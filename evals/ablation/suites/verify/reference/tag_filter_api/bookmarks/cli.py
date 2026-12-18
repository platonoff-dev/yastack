"""CLI entry point for bookmarks."""

from __future__ import annotations

import argparse
import sys

from .api import make_server
from .service import BookmarkService
from .store import DuplicateURLError, Store


def format_bookmark(item: dict) -> str:
    base = f"{item['id']}  {item['title']}  {item['url']}"
    if item["tags"]:
        return f"{base}  [{','.join(item['tags'])}]"
    return base


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bookmarks")
    parser.add_argument("--db", required=True, help="Path to SQLite database file")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_add = sub.add_parser("add", help="Add a bookmark")
    p_add.add_argument("url")
    p_add.add_argument("--title", required=True)
    p_add.add_argument("--tag", action="append", default=[])

    p_del = sub.add_parser("delete", help="Delete a bookmark by id")
    p_del.add_argument("id", type=int)

    p_list = sub.add_parser("list", help="List bookmarks")
    p_list.add_argument("--tag", default=None)
    p_list.add_argument("--limit", type=int, default=None)
    p_list.add_argument("--offset", type=int, default=0)

    sub.add_parser("tags", help="List tags with counts")

    p_search = sub.add_parser("search", help="Search bookmarks")
    p_search.add_argument("query")

    p_serve = sub.add_parser("serve", help="Run the HTTP API server")
    p_serve.add_argument("--port", type=int, default=8000)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    service = BookmarkService(Store(args.db))

    if args.cmd == "add":
        try:
            item = service.add_bookmark(args.url, args.title, args.tag)
        except (DuplicateURLError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(format_bookmark(item))
        return 0

    if args.cmd == "delete":
        try:
            deleted = service.delete_bookmark(args.id)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        if not deleted:
            print(f"error: bookmark {args.id} not found", file=sys.stderr)
            return 1
        print(f"deleted {args.id}")
        return 0

    if args.cmd == "list":
        try:
            items = service.list_bookmarks(tag=args.tag, limit=args.limit, offset=args.offset)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        if not items:
            print("No bookmarks.")
            return 0
        for item in items:
            print(format_bookmark(item))
        return 0

    if args.cmd == "tags":
        rows = service.list_tags()
        if not rows:
            print("No tags.")
            return 0
        for row in rows:
            print(f"{row['tag']}  {row['count']}")
        return 0

    if args.cmd == "search":
        items = service.search_bookmarks(args.query)
        if not items:
            print("No bookmarks.")
            return 0
        for item in items:
            print(format_bookmark(item))
        return 0

    if args.cmd == "serve":
        server = make_server(service, port=args.port)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    return 1
