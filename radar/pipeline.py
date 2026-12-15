"""One radar run: gather, keep what's new, check the code, write a digest."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from radar import links
from radar.claimcheck import Assessment, assess
from radar.sources import arxiv, bluesky, huggingface, x
from radar.sources.arxiv import Paper
from radar.sources.github import GitHub

SECTIONS = {
    "code": "Code released",
    "nocode": "Papers to watch (no code yet)",
    "repos": "New repos and releases",
    "leads": "Links from posts",
}

CODE_SOURCES = {
    "abstract": "linked in the paper",
    "huggingface": "linked by the authors on Hugging Face",
    "search": "found by searching GitHub for the arXiv id; confirm it is the official code",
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
    code_source: str = ""
    note: str = ""
    assessments: list[Assessment] = field(default_factory=list)


@dataclass
class RunResult:
    since: datetime
    now: datetime
    alerts: list[Alert]
    warnings: list[str]
    skipped_seen: int = 0
    rechecked: list[str] = field(default_factory=list)
    pending_waiting: int = 0


class CodeFinder:
    """Finds a paper's code: link in the abstract, then Hugging Face, then GitHub search."""

    def __init__(self, client, watchlist, warnings: list[str], search_budget: int = 10):
        self.client = client
        self.gh = GitHub(client)
        self.watchlist = watchlist
        self.warnings = warnings
        self.search_budget = search_budget

    def find(self, paper: Paper, hf_hint: huggingface.HfInfo | None = None) -> tuple[list[str], str]:
        repos = links.github_repos(paper.text)
        if repos:
            return repos, "abstract"
        if hf_hint and hf_hint.github_repo:
            return [hf_hint.github_repo], "huggingface"
        if self.watchlist.hf_lookup and hf_hint is None:
            try:
                info = huggingface.lookup(self.client, paper.arxiv_id)
                if info and info.github_repo:
                    return [info.github_repo], "huggingface"
            except Exception as err:
                self.warnings.append(f"Hugging Face lookup for {paper.arxiv_id}: {err}")
        if self.watchlist.search_code and self.search_budget > 0:
            self.search_budget -= 1
            try:
                repos = self.gh.search_code_for_paper(paper.arxiv_id)
                if repos:
                    return repos, "search"
            except Exception as err:
                self.warnings.append(f"GitHub search for {paper.arxiv_id}: {err}")
        return [], ""


def _paper_alert(paper: Paper, repos: list[str], source: str, note: str = "") -> Alert:
    section = "code" if repos else "nocode"
    return Alert(
        key=f"paper:{paper.arxiv_id}:{section}", section=section, title=paper.title, url=paper.abs_url,
        when=paper.published, paper=paper, repos=repos, code_source=source,
        note=note or ("Matched your watchlist: " + "; ".join(paper.matched_by)),
    )


def gather(client, watchlist, now: datetime | None = None, pause: float = 3.0,
           warnings: list[str] | None = None) -> tuple[list[Alert], list[str], datetime]:
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=watchlist.lookback_days)
    warnings = warnings if warnings is not None else []
    gh = GitHub(client)
    finder = CodeFinder(client, watchlist, warnings)
    alerts: list[Alert] = []

    papers = [(p, None) for p in arxiv.fetch_recent(client, watchlist, since, pause=pause, warnings=warnings)]
    known = {p.arxiv_id for p, _ in papers}
    for paper, info in huggingface.daily(client, watchlist.hf_daily_keywords, watchlist.hf_daily_min_upvotes,
                                         since, now, warnings):
        if paper.arxiv_id in known:
            continue
        known.add(paper.arxiv_id)
        papers.append((paper, info))
    for paper, info in papers:
        repos, source = finder.find(paper, info)
        alerts.append(_paper_alert(paper, repos, source))

    linked = {r.lower() for a in alerts for r in a.repos}
    for owner in watchlist.github_users:
        try:
            for ev in gh.new_repos(owner, since):
                alerts.append(Alert(key=f"repo:{ev.repo}", section="repos", title=f"New repo {ev.repo}", url=ev.url,
                                    when=ev.when, repos=[ev.repo], note=ev.description))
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
    leads = bluesky.fetch(client, watchlist.bluesky_handles, since, warnings) + x.read_inbox(watchlist.x_inbox)
    for lead in leads:
        ident = ",".join(sorted(lead.repos + lead.arxiv_ids))
        alerts.append(Alert(key=f"lead:{ident}", section="leads", title=lead.text, url=lead.url, when=lead.when,
                            repos=lead.repos,
                            note=" · ".join(filter(None, [lead.source] + [f"arXiv {i}" for i in lead.arxiv_ids]))))
    return alerts, warnings, since


def recheck_pending(client, watchlist, store, now: datetime, skip: set[str], warnings: list[str]) -> tuple[list[Alert], list[str]]:
    """Look again for code for papers that had none when we first saw them."""
    finder = CodeFinder(client, watchlist, warnings)
    found, checked = [], []
    for arxiv_id, data, first_seen in store.due_pending(watchlist.max_pending_checks, now, watchlist.pending_days, skip):
        checked.append(arxiv_id)
        paper = Paper(
            arxiv_id=arxiv_id, title=data["title"], summary="", authors=data.get("authors", []),
            published=datetime.fromisoformat(data["published"]), updated=datetime.fromisoformat(data["published"]),
            abs_url=f"https://arxiv.org/abs/{arxiv_id}",
        )
        repos, source = finder.find(paper)
        if repos:
            waited = (now - datetime.fromisoformat(first_seen)).days
            found.append(_paper_alert(paper, repos, source,
                                      note=f"Code arrived for a paper you've been waiting on ({waited} days)."))
    return found, checked


def check_repos(client, alerts: list[Alert], max_checks: int, now: datetime | None = None,
                warnings: list[str] | None = None, use_hf: bool = True) -> None:
    gh = GitHub(client)
    snaps: dict[str, object] = {}
    models: dict[str, int] = {}
    for alert in alerts:
        paper = alert.paper
        if paper and use_hf and alert.repos and paper.arxiv_id not in models:
            models[paper.arxiv_id] = huggingface.linked_models(client, paper.arxiv_id)
        for repo in alert.repos:
            key = repo.lower()
            if key not in snaps:
                if len(snaps) >= max_checks:
                    continue
                try:
                    snaps[key] = gh.snapshot(repo)
                except Exception as err:
                    if warnings is not None:
                        warnings.append(f"Check of {repo}: {err}")
                    continue
            alert.assessments.append(assess(
                snaps[key], now=now,
                arxiv_id=paper.arxiv_id if paper else None, title=paper.title if paper else "",
                linked_models=models.get(paper.arxiv_id, 0) if paper else 0,
            ))


def run(client, watchlist, store=None, now: datetime | None = None, pause: float = 3.0,
        show_all: bool = False) -> RunResult:
    now = now or datetime.now(timezone.utc)
    alerts, warnings, since = gather(client, watchlist, now=now, pause=pause)
    rechecked: list[str] = []
    if store is not None:
        in_run = {a.paper.arxiv_id for a in alerts if a.paper}
        late, rechecked = recheck_pending(client, watchlist, store, now, in_run, warnings)
        alerts += late
    skipped = 0
    if store is not None and not show_all:
        fresh = store.unseen([a.key for a in alerts])
        skipped = len(alerts) - len(fresh)
        alerts = [a for a in alerts if a.key in fresh]
    check_repos(client, alerts, watchlist.max_checks, now=now, warnings=warnings, use_hf=watchlist.hf_lookup)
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
    pending = store.pending_count() if store is not None else 0
    return RunResult(since=since, now=now, alerts=alerts, warnings=warnings, skipped_seen=skipped,
                     rechecked=rechecked, pending_waiting=pending)


def commit(store, result: RunResult) -> None:
    """After the digest is out: remember what was shown and which papers still wait on code."""
    store.mark([a.key for a in result.alerts], now=result.now)
    store.touch_pending(result.rechecked, result.now)
    for a in result.alerts:
        if not a.paper:
            continue
        if a.section == "nocode":
            store.add_pending(a.paper.arxiv_id, {
                "title": a.paper.title, "authors": a.paper.authors[:5], "published": a.paper.published.isoformat(),
            }, result.now)
        elif a.section == "code":
            store.drop_pending([a.paper.arxiv_id])
