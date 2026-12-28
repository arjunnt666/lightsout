"""One sqlite file of nights. An open night has no up time yet."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS nights (
    id INTEGER PRIMARY KEY,
    down_at TEXT NOT NULL,
    up_at TEXT,
    note TEXT NOT NULL DEFAULT ''
);
"""

TIME_FMT = "%Y-%m-%d %H:%M:%S"


class Usage(Exception):
    """Something the person typed does not make a night."""


@dataclass
class Night:
    id: int
    down_at: datetime
    up_at: datetime | None
    note: str


def parse_when(text: str) -> datetime:
    raw = text.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    raise Usage(f"could not read {text!r}. use 2026-12-26 02:10")


def _store(dt: datetime) -> str:
    return dt.strftime(TIME_FMT)


def _load(text: str | None) -> datetime | None:
    if text is None:
        return None
    return datetime.strptime(text, TIME_FMT)


def _row(row: sqlite3.Row) -> Night:
    return Night(
        id=row["id"],
        down_at=_load(row["down_at"]),
        up_at=_load(row["up_at"]),
        note=row["note"] or "",
    )


class Log:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def open_night(self) -> Night | None:
        row = self.conn.execute(
            "SELECT * FROM nights WHERE up_at IS NULL ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return _row(row) if row else None

    def down(self, when: datetime, note: str = "") -> Night:
        open_night = self.open_night()
        if open_night is not None:
            stamp = open_night.down_at.strftime("%Y-%m-%d %H:%M")
            raise Usage(
                f"already down since {stamp}. `lightsout up` or `lightsout forgot`."
            )
        cur = self.conn.execute(
            "INSERT INTO nights (down_at, note) VALUES (?, ?)",
            (_store(when), note.strip()),
        )
        self.conn.commit()
        return self._get(int(cur.lastrowid))

    def up(self, when: datetime) -> Night:
        open_night = self.open_night()
        if open_night is None:
            raise Usage("no open night. `lightsout down` first.")
        if when <= open_night.down_at:
            stamp = open_night.down_at.strftime("%H:%M")
            raise Usage(f"that up time is not after you went down ({stamp}).")
        self.conn.execute(
            "UPDATE nights SET up_at = ? WHERE id = ?",
            (_store(when), open_night.id),
        )
        self.conn.commit()
        return self._get(open_night.id)

    def forgot(self) -> Night:
        open_night = self.open_night()
        if open_night is None:
            raise Usage("nothing open. you're not marked as in bed.")
        self.conn.execute("DELETE FROM nights WHERE id = ?", (open_night.id,))
        self.conn.commit()
        return open_night

    def recent(self, limit: int = 10) -> list[Night]:
        rows = self.conn.execute(
            "SELECT * FROM nights ORDER BY down_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [_row(r) for r in rows]

    def all_nights(self) -> list[Night]:
        rows = self.conn.execute(
            "SELECT * FROM nights ORDER BY down_at ASC, id ASC"
        ).fetchall()
        return [_row(r) for r in rows]

    def _get(self, night_id: int) -> Night:
        row = self.conn.execute(
            "SELECT * FROM nights WHERE id = ?", (night_id,)
        ).fetchone()
        if row is None:
            raise Usage(f"missing night {night_id}")
        return _row(row)
