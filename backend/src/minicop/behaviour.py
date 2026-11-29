"""Trawling-like behaviour and declared-type mismatch (phase 17b).

A ship whose own recent history is mostly at trawling speed shows "behaviour
compatible with trawling": a flag on the track, never an accusation. A ship
*declared* as cargo or tanker that keeps that behaviour for an hour raises one
`type_mismatch` alert: the behaviour doesn't fit the declared type.

Pure logic on the ship's history (the same filtered points as the live route),
run by the state task.
"""

import tomllib
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import BaseModel

from minicop.alerts import Alert, AlertEngine, AlertKind
from minicop.config import BACKEND_DIR
from minicop.events import Track
from minicop.geo import haversine_nm
from minicop.history import ShipHistory
from minicop.i18n import Msg

DEFAULT_FILE = BACKEND_DIR / "config" / "context.toml"


class FishingConfig(BaseModel):
    window_min: float
    min_span_min: float
    speed_min_kn: float
    speed_max_kn: float
    min_share: float
    min_depth_m: float
    mismatch_after_min: float
    max_length_m: float = 150.0


def load_fishing_config(path: Path = DEFAULT_FILE) -> FishingConfig:
    with path.open("rb") as f:
        return FishingConfig(**tomllib.load(f)["fishing"])


def trawling_share(points: list[tuple[float, float, datetime]], cfg: FishingConfig) -> float | None:
    """Share of the time between consecutive points spent at trawling speed,
    or None if the points span less than min_span_min (not enough to tell).
    Time-weighted: a long leg counts more than a short one."""
    if len(points) < 3:
        return None
    span = (points[-1][2] - points[0][2]).total_seconds()
    if span < cfg.min_span_min * 60:
        return None
    in_band = 0.0
    for (la1, lo1, t1), (la2, lo2, t2) in zip(points, points[1:], strict=False):
        dt = (t2 - t1).total_seconds()
        if dt <= 0:
            continue
        speed = haversine_nm(la1, lo1, la2, lo2) / (dt / 3600)
        if cfg.speed_min_kn <= speed <= cfg.speed_max_kn:
            in_band += dt
    return in_band / span


class BehaviourMonitor:
    def __init__(self, cfg: FishingConfig, alerts: AlertEngine) -> None:
        self.cfg = cfg
        self._alerts = alerts
        self._since: dict[int, datetime] = {}  # trawling-like since (continuously)
        self._mismatch_alerted: set[int] = set()

    def is_trawling(self, track: Track, history: ShipHistory | None) -> bool:
        if history is None:
            return False
        if track.depth_m is not None and track.depth_m < self.cfg.min_depth_m:
            return False
        if track.length_m is not None and track.length_m > self.cfg.max_length_m:
            return False  # a merchant ship slow-steaming at trawling speed
        points = history.recent(track.last_seen - timedelta(minutes=self.cfg.window_min))
        share = trawling_share(points, self.cfg)
        return share is not None and share >= self.cfg.min_share

    def on_track(self, track: Track, trawling: bool) -> list[Alert]:
        """Called with the flag just computed; raises type_mismatch once per ship
        when a declared cargo/tanker has been trawling-like for long enough."""
        if not trawling:
            self._since.pop(track.mmsi, None)
            return []
        since = self._since.setdefault(track.mmsi, track.last_seen)
        long_enough = track.last_seen - since >= timedelta(minutes=self.cfg.mismatch_after_min)
        declared_merchant = track.ship_type is not None and 70 <= track.ship_type <= 89
        if not (long_enough and declared_merchant) or track.mmsi in self._mismatch_alerted:
            return []
        self._mismatch_alerted.add(track.mmsi)
        name = track.ship_name or str(track.mmsi)
        minutes = (track.last_seen - since).total_seconds() / 60
        return [
            self._alerts.record(
                AlertKind.TYPE_MISMATCH,
                track,
                track.last_seen,
                Msg(
                    "type_mismatch",
                    {
                        "ship": name,
                        "type": track.ship_type_label or "merchant",
                        "minutes": minutes,
                        "low": self.cfg.speed_min_kn,
                        "high": self.cfg.speed_max_kn,
                    },
                ),
            )
        ]

    def on_removed(self, mmsi: int) -> None:
        self._since.pop(mmsi, None)
        self._mismatch_alerted.discard(mmsi)
