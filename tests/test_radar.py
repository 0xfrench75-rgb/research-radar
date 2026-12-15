import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from radar import digest, links
from radar.claimcheck import assess
from radar.config import Watchlist
from radar.fixtures import DATA, FixtureClient
from radar.pipeline import commit, run
from radar.sources import arxiv, bluesky, huggingface, x
from radar.sources.github import GitHub, RepoSnapshot
from radar.store import Store

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
LATER = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)


class LinksTest(unittest.TestCase):
    def test_github_repos(self):
        text = "Code: https://github.com/a-lab/model.git, see also github.com/a-lab/model and (github.com/b/c)."
        self.assertEqual(links.github_repos(text), ["a-lab/model", "b/c"])

    def test_skips_non_repo_paths(self):
        self.assertEqual(links.github_repos("https://github.com/orgs/foo"), [])

    def test_arxiv_ids(self):
        self.assertEqual(links.arxiv_ids("arXiv:2612.00001v2 and https://arxiv.org/abs/2401.12345"),
                         ["2612.00001", "2401.12345"])

    def test_parse_target(self):
        self.assertEqual(links.parse_target("2612.00001v3"), ("arxiv", "2612.00001"))
        self.assertEqual(links.arxiv_ids("https://huggingface.co/papers/2612.00001 and alphaxiv.org/abs/2612.00001v2"),
                         ["2612.00001"])
        self.assertEqual(links.github_repos("github.com/A/B and github.com/a/b.git"), ["A/B"])
        self.assertEqual(links.parse_target("https://github.com/a/b"), ("repo", "a/b"))
        self.assertEqual(links.parse_target("a/b"), ("repo", "a/b"))
        with self.assertRaises(ValueError):
            links.parse_target("hello")


class SourcesTest(unittest.TestCase):
    def test_parse_feed(self):
        papers = arxiv.parse_feed((DATA / "arxiv_feed.xml").read_text())
        self.assertEqual([p.arxiv_id for p in papers], ["2612.00001", "2612.00002", "2612.00003", "2611.09999"])
        self.assertEqual(papers[0].authors, ["Ada Researcher", "Ben Example"])
        self.assertEqual(papers[0].primary_category, "cs.RO")

    def test_query_building(self):
        self.assertEqual(arxiv.build_query("author", "Ada Researcher"), 'au:"Ada Researcher"')
        self.assertIn("sortBy=submittedDate", arxiv.query_url("cat:cs.RO", 5))

    def test_hf_lookup(self):
        info = huggingface.lookup(FixtureClient(), "2612.00003")
        self.assertEqual(info.github_repo, "ada-lab/sparse-policy")
        self.assertIsNone(huggingface.lookup(FixtureClient(), "2612.00002"))
        self.assertEqual(huggingface.linked_models(FixtureClient(), "2612.00001"), 2)
        self.assertEqual(huggingface.linked_models(FixtureClient(), "2612.00002"), 0)

    def test_hf_daily_keywords_and_upvotes(self):
        since = datetime(2026, 12, 8, tzinfo=timezone.utc)
        found = huggingface.daily(FixtureClient(), ["world model"], 10, since, NOW)
        self.assertEqual(sorted(p.arxiv_id for p, _ in found), ["2612.00001", "2612.00004"])  # 2612.00005 has 2 upvotes
        self.assertEqual(huggingface.daily(FixtureClient(), [], 10, since, NOW), [])

    def test_bluesky(self):
        since = datetime(2026, 12, 8, tzinfo=timezone.utc)
        leads = bluesky.fetch(FixtureClient(), ["ada.example.social"], since)
        self.assertEqual(len(leads), 1)  # the coffee post has no links; the old post is too old
        self.assertEqual(leads[0].repos, ["example-lab/eval-harness"])
        self.assertEqual(leads[0].arxiv_ids, ["2612.00003"])
        self.assertEqual(leads[0].url, "https://bsky.app/profile/ada.example.social/post/1")

    def test_x_handles_warn(self):
        warnings = []
        x.fetch_handles(["someone"], warnings)
        self.assertEqual(len(warnings), 1)


class ClaimCheckTest(unittest.TestCase):
    def snap(self, repo):
        return GitHub(FixtureClient()).snapshot(repo)

    def test_runnable_repo(self):
        result = assess(self.snap("example-lab/tiny-world-model"), now=NOW, arxiv_id="2612.00001", linked_models=2)
        self.assertEqual(result.verdict, "Looks runnable")
        self.assertIn("README cites this paper", [s.label for s in result.signals])

    def test_placeholder_repo(self):
        self.assertTrue(assess(self.snap("example-lab/coming-soon-planner"), now=NOW).verdict.startswith("Placeholder"))

    def test_missing_repo(self):
        snap = self.snap("nobody/nothing")
        self.assertTrue(snap.missing)
        self.assertEqual(assess(snap, now=NOW).score, 0)

    def test_repo_about_another_paper_is_flagged(self):
        result = assess(self.snap("example-lab/tiny-world-model"), now=NOW, arxiv_id="2612.09999", title="Something else")
        self.assertIn("README doesn't mention this paper", [s.label for s in result.signals])

    def test_archived_and_complaints_lower_score(self):
        base = dict(repo="a/b", url="u", top_level=["train.py", "requirements.txt"], readme="```bash\npython train.py\n```")
        good = assess(RepoSnapshot(**base), now=NOW).score
        worse = assess(RepoSnapshot(**base, archived=True, repro_issue_count=5), now=NOW).score
        self.assertLess(worse, good)


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.watchlist = Watchlist.load(DATA / "watchlist.toml")

    def test_demo_run(self):
        result = run(FixtureClient(), self.watchlist, now=NOW, pause=0)
        by_key = {a.key: a for a in result.alerts}
        self.assertEqual(by_key["paper:2612.00001:code"].code_source, "abstract")
        self.assertEqual(by_key["paper:2612.00003:code"].code_source, "huggingface")
        self.assertEqual(by_key["paper:2612.00002:placeholder"].section, "nocode")
        self.assertEqual(by_key["paper:2612.00004:nocode"].section, "nocode")  # from Hugging Face daily
        self.assertNotIn("paper:2612.00005:nocode", by_key)  # too few upvotes
        self.assertNotIn("paper:2611.09999:nocode", by_key)  # outside lookback
        self.assertNotIn("repo:example-lab/tiny-world-model", by_key)  # same news as the paper
        self.assertIn("repo:example-lab/eval-harness", by_key)
        self.assertTrue(any(k.startswith("release:") for k in by_key))
        self.assertEqual(sum(k.startswith("lead:") for k in by_key), 2)  # one Bluesky, one X inbox
        text = digest.render(result)
        self.assertIn("Code released", text)
        self.assertIn("linked by the authors on Hugging Face", text)
        data = json.loads(digest.to_json(result))
        self.assertEqual(len(data["alerts"]), len(result.alerts))

    def test_second_run_shows_nothing_new(self):
        store = Store(":memory:")
        first = run(FixtureClient(), self.watchlist, store=store, now=NOW, pause=0)
        commit(store, first)
        second = run(FixtureClient(), self.watchlist, store=store, now=NOW, pause=0)
        self.assertEqual(second.alerts, [])
        self.assertEqual(second.skipped_seen, len(first.alerts))

    def test_code_that_arrives_later_alerts(self):
        store = Store(":memory:")
        commit(store, run(FixtureClient(), self.watchlist, store=store, now=NOW, pause=0))
        self.assertEqual(store.pending_count(), 2)  # 2612.00002 (placeholder) and 2612.00004
        # Two weeks later the papers are out of the lookback window, and real code shows up for 2612.00002.
        late = FixtureClient(overrides={"api.github.com/search/repositories?q=2612.00002": "search_repos_late.json"})
        result = run(late, self.watchlist, store=store, now=LATER, pause=0)
        found = [a for a in result.alerts if a.key == "paper:2612.00002:code"]
        self.assertEqual(len(found), 1)
        self.assertIn("waiting on", found[0].note)
        self.assertEqual(found[0].assessments[0].repo, "ada-lab/hier-planner")
        commit(store, result)
        self.assertEqual(store.pending_count(), 1)

    def test_waiting_papers_expire(self):
        store = Store(":memory:")
        commit(store, run(FixtureClient(), self.watchlist, store=store, now=NOW, pause=0))
        self.assertEqual(store.due_pending(10, LATER, max_age_days=5, skip=set()), [])

    def test_config_resolves_inbox_path(self):
        self.assertTrue(self.watchlist.x_inbox.endswith("demo_data/x_inbox.txt"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "w.toml"
            path.write_text("[arxiv]\nqueries = ['x']\n")
            w = Watchlist.load(path)
            self.assertEqual(w.arxiv_queries, ["x"])
            self.assertTrue(w.hf_lookup)


class CliTest(unittest.TestCase):
    def test_init_copies_example(self):
        from radar.cli import main
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "watchlist.toml"
            self.assertEqual(main(["init", str(dest)]), 0)
            self.assertIn("[bluesky]", dest.read_text())
            self.assertEqual(main(["init", str(dest)]), 1)

    def test_bad_target(self):
        from radar.cli import main
        self.assertEqual(main(["check", "not a thing"]), 2)


if __name__ == "__main__":
    unittest.main()
