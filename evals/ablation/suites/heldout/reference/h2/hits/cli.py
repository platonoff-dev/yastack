"""Command-line entry point: ``python3 -m hits <command> LOG``."""

import argparse
import sys

from hits.filters import drop_bots, drop_paths
from hits.hourly import hourly_lines
from hits.parse import read_log
from hits.summary import error_lines, summary_lines
from hits.top import KEYS, path_lines, top_lines


def positive_int(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {value}")
    return value


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("log", help="access log file")
    common.add_argument(
        "--include-bots", action="store_true", help="count requests from crawlers too"
    )
    common.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PREFIX",
        help="leave out requests whose path starts with PREFIX (repeatable)",
    )

    parser = argparse.ArgumentParser(prog="hits", description="Summarize web server access logs.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("summary", parents=[common], help="request count, errors, latency")
    top = commands.add_parser("top", parents=[common], help="most frequent paths, IPs or agents")
    top.add_argument("--by", choices=sorted(KEYS), default="path", help="what to count")
    top.add_argument(
        "-n", type=positive_int, default=10, help="how many rows to print (default 10)"
    )
    commands.add_parser("errors", parents=[common], help="server errors (5xx) by path")
    paths = commands.add_parser("paths", parents=[common], help="latency per path")
    paths.add_argument(
        "-n", type=positive_int, default=10, help="how many rows to print (default 10)"
    )
    commands.add_parser("hourly", parents=[common], help="requests per hour of day (UTC)")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        reqs = list(read_log(args.log))
    except OSError as exc:
        print(f"hits: cannot read {args.log}: {exc.strerror}", file=sys.stderr)
        return 1
    if not args.include_bots:
        reqs = drop_bots(reqs)
    if args.exclude:
        reqs = drop_paths(reqs, args.exclude)
    if not reqs:
        print("No requests.")
        return 0

    if args.command == "summary":
        lines = summary_lines(reqs)
    elif args.command == "top":
        lines = top_lines(reqs, args.by, args.n)
    elif args.command == "errors":
        lines = error_lines(reqs)
    elif args.command == "paths":
        lines = path_lines(reqs, args.n)
    else:
        lines = hourly_lines(reqs)
    print("\n".join(lines))
    return 0
