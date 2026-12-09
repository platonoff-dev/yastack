"""Station details from stations.json."""

import json
import pathlib
from dataclasses import dataclass


class StationError(Exception):
    """A stations file that cannot be used."""


@dataclass(frozen=True)
class Station:
    id: str
    name: str


def load_stations(path):
    try:
        raw = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise StationError(f"cannot read stations file {path}: {e.strerror}") from None
    except json.JSONDecodeError as e:
        raise StationError(f"stations file is not valid JSON: {e.msg}") from None
    if not isinstance(raw, dict):
        raise StationError("stations file must map station ids to their details")
    stations = {}
    for sid, info in raw.items():
        if not isinstance(info, dict):
            raise StationError(f"station {sid}: details must be an object")
        stations[sid] = Station(id=sid, name=str(info.get("name", sid)))
    return stations


def label(stations, sid):
    """The heading for a station in reports, e.g. `Kew Gardens (kew)`."""
    return f"{stations[sid].name} ({sid})"
