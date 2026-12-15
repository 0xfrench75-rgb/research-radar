"""GitHub source: the public REST API. Works without a token (60 calls/hour);
set GITHUB_TOKEN for 5,000/hour."""

from __future__ import annotations

import base64
import contextlib
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from radar.http import Client, HttpError

API = "https://api.github.com"


def _dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


@dataclass
class RepoEvent:
    kind: str  # "new_repo" or "release"
    repo: str
    title: str
    url: str
    when: datetime
    description: str = ""


@dataclass
class RepoSnapshot:
    """Everything the claim check looks at for one repo."""

    repo: str
    url: str
    description: str = ""
    stars: int = 0
    forks: int = 0
    license: str | None = None
    archived: bool = False
    pushed_at: datetime | None = None
    created_at: datetime | None = None
    language: str | None = None
    readme: str = ""
    top_level: list[str] = field(default_factory=list)
    repro_issue_count: int = 0
    missing: bool = False
    # Read only when the matching file or folder exists, so most repos cost no extra calls.
    requirements: str = ""  # text of requirements.txt
    ci_workflows: list[str] = field(default_factory=list)  # files in .github/workflows
    # Models on the Hugging Face Hub that cite the paper (set by the pipeline, not GitHub).
    hf_linked_models: int = 0


class GitHub:
    def __init__(self, client: Client) -> None:
        self.client = client

    def _get(self, path: str, **params: str | int) -> Any:
        query = f"?{urllib.parse.urlencode(params)}" if params else ""
        return self.client.get_json(f"{API}{path}{query}")

    def new_repos(self, owner: str, since: datetime) -> list[RepoEvent]:
        """Repos an account (user or org) created since `since`."""
        repos = self._get(f"/users/{owner}/repos", sort="created", direction="desc", per_page=30)
        events = []
        for r in repos:
            created = _dt(r.get("created_at"))
            if r.get("fork") or not created or created < since:
                continue
            events.append(
                RepoEvent(
                    "new_repo",
                    r["full_name"],
                    r["full_name"],
                    r["html_url"],
                    created,
                    r.get("description") or "",
                )
            )
        return events

    def releases(self, repo: str, since: datetime) -> list[RepoEvent]:
        events = []
        for rel in self._get(f"/repos/{repo}/releases", per_page=10):
            published = _dt(rel.get("published_at"))
            if rel.get("draft") or not published or published < since:
                continue
            name = rel.get("name") or rel.get("tag_name") or "release"
            events.append(
                RepoEvent(
                    "release",
                    repo,
                    f"{repo} {name}",
                    rel["html_url"],
                    published,
                    rel.get("body") or "",
                )
            )
        return events

    def search_code_for_paper(self, arxiv_id: str, limit: int = 3) -> list[str]:
        """Repos whose README or description mentions the arXiv id."""
        data = self._get(
            "/search/repositories",
            q=f"{arxiv_id} in:readme,description",
            sort="stars",
            per_page=limit,
        )
        return [item["full_name"] for item in data.get("items", [])[:limit]]

    def _file_text(self, repo: str, path: str) -> str:
        data = self._get(f"/repos/{repo}/contents/{path}")
        if isinstance(data, dict) and data.get("encoding") == "base64":
            return base64.b64decode(data.get("content", "")).decode("utf-8", errors="replace")
        return ""

    def snapshot(self, repo: str) -> RepoSnapshot:
        try:
            meta = self._get(f"/repos/{repo}")
        except HttpError as err:
            if err.status == 404:
                return RepoSnapshot(repo=repo, url=f"https://github.com/{repo}", missing=True)
            raise
        snap = RepoSnapshot(
            repo=meta["full_name"],
            url=meta["html_url"],
            description=meta.get("description") or "",
            stars=meta.get("stargazers_count", 0),
            forks=meta.get("forks_count", 0),
            license=(meta.get("license") or {}).get("spdx_id"),
            archived=bool(meta.get("archived")),
            pushed_at=_dt(meta.get("pushed_at")),
            created_at=_dt(meta.get("created_at")),
            language=meta.get("language"),
        )
        try:
            readme = self._get(f"/repos/{repo}/readme")
            if readme.get("encoding") == "base64":
                snap.readme = base64.b64decode(readme.get("content", "")).decode(
                    "utf-8", errors="replace"
                )
        except HttpError:
            pass
        with contextlib.suppress(HttpError):
            snap.top_level = [item["name"] for item in self._get(f"/repos/{repo}/contents")]
        names = {n.lower() for n in snap.top_level}
        if "requirements.txt" in names:
            with contextlib.suppress(HttpError):
                snap.requirements = self._file_text(repo, "requirements.txt")
        if ".github" in names:
            with contextlib.suppress(HttpError):
                listing = self._get(f"/repos/{repo}/contents/.github/workflows")
                snap.ci_workflows = [
                    item["name"]
                    for item in listing
                    if item.get("name", "").endswith((".yml", ".yaml"))
                ]
        try:
            issues = self._get(
                "/search/issues",
                q=f"repo:{snap.repo} is:issue reproduce OR reproduction OR reproducible",
                per_page=1,
            )
            snap.repro_issue_count = int(issues.get("total_count", 0))
        except HttpError:
            pass
        return snap
