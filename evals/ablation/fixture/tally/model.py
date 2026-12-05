from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Entry:
    start: datetime
    end: datetime
    project: str
    note: str = ""

    @property
    def minutes(self) -> float:
        return (self.end - self.start).total_seconds() / 60
