"""Turn scores into category percentages, final percentages, and letters."""


def by_student(scores):
    """Group scores by student name, sorted by name."""
    groups = {}
    for score in scores:
        groups.setdefault(score.student, []).append(score)
    return dict(sorted(groups.items()))


def kept_items(category, items):
    """The items that count toward a category: excused ones out, the lowest dropped."""
    graded = [s for s in items if not s.excused]
    drop = min(category.drop_lowest, max(len(graded) - 1, 0))
    if not drop:
        return graded
    # sorted() is stable, so among equal percentages the earliest row is dropped.
    lowest = {id(s) for s in sorted(graded, key=lambda s: s.percent)[:drop]}
    return [s for s in graded if id(s) not in lowest]


def category_percent(category, items):
    """Mean percentage of the kept items, or None when nothing is kept."""
    kept = kept_items(category, items)
    if not kept:
        return None
    return sum(s.percent for s in kept) / len(kept)


def final_percent(course, items):
    """Weighted mean of one student's category percentages, or None."""
    total = weights = 0.0
    for cat in course.categories:
        pct = category_percent(cat, [s for s in items if s.category == cat.name])
        if pct is None:
            continue
        total += cat.weight * pct
        weights += cat.weight
    if not weights:
        return None
    return total / weights


def letter(course, percent):
    for name, cutoff in course.scale:
        if percent >= cutoff:
            return name
    return "F"
