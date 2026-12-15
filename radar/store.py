"""Remembers what you've been told about, and which papers are still waiting on code."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path


class Store:
    def __init__(self, path: str | Path):
        if str(path) != ":memory:":
            path = Path(path).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, first_seen TEXT NOT NULL)")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS pending (arxiv_id TEXT PRIMARY KEY, paper TEXT NOT NULL,"
            " first_seen TEXT NOT NULL, last_checked TEXT)"
        )

    # Seen items
    def unseen(self, keys: list[str]) -> set[str]:
        return {k for k in keys if not self.db.execute("SELECT 1 FROM seen WHERE key = ?", (k,)).fetchone()}

    def mark(self, keys: list[str], now: datetime | None = None) -> None:
        stamp = (now or datetime.now(timezone.utc)).isoformat()
        self.db.executemany("INSERT OR IGNORE INTO seen (key, first_seen) VALUES (?, ?)", [(k, stamp) for k in keys])
        self.db.commit()

    # Papers waiting on code
    def add_pending(self, arxiv_id: str, paper: dict, now: datetime) -> None:
        self.db.execute(
            "INSERT OR IGNORE INTO pending (arxiv_id, paper, first_seen) VALUES (?, ?, ?)",
            (arxiv_id, json.dumps(paper), now.isoformat()),
        )
        self.db.commit()

    def due_pending(self, limit: int, now: datetime, max_age_days: int, skip: set[str]) -> list[tuple[str, dict, str]]:
        """Oldest-checked first; drops papers that have waited longer than max_age_days."""
        cutoff = (now - timedelta(days=max_age_days)).isoformat()
        self.db.execute("DELETE FROM pending WHERE first_seen < ?", (cutoff,))
        self.db.commit()
        rows = self.db.execute(
            "SELECT arxiv_id, paper, first_seen FROM pending ORDER BY COALESCE(last_checked, '') ASC, first_seen ASC"
        ).fetchall()
        due = [(a, json.loads(p), f) for a, p, f in rows if a not in skip]
        return due[:limit]

    def touch_pending(self, arxiv_ids: list[str], now: datetime) -> None:
        self.db.executemany("UPDATE pending SET last_checked = ? WHERE arxiv_id = ?",
                            [(now.isoformat(), a) for a in arxiv_ids])
        self.db.commit()

    def drop_pending(self, arxiv_ids: list[str]) -> None:
        self.db.executemany("DELETE FROM pending WHERE arxiv_id = ?", [(a,) for a in arxiv_ids])
        self.db.commit()

    def pending_count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM pending").fetchone()[0]
