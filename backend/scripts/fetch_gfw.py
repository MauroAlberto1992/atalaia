"""Fishing-effort reference cells from Global Fishing Watch, cut to an area (phase 17b).

Run from backend/:  python scripts/fetch_gfw.py [--area algarve] [--year 2024]

Downloads the GFW monthly 0.1-degree fleet file for one year from Zenodo
(~130 MB), keeps the cells inside the area's boxes, sums apparent fishing hours
per cell (all gears, and trawlers), and writes config/gfw/<area>-<year>.json.
That file is NOT committed: the data is CC BY-NC 4.0 and stays with whoever
downloads it. It is used only to evaluate our trawling-like flag.

Source and required citation:
Global Fishing Watch. (2025). Global AIS-based Apparent Fishing Effort Dataset
(Version 3.0.0) [Dataset]. Global Fishing Watch. https://doi.org/10.5281/zenodo.14982712

Columns (from the real file): date, year, month, cell_ll_lat, cell_ll_lon, flag,
geartype, hours, fishing_hours, mmsi_present. Cells are 0.1 deg, lower-left corner.
"""

import argparse
import csv
import io
import json
import urllib.request
import zipfile
from collections import defaultdict

from minicop.config import BACKEND_DIR, load_area

URL = "https://zenodo.org/records/14982712/files/fleet-monthly-csvs-10-v3-{year}.zip?download=1"
CITATION = (
    "Global Fishing Watch. (2025). Global AIS-based Apparent Fishing Effort Dataset "
    "(Version 3.0.0) [Dataset]. https://doi.org/10.5281/zenodo.14982712 (CC BY-NC 4.0)"
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--area", default="algarve")
    parser.add_argument("--year", type=int, default=2024)
    args = parser.parse_args()
    boxes = load_area(args.area).boxes
    url = URL.format(year=args.year)
    print(f"Downloading {url} (~130 MB) ...")
    with urllib.request.urlopen(url, timeout=900) as r:
        data = r.read()
    cells: dict[str, dict[str, float]] = defaultdict(lambda: {"all": 0.0, "trawlers": 0.0})
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in sorted(n for n in z.namelist() if n.endswith(".csv")):
            with z.open(name) as f:
                for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
                    lat, lon = float(row["cell_ll_lat"]), float(row["cell_ll_lon"])
                    if not any(lo[0] <= lat <= hi[0] and lo[1] <= lon <= hi[1] for lo, hi in boxes):
                        continue
                    hours = float(row["fishing_hours"] or 0)
                    if hours <= 0:
                        continue
                    key = f"{lat:.1f},{lon:.1f}"
                    cells[key]["all"] += hours
                    if row["geartype"] == "trawlers":
                        cells[key]["trawlers"] += hours
    out = BACKEND_DIR / "config" / "gfw" / f"{args.area}-{args.year}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"citation": CITATION, "cell_deg": 0.1, "cells": cells}, indent=0))
    print(f"Wrote {out}: {len(cells)} cells with fishing effort")
    print(CITATION)


if __name__ == "__main__":
    main()
