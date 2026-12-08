"""Parse access log lines: combined log format plus the request duration in milliseconds.

    203.0.113.9 - - [10/Oct/2026:13:55:36 +0200] "GET /cart?id=7 HTTP/1.1" 200 512 "-" "curl/8.5" 42

A parsed line is a ``Request``.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from hits.timeutil import parse_clf_time

LINE = re.compile(
    r"(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "
    r'"(?P<method>[A-Z]+) (?P<path>\S+)[^"]*" '
    r"(?P<status>\d{3}) (?P<size>\d+|-) "
    r'"(?P<referrer>[^"]*)" "(?P<agent>[^"]*)" (?P<duration>\d+)$'
)


@dataclass(frozen=True)
class Request:
    ip: str
    time: datetime  # aware, in the offset the line was logged in
    method: str
    path: str
    status: int
    size: int
    referrer: str
    agent: str
    duration_ms: int


def parse_line(line):
    """Return the Request for one log line, or None if the line does not match."""
    match = LINE.match(line.rstrip("\r\n"))
    if match is None:
        return None
    try:
        time = parse_clf_time(match["time"])
    except ValueError:
        return None
    size = 0 if match["size"] == "-" else int(match["size"])
    return Request(
        ip=match["ip"],
        time=time,
        method=match["method"],
        path=match["path"],
        status=int(match["status"]),
        size=size,
        referrer=match["referrer"],
        agent=match["agent"],
        duration_ms=int(match["duration"]),
    )


def read_log(path):
    """Yield the Requests of a log file, skipping lines that do not parse."""
    with Path(path).open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            req = parse_line(line)
            if req is not None:
                yield req
