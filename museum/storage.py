"""SQLite storage for exhibits, with full-text search.

Every query is scoped to a user_id, so each Telegram user has a private museum.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS exhibits (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    number      INTEGER NOT NULL,
    title       TEXT NOT NULL,
    description TEXT NOT NULL,
    date        TEXT NOT NULL,
    category    TEXT NOT NULL,
    photo_id    TEXT,
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, number)
);

-- Remembers the last catalogue number, so deleted numbers are never reused.
CREATE TABLE IF NOT EXISTS counters (
    user_id     INTEGER PRIMARY KEY,
    last_number INTEGER NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS exhibits_fts USING fts5(
    title, description, category, date,
    content='exhibits', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS exhibits_ai AFTER INSERT ON exhibits BEGIN
    INSERT INTO exhibits_fts(rowid, title, description, category, date)
    VALUES (new.id, new.title, new.description, new.category, new.date);
END;

CREATE TRIGGER IF NOT EXISTS exhibits_ad AFTER DELETE ON exhibits BEGIN
    INSERT INTO exhibits_fts(exhibits_fts, rowid, title, description, category, date)
    VALUES ('delete', old.id, old.title, old.description, old.category, old.date);
END;
"""

COLUMNS = "e.number, e.title, e.description, e.date, e.category, e.photo_id"


@dataclass(frozen=True)
class Exhibit:
    number: int
    title: str
    description: str
    date: str  # YYYY, YYYY-MM or YYYY-MM-DD, so text order is date order
    category: str
    photo_id: str | None = None


def _fts_query(text: str) -> str:
    """Turn free text into a safe FTS5 query: every word must match, by prefix."""
    return " ".join(f'"{word}"*' for word in re.findall(r"\w+", text))


class Museum:
    def __init__(self, path: str | Path) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.executescript(SCHEMA)

    def close(self) -> None:
        self._db.close()

    def add(
        self,
        user_id: int,
        title: str,
        description: str,
        date: str,
        category: str,
        photo_id: str | None = None,
    ) -> Exhibit:
        with self._db:
            self._db.execute(
                "INSERT INTO counters VALUES (?, 1) "
                "ON CONFLICT (user_id) DO UPDATE SET last_number = last_number + 1",
                (user_id,),
            )
            (number,) = self._db.execute(
                "SELECT last_number FROM counters WHERE user_id = ?", (user_id,)
            ).fetchone()
            self._db.execute(
                "INSERT INTO exhibits "
                "(user_id, number, title, description, date, category, photo_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_id, number, title, description, date, category, photo_id),
            )
        return Exhibit(number, title, description, date, category, photo_id)

    def get(self, user_id: int, number: int) -> Exhibit | None:
        rows = self._select("WHERE e.user_id = ? AND e.number = ?", (user_id, number))
        return rows[0] if rows else None

    def delete(self, user_id: int, number: int) -> bool:
        with self._db:
            cursor = self._db.execute(
                "DELETE FROM exhibits WHERE user_id = ? AND number = ?",
                (user_id, number),
            )
        return cursor.rowcount > 0

    def list(self, user_id: int, category: str | None = None) -> list[Exhibit]:
        """All exhibits in chronological order, optionally from one category."""
        if category is None:
            return self._select("WHERE e.user_id = ? ORDER BY e.date, e.number", (user_id,))
        return self._select(
            "WHERE e.user_id = ? AND e.category = ? ORDER BY e.date, e.number",
            (user_id, category),
        )

    def search(self, user_id: int, text: str, limit: int = 20) -> list[Exhibit]:
        """Best matches first. Title hits weigh more than description hits."""
        query = _fts_query(text)
        if not query:
            return []
        return self._select(
            "JOIN exhibits_fts ON exhibits_fts.rowid = e.id "
            "WHERE exhibits_fts MATCH ? AND e.user_id = ? "
            "ORDER BY bm25(exhibits_fts, 5.0, 1.0, 2.0, 1.0) LIMIT ?",
            (query, user_id, limit),
        )

    def random(self, user_id: int) -> Exhibit | None:
        rows = self._select("WHERE e.user_id = ? ORDER BY RANDOM() LIMIT 1", (user_id,))
        return rows[0] if rows else None

    def categories(self, user_id: int) -> list[tuple[str, int]]:
        return self._db.execute(
            "SELECT category, COUNT(*) FROM exhibits WHERE user_id = ? "
            "GROUP BY category ORDER BY COUNT(*) DESC, category",
            (user_id,),
        ).fetchall()

    def _select(self, tail: str, params: tuple) -> list[Exhibit]:
        rows = self._db.execute(f"SELECT {COLUMNS} FROM exhibits e {tail}", params)
        return [Exhibit(*row) for row in rows]
