"""Offline client that answers from radar/demo_data. Used by the demo and tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from radar.http import Headers, HttpError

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
    "api.github.com/repos/example-lab/tiny-world-model/contents/requirements.txt": "requirements_twm.json",
    "api.github.com/search/repositories": "search_repos.json",
    "huggingface.co/api/papers/2612.00001": "hf_paper_00001.json",
    "huggingface.co/api/papers/2612.00002": "hf_paper_00002.json",
    "api.github.com/search/issues": "search_issues.json",
}


class FixtureClient:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def get_text(self, url: str, headers: Headers | None = None) -> str:
        self.calls.append(url)
        path = url.split("://", 1)[-1].split("?", 1)
        base, query = path[0], (path[1] if len(path) > 1 else "")
        candidates = [
            k
            for k in ROUTES
            if (base == k.split("?")[0]) and ("?" not in k or query.startswith(k.split("?")[1]))
        ]
        if not candidates:
            raise HttpError(url, 404)
        return (DATA / ROUTES[max(candidates, key=len)]).read_text(encoding="utf-8")

    def get_json(self, url: str, headers: Headers | None = None) -> Any:
        return json.loads(self.get_text(url, headers))

    def post_json(self, url: str, payload: dict[str, Any]) -> None:
        self.calls.append(f"POST {url}")
