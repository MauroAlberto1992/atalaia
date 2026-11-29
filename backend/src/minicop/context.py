"""Environmental context checks (phase 17a): positions that cannot be right.

A ship reported where the sea is shallower than its declared draught, or on
land well away from the coast, is aground or its position is wrong (GPS fault
or spoofing). Ports and the coastal band are excluded: in a port it is normal
to be close to land, and there the ~115 m grid cannot tell.

Runs in the state task, like the other monitors.
"""

import tomllib
from pathlib import Path

from pydantic import BaseModel

from minicop.alerts import Alert, AlertEngine, AlertKind
from minicop.bathymetry import Bathymetry
from minicop.config import BACKEND_DIR
from minicop.events import Track
from minicop.i18n import Msg, render
from minicop.ports import PORT_MARGIN_NM
from minicop.zones import Zone

DEFAULT_CONTEXT_FILE = BACKEND_DIR / "config" / "context.toml"


class ContextConfig(BaseModel):
    draught_margin_m: float
    coast_margin_m: float
    max_draught_m: float = 25.0
    max_draught_passenger_m: float = 15.0


def implausible_static(track: Track, cfg: ContextConfig) -> Msg | None:
    """Why the ship's declared static data can't be right, or None (phase 17b).
    About the data, not the ship: worded as "looks wrong", never an accusation."""
    d = track.draught_m
    if d is None:
        return None
    ship = track.ship_name or str(track.mmsi)
    if d > cfg.max_draught_m:
        return Msg("static_too_deep", {"ship": ship, "draught": d})
    if (
        track.ship_type is not None
        and 60 <= track.ship_type <= 69
        and d > cfg.max_draught_passenger_m
    ):
        return Msg("static_passenger", {"ship": ship, "draught": d})
    return None
    if d > cfg.max_draught_m:
        return (
            f"declared draught {d:.1f} m is deeper than any ship afloat "
            f"(the largest tankers draw ~24.5 m)"
        )
    if (
        track.ship_type is not None
        and 60 <= track.ship_type <= 69
        and d > cfg.max_draught_passenger_m
    ):
        return (
            f"declared draught {d:.1f} m for a passenger vessel "
            f"(the largest cruise ships draw ~10 m)"
        )
    return None


def load_context_config(path: Path = DEFAULT_CONTEXT_FILE) -> ContextConfig:
    with path.open("rb") as f:
        return ContextConfig(**tomllib.load(f))


UNKNOWN = "unknown"  # can't tell here (outside the grid, port, coastal band, no draught)


def judge(
    track: Track, bathymetry: Bathymetry, cfg: ContextConfig, ports: list[Zone]
) -> Msg | str | None:
    """A reason the position can't be right; None if it is plausible; or
    UNKNOWN when this place (or a missing draught) doesn't allow a verdict."""
    lat, lon = track.latitude, track.longitude
    if not bathymetry.covers(lat, lon):
        return UNKNOWN
    if any(p.near(lat, lon, PORT_MARGIN_NM) for p in ports):
        return UNKNOWN
    land_near, sea_near = bathymetry.surroundings(lat, lon, cfg.coast_margin_m)
    if land_near and sea_near:
        return UNKNOWN  # coastal band: the grid is too coarse here
    # No sea data at the position is NOT "on land": the DTM covers the sea only,
    # so rivers and parts of estuaries have no data either. On the real feed the
    # former "position on land" verdict fired 170 times in 24 h, almost all on
    # legitimate Douro and Arade river boats (evaluation, phase 17a). No verdict.
    depth = bathymetry.depth_m(lat, lon)
    draught = track.draught_m
    if depth is None or draught is None:
        return UNKNOWN
    # Impossible = the hull reaches deeper than the sea plus a margin (tide,
    # grid error). The first version flagged "less than margin under the keel"
    # (depth < draught + margin), which is shallow, not impossible: 94 alerts
    # in 24 h, mostly Tagus ferries in a 4 m estuary (evaluation, phase 17a).
    if draught > depth + cfg.draught_margin_m:
        return Msg(
            "impossible_position",
            {
                "ship": track.ship_name or str(track.mmsi),
                "draught": draught,
                "depth": depth,
                "margin": cfg.draught_margin_m,
            },
        )
    return None


def impossible_reason(
    track: Track, bathymetry: Bathymetry, cfg: ContextConfig, ports: list[Zone]
) -> str | None:
    """Why this position can't be right, or None (possible, or can't tell)."""
    verdict = judge(track, bathymetry, cfg, ports)
    return render(verdict) if isinstance(verdict, Msg) else None


class ContextMonitor:
    def __init__(
        self,
        cfg: ContextConfig,
        bathymetry: Bathymetry | None,
        zones: list[Zone],
        alerts: AlertEngine,
    ) -> None:
        self.cfg = cfg
        self.bathymetry = bathymetry
        self._ports = [z for z in zones if z.kind == "port"]
        self._alerts = alerts
        self._flagged: set[int] = set()  # in an "impossible" episode: alert once
        self._static_flagged: set[int] = set()  # implausible static data: once per ship

    def on_track(self, track: Track) -> list[Alert]:
        return self._check_static(track) + self._check_position(track)

    def _check_static(self, track: Track) -> list[Alert]:
        if track.mmsi in self._static_flagged:
            return []
        reason = implausible_static(track, self.cfg)
        if reason is None:
            return []
        self._static_flagged.add(track.mmsi)
        return [
            self._alerts.record(
                AlertKind.IMPLAUSIBLE_STATIC,
                track,
                track.last_seen,
                reason,
            )
        ]

    def _check_position(self, track: Track) -> list[Alert]:
        if self.bathymetry is None:
            return []
        reason = judge(track, self.bathymetry, self.cfg, self._ports)
        if reason is None:
            self._flagged.discard(track.mmsi)  # plausible again: re-arm
            return []
        if not isinstance(reason, Msg):  # UNKNOWN
            return []  # can't tell here: keep the episode as it is (review fix)
        if track.mmsi in self._flagged:
            return []
        self._flagged.add(track.mmsi)
        return [
            self._alerts.record(
                AlertKind.IMPOSSIBLE_POSITION,
                track,
                track.last_seen,
                reason,
            )
        ]

    def on_removed(self, mmsi: int) -> None:
        self._flagged.discard(mmsi)
        self._static_flagged.discard(mmsi)
