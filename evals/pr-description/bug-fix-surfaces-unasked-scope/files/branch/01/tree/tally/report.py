from tally.model import Entry


def by_project(entries: list[Entry]) -> dict[str, float]:
    minutes: dict[str, float] = {}
    for entry in entries:
        minutes[entry.project] = minutes.get(entry.project, 0.0) + entry.minutes
    return {name: total / 60 for name, total in minutes.items()}


def fmt_hours(value: float) -> str:
    return f"{value:.2f}h"


def render(entries: list[Entry]) -> str:
    totals = by_project(entries)
    if not totals:
        return "No entries."
    width = max(len(name) for name in [*totals, "total"]) + 2
    lines = [f"{name:<{width}}{fmt_hours(totals[name])}" for name in sorted(totals)]
    lines.append(f"{'total':<{width}}{fmt_hours(sum(totals.values()))}")
    return "\n".join(lines)
