from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Entry:
    start: datetime
    end: datetime
    project: str
    note: str = ""

    @property
    def duration(self) -> timedelta:
        return self.end - self.start
