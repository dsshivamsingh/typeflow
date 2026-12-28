"""Local metadata-only history; never store typed text."""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
import sqlite3

from .config import RunConfig, data_directory
from .engine import Result


class History:
    def __init__(self, path: Path | None = None):
        self.path = path or data_directory() / "history.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        with self.connection:
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY,
                    finished_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    wpm INTEGER,
                    sent INTEGER NOT NULL,
                    total INTEGER NOT NULL,
                    duration REAL NOT NULL
                )
            """)

    def add(self, config: RunConfig, result: Result):
        with self.connection:
            self.connection.execute(
                "INSERT INTO runs (finished_at,status,mode,wpm,sent,total,duration) VALUES (?,?,?,?,?,?,?)",
                (datetime.now().astimezone().isoformat(timespec="seconds"), result.status,
                 config.mode, config.wpm if config.mode.startswith("Keyboard") else None,
                 result.sent, result.total, round(result.elapsed, 2)),
            )

    def list(self):
        return self.connection.execute(
            "SELECT finished_at,status,mode,wpm,sent,total,duration FROM runs ORDER BY id DESC"
        ).fetchall()

    def clear(self):
        with self.connection:
            self.connection.execute("DELETE FROM runs")

    def export_csv(self, path: Path):
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(("finished_at", "status", "mode", "wpm", "sent", "total", "duration_seconds"))
            writer.writerows(self.list())

    def close(self):
        self.connection.close()
