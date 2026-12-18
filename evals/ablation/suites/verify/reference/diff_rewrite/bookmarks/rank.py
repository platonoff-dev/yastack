"""Relevance ranking for bookmark search."""

from __future__ import annotations

from collections import Counter


def rank_bookmarks(items: list[dict], query: str) -> list[dict]:
    """Filter and rank bookmarks by query hits and corpus-wide tag connectivity."""
    doc_freq: Counter[str] = Counter()
    item_tag_sets: list[set[str]] = []
    for item in items:
        tags = set(item.get("tags", ()))
        item_tag_sets.append(tags)
        doc_freq.update(tags)

    tokens = list(dict.fromkeys(query.lower().split()))
    ranked: list[tuple[tuple[int, int, str, int], dict]] = []
    for item, item_tags in zip(items, item_tag_sets, strict=True):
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

        peers = sum(doc_freq[tag] - 1 for tag in item_tags)
        score = 3 * title_hits + 2 * tag_hits + url_hits + peers
        key = (-score, -peers, title_lower, item["id"])
        ranked.append((key, item))

    ranked.sort(key=lambda pair: pair[0])
    return [item for _, item in ranked]
