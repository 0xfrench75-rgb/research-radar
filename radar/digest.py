"""Turn a run into a readable Markdown digest."""

from __future__ import annotations

from radar.pipeline import SECTIONS, RunResult


def _date(dt) -> str:
    return dt.strftime("%b %d").replace(" 0", " ") if dt else ""


def render(result: RunResult) -> str:
    lines = [f"# Research radar, {result.now:%Y-%m-%d}", ""]
    count = len(result.alerts)
    lines.append(f"{count} new item{'s' if count != 1 else ''} since {result.since:%Y-%m-%d}."
                 + (f" ({result.skipped_seen} already seen.)" if result.skipped_seen else ""))
    lines.append("")
    shown: set[str] = set()
    for section, heading in SECTIONS.items():
        items = [a for a in result.alerts if a.section == section]
        if not items:
            continue
        lines += [f"## {heading}", ""]
        for a in items:
            head = f"- **{a.title}**"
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
            lines.append(head + (f" ({'; '.join(meta)})" if meta else ""))
            if a.note and section != "code":
                lines.append(f"  {a.note}")
            for check in a.assessments:
                source = " (found by searching GitHub for the arXiv id; confirm it is the official code)" if a.found_by_search else ""
                lines.append(f"  Code: [{check.repo}]({check.url}). Read: **{check.headline}**{source}")
                if check.repo.lower() in shown:
                    continue
                shown.add(check.repo.lower())
                for sig in check.signals:
                    mark = {True: "+", False: "-", None: "·"}[sig.good]
                    lines.append(f"    {mark} {sig.label}")
            unchecked = [r for r in a.repos if r.lower() not in {c.repo.lower() for c in a.assessments}]
            for repo in unchecked:
                lines.append(f"  Code: https://github.com/{repo} (not checked this run)")
            lines.append("")
    if not result.alerts:
        lines += ["Nothing new this time.", ""]
    if result.warnings:
        lines += ["## Notes", ""] + [f"- {w}" for w in result.warnings] + [""]
    lines.append("_The read is a quick check of repo signals, not a reproduction of the paper's numbers._")
    return "\n".join(lines) + "\n"


def slack_text(result: RunResult, limit: int = 10) -> str:
    """Short plain-text version for a chat webhook."""
    out = [f"Research radar: {len(result.alerts)} new since {result.since:%b %d}"]
    for a in result.alerts[:limit]:
        verdict = f" [{a.assessments[0].headline}]" if a.assessments else ""
        out.append(f"• {SECTIONS[a.section]}: {a.title}{verdict} {a.url}".rstrip())
    return "\n".join(out)
