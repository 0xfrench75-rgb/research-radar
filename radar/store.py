"""Remembers what you've already been told about, so alerts only show new things."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path


class Store:
    def __init__(self, path: str | Path) -> None:
        path = Path(path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, first_seen TEXT NOT NULL)"
        )

    def unseen(self, keys: list[str]) -> set[str]:
        return {
            k
            for k in keys
            if not self.db.execute("SELECT 1 FROM seen WHERE key = ?", (k,)).fetchone()
        }

    def mark(self, keys: list[str]) -> None:
        now = datetime.now(UTC).isoformat()
        self.db.executemany(
            "INSERT OR IGNORE INTO seen (key, first_seen) VALUES (?, ?)", [(k, now) for k in keys]
        )
        self.db.commit()

    def close(self) -> None:
        self.db.close()
