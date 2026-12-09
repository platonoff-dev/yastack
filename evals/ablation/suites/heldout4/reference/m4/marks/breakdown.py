"""The per-student breakdown printed by `marks student`."""

from . import fmt, grading


def _dropped_lines(category, items):
    """Line numbers of the items dropped from this category."""
    graded = [s for s in items if not s.excused]
    count = min(category.drop_lowest, max(len(graded) - 1, 0))
    return {s.line for s in sorted(graded, key=lambda s: s.points)[:count]}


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
    if score.late:
        text += f" late {score.late}d"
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
