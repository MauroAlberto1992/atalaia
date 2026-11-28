"""Regression tests for the review of persistence (recorder buffer, routes,
history API errors, GPS jump filter). Each failed before the fix. The parts
that need the real database are in test_db_integration.py."""

from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
from fastapi.testclient import TestClient

from minicop.api import create_app
from minicop.events import Track
from minicop.history import AddResult, ShipHistory
from minicop.recorder import RecordBuffer
from minicop.routes import RoutePoint, route_stats, split_segments, thin, thin_segments

T0 = datetime(2026, 11, 28, 16, 0, tzinfo=UTC)


def track(name: str, t: datetime, ship_type: int | None = None) -> Track:
    return Track(
        mmsi=1,
        ship_name=name,
        latitude=37.0,
        longitude=-8.0,
        sog=8,
        cog=90,
        true_heading=511,
        navigational_status=0,
        last_seen=t,
        ship_type=ship_type,
    )


def test_put_back_keeps_the_name_and_type_of_the_failed_batch():
    buf = RecordBuffer()
    buf.add(track("NAVIO X", T0, ship_type=70))
    rows, names = buf.take(10)  # the write of this batch fails...
    buf.add(track("", T0 + timedelta(seconds=10)))  # ...while a nameless report arrives
    buf.put_back(rows, names)
    _, merged = buf.take(10)
    assert merged[1].name == "NAVIO X" and merged[1].ship_type == 70
    assert merged[1].seen == T0 + timedelta(seconds=10)


def test_first_seen_is_the_earliest_report_in_the_buffer():
    buf = RecordBuffer()
    for minutes in (0, 30, 60):  # e.g. while the database was down
        buf.add(track("X", T0 + timedelta(minutes=minutes)))
    _, names = buf.take(10)
    assert names[1].first_seen == T0 and names[1].seen == T0 + timedelta(minutes=60)


def points(minutes: list[float]) -> list[RoutePoint]:
    # ~1 nm per 5 min, east: 12 kn.
    return [
        RoutePoint(
            time=T0 + timedelta(minutes=m), lat=37.0, lon=-8.0 + 0.0042 * m / 5, sog=12, cog=90
        )
        for m in minutes
    ]


def test_thinning_never_creates_gaps_and_stats_use_all_points():
    # 1 h with a report every second, then 5 h with one every 5 min: continuous.
    dense = [i / 60 for i in range(3600)]
    sparse = [60 + 5 * i for i in range(1, 61)]
    full = split_segments(points(dense + sparse))
    assert len(full) == 1  # no gap in the real data
    segments, thinned = thin_segments(full, cap=500)
    assert thinned and len(segments) == 1
    # The old order (thin, then split) invented gaps out of the thinned points.
    old = split_segments(thin(points(dense + sparse), 500)[0])
    assert len(old) > 1
    assert route_stats(full).longest_gap_s == 0


def test_history_endpoints_answer_503_and_422_not_500():
    app = create_app(ingest=False, zones=[], bathymetry=None)
    with TestClient(app) as client:

        class DeadPool:
            async def route(self, *a):
                raise asyncpg.exceptions.ConnectionDoesNotExistError("gone")

            async def ships(self, *a):
                raise asyncpg.exceptions.ConnectionDoesNotExistError("gone")

            async def close(self):
                pass

        app.state.runtime.history_db = DeadPool()
        assert client.get("/tracks/263000001/route").status_code == 503
        assert client.get("/ships").status_code == 503
        assert client.get("/tracks/99999999999/route").status_code == 422


def test_three_random_glitches_do_not_move_the_ship():
    h = ShipHistory()
    h.add(37.0, -8.0, T0)
    # Three wild positions in different directions, 10 s apart: not one ship.
    for k, (lat, lon) in enumerate([(37.8, -8.0), (37.0, -7.0), (36.2, -8.0)], start=1):
        assert h.add(lat, lon, T0 + timedelta(seconds=10 * k)) is AddResult.JUMP
    # Three that agree with each other (the old fix was wrong): believed.
    for k in range(3):
        result = h.add(37.5, -8.0 + 0.001 * k, T0 + timedelta(minutes=10, seconds=10 * k))
    assert result is AddResult.ADDED


def test_retention_below_one_day_is_refused(monkeypatch):
    from minicop.api import _recorder_from_env

    monkeypatch.setenv("DATABASE_URL", "postgresql://x@localhost/x")
    monkeypatch.setenv("MINICOP_RETENTION_DAYS", "0")
    with pytest.raises(ValueError):
        _recorder_from_env()
