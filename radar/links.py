"""Find GitHub repos and arXiv ids inside free text (abstracts, READMEs, posts)."""

from __future__ import annotations

import re

_GITHUB = re.compile(r"(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9_.-]+)")
_ARXIV = re.compile(r"(?:arxiv\.org/(?:abs|pdf)/|arXiv:\s?)(\d{4}\.\d{4,5})(?:v\d+)?", re.IGNORECASE)
_NOT_REPOS = {"orgs", "settings", "features", "topics", "sponsors", "about", "pricing", "marketplace"}


def github_repos(text: str) -> list[str]:
    """Return unique 'owner/name' strings in the order they appear."""
    found: list[str] = []
    for owner, name in _GITHUB.findall(text or ""):
        name = name.rstrip(".,;:)]}'\"")
        if name.endswith(".git"):
            name = name[:-4]
        if not name or owner.lower() in _NOT_REPOS:
            continue
        slug = f"{owner}/{name}"
        if slug.lower() not in {f.lower() for f in found}:
            found.append(slug)
    return found


def arxiv_ids(text: str) -> list[str]:
    found: list[str] = []
    for arxiv_id in _ARXIV.findall(text or ""):
        if arxiv_id not in found:
            found.append(arxiv_id)
    return found


def parse_target(target: str) -> tuple[str, str]:
    """Classify a CLI target as ('repo', 'owner/name') or ('arxiv', id)."""
    target = target.strip()
    ids = arxiv_ids(target) or ([target] if re.fullmatch(r"\d{4}\.\d{4,5}(v\d+)?", target) else [])
    if ids:
        return "arxiv", ids[0].split("v")[0]
    repos = github_repos(target)
    if repos:
        return "repo", repos[0]
    if re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", target):
        return "repo", target
    raise ValueError(f"Not a GitHub repo or arXiv id: {target}")
