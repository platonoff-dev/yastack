from datetime import timedelta

from tally.model import Entry

HOUR = timedelta(hours=1)


def _hours(entry: Entry) -> float:
    return int(entry.duration / HOUR * 100) / 100


def invoice_lines(entries: list[Entry], rate: float) -> list[tuple[str, float, float]]:
    per_project: dict[str, float] = {}
    for entry in entries:
        per_project[entry.project] = per_project.get(entry.project, 0.0) + _hours(entry)
    return [(name, h, round(h * rate, 2)) for name, h in sorted(per_project.items())]


def render(entries: list[Entry], rate: float) -> str:
    lines = invoice_lines(entries, rate)
    if not lines:
        return "No entries."
    width = max(len(name) for name, _, _ in lines) + 2
    width = max(width, len("total") + 2)
    out = [f"{name:<{width}}{h:>8.2f}h {amount:>10.2f}" for name, h, amount in lines]
    total = sum(amount for _, _, amount in lines)
    out.append(f"{'total':<{width}}{'':>9} {total:>10.2f}")
    return "\n".join(out)
