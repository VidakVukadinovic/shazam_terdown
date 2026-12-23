"""F10: ID Vault storage in SQLite.

Three tables, plus a HashIndex named "vault":

- users: per-user vault settings
- vault_items: one row per saved tag (when, where, status), metadata only
- notifications: written when a saved ID comes out

Saved fingerprints go in the "vault" HashIndex, keyed by vault item id. No
table has a BLOB column, and nothing here accepts audio samples. A saved item
is a set of hashes that can't be turned back into sound.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from ..engine.fingerprint import Fingerprint
from ..engine.index import HashIndex

STREAMING_SERVICES = ("apple_music", "spotify", "none")
SOURCES = ("mic", "app_audio")
STATUSES = ("looking", "found", "expired")

# A "night" runs 06:00 to 06:00 local time, so a 02:00 tag belongs to the
# evening before.
NIGHT_START = timedelta(hours=6)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    streaming_service TEXT NOT NULL DEFAULT 'apple_music'
        CHECK (streaming_service IN ('apple_music', 'spotify', 'none')),
    always_save INTEGER NOT NULL DEFAULT 0,
    saves_count INTEGER NOT NULL DEFAULT 0,
    location_opt_in INTEGER NOT NULL DEFAULT 0,
    vault_enabled INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS vault_items (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tagged_at TEXT NOT NULL,
    utc_offset_min INTEGER NOT NULL DEFAULT 0,
    set_date TEXT NOT NULL,
    set_date_source TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    lat REAL,
    lon REAL,
    place_name TEXT,
    source TEXT NOT NULL CHECK (source IN ('mic', 'app_audio')),
    source_app TEXT,
    status TEXT NOT NULL DEFAULT 'looking'
        CHECK (status IN ('looking', 'found', 'expired')),
    found_track_id INTEGER,
    found_at TEXT,
    note TEXT
);
CREATE INDEX IF NOT EXISTS vault_items_user ON vault_items(user_id);
CREATE INDEX IF NOT EXISTS vault_items_expiry ON vault_items(status, expires_at);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    item_id INTEGER NOT NULL REFERENCES vault_items(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    text TEXT NOT NULL,
    links TEXT NOT NULL
);
"""
# tagged_at, found_at and created_at are UTC ISO 8601. utc_offset_min keeps the
# local offset at tag time, which is needed to group tags by local night.
# links is a JSON list of {"label", "url"}.

_ITEM_COLUMNS = (
    "id, user_id, tagged_at, utc_offset_min, set_date, set_date_source, expires_at,"
    " lat, lon, place_name, source, source_app, status, found_track_id, found_at, note"
)
_USER_FIELDS = ("streaming_service", "always_save", "location_opt_in", "vault_enabled")


def to_utc_iso(dt: datetime) -> str:
    """Timezone-aware datetime to UTC ISO 8601. Naive datetimes are taken as UTC."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def _offset_min(dt: datetime) -> int:
    off = dt.utcoffset()
    return int(off.total_seconds() // 60) if off is not None else 0


def _from_utc_iso(value: str, offset_min: int = 0) -> datetime:
    return datetime.fromisoformat(value).astimezone(timezone(timedelta(minutes=offset_min)))


@dataclass(frozen=True)
class VaultUser:
    id: int
    streaming_service: str
    always_save: bool
    saves_count: int
    location_opt_in: bool
    vault_enabled: bool


@dataclass(frozen=True)
class VaultItem:
    id: int
    user_id: int
    tagged_at: datetime  # local time at the tag, timezone-aware
    set_date: date
    set_date_source: str
    expires_at: date
    lat: float | None
    lon: float | None
    place_name: str | None
    source: str
    source_app: str | None
    status: str
    found_track_id: int | None
    found_at: datetime | None
    note: str | None

    @property
    def night(self) -> date:
        """The night this tag belongs to (06:00 to 06:00 local)."""
        return (self.tagged_at - NIGHT_START).date()


@dataclass(frozen=True)
class Notification:
    id: int
    user_id: int
    item_id: int
    created_at: datetime
    text: str
    links: tuple[dict, ...]


class VaultStore:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        conn.executescript(_SCHEMA)
        self.index = HashIndex(conn, "vault")

    # Users

    def add_user(
        self,
        streaming_service: str = "apple_music",
        *,
        location_opt_in: bool = False,
        always_save: bool = False,
    ) -> VaultUser:
        if streaming_service not in STREAMING_SERVICES:
            raise ValueError(f"unknown streaming service: {streaming_service!r}")
        cur = self.conn.execute(
            "INSERT INTO users (streaming_service, location_opt_in, always_save) VALUES (?, ?, ?)",
            (streaming_service, int(location_opt_in), int(always_save)),
        )
        self.conn.commit()
        return self.get_user(cur.lastrowid)

    def get_user(self, user_id: int) -> VaultUser:
        row = self.conn.execute(
            "SELECT id, streaming_service, always_save, saves_count, location_opt_in, vault_enabled"
            " FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"no user {user_id}")
        return VaultUser(row[0], row[1], bool(row[2]), row[3], bool(row[4]), bool(row[5]))

    def update_user(self, user_id: int, **fields) -> None:
        unknown = set(fields) - set(_USER_FIELDS)
        if unknown:
            raise ValueError(f"cannot update: {sorted(unknown)}")
        for name, value in fields.items():
            self.conn.execute(f"UPDATE users SET {name} = ? WHERE id = ?", (value, user_id))
        self.conn.commit()

    # Items

    def add_item(
        self,
        user_id: int,
        fp: Fingerprint,
        *,
        tagged_at: datetime,
        set_date: date,
        set_date_source: str,
        expires_at: date,
        source: str,
        source_app: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
        place_name: str | None = None,
    ) -> int:
        """Insert an item, store its hashes and count the save. Returns the item id."""
        cur = self.conn.execute(
            "INSERT INTO vault_items (user_id, tagged_at, utc_offset_min, set_date, set_date_source,"
            " expires_at, lat, lon, place_name, source, source_app) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                user_id,
                to_utc_iso(tagged_at),
                _offset_min(tagged_at),
                set_date.isoformat(),
                set_date_source,
                expires_at.isoformat(),
                lat,
                lon,
                place_name,
                source,
                source_app,
            ),
        )
        self.conn.execute("UPDATE users SET saves_count = saves_count + 1 WHERE id = ?", (user_id,))
        item_id = cur.lastrowid
        self.index.add(item_id, fp)  # commits the whole save
        return item_id

    def get_item(self, item_id: int) -> VaultItem | None:
        row = self.conn.execute(
            f"SELECT {_ITEM_COLUMNS} FROM vault_items WHERE id = ?", (item_id,)
        ).fetchone()
        return _item(row) if row else None

    def get_items(self, item_ids: Iterable[int]) -> list[VaultItem]:
        ids = list(item_ids)
        if not ids:
            return []
        marks = ",".join("?" * len(ids))
        rows = self.conn.execute(
            f"SELECT {_ITEM_COLUMNS} FROM vault_items WHERE id IN ({marks}) ORDER BY id", ids
        ).fetchall()
        return [_item(r) for r in rows]

    def items_for_user(self, user_id: int) -> list[VaultItem]:
        rows = self.conn.execute(
            f"SELECT {_ITEM_COLUMNS} FROM vault_items WHERE user_id = ? ORDER BY tagged_at, id",
            (user_id,),
        ).fetchall()
        return [_item(r) for r in rows]

    def expirable(self, today: date) -> list[int]:
        rows = self.conn.execute(
            "SELECT id FROM vault_items WHERE status = 'looking' AND expires_at <= ?",
            (today.isoformat(),),
        ).fetchall()
        return [r[0] for r in rows]

    def mark_found(self, item_id: int, track_id: int, found_at: datetime) -> None:
        """Mark an item found. Its hashes leave the vault index: nothing left to look for."""
        self.conn.execute(
            "UPDATE vault_items SET status = 'found', found_track_id = ?, found_at = ? WHERE id = ?",
            (track_id, to_utc_iso(found_at), item_id),
        )
        self.index.remove(item_id)

    def mark_expired(self, item_ids: Iterable[int]) -> None:
        for item_id in item_ids:
            self.conn.execute("UPDATE vault_items SET status = 'expired' WHERE id = ?", (item_id,))
            self.index.remove(item_id)
        self.conn.commit()

    def delete_item(self, item_id: int, *, uncount: bool = False) -> None:
        """Delete an item row and its hashes. `uncount` also takes back the save (undo)."""
        if uncount:
            self.conn.execute(
                "UPDATE users SET saves_count = MAX(saves_count - 1, 0)"
                " WHERE id = (SELECT user_id FROM vault_items WHERE id = ?)",
                (item_id,),
            )
        self.conn.execute("DELETE FROM vault_items WHERE id = ?", (item_id,))
        self.index.remove(item_id)

    def delete_items_for_user(self, user_id: int) -> int:
        ids = [r[0] for r in self.conn.execute(
            "SELECT id FROM vault_items WHERE user_id = ?", (user_id,)
        ).fetchall()]
        for item_id in ids:
            self.delete_item(item_id)
        return len(ids)

    # Notifications

    def add_notification(
        self, user_id: int, item_id: int, created_at: datetime, text: str, links: tuple[dict, ...]
    ) -> Notification:
        cur = self.conn.execute(
            "INSERT INTO notifications (user_id, item_id, created_at, text, links) VALUES (?, ?, ?, ?, ?)",
            (user_id, item_id, to_utc_iso(created_at), text, json.dumps(list(links))),
        )
        self.conn.commit()
        return Notification(cur.lastrowid, user_id, item_id, created_at, text, tuple(links))

    def notifications_for_user(self, user_id: int) -> list[Notification]:
        rows = self.conn.execute(
            "SELECT id, user_id, item_id, created_at, text, links FROM notifications"
            " WHERE user_id = ? ORDER BY id",
            (user_id,),
        ).fetchall()
        return [
            Notification(r[0], r[1], r[2], _from_utc_iso(r[3]), r[4], tuple(json.loads(r[5])))
            for r in rows
        ]


def _item(row: tuple) -> VaultItem:
    return VaultItem(
        id=row[0],
        user_id=row[1],
        tagged_at=_from_utc_iso(row[2], row[3]),
        set_date=date.fromisoformat(row[4]),
        set_date_source=row[5],
        expires_at=date.fromisoformat(row[6]),
        lat=row[7],
        lon=row[8],
        place_name=row[9],
        source=row[10],
        source_app=row[11],
        status=row[12],
        found_track_id=row[13],
        found_at=_from_utc_iso(row[14]) if row[14] else None,
        note=row[15],
    )
