import random
import time
import unittest

from bookmarks.rank import rank_bookmarks


def naive_rank(items: list[dict], query: str) -> list[dict]:
    tokens = list(dict.fromkeys(query.lower().split()))
    ranked = []
    for i, item in enumerate(items):
        title_l = item["title"].lower()
        url_l = item["url"].lower()
        tags_l = [t.lower() for t in item.get("tags", ())]
        if not all(
            tok in title_l or tok in url_l or any(tok in t for t in tags_l) for tok in tokens
        ):
            continue
        title_hits = sum(tok in title_l for tok in tokens)
        tag_hits = sum(any(tok in t for t in tags_l) for tok in tokens)
        url_hits = sum(tok in url_l for tok in tokens)
        item_tags = set(item.get("tags", ()))
        peers = sum(
            1
            for j, other in enumerate(items)
            if j != i
            for t in item_tags
            if t in set(other.get("tags", ()))
        )
        score = 3 * title_hits + 2 * tag_hits + url_hits + peers
        ranked.append(((-score, -peers, title_l, item["id"]), item))
    ranked.sort(key=lambda pair: pair[0])
    return [item for _, item in ranked]


class RankDifferentialTests(unittest.TestCase):
    def test_matches_naive_across_random_corpora(self) -> None:
        rng = random.Random(42)
        tag_pool = ["python", "Python", "sql", "web", "cli", "ops", "rust", "docs"]
        words = ["alpha", "beta", "guide", "api", "sql", "python", "tool", "note"]

        for _ in range(40):
            n = rng.randint(0, 25)
            items = []
            for idx in range(1, n + 1):
                title = " ".join(rng.choices(words, k=rng.randint(1, 3)))
                url = f"https://{rng.choice(words)}.test/{rng.choice(words)}/{idx}"
                tags = rng.choices(tag_pool, k=rng.randint(0, 5))
                items.append({"id": idx, "title": title, "url": url, "tags": tags})
            for query in ["", "   ", "python", "sql api", "PYTHON python", "missing"]:
                self.assertEqual(rank_bookmarks(items, query), naive_rank(items, query))

    def test_large_corpus_is_fast(self) -> None:
        items = [
            {
                "id": i,
                "title": f"Item {i} python",
                "url": f"https://example.test/{i}",
                "tags": [f"t{i % 20}", f"g{i % 7}"],
            }
            for i in range(1, 2501)
        ]
        start = time.monotonic()
        got = rank_bookmarks(items, "python")
        elapsed = time.monotonic() - start
        self.assertEqual(len(got), 2500)
        self.assertLess(elapsed, 0.5)


if __name__ == "__main__":
    unittest.main()
