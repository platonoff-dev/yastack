import re
from datetime import datetime

from tally.model import Entry

LINE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})\s+(?P<start>\d{2}:\d{2})-(?P<end>\d{2}:\d{2})"
    r"\s+(?P<project>\S+)(?:\s+(?P<note>.*))?$"
)


class ParseError(ValueError):
    pass


def parse_line(line: str) -> Entry | None:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    match = LINE.match(line)
    if not match:
        raise ParseError(f"cannot parse: {line!r}")
    start = datetime.strptime(f"{match['date']} {match['start']}", "%Y-%m-%d %H:%M")
    end = datetime.strptime(f"{match['date']} {match['end']}", "%Y-%m-%d %H:%M")
    if end <= start:
        raise ParseError(f"end before start: {line!r}")
    return Entry(start, end, match["project"], (match["note"] or "").strip())


def parse_log(text: str) -> list[Entry]:
    entries, errors = [], []
    for number, line in enumerate(text.splitlines(), 1):
        try:
            entry = parse_line(line)
        except ParseError as exc:
            errors.append(f"line {number}: {exc}")
            continue
        if entry is not None and entry not in entries:
            entries.append(entry)
    if errors:
        raise ParseError("\n".join(errors))
    return entries
