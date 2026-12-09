"""Number and table formatting shared by the reports."""


def num(value):
    """One decimal place, or `-` when there is no value."""
    return "-" if value is None else f"{value:.1f}"


def table(header, rows, left=1):
    """Align columns two spaces apart: the first `left` to the left, the rest to the right."""
    widths = [max(len(row[i]) for row in [header, *rows]) for i in range(len(header))]
    lines = []
    for row in [header, *rows]:
        cells = [
            cell.ljust(width) if i < left else cell.rjust(width)
            for i, (cell, width) in enumerate(zip(row, widths, strict=True))
        ]
        lines.append("  ".join(cells).rstrip())
    return lines
