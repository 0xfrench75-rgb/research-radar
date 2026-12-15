"""Tests for the research-backed additions: Hugging Face Papers, checklist score, de-duplication.

All offline: they use the fixture client or small stubs, never the network.
"""

import contextlib
import io
import json
import unittest
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest import mock

from radar import cli, digest, links
from radar.claimcheck import assess, has_results_table, pinned_share
from radar.config import Watchlist
from radar.fixtures import DATA, FixtureClient
from radar.http import HttpError
from radar.pipeline import Alert, check_repos, find_code, run
from radar.sources import hf_papers
from radar.sources.arxiv import Paper
from radar.sources.github import GitHub, RepoSnapshot

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)


def paper(arxiv_id: str, summary: str = "No links here.") -> Paper:
    return Paper(arxiv_id, "Title", summary, ["A. Author"], NOW, NOW, abs_url="u")


class StubClient:
    """Answers from a dict of URL (query string ignored) -> JSON; else a 404 (or `status`)."""

    def __init__(self, routes: dict[str, Any], status: int = 404) -> None:
        self.routes = routes
        self.status = status
        self.calls: list[str] = []

    def get_json(self, url: str, headers: dict[str, str] | None = None) -> Any:
        self.calls.append(url)
        base = url.split("?", 1)[0]
        if base in self.routes:
            return self.routes[base]
        raise HttpError(url, self.status)

    def get_text(self, url: str, headers: dict[str, str] | None = None) -> str:
        return json.dumps(self.get_json(url, headers))

    def post_json(self, url: str, payload: dict[str, Any]) -> None:
        self.calls.append(f"POST {url}")


class LinkFormsTest(unittest.TestCase):
    def test_arxiv_links_from_other_sites(self):
        text = (
            "https://huggingface.co/papers/2612.00001 and hf.co/papers/2612.00001v2, "
            "https://www.alphaxiv.org/abs/2612.00003, https://arxiv.org/html/2612.00004v1"
        )
        self.assertEqual(links.arxiv_ids(text), ["2612.00001", "2612.00003", "2612.00004"])

    def test_old_style_ids(self):
        self.assertEqual(links.arxiv_ids("arxiv.org/abs/hep-th/9901001v3"), ["hep-th/9901001"])
        self.assertEqual(links.parse_target("hep-th/9901001"), ("arxiv", "hep-th/9901001"))
        self.assertEqual(links.parse_target("solv-int/9901001v2"), ("arxiv", "solv-int/9901001"))

    def test_repo_case_and_git_suffix_are_one_repo(self):
        self.assertEqual(links.github_repos("github.com/A/B github.com/a/b.git"), ["A/B"])
        self.assertEqual(links.normalize_repo("A/B.git"), "a/b")


class HFPapersTest(unittest.TestCase):
    def test_parse_fixture(self):
        data = json.loads((DATA / "hf_paper_00001.json").read_text())
        hf = hf_papers.parse_paper(data, "2612.00001")
        self.assertEqual(hf.github_repo, "example-lab/tiny-world-model")
        self.assertEqual(hf.linked_models, 1)
        self.assertEqual(hf.url, "https://huggingface.co/papers/2612.00001")

    def test_missing_fields_and_404(self):
        hf = hf_papers.parse_paper({"id": "2612.00009", "linkedModels": [{}, {}]}, "2612.00009")
        self.assertIsNone(hf.github_repo)
        self.assertEqual(hf.linked_models, 2)  # falls back to the list when there is no total
        self.assertIsNone(hf_papers.fetch_paper(StubClient({}), "2612.00009"))


class FindCodeTest(unittest.TestCase):
    hf_url = "https://huggingface.co/api/papers/2612.00009"
    search_url = "https://api.github.com/search/repositories"

    def test_abstract_link_wins(self):
        client = StubClient({self.hf_url: {"githubRepo": "https://github.com/x/hf-repo"}})
        repos, source, hf = find_code(client, paper("2612.00009", "Code: github.com/x/own"))
        self.assertEqual((repos, source), (["x/own"], "paper"))
        self.assertEqual(hf.github_repo, "x/hf-repo")  # still looked up, for its weights count

    def test_hf_before_search(self):
        client = StubClient(
            {
                self.hf_url: {"githubRepo": "https://github.com/x/hf-repo"},
                self.search_url: {"items": [{"full_name": "y/guess"}]},
            }
        )
        repos, source, _ = find_code(client, paper("2612.00009"))
        self.assertEqual((repos, source), (["x/hf-repo"], "hf"))
        self.assertFalse(any(c.startswith(self.search_url) for c in client.calls))

    def test_search_is_the_fallback(self):
        client = StubClient({self.search_url: {"items": [{"full_name": "y/guess"}]}})
        repos, source, hf = find_code(client, paper("2612.00009"))
        self.assertEqual((repos, source, hf), (["y/guess"], "search", None))

    def test_hf_errors_warn_and_fall_back(self):
        client = StubClient({}, status=500)
        warnings: list[str] = []
        repos, source, _ = find_code(client, paper("2612.00009"), warnings=warnings)
        self.assertEqual((repos, source), ([], ""))
        self.assertTrue(any("Hugging Face" in w for w in warnings))

    def test_hf_can_be_turned_off(self):
        client = StubClient({self.hf_url: {"githubRepo": "https://github.com/x/hf-repo"}})
        repos, _, hf = find_code(client, paper("2612.00009"), use_hf=False, use_search=False)
        self.assertEqual((repos, hf), ([], None))
        self.assertEqual(client.calls, [])


class ChecklistScoreTest(unittest.TestCase):
    readme = (
        "## Install\n```bash\npip install -r requirements.txt\n```\n"
        "```bash\npython train.py\npython eval.py --ckpt weights.pt\n```\n\n"
        "| Model | Accuracy |\n| --- | --- |\n| Ours | 91.2 |\n"
    )

    def snap(self, **kw: Any) -> RepoSnapshot:
        base: dict[str, Any] = dict(
            repo="a/b",
            url="u",
            top_level=["src", "train.py", "eval.py", "requirements.txt", "tests"],
            readme=self.readme,
            requirements="torch==2.9.1\nnumpy==2.3.4\n",
            license="MIT",
        )
        base.update(kw)
        return RepoSnapshot(**base)

    def test_full_checklist(self):
        result = assess(self.snap(), now=NOW)
        self.assertEqual(result.score, 10)
        self.assertEqual(result.checklist_summary, "ML code checklist 5/5")

    def test_missing_items_are_named(self):
        result = assess(self.snap(top_level=["src", "requirements.txt"], readme=""), now=NOW)
        self.assertIn(
            "no training, no evaluation, no pretrained models, no results", result.checklist_summary
        )
        self.assertLess(result.score, 8)

    def test_hf_models_count_as_weights(self):
        readme = "```bash\npython train.py\n```"
        without = assess(self.snap(readme=readme), now=NOW)
        with_models = assess(self.snap(readme=readme, hf_linked_models=2), now=NOW)
        self.assertFalse(without.checklist["pretrained models"])
        self.assertTrue(with_models.checklist["pretrained models"])

    def test_pinning(self):
        self.assertEqual(pinned_share("torch==2.9\n# comment\nnumpy>=2\n-e .\n"), 0.5)
        self.assertIsNone(pinned_share("# nothing\n"))
        loose = assess(self.snap(requirements="torch\nnumpy\n"), now=NOW)
        self.assertTrue(any("0% of requirements.txt" in s.label for s in loose.signals))
        locked = assess(self.snap(requirements="", top_level=["src", "uv.lock"]), now=NOW)
        self.assertTrue(any("uv.lock" in s.label for s in locked.signals))

    def test_results_table(self):
        self.assertTrue(has_results_table(self.readme))
        self.assertFalse(has_results_table("| a | b |\n| --- | --- |\n| x | y |\n"))
        self.assertFalse(has_results_table("Results: 91.2 accuracy, no table."))

    def test_ci_counts_like_tests(self):
        no_tests = ["src", "train.py", "eval.py", "requirements.txt"]
        plain = assess(self.snap(top_level=no_tests), now=NOW).score
        with_ci = assess(self.snap(top_level=no_tests, ci_workflows=["ci.yml"]), now=NOW).score
        self.assertEqual(with_ci, plain + 1)

    def test_cautions_are_shown_not_scored(self):
        created = NOW - timedelta(days=30)
        calm = assess(self.snap(stars=500, forks=20), now=NOW)
        odd = assess(
            self.snap(
                stars=500, forks=400, created_at=created, pushed_at=created + timedelta(hours=1)
            ),
            now=NOW,
        )
        self.assertEqual(calm.score, odd.score)
        labels = " ".join(s.label for s in odd.signals)
        self.assertIn("One code drop", labels)
        self.assertIn("forks", labels)
        # A young repo has not had time for follow-up pushes, so it is not flagged.
        young = assess(
            self.snap(created_at=NOW - timedelta(days=2), pushed_at=NOW - timedelta(days=2)),
            now=NOW,
        )
        self.assertNotIn("One code drop", " ".join(s.label for s in young.signals))

    def test_stars_do_not_move_the_score(self):
        self.assertEqual(
            assess(self.snap(stars=0), now=NOW).score, assess(self.snap(stars=90000), now=NOW).score
        )


class SnapshotExtrasTest(unittest.TestCase):
    def test_reads_requirements_when_present(self):
        snap = GitHub(FixtureClient()).snapshot("example-lab/tiny-world-model")
        self.assertIn("torch==", snap.requirements)
        self.assertEqual(snap.ci_workflows, [])


class DedupTest(unittest.TestCase):
    def test_x_post_about_a_digest_paper_is_merged(self):
        result = run(FixtureClient(), Watchlist.load(DATA / "watchlist.toml"), now=NOW, pause=0)
        planner = next(a for a in result.alerts if a.paper and a.paper.arxiv_id == "2612.00002")
        self.assertEqual(planner.also_in, ["your X inbox"])
        self.assertEqual(planner.code_source, "hf")
        leads = [a for a in result.alerts if a.section == "leads"]
        self.assertEqual([a.key for a in leads], ["lead:2612.00077"])
        self.assertIn("Also in your X inbox", digest.render(result))

    def test_renamed_repo_is_checked_once(self):
        meta = {"full_name": "lab/new-name", "html_url": "https://github.com/lab/new-name"}
        client = StubClient(
            {
                "https://api.github.com/repos/lab/old-name": meta,
                "https://api.github.com/repos/lab/new-name": meta,
                "https://api.github.com/search/issues": {"total_count": 0},
            }
        )
        a = Alert(key="a", section="code", title="t", url="u", repos=["lab/old-name"])
        b = Alert(key="b", section="repos", title="t", url="u", repos=["lab/new-name"])
        check_repos(client, [a, b], max_checks=5, now=NOW)
        self.assertIs(a.assessments[0], b.assessments[0])
        repo_calls = [c for c in client.calls if c.endswith(("/old-name", "/new-name"))]
        self.assertEqual(len(repo_calls), 1)


class CheckCommandTest(unittest.TestCase):
    def run_cli(self, *argv: str) -> str:
        out = io.StringIO()
        with mock.patch.object(cli, "HttpClient", FixtureClient), contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(list(argv)), 0)
        return out.getvalue()

    def test_check_paper_uses_hugging_face_link(self):
        text = self.run_cli("check", "https://huggingface.co/papers/2612.00001")
        self.assertIn("Looks runnable", text)
        self.assertIn("ML code checklist 5/5", text)

    def test_check_repo(self):
        text = self.run_cli("check", "example-lab/eval-harness")
        self.assertIn("ML code checklist", text)


if __name__ == "__main__":
    unittest.main()
