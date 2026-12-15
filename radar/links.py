"""Find GitHub repos and arXiv ids inside free text (abstracts, READMEs, posts)."""

from __future__ import annotations

import re

_GITHUB = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9_.-]+)"
)
# New-style ids (2401.12345) and old-style ids (hep-th/9901001), with an optional version.
_ID = r"(\d{4}\.\d{4,5}|[a-z][a-z-]*(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?"
# The same paper is linked from arXiv itself and from the sites people share it on.
_ARXIV = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf|html)/"
    r"|(?:huggingface\.co|hf\.co)/papers/"
    r"|alphaxiv\.org/(?:abs|overview)/"
    r"|arXiv:\s?)" + _ID,
    re.IGNORECASE,
)
_VERSION = re.compile(r"v\d+$")
_NOT_REPOS = {
    "orgs",
    "settings",
    "features",
    "topics",
    "sponsors",
    "about",
    "pricing",
    "marketplace",
}


def normalize_arxiv_id(arxiv_id: str) -> str:
    """Drop the version suffix, so v1 and v2 of a paper are the same item."""
    return _VERSION.sub("", arxiv_id.strip())


def normalize_repo(slug: str) -> str:
    """Case-insensitive key for an 'owner/name' slug (GitHub treats both as the same repo)."""
    return slug.strip().removesuffix(".git").lower()


def github_repos(text: str) -> list[str]:
    """Return unique 'owner/name' strings in the order they appear."""
    found: list[str] = []
    seen: set[str] = set()
    for owner, name in _GITHUB.findall(text or ""):
        name = name.rstrip(".,;:)]}'\"").removesuffix(".git")
        if not name or owner.lower() in _NOT_REPOS:
            continue
        slug = f"{owner}/{name}"
        if normalize_repo(slug) not in seen:
            seen.add(normalize_repo(slug))
            found.append(slug)
    return found


def arxiv_ids(text: str) -> list[str]:
    """Return unique arXiv ids (without version) in the order they appear."""
    found: list[str] = []
    for raw in _ARXIV.findall(text or ""):
        arxiv_id = normalize_arxiv_id(raw)
        if arxiv_id not in found:
            found.append(arxiv_id)
    return found


def parse_target(target: str) -> tuple[str, str]:
    """Classify a CLI target as ('repo', 'owner/name') or ('arxiv', id)."""
    target = target.strip()
    if re.fullmatch(_ID, target):
        return "arxiv", normalize_arxiv_id(target)
    ids = arxiv_ids(target)
    if ids:
        return "arxiv", ids[0]
    repos = github_repos(target)
    if repos:
        return "repo", repos[0]
    if re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", target):
        return "repo", target
    raise ValueError(f"Not a GitHub repo or arXiv id: {target}")
