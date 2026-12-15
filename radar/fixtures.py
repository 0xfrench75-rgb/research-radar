"""Offline client that answers from radar/demo_data. Used by the demo and tests."""

from __future__ import annotations

import json
from pathlib import Path

from radar.http import HttpError

DATA = Path(__file__).parent / "demo_data"

ROUTES = {
    "export.arxiv.org/api/query?search_query": "arxiv_feed.xml",
    "export.arxiv.org/api/query?id_list": "arxiv_feed.xml",
    "api.github.com/users/example-lab/repos": "users_repos.json",
    "api.github.com/repos/example-lab/tiny-world-model": "repo_twm.json",
    "api.github.com/repos/example-lab/tiny-world-model/readme": "readme_twm.json",
    "api.github.com/repos/example-lab/tiny-world-model/contents": "contents_twm.json",
    "api.github.com/repos/example-lab/tiny-world-model/releases": "releases_twm.json",
    "api.github.com/repos/example-lab/coming-soon-planner": "repo_csp.json",
    "api.github.com/repos/example-lab/coming-soon-planner/readme": "readme_csp.json",
    "api.github.com/repos/example-lab/coming-soon-planner/contents": "contents_csp.json",
    "api.github.com/repos/example-lab/eval-harness": "repo_eh.json",
    "api.github.com/repos/example-lab/eval-harness/readme": "readme_eh.json",
    "api.github.com/repos/example-lab/eval-harness/contents": "contents_eh.json",
    "api.github.com/repos/ada-lab/sparse-policy": "repo_sp.json",
    "api.github.com/repos/ada-lab/sparse-policy/readme": "readme_sp.json",
    "api.github.com/repos/ada-lab/sparse-policy/contents": "contents_sp.json",
    "api.github.com/repos/ada-lab/hier-planner": "repo_hp.json",
    "api.github.com/repos/ada-lab/hier-planner/readme": "readme_hp.json",
    "api.github.com/repos/ada-lab/hier-planner/contents": "contents_hp.json",
    "api.github.com/search/repositories": "search_empty.json",
    "api.github.com/search/repositories?q=2612.00002": "search_repos.json",
    "huggingface.co/api/papers/2612.00003": "hf_paper_00003.json",
    "huggingface.co/api/models": "empty_list.json",
    "huggingface.co/api/models?filter=arxiv:2612.00001": "hf_models_twm.json",
    "huggingface.co/api/daily_papers": "hf_daily.json",
    "public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed": "bsky_feed.json",
    "api.github.com/search/issues": "search_issues.json",
}


class FixtureClient:
    """Answers each URL from the longest matching route. `overrides` swaps a route's file,
    e.g. to simulate code appearing later."""

    def __init__(self, overrides: dict[str, str] | None = None):
        self.calls: list[str] = []
        self.routes = {**ROUTES, **(overrides or {})}

    def get_text(self, url: str, headers: dict | None = None) -> str:
        self.calls.append(url)
        if "daily_papers" in url and "date=2026-12-14" not in url:
            return "[]"  # only one demo day has Daily Papers
        path = url.split("://", 1)[-1].split("?", 1)
        base, query = path[0], (path[1] if len(path) > 1 else "")
        candidates = [k for k in self.routes if (base == k.split("?")[0]) and ("?" not in k or query.startswith(k.split("?")[1]))]
        if not candidates:
            raise HttpError(url, 404)
        name = self.routes[max(candidates, key=len)]
        if name is None:
            raise HttpError(url, 404)
        return (DATA / name).read_text(encoding="utf-8")

    def get_json(self, url: str, headers: dict | None = None):
        return json.loads(self.get_text(url, headers))

    def post_json(self, url: str, payload: dict) -> None:
        self.calls.append(f"POST {url}")
