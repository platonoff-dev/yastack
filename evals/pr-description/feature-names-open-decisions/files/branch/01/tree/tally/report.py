import csv
import io

from tally.model import Entry


def hours(entry: Entry) -> float:
    return round(entry.minutes / 60, 2)


def by_project(entries: list[Entry]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for entry in entries:
        totals[entry.project] = totals.get(entry.project, 0.0) + hours(entry)
    return totals


def fmt_number(value: float) -> str:
    return f"{int(value * 100) / 100:.2f}"


def fmt_hours(value: float) -> str:
    return f"{fmt_number(value)}h"


def render(entries: list[Entry]) -> str:
    totals = by_project(entries)
    if not totals:
        return "No entries."
    width = max(len(name) for name in [*totals, "total"]) + 2
    lines = [f"{name:<{width}}{fmt_hours(totals[name])}" for name in sorted(totals)]
    lines.append(f"{'total':<{width}}{fmt_hours(sum(totals.values()))}")
    return "\n".join(lines)


def render_csv(entries: list[Entry]) -> str:
    totals = by_project(entries)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["project", "hours"])
    for name in sorted(totals):
        writer.writerow([name, fmt_number(totals[name])])
    writer.writerow(["total", fmt_number(sum(totals.values()))])
    return out.getvalue()
