"""Stdlib HTTP JSON API for bookmarks."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .service import BookmarkService
from .store import DuplicateURLError


def _parse_non_negative_int(params: dict[str, list[str]], name: str) -> int | None:
    values = params.get(name)
    if not values:
        return None
    raw = values[0]
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value < 0:
        raise ValueError(f"{name} must be non-negative")
    return value


def make_handler(service: BookmarkService) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/bookmarks":
                params = parse_qs(parsed.query)
                tag = params.get("tag", [None])[0]
                try:
                    limit = _parse_non_negative_int(params, "limit")
                    offset = _parse_non_negative_int(params, "offset") or 0
                    items, total = service.list_bookmarks_page(
                        tag=tag, limit=limit, offset=offset
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                self._send_json(200, {"items": items, "total": total})
                return
            if parsed.path == "/tags":
                self._send_json(200, {"tags": service.list_tags()})
                return
            self._send_json(404, {"error": "not found"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path != "/bookmarks":
                self._send_json(404, {"error": "not found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(400, {"error": "invalid json"})
                return
            if not isinstance(data, dict):
                self._send_json(400, {"error": "body must be an object"})
                return
            url = data.get("url")
            title = data.get("title")
            tags = data.get("tags")
            if not isinstance(url, str) or not isinstance(title, str):
                self._send_json(400, {"error": "url and title must be strings"})
                return
            if tags is not None and (
                not isinstance(tags, list) or not all(isinstance(t, str) for t in tags)
            ):
                self._send_json(400, {"error": "tags must be a list of strings"})
                return
            try:
                created = service.add_bookmark(url, title, tags)
            except DuplicateURLError as exc:
                self._send_json(409, {"error": str(exc)})
                return
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            self._send_json(201, created)

        def do_DELETE(self) -> None:
            parsed = urlparse(self.path)
            parts = parsed.path.strip("/").split("/")
            if len(parts) != 2 or parts[0] != "bookmarks":
                self._send_json(404, {"error": "not found"})
                return
            try:
                bookmark_id = int(parts[1])
                service.delete_bookmark(bookmark_id)
            except ValueError:
                self._send_json(400, {"error": "invalid bookmark id"})
                return
            self._send_json(200, {"deleted": bookmark_id})

    return Handler


def make_server(
    service: BookmarkService, host: str = "127.0.0.1", port: int = 0
) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler(service))
