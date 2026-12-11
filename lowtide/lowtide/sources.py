"""Where carbon-intensity time series come from: a CSV file or a live forecast."""

import csv
import json
import urllib.request
from datetime import datetime, timedelta, timezone

from .schedule import Slot

UK_API = "https://api.carbonintensity.org.uk"


def parse_time(text: str) -> datetime:
    """ISO 8601, with or without seconds; naive times are treated as UTC."""
    t = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def read_csv(path: str) -> list[Slot]:
    """Two columns: timestamp, gCO2e/kWh. A header row is optional.

    Works with exports from Electricity Maps, WattTime, NESO, or a
    spreadsheet: lowtide uses the first column as time and the first
    numeric column after it as intensity.
    """
    slots = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if not row or row[0].lstrip().startswith("#"):
                continue
            try:
                t = parse_time(row[0])
                g = next(float(c) for c in row[1:] if _is_number(c))
            except (ValueError, StopIteration):
                if slots:   # a bad row mid-file is an error; a header is not
                    raise ValueError(f"{path}: cannot read row {row!r}")
                continue
            slots.append(Slot(t, g))
    if not slots:
        raise ValueError(f"{path}: no timestamp,intensity rows found")
    return slots


def fetch_uk(region: int | None = None, now: datetime | None = None) -> list[Slot]:
    """48-hour half-hourly forecast for Great Britain from the NESO Carbon
    Intensity API (free, no key, CC BY 4.0). `region` is a DNO region id 1-17.
    """
    now = (now or datetime.now(timezone.utc)).replace(second=0, microsecond=0)
    now -= timedelta(minutes=now.minute % 30)
    stamp = now.strftime("%Y-%m-%dT%H:%MZ")
    url = (f"{UK_API}/regional/intensity/{stamp}/fw48h/regionid/{region}" if region
           else f"{UK_API}/intensity/{stamp}/fw48h")
    req = urllib.request.Request(url, headers={"Accept": "application/json",
                                               "User-Agent": "lowtide"})
    with urllib.request.urlopen(req, timeout=20) as r:
        payload = json.load(r)["data"]
    rows = payload["data"] if region else payload
    return [Slot(parse_time(d["from"]), float(d["intensity"]["forecast"]))
            for d in rows if d["intensity"]["forecast"] is not None]


def _is_number(text: str) -> bool:
    try:
        float(text)
        return True
    except ValueError:
        return False
