"""Integration tests against a real TimescaleDB + PostGIS.

Skipped unless TEST_DATABASE_URL is set (CI runs them with a service
container; locally: docker compose up db, then
TEST_DATABASE_URL=postgresql://postgres:<password>@localhost:5432/minicop_test).
The test database is wiped at the start of each test.
"""

import asyncio
import os
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest

from minicop.db import migrate, set_retention
from minicop.events import Track
from minicop.recorder import Recorder

DSN = os.getenv("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL not set")
T0 = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)


async def connect_when_ready() -> asyncpg.Connection:
    """The timescaledb-ha image starts a temporary server during first-time
    init, then restarts it. pg_isready (socket or TCP) reports "ready" during
    that temporary phase, so a health-checked container can still reset the
    first connections. Retry for up to 30 s. (The service's Recorder already
    reconnects with backoff; only these tests connected exactly once.)"""
    for _ in range(60):
        try:
            conn = await asyncpg.connect(DSN, timeout=5)
            await conn.fetchval("SELECT 1")
            return conn
        except (OSError, asyncpg.PostgresError):
            await asyncio.sleep(0.5)
    return await asyncpg.connect(DSN, timeout=5)  # last try: let it raise


async def fresh_connection() -> asyncpg.Connection:
    conn = await connect_when_ready()
    await conn.execute(
        "DROP TABLE IF EXISTS positions CASCADE; DROP TABLE IF EXISTS ships CASCADE;"
        "DROP TABLE IF EXISTS user_zones; DROP TABLE IF EXISTS schema_migrations;"
    )
    return conn


def run(coro):  # tiny helper: async tests without a pytest plugin
    return asyncio.run(coro)


def test_migrations_apply_once():
    async def body():
        conn = await fresh_connection()
        try:
            assert await migrate(conn) == [
                "001_positions.sql",
                "002_ais_class.sql",
                "003_user_zones.sql",
                "004_ship_static.sql",
                "005_ship_length.sql",
            ]
            assert await migrate(conn) == []  # idempotent
            hypertables = await conn.fetchval(
                "SELECT count(*) FROM timescaledb_information.hypertables"
                " WHERE hypertable_name = 'positions'"
            )
            assert hypertables == 1
        finally:
            await conn.close()

    run(body())


def test_policies_are_in_place():
    async def body():
        conn = await fresh_connection()
        try:
            await migrate(conn)
            await set_retention(conn, 30)
            await set_retention(conn, 7)  # changing it replaces the policy
            jobs = await conn.fetch(
                "SELECT proc_name, config FROM timescaledb_information.jobs"
                " WHERE hypertable_name = 'positions'"
            )
            names = sorted(j["proc_name"] for j in jobs)
            assert names == ["policy_compression", "policy_retention"]
            retention = next(j for j in jobs if j["proc_name"] == "policy_retention")
            assert "7 days" in retention["config"]
        finally:
            await conn.close()

    run(body())


def test_recorder_writes_positions_and_ships():
    async def body():
        conn = await fresh_connection()
        recorder = Recorder(DSN, retention_days=30)
        for s in range(3):
            recorder.enqueue(
                Track(
                    mmsi=263000001,
                    ship_name="" if s == 2 else "TEST SHIP",
                    latitude=37.0 + s * 0.001,
                    longitude=-8.0,
                    sog=6,
                    cog=0,
                    true_heading=511,
                    navigational_status=0,
                    last_seen=T0 + timedelta(seconds=10 * s),
                    ais_class="B" if s == 2 else "A",
                    # Phase 17a: static data; the last report has none and must not erase it.
                    ship_type=None if s == 2 else 70,
                    draught_m=None if s == 2 else 10.6,
                )
            )
        task = asyncio.create_task(recorder.run())
        try:
            for _ in range(100):  # wait up to ~10 s for the batch
                if recorder.written == 3:
                    break
                await asyncio.sleep(0.1)
            assert recorder.written == 3
            rows = await conn.fetch(
                "SELECT lat, ST_Y(geom::geometry) AS geom_lat, ais_class"
                " FROM positions ORDER BY time"
            )
            assert [r["ais_class"] for r in rows] == ["A", "A", "B"]
            assert [round(r["lat"], 3) for r in rows] == [37.0, 37.001, 37.002]
            assert all(abs(r["lat"] - r["geom_lat"]) < 1e-9 for r in rows)  # geom derived
            ship = await conn.fetchrow("SELECT * FROM ships WHERE mmsi = 263000001")
            assert ship["name"] == "TEST SHIP"  # empty name didn't overwrite it
            assert ship["last_seen"] == T0 + timedelta(seconds=20)
            assert ship["ship_type"] == 70 and abs(ship["draught_m"] - 10.6) < 1e-3
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await conn.close()

    run(body())


def test_route_and_ships_queries():
    """Read side (phase 14): positions written as the recorder would."""
    from minicop.history_db import HistoryDB

    async def body():
        conn = await fresh_connection()
        await migrate(conn)
        now = datetime.now(UTC)
        rows = [
            (now - timedelta(minutes=m), 263000001, 37.0 + m * 0.001, -8.5, 6.0, 0.0, 511, 0, "A")
            for m in (50, 40, 30)
        ] + [(now - timedelta(minutes=10), 263000002, 38.0, -9.0, 3.0, 90.0, 511, 15, "B")]
        await conn.copy_records_to_table(
            "positions",
            records=rows,
            columns=[
                "time",
                "mmsi",
                "lat",
                "lon",
                "sog",
                "cog",
                "true_heading",
                "nav_status",
                "ais_class",
            ],
        )
        await conn.execute(
            "INSERT INTO ships VALUES (263000001, 'OLD SHIP', $1, $1)", now - timedelta(hours=1)
        )
        db = HistoryDB(DSN)
        try:
            route = await db.route(263000001, now - timedelta(hours=1))
            # oldest first: 50, 40, 30 minutes ago -> lat 37.05, 37.04, 37.03
            assert [round(p.lat, 3) for p in route] == [37.05, 37.04, 37.03]
            assert all(a.time < b.time for a, b in zip(route, route[1:], strict=False))
            assert await db.route(263000001, now - timedelta(minutes=35)) != route  # window
            ships = await db.ships(now - timedelta(hours=1))
            assert [s.mmsi for s in ships] == [263000002, 263000001]  # last seen first
            assert ships[1].name == "OLD SHIP" and ships[1].points == 3
            assert ships[0].ais_class == "B" and ships[0].name == ""
        finally:
            await db.close()
            await conn.close()

    run(body())


def test_drawn_areas_round_trip():
    """Phase 16: an area drawn by an operator survives a restart."""
    from minicop.user_zones import (
        UserZoneIn,
        delete_user_zone,
        load_user_zones,
        save_user_zone,
    )

    async def body():
        conn = await fresh_connection()
        await migrate(conn)
        await conn.close()
        pool = await asyncpg.create_pool(DSN, min_size=1, max_size=2)
        try:
            zone = UserZoneIn(
                name="Night watch",
                kind="watch",
                polygon=[(36.9, -8.5), (36.9, -8.4), (36.8, -8.45)],
            ).to_zone()
            await save_user_zone(pool, zone)
            loaded = await load_user_zones(pool)
            assert loaded == [zone]
            assert loaded[0].source == "user" and loaded[0].alert_on_entry
            with pytest.raises(asyncpg.UniqueViolationError):
                await save_user_zone(pool, zone)
            await delete_user_zone(pool, "Night watch")
            assert await load_user_zones(pool) == []
        finally:
            await pool.close()

    run(body())


def _track(mmsi: int, s: int, name: str = "OK") -> Track:
    return Track(
        mmsi=mmsi,
        ship_name=name,
        latitude=37.0,
        longitude=-8.0 + s * 0.001,
        sog=6,
        cog=90,
        true_heading=511,
        navigational_status=0,
        last_seen=T0 + timedelta(seconds=10 * s),
    )


def test_a_batch_the_database_refuses_is_dropped_and_recording_goes_on():
    """Review fix: a bad row (NUL in a name) used to be retried forever."""

    async def body():
        conn = await fresh_connection()
        recorder = Recorder(DSN, retention_days=30)
        recorder.enqueue(_track(263000010, 0, name="BAD\x00NAME"))
        task = asyncio.create_task(recorder.run())
        try:
            for _ in range(100):
                if recorder.rejected:
                    break
                await asyncio.sleep(0.1)
            assert recorder.rejected == 1
            recorder.enqueue(_track(263000011, 1))
            for _ in range(100):
                if recorder.written:
                    break
                await asyncio.sleep(0.1)
            assert recorder.written == 1
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await conn.close()

    run(body())


def test_shutdown_writes_what_is_buffered():
    """Review fix: cancelling the recorder used to drop the buffered rows."""

    async def body():
        conn = await fresh_connection()
        recorder = Recorder(DSN, retention_days=30)
        task = asyncio.create_task(recorder.run())
        try:
            for _ in range(100):
                if recorder.connected:
                    break
                await asyncio.sleep(0.1)
            for s in range(5):
                recorder.buffer.add(_track(263000020, s))  # no wake-up: still buffered
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            assert await conn.fetchval("SELECT count(*) FROM positions") == 5
        finally:
            await conn.close()

    run(body())


def test_retention_is_validated_and_replaced_atomically():
    async def body():
        conn = await fresh_connection()
        try:
            await migrate(conn)
            with pytest.raises(ValueError):
                await set_retention(conn, 0)
            await set_retention(conn, 7)
            n = await conn.fetchval(
                "SELECT count(*) FROM timescaledb_information.jobs"
                " WHERE proc_name = 'policy_retention'"
            )
            assert n == 1
        finally:
            await conn.close()

    run(body())


def test_fishing_evaluation_runs_on_recorded_data(tmp_path, monkeypatch, capsys):
    """Phase 17b: a trawler in a busy GFW cell is trawling-like, a transit isn't,
    and a ferry declaring 24.8 m is listed as implausible static data."""
    import json
    import math

    from minicop import evaluate_fishing
    from minicop.recorder import POSITION_COLUMNS

    gfw = tmp_path / "config" / "gfw"
    gfw.mkdir(parents=True)
    (gfw / "algarve-2024.json").write_text(
        json.dumps(
            {
                "citation": "GFW test",
                "cell_deg": 0.1,
                "cells": {"36.8,-8.1": {"all": 9, "trawlers": 9}},
            }
        )
    )
    monkeypatch.setattr(evaluate_fishing, "BACKEND_DIR", tmp_path)
    monkeypatch.setenv("DATABASE_URL", DSN)

    async def seed():
        conn = await fresh_connection()
        await migrate(conn)
        now = datetime.now(UTC)
        rows = []
        for k in range(240):  # 2 h towing 3.5 kn back and forth inside cell 36.8,-8.1
            leg = (k // 40) % 2
            x = (k % 40) * 3.5 * 30 / 3600 * (1 if leg == 0 else -1) + (
                0 if leg == 0 else 40 * 3.5 * 30 / 3600
            )
            lon = -8.07 + x / (60 * math.cos(math.radians(36.85)))
            rows.append(
                (now - timedelta(seconds=30 * (240 - k)), 1, 36.85, lon, 3.5, 90, 511, 0, "A")
            )
            rows.append(
                (
                    now - timedelta(seconds=30 * (240 - k)),
                    2,
                    36.70,
                    -9.1 + k * 0.0021,
                    12,
                    90,
                    511,
                    0,
                    "A",
                )
            )
        await conn.copy_records_to_table("positions", records=rows, columns=POSITION_COLUMNS)
        await conn.execute("INSERT INTO ships VALUES (3, 'CARNIDE', $1, $1, 60, 24.8, 20)", now)
        await conn.close()

    run(seed())
    run(evaluate_fishing.main(3, "algarve", 2024))
    out = capsys.readouterr().out
    assert "Trawling-like positions: 180 (1 ships)" in out
    assert (
        "in the top 25% GFW trawling cells: trawling-like 100% vs all 50%" in out
    )  # 240 of 480: only the trawler is in the cell
    assert "CARNIDE" in out and "GFW test" in out
