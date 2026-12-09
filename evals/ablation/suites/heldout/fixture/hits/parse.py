"""Parse access log lines: combined log format plus the request duration in milliseconds.

    203.0.113.9 - - [10/Oct/2026:13:55:36 +0200] "GET /cart?id=7 HTTP/1.1" 200 512 "-" "curl/8.5" 42

A parsed request is a tuple:

    (ip, time, method, path, status, size, referrer, agent, duration_ms)
      0    1     2      3      4      5      6        7        8
"""

import re
from pathlib import Path

from hits.timeutil import parse_clf_time

LINE = re.compile(
    r"(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "
    r'"(?P<method>[A-Z]+) (?P<path>\S+)[^"]*" '
    r"(?P<status>\d{3}) (?P<size>\d+|-) "
    r'"(?P<referrer>[^"]*)" "(?P<agent>[^"]*)" (?P<duration>\d+)$'
)


def parse_line(line):
    """Return the request tuple for one log line, or None if the line does not match."""
    match = LINE.match(line.rstrip("\r\n"))
    if match is None:
        return None
    try:
        time = parse_clf_time(match["time"])
    except ValueError:
        return None
    size = 0 if match["size"] == "-" else int(match["size"])
    return (
        match["ip"],
        time,
        match["method"],
        match["path"],
        int(match["status"]),
        size,
        match["referrer"],
        match["agent"],
        int(match["duration"]),
    )


def read_log(path):
    """Yield the request tuples of a log file, skipping lines that do not parse."""
    with Path(path).open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            req = parse_line(line)
            if req is not None:
                yield req
