"""Phase 17b: behaviour compatible with trawling, and declared-type mismatch.
Tracks are physically plausible: a trawler towing back and forth at 3.5 kn,
a cargo ship transiting at 12 kn, a ship at anchor."""

import math
from datetime import UTC, datetime, timedelta

from minicop.alerts import AlertEngine, AlertKind, load_priority_config, score
from minicop.behaviour import BehaviourMonitor, load_fishing_config, trawling_share
from minicop.events import Track
from minicop.history import ShipHistory
from minicop.i18n import render
from minicop.zones import Zone

CFG = load_fishing_config()
T0 = datetime(2026, 11, 29, 6, 0, tzinfo=UTC)
START = (36.95, -8.40)  # offshore the Algarve


def towing(
    minutes: int, speed_kn: float, leg_min: int = 20, every_s: int = 30
) -> list[tuple[float, float, datetime]]:
    """Back-and-forth tows east/west, `leg_min` per leg, reports every `every_s`."""
    pts = []
    lat, lon = START
    direction = 1
    for k in range(int(minutes * 60 / every_s) + 1):
        t = T0 + timedelta(seconds=every_s * k)
        if k and (k * every_s) % (leg_min * 60) == 0:
            direction = -direction
        if k:
            nm = speed_kn * every_s / 3600
            lon += direction * nm / (60 * math.cos(math.radians(lat)))
        pts.append((lat, lon, t))
    return pts


def history(points) -> ShipHistory:
    h = ShipHistory()
    for lat, lon, t in points:
        h.add(lat, lon, t)
    return h


def track(points, ship_type: int | None, mmsi: int = 1, depth: float | None = 80.0) -> Track:
    lat, lon, t = points[-1]
    return Track(
        mmsi=mmsi,
        ship_name="SHIP",
        latitude=lat,
        longitude=lon,
        sog=3.5,
        cog=90,
        true_heading=511,
        navigational_status=0,
        last_seen=t,
        ship_type=ship_type,
        ship_type_label={70: "Cargo", 30: "Fishing"}.get(ship_type or 0, ""),
        depth_m=depth,
    )


def test_a_trawler_towing_at_3_5_kn_is_trawling_like():
    pts = towing(60, 3.5)
    assert (trawling_share(pts, CFG) or 0) > 0.9
    mon = BehaviourMonitor(CFG, AlertEngine([]))
    assert mon.is_trawling(track(pts, 30), history(pts))


def test_a_cargo_transit_and_a_ship_at_anchor_are_not():
    mon = BehaviourMonitor(CFG, AlertEngine([]))
    transit = towing(60, 12.0, leg_min=999)  # straight line at 12 kn
    anchored = towing(60, 0.0)
    assert not mon.is_trawling(track(transit, 70), history(transit))
    assert not mon.is_trawling(track(anchored, 70), history(anchored))


def test_too_little_history_or_very_shallow_water_says_no():
    mon = BehaviourMonitor(CFG, AlertEngine([]))
    short = towing(15, 3.5)  # 15 min < min_span_min
    assert trawling_share(short, CFG) is None
    assert not mon.is_trawling(track(short, 30), history(short))
    pts = towing(60, 3.5)
    assert not mon.is_trawling(track(pts, 30, depth=5.0), history(pts))  # harbour-shallow


def test_a_declared_cargo_ship_trawling_for_an_hour_raises_one_mismatch():
    engine = AlertEngine([])
    mon = BehaviourMonitor(CFG, engine)
    pts = towing(130, 3.5)
    alerts = []
    for i in range(60, len(pts), 10):  # flag on from the first full hour, then 70 min more
        alerts += mon.on_track(track(pts[: i + 1], 70), True)
    assert [a.kind for a in alerts] == ["type_mismatch"]
    assert "declared cargo" in alerts[0].message and "trawling" in alerts[0].message


def test_a_declared_fishing_vessel_or_an_interrupted_pattern_raises_nothing():
    mon = BehaviourMonitor(CFG, AlertEngine([]))
    pts = towing(130, 3.5)
    assert all(mon.on_track(track(pts[: i + 1], 30), True) == [] for i in range(60, len(pts), 10))
    # A cargo ship whose pattern stops every 25 min never reaches the hour.
    mon2 = BehaviourMonitor(CFG, AlertEngine([]))
    out = []
    for i in range(60, len(pts), 10):
        on = ((i - 60) // 10) % 6 != 5  # 5 checks on (25 min), then one off
        out += mon2.on_track(track(pts[: i + 1], 70, mmsi=2), on)
    assert out == []


# ---- priority (phase 17b) -----------------------------------------------------------


PRIO = load_priority_config()
BOX = [(37.0, -8.5), (37.0, -8.3), (36.9, -8.3), (36.9, -8.5)]


def test_priority_adds_up_with_its_reasons():
    pts = towing(60, 3.5)
    t = track(pts, 70).model_copy(update={"trawling": True})
    restricted = Zone(name="No-go", kind="restricted", alert_on_entry=True, polygon=BOX)
    p, reasons = score(AlertKind.TYPE_MISMATCH, t, 36.95, -8.40, [restricted], PRIO)
    assert p == 45 + 20 + 10
    assert [render(r) for r in reasons] == [
        "type mismatch (+45)",
        "inside restricted area No-go (+20)",
        "behaviour compatible with trawling (+10)",
    ]


def test_a_dark_contact_in_a_watch_area_outranks_a_zone_exit():
    plain = track(towing(60, 0.0), None)
    watch = Zone(name="Bay", kind="watch", alert_on_entry=True, polygon=BOX)
    dark, _ = score(AlertKind.DARK_IN_ZONE, plain, 36.95, -8.40, [watch], PRIO)
    leaving, _ = score(AlertKind.EXIT, plain, 36.0, -8.40, [watch], PRIO)  # outside the area
    assert dark == 80 and leaving == 5


def test_every_alert_kind_has_a_base_priority():
    assert {k.value for k in AlertKind} <= set(PRIO.base)


def test_gfw_cell_keys_match_the_lower_left_corner():
    from minicop.evaluate_fishing import cell_key

    assert cell_key(36.95, -8.43) == "36.9,-8.5"  # floor, also for negative longitudes
    assert cell_key(37.0, -8.4) == "37.0,-8.4"  # exact edges: no floating-point slip to 36.9


def test_a_long_merchant_ship_slow_steaming_is_not_trawling_like():
    """17b test on the real feed: a container ship (~300 m class) at 5.5 kn in a
    straight line was flagged. Longer than the largest trawler (~145 m): never."""
    mon = BehaviourMonitor(CFG, AlertEngine([]))
    slow = towing(60, 5.0, leg_min=999)  # straight, 5 kn
    big = track(slow, None).model_copy(update={"length_m": 300.0})
    small = track(slow, None, mmsi=2).model_copy(update={"length_m": 40.0})
    unknown = track(slow, None, mmsi=3)
    assert not mon.is_trawling(big, history(slow))
    assert mon.is_trawling(small, history(slow))  # speed alone: a 40 m boat could be trawling
    assert mon.is_trawling(unknown, history(slow))  # no length declared: the stated limitation
