from collections.abc import Callable

from tally.model import Entry


def hours(entry: Entry) -> float:
    return round(entry.minutes / 60, 2)


def group(entries: list[Entry], key: Callable[[Entry], str]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for entry in entries:
        totals[key(entry)] = totals.get(key(entry), 0.0) + hours(entry)
    return totals


def by_project(entries: list[Entry]) -> dict[str, float]:
    return group(entries, lambda entry: entry.project)


def by_day(entries: list[Entry]) -> dict[str, float]:
    return group(entries, lambda entry: entry.start.date().isoformat())


def fmt_hours(value: float) -> str:
    return f"{int(value * 100) / 100:.2f}h"


def render(entries: list[Entry], by: str = "project") -> str:
    totals = by_day(entries) if by == "day" else by_project(entries)
    if not totals:
        return "No entries."
    width = max(len(name) for name in [*totals, "total"]) + 2
    lines = [f"{name:<{width}}{fmt_hours(totals[name])}" for name in sorted(totals)]
    lines.append(f"{'total':<{width}}{fmt_hours(sum(totals.values()))}")
    return "\n".join(lines)
