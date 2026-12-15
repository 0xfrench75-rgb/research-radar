"""Hugging Face Papers: free, no key.

Authors can attach their GitHub repo to a paper's page there, which makes it a
better source of "official code" than searching GitHub. Since Papers with Code
shut down in July 2025, its links redirect to Hugging Face Papers.
Field names follow Hugging Face's published OpenAPI spec for /api/papers and
/api/daily_papers.
"""

from __future__ import annotations

import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timedelta

from radar import links
from radar.http import HttpError
from radar.sources.arxiv import Paper

API = "https://huggingface.co/api"


@dataclass
class HfInfo:
    arxiv_id: str
    github_repo: str | None
    github_stars: int | None
    upvotes: int


def _repo(url: str | None) -> str | None:
    found = links.github_repos(url or "")
    return found[0] if found else None


def lookup(client, arxiv_id: str) -> HfInfo | None:
    """The paper's Hugging Face page, or None if it isn't indexed there."""
    try:
        data = client.get_json(f"{API}/papers/{arxiv_id}")
    except HttpError as err:
        if err.status == 404:
            return None
        raise
    return HfInfo(arxiv_id, _repo(data.get("githubRepo")), data.get("githubStars"), int(data.get("upvotes") or 0))


def linked_models(client, arxiv_id: str) -> int:
    """How many Hugging Face models cite this paper (a sign weights were released)."""
    try:
        return len(client.get_json(f"{API}/models?filter=arxiv:{arxiv_id}&limit=20"))
    except HttpError:
        return 0


def _dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def daily(client, keywords: list[str], min_upvotes: int, since: datetime, now: datetime,
          warnings: list | None = None) -> list[tuple[Paper, HfInfo]]:
    """Daily Papers since `since` whose title or abstract contains a keyword."""
    if not keywords:
        return []
    found: dict[str, tuple[Paper, HfInfo]] = {}
    day = since.date()
    while day <= now.date():
        url = f"{API}/daily_papers?{urllib.parse.urlencode({'date': day.isoformat(), 'limit': 100})}"
        day += timedelta(days=1)
        try:
            items = client.get_json(url)
        except Exception as err:
            if warnings is not None:
                warnings.append(f"Hugging Face daily papers {day - timedelta(days=1)}: {err}")
            continue
        for item in items:
            p = item.get("paper") or item
            text = f"{p.get('title', '')} {p.get('summary', '')}".lower()
            hits = [k for k in keywords if k.lower() in text]
            if not hits or int(p.get("upvotes") or 0) < min_upvotes or p.get("id") in found:
                continue
            published = _dt(p["publishedAt"])
            paper = Paper(
                arxiv_id=p["id"], title=" ".join(p.get("title", "").split()), summary=p.get("summary", ""),
                authors=[a.get("name", "") for a in p.get("authors", [])], published=published, updated=published,
                abs_url=f"https://arxiv.org/abs/{p['id']}",
                matched_by=[f"Hugging Face daily: {', '.join(hits)} ({p.get('upvotes', 0)} upvotes)"],
            )
            found[p["id"]] = (paper, HfInfo(p["id"], _repo(p.get("githubRepo")), p.get("githubStars"),
                                            int(p.get("upvotes") or 0)))
    return list(found.values())
