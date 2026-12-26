"""Зберігання витрат у локальній базі SQLite."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    created_at  TEXT    NOT NULL,   -- UTC, ISO 8601
    description TEXT    NOT NULL,
    amount_kop  INTEGER NOT NULL,
    category    TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_expenses_user_time ON expenses(user_id, created_at);

-- Слова, для яких людина вручну задала категорію: бот їх запам'ятовує.
CREATE TABLE IF NOT EXISTS rules (
    user_id  INTEGER NOT NULL,
    word     TEXT    NOT NULL,
    category TEXT    NOT NULL,
    PRIMARY KEY (user_id, word)
);
"""


@dataclass(frozen=True)
class Expense:
    id: int
    user_id: int
    created_at: datetime
    description: str
    amount_kop: int
    category: str


def _utc_iso(moment: datetime) -> str:
    if moment.tzinfo is None:
        raise ValueError("Потрібен час із часовим поясом")
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def _row(row: sqlite3.Row) -> Expense:
    return Expense(
        id=row["id"],
        user_id=row["user_id"],
        created_at=datetime.fromisoformat(row["created_at"]),
        description=row["description"],
        amount_kop=row["amount_kop"],
        category=row["category"],
    )


class Storage:
    def __init__(self, path: str = "expenses.db") -> None:
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def add(self, user_id: int, description: str, amount_kop: int, category: str,
            when: datetime | None = None) -> Expense:
        when = when or datetime.now(timezone.utc)
        cur = self.conn.execute(
            "INSERT INTO expenses (user_id, created_at, description, amount_kop, category)"
            " VALUES (?, ?, ?, ?, ?)",
            (user_id, _utc_iso(when), description, amount_kop, category),
        )
        self.conn.commit()
        return self.get(cur.lastrowid)

    def get(self, expense_id: int) -> Expense:
        row = self.conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
        return _row(row)

    def last(self, user_id: int, limit: int = 10) -> list[Expense]:
        rows = self.conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [_row(r) for r in rows]

    def delete_last(self, user_id: int) -> Expense | None:
        items = self.last(user_id, 1)
        if not items:
            return None
        self.conn.execute("DELETE FROM expenses WHERE id = ?", (items[0].id,))
        self.conn.commit()
        return items[0]

    def set_category(self, expense_id: int, category: str) -> None:
        self.conn.execute("UPDATE expenses SET category = ? WHERE id = ?", (category, expense_id))
        self.conn.commit()

    def between(self, user_id: int, start: datetime, end: datetime) -> list[Expense]:
        """Витрати від start (включно) до end (не включно)."""
        rows = self.conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? AND created_at >= ? AND created_at < ?"
            " ORDER BY created_at",
            (user_id, _utc_iso(start), _utc_iso(end)),
        ).fetchall()
        return [_row(r) for r in rows]

    def remember_rule(self, user_id: int, word: str, category: str) -> None:
        self.conn.execute(
            "INSERT INTO rules (user_id, word, category) VALUES (?, ?, ?)"
            " ON CONFLICT(user_id, word) DO UPDATE SET category = excluded.category",
            (user_id, word, category),
        )
        self.conn.commit()

    def rules(self, user_id: int) -> dict[str, str]:
        rows = self.conn.execute(
            "SELECT word, category FROM rules WHERE user_id = ?", (user_id,)
        ).fetchall()
        return {r["word"]: r["category"] for r in rows}
