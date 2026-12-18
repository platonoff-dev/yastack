"""SQLite persistence for bookmarks."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS bookmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bookmark_tags (
    bookmark_id INTEGER NOT NULL REFERENCES bookmarks(id) ON DELETE CASCADE,
    tag TEXT NOT NULL,
    PRIMARY KEY (bookmark_id, tag)
);
"""


def normalize_tags(tags: list[str] | tuple[str, ...] | None) -> list[str]:
    if not tags:
        return []
    seen: set[str] = set()
    result: list[str] = []
    for raw in tags:
        clean = raw.strip().lower()
        if clean and clean not in seen:
            seen.add(clean)
            result.append(clean)
    return sorted(result)


class DuplicateURLError(ValueError):
    """Raised when inserting a URL that already exists."""


class Store:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _load_tags(self, conn: sqlite3.Connection, ids: list[int]) -> dict[int, list[str]]:
        if not ids:
            return {}
        placeholders = ",".join("?" for _ in ids)
        rows = conn.execute(
            f"SELECT bookmark_id, tag FROM bookmark_tags "
            f"WHERE bookmark_id IN ({placeholders}) ORDER BY tag ASC",
            ids,
        ).fetchall()
        by_id: dict[int, list[str]] = {bid: [] for bid in ids}
        for row in rows:
            by_id[row["bookmark_id"]].append(row["tag"])
        return by_id

    def add(self, url: str, title: str, tags: list[str] | None = None) -> dict:
        clean_tags = normalize_tags(tags)
        with self._connect() as conn:
            try:
                cur = conn.execute(
                    "INSERT INTO bookmarks (url, title) VALUES (?, ?)",
                    (url, title),
                )
            except sqlite3.IntegrityError as exc:
                raise DuplicateURLError(f"duplicate url: {url}") from exc
            bookmark_id = int(cur.lastrowid)
            if clean_tags:
                conn.executemany(
                    "INSERT INTO bookmark_tags (bookmark_id, tag) VALUES (?, ?)",
                    [(bookmark_id, tag) for tag in clean_tags],
                )
        return {"id": bookmark_id, "url": url, "title": title, "tags": clean_tags}

    def delete(self, bookmark_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM bookmarks WHERE id = ?", (bookmark_id,))
            return cur.rowcount > 0

    def list_all(self) -> list[dict]:
        items, _ = self.list_page()
        return items

    def list_page(
        self,
        *,
        tag: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[list[dict], int]:
        if limit is not None and limit < 0:
            raise ValueError("limit must be non-negative")
        if offset < 0:
            raise ValueError("offset must be non-negative")

        clean_tag = tag.strip().lower() if tag is not None else None
        with self._connect() as conn:
            if clean_tag is not None:
                total = conn.execute(
                    "SELECT COUNT(*) FROM bookmarks b "
                    "JOIN bookmark_tags t ON t.bookmark_id = b.id "
                    "WHERE t.tag = ?",
                    (clean_tag,),
                ).fetchone()[0]
                sql = (
                    "SELECT b.id, b.url, b.title FROM bookmarks b "
                    "JOIN bookmark_tags t ON t.bookmark_id = b.id "
                    "WHERE t.tag = ? ORDER BY b.id ASC"
                )
                params: list[object] = [clean_tag]
            else:
                total = conn.execute("SELECT COUNT(*) FROM bookmarks").fetchone()[0]
                sql = "SELECT id, url, title FROM bookmarks ORDER BY id ASC"
                params = []

            if limit is not None:
                sql += " LIMIT ? OFFSET ?"
                params.extend([limit, offset])
            elif offset:
                sql += " LIMIT -1 OFFSET ?"
                params.append(offset)

            rows = conn.execute(sql, params).fetchall()
            ids = [row["id"] for row in rows]
            tags_by_id = self._load_tags(conn, ids)

        items = [
            {
                "id": row["id"],
                "url": row["url"],
                "title": row["title"],
                "tags": tags_by_id[row["id"]],
            }
            for row in rows
        ]
        return items, int(total)

    def tag_counts(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT tag, COUNT(*) AS count FROM bookmark_tags GROUP BY tag ORDER BY tag ASC"
            ).fetchall()
        return [{"tag": row["tag"], "count": row["count"]} for row in rows]
