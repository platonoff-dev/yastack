"""Select readings and group them by station and day, for every report."""


def group_days(readings, station=None, start=None, end=None):
    """Map (station, day) to that station's readings on that day, in file order.

    `station`, `start` and `end` narrow the readings; `start` and `end` are dates and include
    both ends. Keys come in the order they first appear in the file. A 24:00 reading is grouped
    under the day it is written on.
    """
    days = {}
    for r in readings:
        if station is not None and r.station != station:
            continue
        if (start is not None and r.day < start) or (end is not None and r.day > end):
            continue
        days.setdefault((r.station, r.day), []).append(r)
    return days
