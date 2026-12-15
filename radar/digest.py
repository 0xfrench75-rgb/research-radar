"""Turn a run into a readable digest: Markdown, short chat text, or JSON."""

from __future__ import annotations

import json

from radar.pipeline import CODE_SOURCES, SECTIONS, RunResult

FOOTER = "_The read is a quick check of repo signals, not a reproduction of the paper's numbers._"


def _date(dt) -> str:
    return f"{dt:%b} {dt.day}" if dt else ""


def render(result: RunResult) -> str:
    lines = [f"# Research radar, {result.now:%Y-%m-%d}", ""]
    count = len(result.alerts)
    summary = f"{count} new item{'s' if count != 1 else ''} since {result.since:%Y-%m-%d}."
    if result.skipped_seen:
        summary += f" {result.skipped_seen} already seen."
    if result.pending_waiting:
        summary += f" Still waiting on code for {result.pending_waiting} paper{'s' if result.pending_waiting != 1 else ''}."
    lines += [summary, ""]
    shown: set[str] = set()
    for section, heading in SECTIONS.items():
        items = [a for a in result.alerts if a.section == section]
        if not items:
            continue
        lines += [f"## {heading}", ""]
        for a in items:
            meta = []
            if a.paper:
                meta.append(f"[arXiv {a.paper.arxiv_id}]({a.url})")
                authors = ", ".join(a.paper.authors[:3]) + (" et al." if len(a.paper.authors) > 3 else "")
                if authors:
                    meta.append(authors)
            elif a.url:
                meta.append(f"[link]({a.url})")
            if a.when:
                meta.append(_date(a.when))
            lines.append(f"- **{a.title}**" + (f" ({'; '.join(meta)})" if meta else ""))
            if a.note:
                lines.append(f"  {a.note}")
            for check in a.assessments:
                where = f" Code {CODE_SOURCES[a.code_source]}." if a.code_source else ""
                lines.append(f"  Code: [{check.repo}]({check.url}). Read: **{check.headline}**.{where}")
                if check.repo.lower() in shown:
                    continue
                shown.add(check.repo.lower())
                for sig in check.signals:
                    mark = {True: "+", False: "-", None: "·"}[sig.good]
                    lines.append(f"    {mark} {sig.label}")
            checked = {c.repo.lower() for c in a.assessments}
            for repo in a.repos:
                if repo.lower() not in checked:
                    lines.append(f"  Code: https://github.com/{repo} (not checked this run)")
            lines.append("")
    if not result.alerts:
        lines += ["Nothing new this time.", ""]
    if result.warnings:
        lines += ["## Notes", ""] + [f"- {w}" for w in result.warnings] + [""]
    lines.append(FOOTER)
    return "\n".join(lines) + "\n"


def slack_text(result: RunResult, limit: int = 10) -> str:
    """Short plain-text version for a chat webhook."""
    out = [f"Research radar: {len(result.alerts)} new since {_date(result.since)}"]
    for a in result.alerts[:limit]:
        verdict = f" [{a.assessments[0].headline}]" if a.assessments else ""
        out.append(f"• {SECTIONS[a.section]}: {a.title}{verdict} {a.url}".rstrip())
    if len(result.alerts) > limit:
        out.append(f"…and {len(result.alerts) - limit} more in the full digest.")
    return "\n".join(out)


def to_json(result: RunResult) -> str:
    def alert(a):
        return {
            "section": a.section, "title": a.title, "url": a.url,
            "when": a.when.isoformat() if a.when else None,
            "arxiv_id": a.paper.arxiv_id if a.paper else None,
            "authors": a.paper.authors if a.paper else [],
            "repos": a.repos, "code_source": a.code_source or None, "note": a.note,
            "checks": [{"repo": c.repo, "url": c.url, "score": c.score, "verdict": c.verdict,
                        "signals": [{"label": s.label, "good": s.good} for s in c.signals]} for c in a.assessments],
        }
    return json.dumps({
        "generated": result.now.isoformat(), "since": result.since.isoformat(),
        "alerts": [alert(a) for a in result.alerts], "warnings": result.warnings,
        "pending_waiting": result.pending_waiting,
    }, indent=2) + "\n"
