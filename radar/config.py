"""Watchlist: who and what to follow. Stored as TOML."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Watchlist:
    arxiv_authors: list[str] = field(default_factory=list)
    arxiv_queries: list[str] = field(default_factory=list)
    arxiv_categories: list[str] = field(default_factory=list)
    github_users: list[str] = field(default_factory=list)
    github_repos: list[str] = field(default_factory=list)
    hf_lookup: bool = True
    hf_daily_keywords: list[str] = field(default_factory=list)
    hf_daily_min_upvotes: int = 10
    bluesky_handles: list[str] = field(default_factory=list)
    x_handles: list[str] = field(default_factory=list)
    x_inbox: str | None = None
    lookback_days: int = 7
    max_results: int = 25
    max_checks: int = 10
    search_code: bool = True
    pending_days: int = 60
    max_pending_checks: int = 10

    @classmethod
    def load(cls, path: str | Path) -> "Watchlist":
        path = Path(path)
        with path.open("rb") as fh:
            data = tomllib.load(fh)
        settings = data.get("settings", {})
        arxiv = data.get("arxiv", {})
        github = data.get("github", {})
        hf = data.get("huggingface", {})
        bsky = data.get("bluesky", {})
        x = data.get("x", {})
        inbox = x.get("inbox")
        if inbox and not Path(inbox).is_absolute():
            inbox = str(path.parent / inbox)
        return cls(
            arxiv_authors=list(arxiv.get("authors", [])),
            arxiv_queries=list(arxiv.get("queries", [])),
            arxiv_categories=list(arxiv.get("categories", [])),
            github_users=list(github.get("users", [])),
            github_repos=list(github.get("repos", [])),
            hf_lookup=bool(hf.get("lookup", True)),
            hf_daily_keywords=list(hf.get("daily_keywords", [])),
            hf_daily_min_upvotes=int(hf.get("daily_min_upvotes", 10)),
            bluesky_handles=list(bsky.get("handles", [])),
            x_handles=list(x.get("handles", [])),
            x_inbox=inbox,
            lookback_days=int(settings.get("lookback_days", 7)),
            max_results=int(settings.get("max_results", 25)),
            max_checks=int(settings.get("max_checks", 10)),
            search_code=bool(settings.get("search_code", True)),
            pending_days=int(settings.get("pending_days", 60)),
            max_pending_checks=int(settings.get("max_pending_checks", 10)),
        )
