"""Evaluate the trawling-like flag against Global Fishing Watch, and count
implausible declared static data, on the recorded real AIS (phase 17b).

Run inside the backend container, after scripts/fetch_gfw.py on the host and a
rebuild (the GFW cut lives in config/gfw/, never committed):
    docker compose exec backend python -m minicop.evaluate_fishing --hours 24

Every recorded position is replayed through each ship's own history, the same
way the live flag is computed, and labelled trawling-like or not. GFW cells are
0.1 deg and in busy areas almost all have *some* trawling, so "is it in a
fishing cell" means little. What is reported instead:
- lift: mean GFW trawling hours in the cells of our trawling-like positions,
  divided by the same mean over all positions (1 = no better than chance);
- share of positions in the top 25% of cells by GFW trawling hours, for
  trawling-like positions vs all positions (baseline).
GFW data covers 2024 and ours is recent: this compares *where*, not *who*.
"""

import argparse
import asyncio
import json
import math
import os
from collections import defaultdict
from datetime import UTC, datetime, timedelta

import asyncpg

from minicop.behaviour import load_fishing_config, trawling_share
from minicop.config import BACKEND_DIR
from minicop.context import implausible_static, load_context_config
from minicop.events import Track
from minicop.history import ShipHistory
from minicop.i18n import render


def cell_key(lat: float, lon: float, deg: float = 0.1) -> str:
    # Lower-left corner, as in the GFW files (floor: int() is wrong for negatives).
    # round() first: 37.0 / 0.1 is 369.99999999999994 in floating point.
    lat_i, lon_i = math.floor(round(lat / deg, 6)), math.floor(round(lon / deg, 6))
    return f"{lat_i * deg:.1f},{lon_i * deg:.1f}"


async def main(
    hours: int, area: str, year: int, known_length: bool = False, length_rule: bool = True
) -> None:
    path = BACKEND_DIR / "config" / "gfw" / f"{area}-{year}.json"
    if not path.exists():
        raise SystemExit(
            f"No GFW cut at {path}: on the host run "
            f"`cd backend && python scripts/fetch_gfw.py --area {area} --year {year}`, then rebuild"
        )
    gfw = json.loads(path.read_text())
    trawl_hours = {k: v["trawlers"] for k, v in gfw["cells"].items()}
    ranked = sorted((h for h in trawl_hours.values() if h > 0), reverse=True)
    top_cut = ranked[max(0, len(ranked) // 4 - 1)] if ranked else float("inf")

    cfg = load_fishing_config()
    conn = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        rows = await conn.fetch(
            "SELECT mmsi, time, lat, lon FROM positions WHERE time >= $1 ORDER BY mmsi, time",
            datetime.now(UTC) - timedelta(hours=hours),
        )
        ships = await conn.fetch(
            "SELECT mmsi, name, ship_type, draught_m FROM ships WHERE draught_m IS NOT NULL"
        )
        lengths = {
            r["mmsi"]: r["length_m"]
            for r in await conn.fetch("SELECT mmsi, length_m FROM ships WHERE length_m IS NOT NULL")
        }
    finally:
        await conn.close()

    histories: dict[int, ShipHistory] = defaultdict(ShipHistory)
    stats = {"all": [0, 0.0, 0], "trawling": [0, 0.0, 0]}  # positions, sum of hours, in top 25%
    trawling_ships: set[int] = set()
    for r in rows:
        # --known-length: only ships whose declared length is recorded, so the
        # 150 m rule really applies to every position counted (length is only
        # stored since phase 17b; older-only ships fall back to speed alone).
        if known_length and r["mmsi"] not in lengths:
            continue
        h = histories[r["mmsi"]]
        h.add(r["lat"], r["lon"], r["time"])
        share = trawling_share(h.recent(r["time"] - timedelta(minutes=cfg.window_min)), cfg)
        # Same rule as the live flag; --no-length-rule turns it off, to measure its
        # effect on the same window (run once with, once without).
        too_long = length_rule and lengths.get(r["mmsi"], 0) > cfg.max_length_m
        is_trawling = share is not None and share >= cfg.min_share and not too_long
        hrs = trawl_hours.get(cell_key(r["lat"], r["lon"]), 0.0)
        for label in ("all", "trawling") if is_trawling else ("all",):
            s = stats[label]
            s[0] += 1
            s[1] += hrs
            s[2] += hrs >= top_cut
        if is_trawling:
            trawling_ships.add(r["mmsi"])

    n_all, sum_all, top_all = stats["all"]
    n_tr, sum_tr, top_tr = stats["trawling"]
    print(f"Recorded positions in the last {hours} h: {n_all} ({len(histories)} ships)")
    print(f"150 m length rule: {'on' if length_rule else 'OFF (--no-length-rule)'}")
    print(f"Trawling-like positions: {n_tr} ({len(trawling_ships)} ships)")
    tr_len = len(trawling_ships & lengths.keys())
    all_len = len(histories.keys() & lengths.keys())
    print(f"  with a recorded length (150 m rule applied): {tr_len} of {len(trawling_ships)} ships")
    print(f"All ships with a recorded length: {all_len} of {len(histories)}")
    if n_all and n_tr:
        mean_all, mean_tr = sum_all / n_all, sum_tr / n_tr
        print(
            f"  mean GFW trawling hours in the cell: "
            f"trawling-like {mean_tr:.0f} vs all {mean_all:.0f}"
        )
        print(
            f"  lift: {mean_tr / mean_all:.2f}x"
            if mean_all
            else "  lift: n/a (no effort in any cell)"
        )
        print(
            f"  in the top 25% GFW trawling cells: trawling-like {100 * top_tr / n_tr:.0f}% "
            f"vs all {100 * top_all / n_all:.0f}%"
        )
    ctx = load_context_config()
    odd = []
    for ship in ships:
        t = Track(
            mmsi=ship["mmsi"],
            ship_name=ship["name"] or "",
            latitude=0,
            longitude=0,
            sog=0,
            cog=360,
            true_heading=511,
            navigational_status=0,
            last_seen=datetime.now(UTC),
            ship_type=ship["ship_type"],
            draught_m=ship["draught_m"],
        )
        reason = implausible_static(t, ctx)
        if reason:
            odd.append(f"  {ship['mmsi']} {render(reason)}")
    print(f"Ships with implausible declared static data: {len(odd)} of {len(ships)} with a draught")
    print("\n".join(odd))
    print(gfw["citation"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Trawling-like flag vs GFW, and implausible static data."
    )
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--area", default=os.getenv("MINICOP_AREA", "algarve"))
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument(
        "--known-length",
        action="store_true",
        help="only ships with a recorded length (the 150 m rule applies to all of them)",
    )
    parser.add_argument(
        "--no-length-rule",
        action="store_true",
        help="ignore the 150 m length rule, to compare with and without it on the same window",
    )
    args = parser.parse_args()
    asyncio.run(main(args.hours, args.area, args.year, args.known_length, not args.no_length_rule))
