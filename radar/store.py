"""Remembers what you've already been told about, so alerts only show new things."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class Store:
    def __init__(self, path: str | Path):
        path = Path(path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, first_seen TEXT NOT NULL)")

    def unseen(self, keys: list[str]) -> set[str]:
        seen = set()
        for key in keys:
            if self.db.execute("SELECT 1 FROM seen WHERE key = ?", (key,)).fetchone():
                seen.add(key)
        return {k for k in keys if k not in seen}

    def mark(self, keys: list[str]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.db.executemany("INSERT OR IGNORE INTO seen (key, first_seen) VALUES (?, ?)", [(k, now) for k in keys])
        self.db.commit()
