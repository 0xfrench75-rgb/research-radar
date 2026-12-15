"""One radar run: gather, keep what's new, check the code, write a digest."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from radar import links
from radar.claimcheck import Assessment, assess
from radar.sources import arxiv, x
from radar.sources.arxiv import Paper
from radar.sources.github import GitHub

SECTIONS = {
    "code": "Code released",
    "nocode": "Papers to watch (no code yet)",
    "repos": "New repos and releases",
    "leads": "Leads from your X inbox",
}


@dataclass
class Alert:
    key: str
    section: str
    title: str
    url: str
    when: datetime | None = None
    paper: Paper | None = None
    repos: list[str] = field(default_factory=list)
    found_by_search: bool = False
    note: str = ""
    assessments: list[Assessment] = field(default_factory=list)


@dataclass
class RunResult:
    since: datetime
    now: datetime
    alerts: list[Alert]
    warnings: list[str]
    skipped_seen: int = 0


def gather(client, watchlist, now: datetime | None = None, pause: float = 3.0) -> tuple[list[Alert], list[str], datetime]:
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=watchlist.lookback_days)
    warnings: list[str] = []
    gh = GitHub(client)
    alerts: list[Alert] = []
    searches_left = 10

    for paper in arxiv.fetch_recent(client, watchlist, since, pause=pause, warnings=warnings):
        repos = links.github_repos(paper.text)
        by_search = False
        if not repos and watchlist.search_code and searches_left > 0:
            searches_left -= 1
            try:
                repos = gh.search_code_for_paper(paper.arxiv_id)
                by_search = bool(repos)
            except Exception as err:
                warnings.append(f"GitHub search for {paper.arxiv_id}: {err}")
        section = "code" if repos else "nocode"
        alerts.append(Alert(
            key=f"paper:{paper.arxiv_id}:{section}", section=section, title=paper.title, url=paper.abs_url,
            when=paper.published, paper=paper, repos=repos, found_by_search=by_search,
            note="Matched your watchlist: " + "; ".join(paper.matched_by),
        ))

    linked = {r.lower() for a in alerts for r in a.repos}
    for owner in watchlist.github_users:
        try:
            for ev in gh.new_repos(owner, since):
                alerts.append(Alert(
                    key=f"repo:{ev.repo}", section="repos", title=f"New repo {ev.repo}", url=ev.url, when=ev.when,
                    repos=[ev.repo], note=ev.description,
                ))
        except Exception as err:
            warnings.append(f"GitHub account {owner}: {err}")
    for repo in watchlist.github_repos:
        try:
            for ev in gh.releases(repo, since):
                alerts.append(Alert(key=f"release:{ev.url}", section="repos", title=f"Release {ev.title}",
                                    url=ev.url, when=ev.when, repos=[ev.repo]))
        except Exception as err:
            warnings.append(f"GitHub repo {repo}: {err}")
    # A new repo that a paper above already links to is the same news; keep the paper entry.
    alerts = [a for a in alerts if not (a.key.startswith("repo:") and a.repos[0].lower() in linked)]

    x.fetch_handles(watchlist.x_handles, warnings)
    for lead in x.read_inbox(watchlist.x_inbox):
        ident = ",".join(sorted(lead.repos + lead.arxiv_ids))
        alerts.append(Alert(key=f"lead:{ident}", section="leads", title=lead.text, url="",
                            repos=lead.repos, note=", ".join(f"arXiv {i}" for i in lead.arxiv_ids)))
    return alerts, warnings, since


def check_repos(client, alerts: list[Alert], max_checks: int, now: datetime | None = None,
                warnings: list[str] | None = None) -> None:
    gh = GitHub(client)
    cache: dict[str, Assessment] = {}
    for alert in alerts:
        for repo in alert.repos:
            key = repo.lower()
            if key not in cache:
                if len(cache) >= max_checks:
                    continue
                try:
                    cache[key] = assess(gh.snapshot(repo), now=now)
                except Exception as err:
                    if warnings is not None:
                        warnings.append(f"Check of {repo}: {err}")
                    continue
            alert.assessments.append(cache[key])


def run(client, watchlist, store=None, now: datetime | None = None, pause: float = 3.0,
        show_all: bool = False) -> RunResult:
    now = now or datetime.now(timezone.utc)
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
        if a.section == "code" and a.assessments and all(c.verdict.startswith("Placeholder") for c in a.assessments):
            a.section = "nocode"
            a.key = f"paper:{a.paper.arxiv_id}:placeholder"
            placeholders.append(a.key)
    if store is not None and not show_all and placeholders:
        fresh = store.unseen(placeholders)
        before = len(alerts)
        alerts = [a for a in alerts if a.key not in placeholders or a.key in fresh]
        skipped += before - len(alerts)
    return RunResult(since=since, now=now, alerts=alerts, warnings=warnings, skipped_seen=skipped)
