from datetime import timedelta

from tally.model import Entry

HOUR = timedelta(hours=1)


def hours(entry: Entry) -> float:
    return round(entry.duration / HOUR, 2)


def by_project(entries: list[Entry]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for entry in entries:
        totals[entry.project] = totals.get(entry.project, 0.0) + hours(entry)
    return totals


def fmt_hours(value: float) -> str:
    return f"{int(value * 100) / 100:.2f}h"


def render(entries: list[Entry]) -> str:
    totals = by_project(entries)
    if not totals:
        return "No entries."
    width = max(len(name) for name in [*totals, "total"]) + 2
    lines = [f"{name:<{width}}{fmt_hours(totals[name])}" for name in sorted(totals)]
    lines.append(f"{'total':<{width}}{fmt_hours(sum(totals.values()))}")
    return "\n".join(lines)
