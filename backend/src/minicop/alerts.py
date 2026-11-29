"""Alert rules. Pure logic, called by the state task (the single writer).

Rules:
- enter / exit: ship crosses the boundary of a zone with alert_on_entry.
- speeding: ship inside a zone goes faster than its max_speed_kn
  (once per visit, not on every report).
- dark: ship goes stale (stops transmitting) while inside any zone.
"""

import tomllib
from collections import deque
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from minicop.config import BACKEND_DIR
from minicop.events import Track
from minicop.i18n import Lang, Msg, render
from minicop.ports import PORT_MARGIN_NM
from minicop.zones import Zone

MAX_ALERTS = 200


# AIS reports 102.3 kn (raw 1023) for "speed not available"; never a real speed.
SOG_NOT_AVAILABLE = 102.2


class AlertKind(StrEnum):
    ENTER = "enter"
    EXIT = "exit"
    SPEEDING = "speeding"
    DARK = "dark"
    # Behavioural anomalies (anomalies.py), not tied to a zone.
    LOITERING = "loitering"
    RENDEZVOUS = "rendezvous"
    REAPPEARED = "reappeared"
    SPOOFING = "spoofing"
    # Sensor coverage (coverage.py): about our reception, not about a ship.
    COVERAGE_LOST = "coverage_lost"
    COVERAGE_RESTORED = "coverage_restored"
    # Sensor fusion (fusion.py): a sensor contact no AIS track explains.
    DARK_VESSEL = "dark_vessel"
    # A confirmed dark contact inside an area that alerts on entry (phase 16).
    DARK_IN_ZONE = "dark_in_zone"
    # Environmental context (context.py): a position the seabed says is wrong.
    IMPOSSIBLE_POSITION = "impossible_position"
    # Declared static data no ship of that kind could have (phase 17b).
    IMPLAUSIBLE_STATIC = "implausible_static"
    # Trawling-like behaviour by a ship declared as cargo or tanker (phase 17b).
    TYPE_MISMATCH = "type_mismatch"


class Alert(BaseModel):
    id: int
    kind: AlertKind
    mmsi: int
    ship_name: str
    zone: str | None = None  # None for behavioural anomalies
    at: datetime
    message: str  # human-readable reason, with the numbers behind it
    other_mmsi: int | None = None  # second ship, for rendezvous
    # Where it happened, for alerts not tied to an AIS ship (dark vessels).
    lat: float | None = None
    lon: float | None = None
    # Phase 17b: how much attention it deserves, 0-100, and why (config/priority.toml).
    priority: int = 0
    reasons: list[str] = []
    # Phase 18: the message and the reasons as template keys + parameters, so
    # they can be rendered in the language each client asks for. `message` and
    # `reasons` above hold the English text (logs, tests, default).
    msg_key: str = ""
    msg_params: dict[str, Any] = {}
    reason_msgs: list[tuple[str, dict[str, Any]]] = []

    def localized(self, lang: Lang) -> "Alert":
        """This alert with its message and reasons in `lang`."""
        if lang == "en" or not self.msg_key:
            return self
        return self.model_copy(
            update={
                "message": render(Msg(self.msg_key, self.msg_params), lang),
                "reasons": [render(Msg(k, p), lang) for k, p in self.reason_msgs],
            }
        )


class PriorityConfig(BaseModel):
    base: dict[str, int]
    bonus: dict[str, int]


def load_priority_config(path: Path = BACKEND_DIR / "config" / "priority.toml") -> PriorityConfig:
    with path.open("rb") as f:
        return PriorityConfig(**tomllib.load(f))


def score(
    kind: "AlertKind", track: Track, lat: float, lon: float, zones: list[Zone], cfg: PriorityConfig
) -> tuple[int, list[Msg]]:
    """Priority and its reasons. Pure: the same inputs always give the same score."""
    base = cfg.base.get(kind.value, 0)
    reasons = [Msg("reason_base", {"kind": kind.value, "points": base})]
    total = base
    areas = [z for z in zones if z.kind != "port" and z.contains(lat, lon)]
    restricted = [z for z in areas if z.kind == "restricted"]
    watched = [z for z in areas if z.kind == "watch"]
    if restricted:
        bonus = cfg.bonus["restricted_area"]
        total += bonus
        reasons.append(Msg("reason_restricted", {"zone": restricted[0].name, "points": bonus}))
    elif watched:
        bonus = cfg.bonus["watch_area"]
        total += bonus
        reasons.append(Msg("reason_watch", {"zone": watched[0].name, "points": bonus}))
    if track.trawling:
        total += cfg.bonus["trawling"]
        reasons.append(Msg("reason_trawling", {"points": cfg.bonus["trawling"]}))
    return min(100, total), reasons


class AlertEngine:
    def __init__(
        self,
        zones: list[Zone],
        max_alerts: int = MAX_ALERTS,
        priority: PriorityConfig | None = None,
    ) -> None:
        self._priority = priority or load_priority_config()
        # Own copy: user areas are added and removed here (phase 16), and the
        # caller's list is shared with other components.
        self._zones = list(zones)
        self._inside: dict[int, set[str]] = {}  # mmsi -> names of zones it is in
        self._speeding: set[tuple[int, str]] = set()  # already alerted this visit
        self._alerts: deque[Alert] = deque(maxlen=max_alerts)  # oldest drop off
        self._next_id = 1

    def record(
        self,
        kind: AlertKind,
        track: Track,
        at: datetime,
        message: Msg,
        zone: str | None = None,
        other_mmsi: int | None = None,
        lat: float | None = None,
        lon: float | None = None,
    ) -> Alert:
        """Create and keep an alert. Public so the anomaly detector shares the
        same id sequence and recent-alerts list."""
        where_lat = lat if lat is not None else track.latitude
        where_lon = lon if lon is not None else track.longitude
        prio, reasons = score(kind, track, where_lat, where_lon, self._zones, self._priority)
        alert = Alert(
            priority=prio,
            reasons=[render(r) for r in reasons],
            reason_msgs=[(r.key, r.params) for r in reasons],
            msg_key=message.key,
            msg_params=message.params,
            id=self._next_id,
            kind=kind,
            mmsi=track.mmsi,
            ship_name=track.ship_name or str(track.mmsi),
            zone=zone,
            at=at,
            message=render(message),
            other_mmsi=other_mmsi,
            lat=lat,
            lon=lon,
        )
        self._next_id += 1
        self._alerts.append(alert)
        return alert

    @property
    def zones(self) -> list[Zone]:
        return list(self._zones)

    def add_zone(self, zone: Zone, tracks: list[Track]) -> None:
        """Add an area while running. Ships already inside are recorded as
        inside without an alert: only a real entry after creation alerts.
        (At startup, by contrast, a ship first seen inside counts as entering.)"""
        self._zones.append(zone)
        for t in tracks:
            if not t.stale and zone.contains(t.latitude, t.longitude):
                self._inside.setdefault(t.mmsi, set()).add(zone.name)

    def remove_zone(self, name: str) -> None:
        """Remove an area without exit alerts: the area went, not the ships."""
        self._zones = [z for z in self._zones if z.name != name]
        for inside in self._inside.values():
            inside.discard(name)
        self._speeding = {k for k in self._speeding if k[1] != name}

    def zones_containing(self, lat: float, lon: float) -> list[Zone]:
        """Areas that alert on entry and contain this point (ports excluded)."""
        return [
            z for z in self._zones if z.alert_on_entry and z.kind != "port" and z.contains(lat, lon)
        ]

    def _raise(self, kind: AlertKind, track: Track, zone: str, at: datetime, message: Msg) -> Alert:
        return self.record(kind, track, at, message, zone=zone)

    def on_track(self, track: Track) -> list[Alert]:
        """Evaluate a ship's new position. Returns the alerts it raised."""
        out: list[Alert] = []
        now_inside = {z.name for z in self._zones if z.contains(track.latitude, track.longitude)}
        before = self._inside.get(track.mmsi, set())
        name = track.ship_name or str(track.mmsi)

        for zone in self._zones:
            entered = zone.name in now_inside and zone.name not in before
            left = zone.name in before and zone.name not in now_inside
            if left:
                self._speeding.discard((track.mmsi, zone.name))  # next visit can alert again
            if zone.alert_on_entry and entered:
                # A ship first seen already inside also counts as "entered".
                out.append(
                    self._raise(
                        AlertKind.ENTER,
                        track,
                        zone.name,
                        track.last_seen,
                        Msg("enter", {"ship": name, "zone": zone.name}),
                    )
                )
            if zone.alert_on_entry and left:
                out.append(
                    self._raise(
                        AlertKind.EXIT,
                        track,
                        zone.name,
                        track.last_seen,
                        Msg("exit", {"ship": name, "zone": zone.name}),
                    )
                )
            if (
                zone.name in now_inside
                and zone.max_speed_kn is not None
                and track.sog > zone.max_speed_kn
                and track.sog < SOG_NOT_AVAILABLE
                and (track.mmsi, zone.name) not in self._speeding
            ):
                self._speeding.add((track.mmsi, zone.name))
                out.append(
                    self._raise(
                        AlertKind.SPEEDING,
                        track,
                        zone.name,
                        track.last_seen,
                        Msg(
                            "speeding",
                            {
                                "ship": name,
                                "sog": track.sog,
                                "zone": zone.name,
                                "limit": zone.max_speed_kn,
                            },
                        ),
                    )
                )

        self._inside[track.mmsi] = now_inside
        return out

    def on_stale(self, track: Track, now: datetime) -> list[Alert]:
        """A ship stopped transmitting. Alert for each zone it was last seen in."""
        name = track.ship_name or str(track.mmsi)
        # Switching AIS off in port is normal: no "dark" alert in or next to a
        # port (same margin as for anomalies), even inside another zone.
        if any(
            z.kind == "port" and z.near(track.latitude, track.longitude, PORT_MARGIN_NM)
            for z in self._zones
        ):
            return []
        ports = {z.name for z in self._zones if z.kind == "port"}
        return [
            self._raise(AlertKind.DARK, track, zone, now, Msg("dark", {"ship": name, "zone": zone}))
            for zone in sorted(self._inside.get(track.mmsi, set()) - ports)
        ]

    def on_removed(self, mmsi: int) -> None:
        """Forget a ship without raising exit alerts: it vanished, it didn't leave."""
        self._inside.pop(mmsi, None)
        self._speeding = {k for k in self._speeding if k[0] != mmsi}

    def recent(self) -> list[Alert]:
        """Newest first."""
        return list(reversed(self._alerts))
