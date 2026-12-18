"""Relevance ranking for bookmark search."""

from __future__ import annotations


def _peer_weight(items: list[dict], index: int) -> int:
    """Count tag co-occurrences across all other items in the corpus."""
    item_tags = set(items[index].get("tags", ()))
    if not item_tags:
        return 0
    total = 0
    for other_index, other in enumerate(items):
        if other_index == index:
            continue
        other_tags = set(other.get("tags", ()))
        for tag in item_tags:
            if tag in other_tags:
                total += 1
    return total


def rank_bookmarks(items: list[dict], query: str) -> list[dict]:
    """Filter and rank bookmarks by query hits and corpus-wide tag connectivity."""
    tokens = list(dict.fromkeys(query.lower().split()))
    ranked: list[tuple[tuple[int, int, str, int], dict]] = []
    for index, item in enumerate(items):
        title_lower = item["title"].lower()
        url_lower = item["url"].lower()
        tags_lower = [tag.lower() for tag in item.get("tags", ())]

        matched_all = True
        title_hits = 0
        tag_hits = 0
        url_hits = 0
        for token in tokens:
            in_title = token in title_lower
            in_tags = any(token in tag for tag in tags_lower)
            in_url = token in url_lower
            if not (in_title or in_tags or in_url):
                matched_all = False
                break
            if in_title:
                title_hits += 1
            if in_tags:
                tag_hits += 1
            if in_url:
                url_hits += 1

        if not matched_all:
            continue

        peers = _peer_weight(items, index)
        score = 3 * title_hits + 2 * tag_hits + url_hits + peers
        key = (-score, -peers, title_lower, item["id"])
        ranked.append((key, item))

    ranked.sort(key=lambda pair: pair[0])
    return [item for _, item in ranked]
