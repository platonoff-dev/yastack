from tally.model import Entry


def invoice_lines(entries: list[Entry], rate: float) -> list[tuple[str, float, float]]:
    minutes: dict[str, float] = {}
    for entry in entries:
        minutes[entry.project] = minutes.get(entry.project, 0.0) + entry.minutes
    hours = {name: total / 60 for name, total in minutes.items()}
    return [(name, h, round(h * rate, 2)) for name, h in sorted(hours.items())]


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
