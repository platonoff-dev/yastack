import datetime as dt
from dataclasses import dataclass, field


class TodoError(Exception):
    """A user error: the CLI prints it and exits with status 1."""


@dataclass
class Task:
    id: int  # the task's line number in the file
    text: str  # the description, without key:value tags
    done: bool = False
    priority: str | None = None
    completed: dt.date | None = None
    created: dt.date | None = None
    due: dt.date | None = None
    threshold: dt.date | None = None
    projects: list[str] = field(default_factory=list)
    contexts: list[str] = field(default_factory=list)
    tags: dict[str, str] = field(default_factory=dict)  # every key:value tag, due: and t: too
