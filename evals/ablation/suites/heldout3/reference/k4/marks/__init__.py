"""marks: a command-line gradebook."""

from .course import CourseError, Gradebook, open_course

__all__ = ["CourseError", "Gradebook", "open_course"]
__version__ = "0.4.0"
