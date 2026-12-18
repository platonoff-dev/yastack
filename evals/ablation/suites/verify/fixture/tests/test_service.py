import unittest
from unittest.mock import MagicMock

from bookmarks.service import BookmarkService


class ServiceTests(unittest.TestCase):
    def test_add_strips_url_and_title(self) -> None:
        store = MagicMock()
        store.add.return_value = {"id": 1, "url": "https://a.test", "title": "A", "tags": ["py"]}
        svc = BookmarkService(store)
        got = svc.add_bookmark("  https://a.test ", "  A ", ["py"])
        store.add.assert_called_once_with("https://a.test", "A", ["py"])
        self.assertEqual(got["id"], 1)

    def test_add_rejects_blank_url(self) -> None:
        svc = BookmarkService(MagicMock())
        with self.assertRaises(ValueError):
            svc.add_bookmark("   ", "Title")

    def test_delete_delegates_to_store(self) -> None:
        store = MagicMock()
        store.delete.return_value = True
        svc = BookmarkService(store)
        self.assertTrue(svc.delete_bookmark(3))
        store.delete.assert_called_once_with(3)


if __name__ == "__main__":
    unittest.main()
