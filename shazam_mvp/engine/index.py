"""F03: the hash index and the track catalog, in SQLite.

`HashIndex` maps hash -> (item_id, anchor offset). It knows nothing about what
an item is, so the same structure serves the catalog of released tracks here
and the index of vaulted fingerprints in ID Vault (F10).
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import date

import numpy as np

from .fingerprint import Fingerprint, fingerprint
from .voting import MIN_ALIGNED, MIN_LEAD, pick, score_candidates

_NAME_RE = re.compile(r"^[a-z_][a-z0-9_]*$")


def connect(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


class HashIndex:
    def __init__(self, conn: sqlite3.Connection, name: str):
        if not _NAME_RE.match(name):
            raise ValueError(f"invalid index name: {name!r}")
        self.conn = conn
        self.table = f"{name}_hashes"
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS {self.table} ("
            " hash INTEGER NOT NULL, item_id INTEGER NOT NULL, offset INTEGER NOT NULL)"
        )
        conn.execute(f"CREATE INDEX IF NOT EXISTS {self.table}_hash ON {self.table}(hash)")
        conn.execute(f"CREATE INDEX IF NOT EXISTS {self.table}_item ON {self.table}(item_id)")

    def add(self, item_id: int, fp: Fingerprint) -> None:
        rows = zip(fp.hashes.tolist(), [item_id] * len(fp), fp.offsets.tolist())
        self.conn.executemany(f"INSERT INTO {self.table} VALUES (?, ?, ?)", rows)
        self.conn.commit()

    def remove(self, item_id: int) -> None:
        self.conn.execute(f"DELETE FROM {self.table} WHERE item_id = ?", (item_id,))
        self.conn.commit()

    def count(self, item_id: int | None = None) -> int:
        if item_id is None:
            return self.conn.execute(f"SELECT COUNT(*) FROM {self.table}").fetchone()[0]
        return self.conn.execute(
            f"SELECT COUNT(*) FROM {self.table} WHERE item_id = ?", (item_id,)
        ).fetchone()[0]

    def lookup(self, fp: Fingerprint) -> tuple[np.ndarray, np.ndarray]:
        """Every index entry sharing a hash with `fp`.

        Returns parallel arrays (item_ids, deltas), where delta is the item's
        anchor offset minus the query's. Hashes from the right item pile up on
        one delta: the position of the query inside that item.
        """
        if len(fp) == 0:
            return np.empty(0, np.int64), np.empty(0, np.int64)
        cur = self.conn.cursor()
        cur.execute("CREATE TEMP TABLE IF NOT EXISTS _query (hash INTEGER, offset INTEGER)")
        cur.execute("DELETE FROM _query")
        cur.executemany(
            "INSERT INTO _query VALUES (?, ?)", zip(fp.hashes.tolist(), fp.offsets.tolist())
        )
        rows = cur.execute(
            f"SELECT h.item_id, h.offset - q.offset FROM _query q"
            f" JOIN {self.table} h ON h.hash = q.hash"
        ).fetchall()
        cur.execute("DELETE FROM _query")
        if not rows:
            return np.empty(0, np.int64), np.empty(0, np.int64)
        arr = np.asarray(rows, dtype=np.int64)
        return arr[:, 0], arr[:, 1]


@dataclass(frozen=True)
class Track:
    id: int
    title: str
    artist: str
    release_date: date | None = None


class DuplicateTrackError(ValueError):
    """The audio being added already matches a track in the catalog."""

    def __init__(self, existing: "Track"):
        self.existing = existing
        super().__init__(
            f"already in the library as #{existing.id}: {existing.artist} - {existing.title}"
        )


class Catalog:
    """Released tracks plus their hash index.

    `add` refuses audio that already matches a track (DuplicateTrackError).
    """

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        conn.execute(
            "CREATE TABLE IF NOT EXISTS tracks ("
            " id INTEGER PRIMARY KEY, title TEXT NOT NULL, artist TEXT NOT NULL,"
            " release_date TEXT)"
        )
        conn.commit()
        self.index = HashIndex(conn, "catalog")

    def add(
        self,
        title: str,
        artist: str,
        samples: np.ndarray | None = None,
        *,
        fp: Fingerprint | None = None,
        release_date: date | None = None,
    ) -> Track:
        if fp is None:
            if samples is None:
                raise ValueError("pass samples or a fingerprint")
            fp = fingerprint(samples)
        # Two copies of the same audio tie on score, and a tie fails the
        # matcher's lead test, so a duplicate would make both unrecognisable.
        existing = self.find(fp)
        if existing is not None:
            raise DuplicateTrackError(existing)
        cur = self.conn.execute(
            "INSERT INTO tracks (title, artist, release_date) VALUES (?, ?, ?)",
            (title, artist, release_date.isoformat() if release_date else None),
        )
        track = Track(cur.lastrowid, title, artist, release_date)
        self.index.add(track.id, fp)
        return track

    def find(self, fp: Fingerprint) -> Track | None:
        """The catalog track this fingerprint matches, if any."""
        best = pick(score_candidates(*self.index.lookup(fp)), MIN_ALIGNED, MIN_LEAD)
        return self.get(best.item_id) if best else None

    def get(self, track_id: int) -> Track | None:
        row = self.conn.execute(
            "SELECT id, title, artist, release_date FROM tracks WHERE id = ?", (track_id,)
        ).fetchone()
        if row is None:
            return None
        rd = date.fromisoformat(row[3]) if row[3] else None
        return Track(row[0], row[1], row[2], rd)

    def __len__(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM tracks").fetchone()[0]
