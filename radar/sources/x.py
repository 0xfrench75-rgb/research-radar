"""X (Twitter) source.

X's API charges for every post read (pay per use, about half a cent a post as
of December 2026), so the prototype does not call it. Instead, paste
posts you care about into an inbox file (one post or URL per line, or blocks
separated by blank lines). The radar pulls GitHub and arXiv links out of them
and treats each as a lead.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from radar import links


@dataclass
class Lead:
    text: str
    repos: list[str]
    arxiv_ids: list[str]
    url: str = ""
    when: datetime | None = None
    source: str = "X inbox"


def read_inbox(path: str | None) -> list[Lead]:
    if not path or not Path(path).exists():
        return []
    raw = Path(path).read_text(encoding="utf-8")
    kept = "\n".join(line for line in raw.splitlines() if not line.lstrip().startswith("#"))
    blocks = [b.strip() for b in kept.split("\n\n") if b.strip()]
    leads = []
    for block in blocks:
        repos, ids = links.github_repos(block), links.arxiv_ids(block)
        if repos or ids:
            leads.append(Lead(text=" ".join(block.split())[:200], repos=repos, arxiv_ids=ids))
    return leads


def fetch_handles(handles: list[str], warnings: list | None = None) -> list[Lead]:
    if handles and warnings is not None:
        warnings.append("X handles are listed but not fetched: X charges per post read. "
                        "Use [bluesky] handles or the [x] inbox file instead.")
    return []
