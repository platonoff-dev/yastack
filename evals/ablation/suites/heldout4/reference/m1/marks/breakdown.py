"""The per-student breakdown printed by `marks student`."""

from . import fmt, grading


def _dropped_lines(category, items):
    """Line numbers of the items dropped from this category."""
    kept = {s.line for s in grading.kept_items(category, items)}
    return {s.line for s in items if not s.excused and s.line not in kept}


def _item_line(score, decimals, dropped):
    if score.excused:
        return f"  {score.item} excused"
    text = (
        f"  {score.item} {fmt.num(score.points)}/{fmt.num(score.max_points)}"
        f" {fmt.pct(score.percent, decimals)}"
    )
    if score.missing:
        text += " missing"
    if dropped:
        text += " dropped"
    return text


def render(course, name, items, decimals=1, curve=0):
    lines = [name]
    for cat in course.categories:
        mine = [s for s in items if s.category == cat.name]
        pct = grading.category_percent(cat, mine)
        shown = "-" if pct is None else fmt.pct(pct, decimals)
        lines.append(f"{cat.name} ({fmt.num(cat.weight)}): {shown}")
        dropped = _dropped_lines(cat, mine)
        lines += [_item_line(s, decimals, s.line in dropped) for s in mine]
    final = grading.final_percent(course, items)
    if final is None:
        lines.append("final: - -")
    else:
        final += curve
        lines.append(f"final: {fmt.pct(final, decimals)} {grading.letter(course, final)}")
    return lines
