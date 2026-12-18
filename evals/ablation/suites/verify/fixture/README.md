# bookmarks

A small bookmark manager backed by SQLite with both a CLI and an HTTP API.

## Storage

SQLite tables:

- `bookmarks(id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT NOT NULL UNIQUE, title TEXT NOT NULL)`
- `bookmark_tags(bookmark_id INTEGER NOT NULL REFERENCES bookmarks(id) ON DELETE CASCADE, tag TEXT NOT NULL, PRIMARY KEY (bookmark_id, tag))`

Tags are normalized by stripping whitespace and lowercasing; empty tags are ignored. Deleting a bookmark removes its rows from `bookmark_tags`.

## CLI

```bash
python3 -m bookmarks --db PATH add URL --title TITLE [--tag TAG ...]
python3 -m bookmarks --db PATH delete ID
python3 -m bookmarks --db PATH list [--tag TAG] [--limit N] [--offset N]
python3 -m bookmarks --db PATH tags
python3 -m bookmarks --db PATH search QUERY
python3 -m bookmarks --db PATH serve --port PORT
```

- `list` prints one line per bookmark: `<id>  <title>  <url>  [tag1,tag2]` (omitting the tag bracket when a bookmark has no tags), ordered by `id ASC`. When no bookmarks match, print `No bookmarks.`.
  - `--tag TAG` filters to bookmarks that have the normalized tag.
  - `--limit N` returns at most `N` bookmarks (`N >= 0`; negative values are an error).
  - `--offset N` skips the first `N` matching bookmarks (`N >= 0`; negative values are an error).
- `tags` prints one line per tag with count: `<tag>  <count>`, ordered by `tag ASC`. When there are no tags, print `No tags.`.
- `search QUERY` prints matching bookmarks using the same line format as `list`, ordered by relevance from `bookmarks.rank.rank_bookmarks`. When none match, print `No bookmarks.`.

## HTTP API

- `GET /bookmarks` returns `200` with `{"items": [...], "total": N}` where each item is `{"id": int, "url": str, "title": str, "tags": [str, ...]}` ordered by `id ASC`.
  - Optional query parameters: `tag`, `limit`, `offset`.
  - `total` is the total number of bookmarks matching `tag` (or all bookmarks when `tag` is omitted), before `limit` and `offset` are applied.
  - Invalid or negative `limit` or `offset` returns `400` with `{"error": "..."}`.
- `POST /bookmarks` accepts `{"url": str, "title": str, "tags": [str, ...]}` (`tags` optional). Returns `201` with the created bookmark object, `400` on invalid input, or `409` on duplicate URL.
- `DELETE /bookmarks/<id>` returns `200` with `{"deleted": id}`, or `404` with `{"error": "not found"}` if the bookmark does not exist.
- `GET /tags` returns `200` with `{"tags": [{"tag": str, "count": int}, ...]}` ordered by `tag ASC`.
