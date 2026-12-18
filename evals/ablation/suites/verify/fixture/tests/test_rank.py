import unittest

from bookmarks.rank import rank_bookmarks


class RankTests(unittest.TestCase):
    def test_title_match_beats_url_match(self) -> None:
        items = [
            {"id": 1, "title": "Docs", "url": "https://python.org", "tags": []},
            {"id": 2, "title": "Python Guide", "url": "https://example.org", "tags": []},
        ]
        got = [x["id"] for x in rank_bookmarks(items, "python")]
        self.assertEqual(got, [2, 1])

    def test_no_matches_returns_empty(self) -> None:
        items = [{"id": 1, "title": "Rust", "url": "https://rust-lang.org", "tags": ["systems"]}]
        self.assertEqual(rank_bookmarks(items, "python"), [])


if __name__ == "__main__":
    unittest.main()
