#!/usr/bin/env bash
# Runs once in the fresh fixture repo after its initial commit. Adds the project's recent history,
# so the repo shows its commit message and changelog conventions.
set -euo pipefail

commit() {
  local date=$1
  shift
  GIT_AUTHOR_DATE="$date" GIT_COMMITTER_DATE="$date" \
    git -c user.name="Robin Vale" -c user.email=robin@example.invalid commit -q "$@"
}

cat > CHANGELOG.md <<'EOF'
# Changelog

All notable changes to hits, newest first. Every user-visible change adds an entry under
"Unreleased" in the same commit.

## Unreleased

## 0.2.0 (2026-10-02)

- Added: `paths` command with request count, mean and p95 duration per path.
- Added: `top --by agent`.
- Fixed: `top` breaks ties alphabetically instead of by first appearance.

## 0.1.0 (2026-08-14)

- Added: `summary`, `top`, `errors`, and `hourly` commands.
- Added: crawler requests are left out unless `--include-bots` is given.
EOF
git add CHANGELOG.md
commit "2026-10-02T17:20:00+00:00" -m "chore: add changelog" \
  -m "Backfilled from the 0.1.0 and 0.2.0 release notes."

python3 - <<'EOF'
from pathlib import Path

cli = Path("hits/cli.py")
text = cli.read_text()
old_def = "\n\ndef build_parser():"
new_def = '''

def positive_int(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {value}")
    return value


def build_parser():'''
assert text.count(old_def) == 1 and text.count('"-n", type=int') == 2
text = text.replace(old_def, new_def).replace('"-n", type=int', '"-n", type=positive_int')
cli.write_text(text)

changelog = Path("CHANGELOG.md")
text = changelog.read_text()
old = "## Unreleased\n"
new = (
    "## Unreleased\n\n"
    "- Fixed: `top -n` and `paths -n` reject values below 1. `paths -n 0` used to crash.\n"
)
assert text.count(old) == 1
changelog.write_text(text.replace(old, new))

tests = Path("tests/test_cli.py")
text = tests.read_text()
old = '\n\nif __name__ == "__main__":'
new = '''

class LimitTest(unittest.TestCase):
    def test_rejects_limit_below_one(self):
        for command in ("top", "paths"):
            with (
                self.subTest(command=command),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as exit_,
            ):
                main([command, "access.log", "-n", "0"])
            self.assertEqual(exit_.exception.code, 2)


if __name__ == "__main__":'''
assert text.count(old) == 1
tests.write_text(text.replace(old, new))
EOF
git add hits/cli.py CHANGELOG.md tests/test_cli.py
commit "2026-10-20T09:45:00+00:00" -m "fix(cli): reject -n values below 1" \
  -m "paths -n 0 crashed in max() and top -n 0 printed an empty report."

cat >> README.md <<'EOF'

## Exit codes

- `0`: the report was printed, including `No requests.`
- `1`: the log file could not be read.
- `2`: the command line was invalid.
EOF
git add README.md
commit "2026-10-28T14:05:00+00:00" -m "docs(readme): document exit codes"

python3 - <<'EOF'
from pathlib import Path

tests = Path("tests/test_parse.py")
text = tests.read_text()
old = '\n\n\nclass ReadLogTest(unittest.TestCase):'
new = '''

    def test_ipv6_client(self):
        req = parse_line(LINE.replace("203.0.113.9", "2001:db8::17"))
        self.assertEqual(req[0], "2001:db8::17")


class ReadLogTest(unittest.TestCase):'''
assert text.count(old) == 1
tests.write_text(text.replace(old, new))
EOF
git add tests/test_parse.py
commit "2026-11-12T11:30:00+00:00" -m "test(parse): cover IPv6 client addresses"
