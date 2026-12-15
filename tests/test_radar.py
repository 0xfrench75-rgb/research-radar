import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from radar import digest, links
from radar.claimcheck import assess
from radar.config import Watchlist
from radar.fixtures import DATA, FixtureClient
from radar.pipeline import run
from radar.sources import arxiv, x
from radar.sources.github import GitHub, RepoSnapshot
from radar.store import Store

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)


class LinksTest(unittest.TestCase):
    def test_github_repos(self):
        text = "Code: https://github.com/a-lab/model.git, see also github.com/a-lab/model and (github.com/b/c)."
        self.assertEqual(links.github_repos(text), ["a-lab/model", "b/c"])

    def test_skips_non_repo_paths(self):
        self.assertEqual(links.github_repos("https://github.com/orgs/foo"), [])

    def test_arxiv_ids(self):
        self.assertEqual(
            links.arxiv_ids("arXiv:2612.00001v2 and https://arxiv.org/abs/2401.12345"),
            ["2612.00001", "2401.12345"],
        )

    def test_parse_target(self):
        self.assertEqual(links.parse_target("2612.00001v3"), ("arxiv", "2612.00001"))
        self.assertEqual(links.parse_target("https://github.com/a/b"), ("repo", "a/b"))
        self.assertEqual(links.parse_target("a/b"), ("repo", "a/b"))
        with self.assertRaises(ValueError):
            links.parse_target("hello")


class ArxivTest(unittest.TestCase):
    def test_parse_feed(self):
        papers = arxiv.parse_feed((DATA / "arxiv_feed.xml").read_text())
        self.assertEqual(len(papers), 3)
        self.assertEqual(papers[1].arxiv_id, "2612.00002")
        self.assertEqual(papers[0].authors, ["Ada Researcher", "Ben Example"])
        self.assertEqual(papers[0].primary_category, "cs.RO")

    def test_query_building(self):
        self.assertEqual(arxiv.build_query("author", "Ada Researcher"), 'au:"Ada Researcher"')
        self.assertIn("sortBy=submittedDate", arxiv.query_url("cat:cs.RO", 5))


class ClaimCheckTest(unittest.TestCase):
    def test_runnable_repo(self):
        snap = GitHub(FixtureClient()).snapshot("example-lab/tiny-world-model")
        result = assess(snap, now=NOW)
        self.assertEqual(result.verdict, "Looks runnable")

    def test_placeholder_repo(self):
        snap = GitHub(FixtureClient()).snapshot("example-lab/coming-soon-planner")
        self.assertTrue(assess(snap, now=NOW).verdict.startswith("Placeholder"))

    def test_missing_repo(self):
        snap = GitHub(FixtureClient()).snapshot("nobody/nothing")
        self.assertTrue(snap.missing)
        self.assertEqual(assess(snap, now=NOW).score, 0)

    def test_archived_and_complaints_lower_score(self):
        base = dict(
            repo="a/b",
            url="u",
            top_level=["train.py", "requirements.txt"],
            readme="```bash\npython train.py\n```",
        )
        good = assess(RepoSnapshot(**base), now=NOW).score
        worse = assess(RepoSnapshot(**base, archived=True, repro_issue_count=5), now=NOW).score
        self.assertLess(worse, good)


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.watchlist = Watchlist.load(DATA / "watchlist.toml")

    def test_demo_run(self):
        result = run(FixtureClient(), self.watchlist, now=NOW, pause=0)
        sections = {a.key: a.section for a in result.alerts}
        self.assertEqual(sections["paper:2612.00001:code"], "code")
        self.assertEqual(sections["paper:2612.00002:placeholder"], "nocode")
        self.assertNotIn("paper:2611.09999:nocode", sections)  # outside lookback
        self.assertNotIn("repo:example-lab/tiny-world-model", sections)  # same news as the paper
        self.assertIn("repo:example-lab/eval-harness", sections)
        self.assertTrue(any(k.startswith("release:") for k in sections))
        self.assertTrue(any(k.startswith("lead:") for k in sections))
        # The X post about 2612.00002 is folded into that paper, not a second alert.
        self.assertNotIn("lead:2612.00002,example-lab/coming-soon-planner", sections)
        text = digest.render(result)
        self.assertIn("Code released", text)
        self.assertIn("Looks runnable", text)

    def test_second_run_shows_nothing_new(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "state.db")
            first = run(FixtureClient(), self.watchlist, store=store, now=NOW, pause=0)
            store.mark([a.key for a in first.alerts])
            second = run(FixtureClient(), self.watchlist, store=store, now=NOW, pause=0)
            self.assertEqual(second.alerts, [])
            self.assertEqual(second.skipped_seen, len(first.alerts))

    def test_x_handles_warn(self):
        warnings = []
        x.fetch_handles(["someone"], warnings)
        self.assertEqual(len(warnings), 1)


if __name__ == "__main__":
    unittest.main()
