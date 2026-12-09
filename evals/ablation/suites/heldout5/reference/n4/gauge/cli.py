"""Command-line interface: python3 -m gauge <command> READINGS [options]"""

import argparse
import datetime as dt
import sys

from .alerts import alerts
from .daily import daily
from .degrees import DEFAULT_BASE, degrees
from .extremes import extremes
from .monthly import monthly
from .readings import ReadingError, load_readings
from .stations import StationError, load_stations

COMMANDS = {
    "daily": (daily, "one line per station and day"),
    "monthly": (monthly, "one line per station and month"),
    "extremes": (extremes, "each station's records"),
    "alerts": (alerts, "frost, gale and heavy rain days"),
    "degrees": (degrees, "heating and cooling degree days per station and month"),
}


def _date(text):
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a YYYY-MM-DD date: {text!r}") from None


def _parser():
    parser = argparse.ArgumentParser(prog="gauge", description="Reports from weather stations.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, (_, help_text) in COMMANDS.items():
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("readings", help="readings file (CSV)")
        cmd.add_argument("--station", help="only this station")
        cmd.add_argument("--from", dest="start", type=_date, help="first day, YYYY-MM-DD")
        cmd.add_argument("--to", dest="end", type=_date, help="last day, YYYY-MM-DD")
        cmd.add_argument(
            "--stations", default="stations.json", help="stations file (default stations.json)"
        )
        if name == "degrees":
            cmd.add_argument(
                "--base",
                type=float,
                default=DEFAULT_BASE,
                help=f"base temperature in °C (default {DEFAULT_BASE})",
            )
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    if args.start and args.end and args.start > args.end:
        print("error: --from is after --to", file=sys.stderr)
        return 2
    try:
        stations = load_stations(args.stations)
        readings = load_readings(args.readings)
    except (ReadingError, StationError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    command, _ = COMMANDS[args.command]
    extra = {"base": args.base} if args.command == "degrees" else {}
    for line in command(readings, stations, args.station, args.start, args.end, **extra):
        print(line)
    return 0
