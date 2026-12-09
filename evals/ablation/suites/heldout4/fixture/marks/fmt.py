"""Number formatting for command output."""


def pct(value, decimals=1):
    """A percentage with a fixed number of decimal places."""
    return f"{value:.{decimals}f}"


def num(value):
    """A score or weight as written: 9 not 9.0, 7.5 stays 7.5."""
    if float(value).is_integer():
        return str(int(value))
    return repr(float(value))
