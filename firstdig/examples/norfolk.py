"""Download Norfolk, Virginia's public service line inventory and save it as norfolk.csv.

Source: https://data.norfolk.gov/d/62wx-9fci (updated often, so your numbers will drift).
Street addresses are not requested. Only the customer-owned side of each line is used.
"""

import csv
import json
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

URL = "https://data.norfolk.gov/resource/62wx-9fci.json"
FIELDS = ("inventoryid,buildingtype,ward,x,y,utilinstalldate,custinstalldate,custmaterial,"
          "custverifmethod,custverifdate,custreplacedate")
STATUS = {"Lead": "lead", "Galvanized Requiring Replacement": "galvanized",
          "Non-Lead": "non-lead", "Unknown": "unknown"}
COLUMNS = ["id", "status", "verified_on", "lat", "lon", "built", "installed", "building", "ward"]


def convert(record):
    """One city record as one firstdig row, or None if we cannot trust its label."""
    get = lambda name: record.get(name, "")
    status = STATUS[get("custmaterial")]
    if status != "unknown":
        # Many "Non-Lead" labels are another model's guess. Learn only from pipe someone dug up.
        if "excavation" not in get("custverifmethod"):
            return None
        # Once a bad pipe is replaced the city relabels it "Non-Lead". What was found is lost.
        if get("custreplacedate"):
            return None
    return [get("inventoryid"), status, get("custverifdate")[:10], get("y"), get("x"),
            get("custinstalldate")[:4], get("utilinstalldate")[:4], get("buildingtype"), get("ward")]


def main(out="norfolk.csv"):
    query = urlencode({"$select": FIELDS, "$limit": 200_000, "$order": "inventoryid"})
    with urlopen(f"{URL}?{query}", timeout=120) as response:
        rows = [row for row in map(convert, json.load(response)) if row]
    with open(out, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([COLUMNS, *rows])
    dug = sum(row[1] != "unknown" for row in rows)
    print(f"{out}: {dug:,} lines dug and verified, {len(rows) - dug:,} unknown")


if __name__ == "__main__":
    main(*sys.argv[1:])
