"""Command line: `python -m radar run|check|demo|init`."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from radar import digest, links
from radar.claimcheck import assess
from radar.config import Watchlist
from radar.http import HttpClient
from radar.pipeline import Alert, CodeFinder, RunResult, check_repos, commit, run
from radar.sources import arxiv
from radar.sources.github import GitHub
from radar.store import Store

DEFAULT_DB = "~/.research-radar/state.db"


def _write_digest(result: RunResult, out_dir: str | None, fmt: str = "md") -> str:
    text = digest.to_json(result) if fmt == "json" else digest.render(result)
    if out_dir:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{result.now:%Y-%m-%d}.{fmt}"
        path.write_text(text, encoding="utf-8")
        print(f"Digest saved to {path}", file=sys.stderr)
    return text


def cmd_run(args) -> int:
    watchlist = Watchlist.load(args.watchlist)
    client = HttpClient()
    store = None if args.dry_run else Store(args.db)
    result = run(client, watchlist, store=store, show_all=args.all)
    print(_write_digest(result, args.out, args.format))
    webhook = os.environ.get("RADAR_WEBHOOK_URL")
    if webhook and result.alerts and not args.dry_run:
        try:
            client.post_json(webhook, {"text": digest.slack_text(result)})
        except Exception as err:
            print(f"Webhook post failed: {err}", file=sys.stderr)
    if store is not None:
        commit(store, result)
    return 0


def cmd_check(args) -> int:
    client = HttpClient()
    kind, value = links.parse_target(args.target)
    if kind == "repo":
        result = assess(GitHub(client).snapshot(value))
        print(f"{result.repo}: {result.headline}")
        for sig in result.signals:
            print(f"  {'+' if sig.good else '-' if sig.good is False else '·'} {sig.label}")
        return 0
    paper = arxiv.fetch_one(client, value)
    if not paper:
        print(f"arXiv {value} not found")
        return 1
    warnings: list[str] = []
    repos, source = CodeFinder(client, Watchlist(), warnings).find(paper)
    alert = Alert(key="check", section="code" if repos else "nocode", title=paper.title, url=paper.abs_url,
                  when=paper.published, paper=paper, repos=repos, code_source=source)
    now = datetime.now(timezone.utc)
    check_repos(client, [alert], max_checks=3, now=now, warnings=warnings)
    print(digest.render(RunResult(since=paper.published, now=now, alerts=[alert], warnings=warnings)))
    return 0


def cmd_demo(args) -> int:
    """Runs the whole pipeline on made-up sample data, no network needed."""
    from radar.fixtures import DATA, FixtureClient

    watchlist = Watchlist.load(DATA / "watchlist.toml")
    now = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
    result = run(FixtureClient(), watchlist, now=now, pause=0)
    print(_write_digest(result, args.out, args.format))
    return 0


def cmd_waiting(args) -> int:
    store = Store(args.db)
    now = datetime.now(timezone.utc)
    rows = store.due_pending(limit=10_000, now=now, max_age_days=args.days, skip=set())
    if not rows:
        print("No papers are waiting on code.")
    for arxiv_id, data, first_seen in rows:
        print(f"{arxiv_id}  {data['title']}  (waiting since {first_seen[:10]})")
    return 0


def cmd_init(args) -> int:
    dest = Path(args.path)
    if dest.exists():
        print(f"{dest} already exists; not overwriting.")
        return 1
    shutil.copy(Path(__file__).parent / "watchlist.example.toml", dest)
    print(f"Wrote {dest}. Edit it, then run: python -m radar run --watchlist {dest}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="radar", description="Follow researchers, labs and repos; get told when code ships.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("run", help="Check everything on your watchlist and print a digest of what's new")
    p.add_argument("--watchlist", default="watchlist.toml")
    p.add_argument("--db", default=DEFAULT_DB, help="Where to remember what you've already seen")
    p.add_argument("--out", default="digests", help="Folder for dated digest files ('' to skip)")
    p.add_argument("--all", action="store_true", help="Show items even if seen before")
    p.add_argument("--dry-run", action="store_true", help="Don't remember items or post to the webhook")
    p.add_argument("--format", choices=["md", "json"], default="md")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("check", help="Quick read on one repo (owner/name or URL) or one arXiv paper (id)")
    p.add_argument("target")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("demo", help="Run on built-in sample data, offline")
    p.add_argument("--out", default="")
    p.add_argument("--format", choices=["md", "json"], default="md")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("waiting", help="List papers you're still waiting on code for")
    p.add_argument("--db", default=DEFAULT_DB)
    p.add_argument("--days", type=int, default=60)
    p.set_defaults(func=cmd_waiting)

    p = sub.add_parser("init", help="Create a watchlist.toml from the example")
    p.add_argument("path", nargs="?", default="watchlist.toml")
    p.set_defaults(func=cmd_init)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, FileNotFoundError) as err:
        print(f"radar: {err}", file=sys.stderr)
        return 2
