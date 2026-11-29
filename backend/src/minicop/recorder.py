"""Recorder: writes every accepted position to the database, in batches.

The state task calls `enqueue()`, which never waits, so a slow or absent
database can never slow down the live map. A separate task drains the buffer
and writes with PostgreSQL COPY.

When the database is down, rows keep accumulating up to `max_buffered`; past
that the *oldest* rows are dropped and counted. The live picture always has
priority over the archive.
"""

import asyncio
import contextlib
import logging
import time
from collections import deque
from datetime import datetime
from typing import NamedTuple

import asyncpg

from minicop.db import migrate, set_retention
from minicop.events import Track
from minicop.ingest import Backoff

log = logging.getLogger(__name__)

BATCH_ROWS = 1000  # write as soon as this many rows are waiting...
BATCH_SECONDS = 1.0  # ...or at least this often
MAX_BUFFERED = 200_000  # ~1-2 h of a whole-coast feed while the DB is down

PositionRow = tuple[datetime, int, float, float, float, float, int, int, str]
POSITION_COLUMNS = [
    "time",
    "mmsi",
    "lat",
    "lon",
    "sog",
    "cog",
    "true_heading",
    "nav_status",
    "ais_class",
]


class ShipRow(NamedTuple):
    """Per-ship data written to the ships table (phase 17a adds type and draught)."""

    name: str
    seen: datetime  # latest report in the buffer
    ship_type: int | None = None
    draught_m: float | None = None
    first_seen: datetime | None = None  # earliest report in the buffer (None = seen)
    length_m: float | None = None


def _merge(old: ShipRow | None, new: ShipRow) -> ShipRow:
    """Combine two entries for one ship: the newest known name/type/draught
    (empty or None means "not known", never "erase"), latest seen, earliest first_seen."""
    if old is None:
        return new
    return ShipRow(
        name=new.name or old.name,
        seen=max(old.seen, new.seen),
        ship_type=new.ship_type if new.ship_type is not None else old.ship_type,
        draught_m=new.draught_m if new.draught_m is not None else old.draught_m,
        first_seen=min(old.first_seen or old.seen, new.first_seen or new.seen),
        length_m=new.length_m if new.length_m is not None else old.length_m,
    )


class RecordBuffer:
    """Bounded FIFO of rows waiting to be written. Pure, no I/O."""

    def __init__(self, max_rows: int = MAX_BUFFERED) -> None:
        self._rows: deque[PositionRow] = deque(maxlen=max_rows)
        self._names: dict[int, ShipRow] = {}  # latest known data per ship
        self.dropped = 0

    def add(self, track: Track) -> None:
        if len(self._rows) == self._rows.maxlen:
            self.dropped += 1  # deque drops the oldest on append when full
        self._rows.append(
            (
                track.last_seen,
                track.mmsi,
                track.latitude,
                track.longitude,
                track.sog,
                track.cog,
                track.true_heading,
                track.navigational_status,
                track.ais_class,
            )
        )
        # Keep the last *known* name and static data: many reports carry none,
        # and an empty one must not replace a real one (the SQL upsert only
        # protects values already in the table, not a ship first written in
        # this batch). The earliest report gives first_seen (it used to be the
        # latest one, wrong after a database outage: found in review).
        self._names[track.mmsi] = _merge(
            self._names.get(track.mmsi),
            ShipRow(
                track.ship_name,
                track.last_seen,
                track.ship_type,
                track.draught_m,
                length_m=track.length_m,
            ),
        )

    def take(self, n: int) -> tuple[list[PositionRow], dict[int, ShipRow]]:
        """Remove up to n oldest rows, plus the ship names seen so far."""
        rows = [self._rows.popleft() for _ in range(min(n, len(self._rows)))]
        names, self._names = self._names, {}
        return rows, names

    def put_back(self, rows: list[PositionRow], names: dict[int, ShipRow]) -> None:
        """A write failed: return the rows to the front, keeping order. If new
        rows arrived meanwhile and there is no room, the oldest are dropped."""
        for row in reversed(rows):
            if len(self._rows) == self._rows.maxlen:
                self.dropped += 1
                continue  # the buffer is full of newer rows: drop this old one
            self._rows.appendleft(row)
        # Merge field by field: setdefault kept a newer, emptier entry and lost
        # the name/type of a ship first seen in the failed batch (review).
        for mmsi, value in names.items():
            current = self._names.get(mmsi)
            self._names[mmsi] = _merge(value, current) if current else value

    def __len__(self) -> int:
        return len(self._rows)


class Recorder:
    def __init__(self, dsn: str, retention_days: int, max_buffered: int = MAX_BUFFERED) -> None:
        self._dsn = dsn
        self._retention_days = retention_days
        self.buffer = RecordBuffer(max_buffered)
        self._wake = asyncio.Event()
        self.connected = False
        self.written = 0
        self.rejected = 0  # rows in batches the database refused as bad data

    def enqueue(self, track: Track) -> None:
        """Called by the state task. Never waits."""
        self.buffer.add(track)
        if len(self.buffer) >= BATCH_ROWS:
            self._wake.set()

    async def run(self) -> None:
        """Connect, migrate, then write batches forever (until cancelled)."""
        backoff = Backoff()
        while True:
            try:
                conn = await asyncpg.connect(self._dsn, timeout=10)
                try:
                    await migrate(conn)
                    await set_retention(conn, self._retention_days)
                    self.connected = True
                    backoff.reset()
                    log.info("Recorder connected to the database")
                    try:
                        await self._write_loop(conn)
                    except asyncio.CancelledError:
                        await self._final_flush(conn)  # shutdown: one bounded last write
                        raise
                finally:
                    self.connected = False
                    # Never let a failing close replace the original exception:
                    # a swallowed cancellation kept the recorder looping and
                    # hung shutdown (found in review).
                    with contextlib.suppress(Exception):
                        await conn.close(timeout=5)
            except asyncio.CancelledError:
                if len(self.buffer):
                    log.warning("Recorder stopped with %d rows not written", len(self.buffer))
                raise
            except Exception as exc:  # connection refused, DB restart, ...
                log.warning("Recorder database error: %r", exc)
            delay = backoff.next()
            log.info("Recorder reconnecting in %.1f s (%d rows buffered)", delay, len(self.buffer))
            await asyncio.sleep(delay)

    async def _final_flush(self, conn: asyncpg.Connection, timeout_s: float = 5.0) -> None:
        """On shutdown, try to write what is buffered (bounded), and say what
        could not be written instead of losing it silently."""
        in_flight = 0
        try:
            async with asyncio.timeout(timeout_s):
                while len(self.buffer):
                    rows, names = self.buffer.take(BATCH_ROWS)
                    in_flight = len(rows)
                    await self._write(conn, rows, names)
                    self.written += in_flight
                    in_flight = 0
        except Exception as exc:
            log.warning(
                "Recorder final flush incomplete (%r): %d rows not written",
                exc,
                len(self.buffer) + in_flight,
            )

    async def _write_loop(self, conn: asyncpg.Connection) -> None:
        while True:
            # Wait for a full batch or BATCH_SECONDS, whichever comes first.
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), BATCH_SECONDS)
            self._wake.clear()
            while len(self.buffer):
                rows, names = self.buffer.take(BATCH_ROWS)
                started = time.monotonic()
                try:
                    await self._write(conn, rows, names)
                except (asyncpg.DataError, asyncpg.IntegrityConstraintViolationError) as exc:
                    # Bad data, not a bad connection: retrying the same batch
                    # failed forever and stopped all recording (found in review).
                    # The transaction rolled back; drop this batch, keep going.
                    self.rejected += len(rows)
                    log.error(
                        "Recorder dropped a batch of %d rows the database refused: %r "
                        "| first row: %.200r",
                        len(rows),
                        exc,
                        rows[0] if rows else None,
                    )
                    continue
                except BaseException:
                    self.buffer.put_back(rows, names)  # connection lost: nothing is lost
                    raise
                self.written += len(rows)
                log.debug("Wrote %d rows in %.3f s", len(rows), time.monotonic() - started)

    @staticmethod
    async def _write(
        conn: asyncpg.Connection,
        rows: list[PositionRow],
        names: dict[int, ShipRow],
    ) -> None:
        async with conn.transaction():
            await conn.copy_records_to_table("positions", records=rows, columns=POSITION_COLUMNS)
            if names:
                # Keep a known name if a report came without one; widen the
                # first/last seen window.
                await conn.executemany(
                    """
                    INSERT INTO ships
                        (mmsi, name, first_seen, last_seen, ship_type, draught_m, length_m)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    ON CONFLICT (mmsi) DO UPDATE SET
                        name = COALESCE(NULLIF(EXCLUDED.name, ''), ships.name),
                        first_seen = LEAST(ships.first_seen, EXCLUDED.first_seen),
                        last_seen = GREATEST(ships.last_seen, EXCLUDED.last_seen),
                        ship_type = COALESCE(EXCLUDED.ship_type, ships.ship_type),
                        draught_m = COALESCE(EXCLUDED.draught_m, ships.draught_m),
                        length_m = COALESCE(EXCLUDED.length_m, ships.length_m)
                    """,
                    [
                        (
                            mmsi,
                            r.name,
                            r.first_seen or r.seen,
                            r.seen,
                            r.ship_type,
                            r.draught_m,
                            r.length_m,
                        )
                        for mmsi, r in names.items()
                    ],
                )
