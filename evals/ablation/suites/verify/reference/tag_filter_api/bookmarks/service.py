"""Application service coordinating storage and ranking."""

from __future__ import annotations

from .rank import rank_bookmarks
from .store import Store


class BookmarkService:
    def __init__(self, store: Store) -> None:
        self.store = store

    def add_bookmark(self, url: str, title: str, tags: list[str] | None = None) -> dict:
        clean_url = url.strip()
        clean_title = title.strip()
        if not clean_url:
            raise ValueError("url is required")
        if not clean_title:
            raise ValueError("title is required")
        return self.store.add(clean_url, clean_title, tags)

    def delete_bookmark(self, bookmark_id: int) -> bool:
        if bookmark_id <= 0:
            raise ValueError("bookmark_id must be positive")
        return self.store.delete(bookmark_id)

    def list_bookmarks(
        self,
        *,
        tag: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict]:
        items, _ = self.list_bookmarks_page(tag=tag, limit=limit, offset=offset)
        return items

    def list_bookmarks_page(
        self,
        *,
        tag: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[list[dict], int]:
        if tag is None and limit is None and offset == 0:
            items = self.store.list_all()
            return items, len(items)
        return self.store.list_page(tag=tag, limit=limit, offset=offset)

    def list_tags(self) -> list[dict]:
        return self.store.tag_counts()

    def search_bookmarks(self, query: str) -> list[dict]:
        return rank_bookmarks(self.store.list_all(), query)
