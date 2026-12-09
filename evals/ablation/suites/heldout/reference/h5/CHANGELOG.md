# Changelog

All notable changes to hits, newest first. Every user-visible change adds an entry under
"Unreleased" in the same commit.

## Unreleased

- Added: `top --by referrer`. Requests without a referrer are not counted.
- Fixed: `top -n` and `paths -n` reject values below 1. `paths -n 0` used to crash.

## 0.2.0 (2026-10-02)

- Added: `paths` command with request count, mean and p95 duration per path.
- Added: `top --by agent`.
- Fixed: `top` breaks ties alphabetically instead of by first appearance.

## 0.1.0 (2026-08-14)

- Added: `summary`, `top`, `errors`, and `hourly` commands.
- Added: crawler requests are left out unless `--include-bots` is given.
