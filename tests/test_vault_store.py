from datetime import date, datetime, timedelta, timezone

import pytest

from shazam_mvp.engine import connect
from shazam_mvp.vault import VaultStore

BERLIN = timezone(timedelta(hours=1))


@pytest.fixture
def store():
    return VaultStore(connect())


def _add(store, user_id, fp, tagged_at):
    return store.add_item(
        user_id,
        fp,
        tagged_at=tagged_at,
        set_date=tagged_at.date(),
        set_date_source="user_live",
        expires_at=tagged_at.date() + timedelta(days=365),
        source="mic",
    )


def test_no_table_stores_audio(store):
    """No raw audio at any point: no BLOB column, nothing named like samples or audio."""
    tables = [r[0] for r in store.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    assert {"users", "vault_items", "notifications", "vault_hashes"} <= set(tables)
    for table in tables:
        for _, name, col_type, *_ in store.conn.execute(f"PRAGMA table_info({table})"):
            assert "BLOB" not in col_type.upper(), (table, name)
            assert not any(w in name.lower() for w in ("sample", "audio", "wav", "pcm")), (table, name)


def test_new_user_defaults(store):
    user = store.add_user()
    assert user.streaming_service == "apple_music"
    assert user.vault_enabled and not user.always_save and not user.location_opt_in
    assert user.saves_count == 0
    with pytest.raises(ValueError):
        store.add_user("tidal")


def test_item_roundtrip_keeps_local_time(store, id_clip_fp):
    user = store.add_user()
    tagged = datetime(2026, 12, 20, 2, 15, tzinfo=BERLIN)
    item_id = _add(store, user.id, id_clip_fp, tagged)

    item = store.get_item(item_id)
    assert item.tagged_at == tagged and item.tagged_at.utcoffset() == timedelta(hours=1)
    stored = store.conn.execute("SELECT tagged_at FROM vault_items WHERE id = ?", (item_id,)).fetchone()[0]
    assert stored == "2026-12-20T01:15:00+00:00"  # UTC in the database
    assert item.night == date(2026, 12, 19)  # 02:15 belongs to the evening before
    assert item.status == "looking"
    assert store.index.count(item_id) == len(id_clip_fp)
    assert store.get_user(user.id).saves_count == 1


def test_delete_item_removes_its_hashes(store, id_clip_fp):
    user = store.add_user()
    item_id = _add(store, user.id, id_clip_fp, datetime(2026, 12, 20, 23, 0, tzinfo=BERLIN))
    store.delete_item(item_id)
    assert store.get_item(item_id) is None
    assert store.index.count(item_id) == 0


def test_empty_store_has_no_hashes(store):
    assert store.index.count() == 0
    assert store.get_items([]) == []
    with pytest.raises(KeyError):
        store.get_user(99)

