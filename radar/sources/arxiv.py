"""arXiv source: the public Atom API, no key needed.

API docs: https://info.arxiv.org/help/api/user-manual.html
arXiv asks clients to wait about 3 seconds between calls, so we do.
"""

from __future__ import annotations

import time
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING

from radar.links import normalize_arxiv_id

if TYPE_CHECKING:
    from radar.config import Watchlist
    from radar.http import Client

API = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


@dataclass
class Paper:
    arxiv_id: str
    title: str
    summary: str
    authors: list[str]
    published: datetime
    updated: datetime
    comment: str = ""
    primary_category: str = ""
    abs_url: str = ""
    matched_by: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return f"{self.summary}\n{self.comment}"


def _clean(text: str | None) -> str:
    return " ".join((text or "").split())


def parse_feed(xml_text: str) -> list[Paper]:
    root = ET.fromstring(xml_text)
    papers: list[Paper] = []
    for entry in root.findall("a:entry", NS):
        raw_id = _clean(entry.findtext("a:id", default="", namespaces=NS))
        if not raw_id:
            continue
        arxiv_id = normalize_arxiv_id(raw_id.rsplit("/abs/", 1)[-1])
        primary = entry.find("arxiv:primary_category", NS)
        papers.append(
            Paper(
                arxiv_id=arxiv_id,
                title=_clean(entry.findtext("a:title", default="", namespaces=NS)),
                summary=_clean(entry.findtext("a:summary", default="", namespaces=NS)),
                authors=[
                    _clean(a.findtext("a:name", default="", namespaces=NS))
                    for a in entry.findall("a:author", NS)
                ],
                published=datetime.fromisoformat(entry.findtext("a:published", namespaces=NS)),
                updated=datetime.fromisoformat(entry.findtext("a:updated", namespaces=NS)),
                comment=_clean(entry.findtext("arxiv:comment", default="", namespaces=NS)),
                primary_category=primary.get("term", "") if primary is not None else "",
                abs_url=f"https://arxiv.org/abs/{arxiv_id}",
            )
        )
    return papers


def build_query(kind: str, value: str) -> str:
    if kind == "author":
        return f'au:"{value}"'
    if kind == "category":
        return f"cat:{value}"
    return f'all:"{value}"'


def query_url(search_query: str, max_results: int) -> str:
    params = {
        "search_query": search_query,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": str(max_results),
    }
    return f"{API}?{urllib.parse.urlencode(params)}"


def id_url(arxiv_id: str) -> str:
    return f"{API}?{urllib.parse.urlencode({'id_list': arxiv_id})}"


def fetch_recent(
    client: Client,
    watchlist: Watchlist,
    since: datetime,
    pause: float = 3.0,
    warnings: list[str] | None = None,
) -> list[Paper]:
    """One query per watch item; keep papers first published since `since`."""
    items = (
        [("author", a) for a in watchlist.arxiv_authors]
        + [("query", q) for q in watchlist.arxiv_queries]
        + [("category", c) for c in watchlist.arxiv_categories]
    )
    by_id: dict[str, Paper] = {}
    for i, (kind, value) in enumerate(items):
        if i and pause:
            time.sleep(pause)
        try:
            papers = parse_feed(
                client.get_text(query_url(build_query(kind, value), watchlist.max_results))
            )
        except Exception as err:  # keep going on one bad query
            if warnings is not None:
                warnings.append(f"arXiv {kind} '{value}': {err}")
            continue
        for paper in papers:
            if paper.published < since:
                continue
            kept = by_id.setdefault(paper.arxiv_id, paper)
            kept.matched_by.append(f"{kind}: {value}")
    return sorted(by_id.values(), key=lambda p: p.published, reverse=True)


def fetch_one(client: Client, arxiv_id: str) -> Paper | None:
    papers = parse_feed(client.get_text(id_url(arxiv_id)))
    return papers[0] if papers else None
