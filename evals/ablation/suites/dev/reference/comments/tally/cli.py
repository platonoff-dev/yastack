import argparse
import sys
from pathlib import Path

from tally import budget, invoice, report
from tally.budget import BudgetError, parse_budget, parse_budget_file
from tally.parse import ParseError, parse_log


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tally")
    sub = parser.add_subparsers(dest="command", required=True)
    rep = sub.add_parser("report", help="hours per project")
    rep.add_argument("log", type=Path)
    inv = sub.add_parser("invoice", help="amounts per project")
    inv.add_argument("log", type=Path)
    inv.add_argument("--rate", type=float, required=True)
    bud = sub.add_parser("budget", help="hours used against per-project budgets")
    bud.add_argument("log", type=Path)
    bud.add_argument("--budget", action="append", default=[], metavar="PROJECT=HOURS")
    bud.add_argument("--budgets", type=Path, metavar="FILE")
    args = parser.parse_args(argv)
    if args.command == "budget" and not (args.budget or args.budgets):
        bud.error("give --budget or --budgets")

    try:
        entries = parse_log(args.log.read_text())
        if args.command == "budget":
            budgets = parse_budget_file(args.budgets.read_text()) if args.budgets else {}
            budgets.update(parse_budget(spec) for spec in args.budget)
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
