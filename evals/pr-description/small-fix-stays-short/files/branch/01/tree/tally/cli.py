import argparse
import sys
from pathlib import Path

from tally import budget, invoice, report
from tally.budget import BudgetError, parse_budget
from tally.parse import ParseError, parse_log


def rate(text: str) -> float:
    value = float(text)
    if not value >= 0:
        raise argparse.ArgumentTypeError(f"rate must not be negative: {text}")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tally")
    sub = parser.add_subparsers(dest="command", required=True)
    rep = sub.add_parser("report", help="hours per project")
    rep.add_argument("log", type=Path)
    inv = sub.add_parser("invoice", help="amounts per project")
    inv.add_argument("log", type=Path)
    inv.add_argument("--rate", type=rate, required=True)
    bud = sub.add_parser("budget", help="hours used against per-project budgets")
    bud.add_argument("log", type=Path)
    bud.add_argument("--budget", action="append", required=True, metavar="PROJECT=HOURS")
    args = parser.parse_args(argv)

    try:
        entries = parse_log(args.log.read_text())
        if args.command == "budget":
            budgets = dict(parse_budget(spec) for spec in args.budget)
    except (OSError, ParseError, BudgetError) as exc:
        print(f"tally: {exc}", file=sys.stderr)
        return 1

    if args.command == "report":
        print(report.render(entries))
    elif args.command == "invoice":
        print(invoice.render(entries, args.rate))
    else:
        print(budget.render(entries, budgets))
    return 0
