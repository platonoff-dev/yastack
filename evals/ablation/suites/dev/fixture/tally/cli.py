import argparse
from pathlib import Path

from tally import invoice, report
from tally.parse import parse_log


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tally")
    sub = parser.add_subparsers(dest="command", required=True)
    rep = sub.add_parser("report", help="hours per project")
    rep.add_argument("log", type=Path)
    inv = sub.add_parser("invoice", help="amounts per project")
    inv.add_argument("log", type=Path)
    inv.add_argument("--rate", type=float, required=True)
    args = parser.parse_args(argv)

    entries = parse_log(args.log.read_text())
    if args.command == "report":
        print(report.render(entries))
    else:
        print(invoice.render(entries, args.rate))
    return 0
