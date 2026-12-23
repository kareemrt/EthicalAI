"""Rebuild areas.csv and sites.csv for Phoenix, Arizona from public data (needs internet).

    python examples/phoenix/build.py

Live sources change, so a rebuild will not match the committed files exactly.
"""

import csv
import io
import json
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
CENTRES = "https://www2.census.gov/geo/docs/reference/cenpop2020/blkgrp/CenPop2020_Mean_BG04.txt"
SVI = "https://svi.cdc.gov/Documents/Data/2022/csv/states/Arizona.csv"
PHX = "https://maps.phoenix.gov/pub/rest/services/Public/{}/MapServer/0"
NETWORK = "https://services1.arcgis.com/MdyCMZnX1raZ7TS3/arcgis/rest/services/HRN_Public_view/FeatureServer/0"
INDOOR = {"Cooling Center", "Respite Center"}  # hydration stations only hand out water
MARICOPA = "013"


def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read().decode("utf-8-sig")


def features(layer, fields):
    query = {"where": "1=1", "outFields": fields, "outSR": 4326, "f": "json", "resultRecordCount": 2000}
    reply = json.loads(fetch(f"{layer}/query?{urllib.parse.urlencode(query)}"))
    if "features" not in reply or reply.get("exceededTransferLimit"):
        raise SystemExit(f"Incomplete reply from {layer}")
    return [(f["attributes"], f["geometry"]) for f in reply["features"]]


def inside(lon, lat, rings):
    """Even-odd test: a point is inside if a ray from it crosses the outline an odd number of times."""
    hit = False
    for ring in rings:
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                hit = not hit
    return hit


def build_areas():
    """Census block groups, each with its tract's share of residents aged 65 or over."""
    share = {}
    for row in csv.DictReader(io.StringIO(fetch(SVI))):
        total, older = float(row["E_TOTPOP"]), float(row["E_AGE65"])
        if total > 0 and older >= 0:  # the CDC marks missing values as -999
            share[row["FIPS"].zfill(11)] = older / total
    villages = [(a["NAME"], g["rings"]) for a, g in features(PHX.format("Villages"), "NAME")]
    for row in csv.DictReader(io.StringIO(fetch(CENTRES))):
        if row["COUNTYFP"] != MARICOPA:
            continue
        lat, lon = float(row["LATITUDE"]), float(row["LONGITUDE"])
        village = next((name for name, rings in villages if inside(lon, lat, rings)), None)
        tract = row["STATEFP"] + row["COUNTYFP"] + row["TRACTCE"]
        older = round(int(row["POPULATION"]) * share.get(tract, 0))
        if village and older:
            yield tract + row["BLKGRPCE"], village, f"{lat:.5f}", f"{lon:.5f}", older


def build_sites():
    """Open indoor centres anywhere in the region, plus Phoenix public schools as candidates.

    City libraries are left out as candidates because the network already lists them as open.
    """
    for n, (a, g) in enumerate(features(NETWORK, "Location,HeatRelief_Type"), 1):
        if a["HeatRelief_Type"] in INDOOR:
            yield f"open-{n}", tidy(a["Location"]), f"{g['y']:.5f}", f"{g['x']:.5f}", "yes"
    for a, g in features(PHX.format("School_Locations"), "OBJECTID,SCHOOL_NAME,SCHOOL_TYPE"):
        if a["SCHOOL_TYPE"].upper() == "PUBLIC":
            name = tidy(a["SCHOOL_NAME"]).title().replace("'S", "'s")
            yield f"school-{a['OBJECTID']}", name, f"{g['y']:.5f}", f"{g['x']:.5f}", "no"


def tidy(text):
    return " ".join(text.split())


def save(name, header, rows):
    rows = list(rows)
    with open(HERE / name, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    print(f"{name}: {len(rows)} rows")


if __name__ == "__main__":
    save("areas.csv", ["id", "group", "lat", "lon", "people"], build_areas())
    save("sites.csv", ["id", "name", "lat", "lon", "open"], build_sites())
