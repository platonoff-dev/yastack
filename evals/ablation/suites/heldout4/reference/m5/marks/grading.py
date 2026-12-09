"""Turn scores into category percentages, final percentages, and letters."""

from dataclasses import dataclass


@dataclass(frozen=True)
class StudentGrade:
    # Category name -> percentage, or None when the category doesn't count. Course order.
    categories: dict
    # Final percentage with the curve applied, or None when nothing counts.
    final: float | None
    letter: str | None


def grade_student(course, items, curve=0):
    """Grade one student's scores: the only place that applies the curve."""
    categories = {
        cat.name: category_percent(cat, [s for s in items if s.category == cat.name])
        for cat in course.categories
    }
    final = final_percent(course, items)
    if final is None:
        return StudentGrade(categories, None, None)
    final += curve
    return StudentGrade(categories, final, letter(course, final))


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
    lowest = sorted(graded, key=lambda s: s.points)[:drop]
    return [s for s in graded if s not in lowest]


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
