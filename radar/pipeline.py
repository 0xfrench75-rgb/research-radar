"""One radar run: gather, keep what's new, check the code, write a digest."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from radar import links
from radar.claimcheck import Assessment, assess
from radar.sources import arxiv, hf_papers, x
from radar.sources.arxiv import Paper
from radar.sources.github import GitHub
from radar.sources.hf_papers import HFPaper

if TYPE_CHECKING:
    from radar.config import Watchlist
    from radar.http import Client
    from radar.store import Store

SECTIONS = {
    "code": "Code released",
    "nocode": "Papers to watch (no code yet)",
    "repos": "New repos and releases",
    "leads": "Leads from your X inbox",
}


# Where a paper's repo link came from, most trusted first.
CODE_SOURCES = {
    "paper": "",
    "hf": " (linked on the paper's Hugging Face page)",
    "search": " (found by searching GitHub for the arXiv id; confirm it is the official code)",
}
MAX_HF_LOOKUPS = 25
MAX_GITHUB_SEARCHES = 10


@dataclass
class Alert:
    key: str
    section: str
    title: str
    url: str
    when: datetime | None = None
    paper: Paper | None = None
    repos: list[str] = field(default_factory=list)
    code_source: str = ""  # a key of CODE_SOURCES when repos came from a paper
    hf: HFPaper | None = None
    note: str = ""
    also_in: list[str] = field(default_factory=list)  # other sources that pointed here
    assessments: list[Assessment] = field(default_factory=list)

    @property
    def found_by_search(self) -> bool:
        return self.code_source == "search"


@dataclass
class RunResult:
    since: datetime
    now: datetime
    alerts: list[Alert]
    warnings: list[str]
    skipped_seen: int = 0


@dataclass
class _Budget:
    hf: int = MAX_HF_LOOKUPS
    search: int = MAX_GITHUB_SEARCHES


def find_code(
    client: Client,
    paper: Paper,
    *,
    use_hf: bool = True,
    use_search: bool = True,
    budget: _Budget | None = None,
    warnings: list[str] | None = None,
) -> tuple[list[str], str, HFPaper | None]:
    """A paper's repos, where they came from, and its Hugging Face record if looked up.

    Order of trust: links in the abstract or comment, then the repo attached on the
    paper's Hugging Face page, then a GitHub search for the arXiv id.
    """
    budget = budget or _Budget()
    warnings = warnings if warnings is not None else []
    hf: HFPaper | None = None
    if use_hf and budget.hf > 0:
        budget.hf -= 1
        try:
            hf = hf_papers.fetch_paper(client, paper.arxiv_id)
        except Exception as err:
            warnings.append(f"Hugging Face Papers for {paper.arxiv_id}: {err}")
    repos = links.github_repos(paper.text)
    if repos:
        return repos, "paper", hf
    if hf and hf.github_repo:
        return [hf.github_repo], "hf", hf
    if use_search and budget.search > 0:
        budget.search -= 1
        try:
            found = GitHub(client).search_code_for_paper(paper.arxiv_id)
        except Exception as err:
            warnings.append(f"GitHub search for {paper.arxiv_id}: {err}")
        else:
            if found:
                return found, "search", hf
    return [], "", hf


def gather(
    client: Client, watchlist: Watchlist, now: datetime | None = None, pause: float = 3.0
) -> tuple[list[Alert], list[str], datetime]:
    now = now or datetime.now(UTC)
    since = now - timedelta(days=watchlist.lookback_days)
    warnings: list[str] = []
    gh = GitHub(client)
    alerts: list[Alert] = []
    budget = _Budget()

    for paper in arxiv.fetch_recent(client, watchlist, since, pause=pause, warnings=warnings):
        repos, source, hf = find_code(
            client,
            paper,
            use_hf=watchlist.hf_papers,
            use_search=watchlist.search_code,
            budget=budget,
            warnings=warnings,
        )
        section = "code" if repos else "nocode"
        alerts.append(
            Alert(
                key=f"paper:{paper.arxiv_id}:{section}",
                section=section,
                title=paper.title,
                url=paper.abs_url,
                when=paper.published,
                paper=paper,
                repos=repos,
                code_source=source,
                hf=hf,
                note="Matched your watchlist: " + "; ".join(paper.matched_by),
            )
        )

    linked = {links.normalize_repo(r) for a in alerts for r in a.repos}
    for owner in watchlist.github_users:
        try:
            for ev in gh.new_repos(owner, since):
                alerts.append(
                    Alert(
                        key=f"repo:{ev.repo}",
                        section="repos",
                        title=f"New repo {ev.repo}",
                        url=ev.url,
                        when=ev.when,
                        repos=[ev.repo],
                        note=ev.description,
                    )
                )
        except Exception as err:
            warnings.append(f"GitHub account {owner}: {err}")
    for repo in watchlist.github_repos:
        try:
            for ev in gh.releases(repo, since):
                alerts.append(
                    Alert(
                        key=f"release:{ev.url}",
                        section="repos",
                        title=f"Release {ev.title}",
                        url=ev.url,
                        when=ev.when,
                        repos=[ev.repo],
                    )
                )
        except Exception as err:
            warnings.append(f"GitHub repo {repo}: {err}")
    # A new repo that a paper above already links to is the same news; keep the paper entry.
    alerts = [
        a
        for a in alerts
        if not (a.key.startswith("repo:") and links.normalize_repo(a.repos[0]) in linked)
    ]

    x.fetch_handles(watchlist.x_handles, warnings)
    for lead in x.read_inbox(watchlist.x_inbox):
        same = _matching_alert(alerts, lead.arxiv_ids, lead.repos)
        if same is not None:
            # The post is about something already in the digest: note it there, once.
            if "your X inbox" not in same.also_in:
                same.also_in.append("your X inbox")
            continue
        ident = ",".join(sorted(lead.repos + lead.arxiv_ids))
        alerts.append(
            Alert(
                key=f"lead:{ident}",
                section="leads",
                title=lead.text,
                url="",
                repos=lead.repos,
                note=", ".join(f"arXiv {i}" for i in lead.arxiv_ids),
            )
        )
    return alerts, warnings, since


def _matching_alert(alerts: list[Alert], arxiv_ids: list[str], repos: list[str]) -> Alert | None:
    """The first alert about one of these papers, or failing that one of these repos."""
    ids = {links.normalize_arxiv_id(i) for i in arxiv_ids}
    for alert in alerts:
        if alert.paper and alert.paper.arxiv_id in ids:
            return alert
    wanted = {links.normalize_repo(r) for r in repos}
    for alert in alerts:
        if wanted & {links.normalize_repo(r) for r in alert.repos}:
            return alert
    return None


def check_repos(
    client: Client,
    alerts: list[Alert],
    max_checks: int,
    now: datetime | None = None,
    warnings: list[str] | None = None,
) -> None:
    gh = GitHub(client)
    cache: dict[str, Assessment] = {}
    checked = 0
    for alert in alerts:
        for repo in alert.repos:
            key = links.normalize_repo(repo)
            if key not in cache:
                if checked >= max_checks:
                    continue
                checked += 1
                try:
                    snap = gh.snapshot(repo)
                except Exception as err:
                    if warnings is not None:
                        warnings.append(f"Check of {repo}: {err}")
                    continue
                if alert.hf is not None:
                    snap.hf_linked_models = alert.hf.linked_models
                result = assess(snap, now=now)
                # GitHub follows renames, so an old link and the new name are one repo.
                cache[key] = cache[links.normalize_repo(snap.repo)] = result
            if cache[key] not in alert.assessments:
                alert.assessments.append(cache[key])


def run(
    client: Client,
    watchlist: Watchlist,
    store: Store | None = None,
    now: datetime | None = None,
    pause: float = 3.0,
    show_all: bool = False,
) -> RunResult:
    now = now or datetime.now(UTC)
    alerts, warnings, since = gather(client, watchlist, now=now, pause=pause)
    skipped = 0
    if store is not None and not show_all:
        fresh = store.unseen([a.key for a in alerts])
        skipped = len(alerts) - len(fresh)
        alerts = [a for a in alerts if a.key in fresh]
    check_repos(client, alerts, watchlist.max_checks, now=now, warnings=warnings)
    # A paper whose only "code" is a placeholder repo is not a code release yet. File it under
    # papers to watch, with its own key, so the real release still alerts later.
    placeholders = []
    for a in alerts:
        if (
            a.section == "code"
            and a.assessments
            and all(c.verdict.startswith("Placeholder") for c in a.assessments)
        ):
            a.section = "nocode"
            a.key = f"paper:{a.paper.arxiv_id}:placeholder"
            placeholders.append(a.key)
    if store is not None and not show_all and placeholders:
        fresh = store.unseen(placeholders)
        before = len(alerts)
        alerts = [a for a in alerts if a.key not in placeholders or a.key in fresh]
        skipped += before - len(alerts)
    return RunResult(since=since, now=now, alerts=alerts, warnings=warnings, skipped_seen=skipped)
