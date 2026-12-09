"""Read station readings from a logger CSV export."""

import csv
import datetime as dt
import math
import pathlib
from dataclasses import dataclass

COLUMNS = ("time", "station", "temp_c", "rain_mm", "wind_kmh", "gust_kmh")


class ReadingError(Exception):
    """A readings file that cannot be used. The message names the line when there is one."""


@dataclass(frozen=True)
class Reading:
    line: int
    station: str
    stamp: str  # the time as written in the file
    time: dt.datetime
    day: dt.date  # the day the reading belongs to, see parse_stamp
    temp_c: float | None
    rain_mm: float | None
    wind_kmh: float | None
    gust_kmh: float | None


def parse_stamp(text):
    """Return (time, day) for a `YYYY-MM-DD HH:MM` stamp.

    Some loggers write the last reading of a day as 24:00. In time that is 00:00 the next day,
    but the reading belongs to the day it is written on.
    """
    date_part, _, clock = text.partition(" ")
    if clock == "24:00":
        day = dt.date.fromisoformat(date_part)
        return dt.datetime.combine(day + dt.timedelta(days=1), dt.time()), day
    time = dt.datetime.strptime(text, "%Y-%m-%d %H:%M")
    return time, time.date()


def _number(text, column, line, *, negative=False):
    if text == "":
        return None
    try:
        value = float(text)
    except ValueError:
        raise ReadingError(f"line {line}: {column} is not a number: {text!r}") from None
    if not math.isfinite(value):
        raise ReadingError(f"line {line}: {column} is not a number: {text!r}")
    if value < 0 and not negative:
        raise ReadingError(f"line {line}: {column} must not be negative")
    return value


def load_readings(path):
    try:
        with pathlib.Path(path).open(encoding="utf-8", newline="") as f:
            return parse_readings(f)
    except OSError as e:
        raise ReadingError(f"cannot read readings file {path}: {e.strerror}") from None
    except UnicodeDecodeError:
        raise ReadingError("readings file is not UTF-8") from None


def parse_readings(lines):
    """Parse CSV lines into Readings, in file order.

    A blank cell means the sensor did not report. When a station has more than one reading with
    the same stamp, the first one is used.
    """
    reader = csv.DictReader(lines)
    header = [name.strip() for name in reader.fieldnames or []]
    for column in COLUMNS:
        if column not in header:
            raise ReadingError(f"readings file is missing column: {column}")
    reader.fieldnames = header
    readings = []
    for row in reader:
        line = reader.line_num
        cell = {column: (row.get(column) or "").strip() for column in COLUMNS}
        # Station ids are not case-sensitive (README); some loggers write them in upper case.
        cell["station"] = cell["station"].lower()
        if not cell["station"]:
            raise ReadingError(f"line {line}: station is empty")
        try:
            time, day = parse_stamp(cell["time"])
        except ValueError:
            raise ReadingError(
                f"line {line}: time is not YYYY-MM-DD HH:MM: {cell['time']!r}"
            ) from None
        reading = Reading(
            line=line,
            station=cell["station"],
            stamp=cell["time"],
            time=time,
            day=day,
            temp_c=_number(cell["temp_c"], "temp_c", line, negative=True),
            rain_mm=_number(cell["rain_mm"], "rain_mm", line),
            wind_kmh=_number(cell["wind_kmh"], "wind_kmh", line),
            gust_kmh=_number(cell["gust_kmh"], "gust_kmh", line),
        )
        # Stamps are compared as written: a 24:00 reading and the next day's 00:00 reading are
        # two readings, one for each day.
        if any(r.station == reading.station and r.stamp == reading.stamp for r in readings):
            continue
        readings.append(reading)
    return readings
