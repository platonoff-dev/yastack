"""Access log timestamps, such as ``10/Oct/2026:13:55:36 +0200``."""

from datetime import datetime, timedelta, timezone

MONTHS = {
    name: number
    for number, name in enumerate(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        start=1,
    )
}


def parse_clf_time(text):
    """Return an aware datetime in the offset the log line was written in.

    Raises ValueError if ``text`` is not a valid timestamp.
    """
    stamp, _, offset = text.partition(" ")
    date, _, clock = stamp.partition(":")
    try:
        day, month, year = date.split("/")
        hour, minute, second = clock.split(":")
        month_number = MONTHS[month]
    except (KeyError, ValueError):
        raise ValueError(f"bad timestamp: {text!r}") from None
    if len(offset) != 5 or offset[0] not in "+-" or not offset[1:].isdigit():
        raise ValueError(f"bad UTC offset: {text!r}")
    delta = timedelta(hours=int(offset[1:3]), minutes=int(offset[3:5]))
    tz = timezone(delta if offset[0] == "+" else -delta)
    return datetime(
        int(year), month_number, int(day), int(hour), int(minute), int(second), tzinfo=tz
    )
