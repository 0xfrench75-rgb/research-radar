"""Hugging Face Papers: a free, keyless lookup from an arXiv id to its code and weights.

Since Papers with Code was retired in July 2025, the Hugging Face paper page is the
main open place where authors and readers attach a GitHub repo to an arXiv paper.
`GET https://huggingface.co/api/papers/{arxiv_id}` returns JSON that, when someone
has added them, includes `githubRepo`, `githubStars`, `projectPage` and the models,
datasets and Spaces on the Hub that cite the paper (`numTotalModels` and friends).

The lookup is optional: a paper that is not indexed on Hugging Face returns 404,
and any error leaves the radar to its other ways of finding code.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from radar import links
from radar.http import HttpError

if TYPE_CHECKING:
    from radar.http import Client

API = "https://huggingface.co/api/papers"


@dataclass(frozen=True, slots=True)
class HFPaper:
    arxiv_id: str
    github_repo: str | None = None  # "owner/name"
    github_stars: int | None = None
    project_page: str | None = None
    linked_models: int = 0
    linked_datasets: int = 0
    linked_spaces: int = 0

    @property
    def url(self) -> str:
        return f"https://huggingface.co/papers/{self.arxiv_id}"


def paper_url(arxiv_id: str) -> str:
    return f"{API}/{links.normalize_arxiv_id(arxiv_id)}"


def _count(data: dict[str, Any], total_key: str, list_key: str) -> int:
    total = data.get(total_key)
    if isinstance(total, int):
        return total
    return len(data.get(list_key) or [])


def parse_paper(data: dict[str, Any], arxiv_id: str) -> HFPaper:
    repos = links.github_repos(data.get("githubRepo") or "")
    stars = data.get("githubStars")
    return HFPaper(
        arxiv_id=links.normalize_arxiv_id(str(data.get("id") or arxiv_id)),
        github_repo=repos[0] if repos else None,
        github_stars=stars if isinstance(stars, int) else None,
        project_page=data.get("projectPage") or None,
        linked_models=_count(data, "numTotalModels", "linkedModels"),
        linked_datasets=_count(data, "numTotalDatasets", "linkedDatasets"),
        linked_spaces=_count(data, "numTotalSpaces", "linkedSpaces"),
    )


def fetch_paper(client: Client, arxiv_id: str) -> HFPaper | None:
    """The paper's Hugging Face record, or None if Hugging Face has not indexed it."""
    try:
        data = client.get_json(paper_url(arxiv_id))
    except HttpError as err:
        if err.status == 404:
            return None
        raise
    if not isinstance(data, dict):
        return None
    return parse_paper(data, arxiv_id)
