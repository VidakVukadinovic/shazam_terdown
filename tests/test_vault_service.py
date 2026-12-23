import inspect
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pytest

from shazam_mvp.engine import Fingerprint, connect
from shazam_mvp.vault import (
    Location,
    TagContext,
    TooOldError,
    VaultDisabledError,
    VaultService,
)
from shazam_mvp.vault.service import SAVE_PROMPT, TOO_OLD_REASON

BERLIN = timezone(timedelta(hours=1))
NOW = datetime(2026, 12, 20, 1, 30, tzinfo=BERLIN)
CLUB = Location(52.511, 13.443, "Berghain")


def ctx(**kw):
    return TagContext(kw.pop("tagged_at", NOW), **kw)


@pytest.fixture
def vault():
    return VaultService(connect(), clock=lambda: NOW)


def test_failed_tag_prompts_and_saved_item_appears_right_away(vault, id_clip_fp):
    """AC: a failed match shows the save prompt; a saved item appears immediately with time and date."""
    user = vault.add_user()
    outcome = vault.on_failed_tag(user.id, id_clip_fp, ctx(venue_is_live=True))
    assert outcome.kind == "prompt"
    assert outcome.message == SAVE_PROMPT and outcome.actions == ("Save", "Not now")
    assert vault.list_items(user.id) == []  # nothing is saved until the user taps Save

    item_id = vault.save(user.id, id_clip_fp, ctx(venue_is_live=True))
    [group] = vault.list_items(user.id)
    [item] = group.items
    assert item.id == item_id and item.status == "looking"
    assert item.tagged_at == NOW  # time and date, in local time
    assert item.set_date == NOW.date() and item.set_date_source == "live_venue"
    assert item.expires_at == NOW.date() + timedelta(days=365)
    assert vault.store.index.count(item_id) == len(id_clip_fp)


def test_always_save_offered_after_three_saves_then_auto_saves_with_undo(vault, id_clip_fp):
    user = vault.add_user()
    for i in range(3):
        assert vault.on_failed_tag(user.id, id_clip_fp, ctx()).offer_always_save is False
        vault.save(user.id, id_clip_fp, ctx(tagged_at=NOW + timedelta(minutes=i)))
    assert vault.on_failed_tag(user.id, id_clip_fp, ctx()).offer_always_save is True

    vault.set_always_save(user.id, True)
    outcome = vault.on_failed_tag(user.id, id_clip_fp, ctx())
    assert outcome.kind == "auto_saved" and outcome.actions == ("Undo",)
    assert outcome.offer_always_save is False
    assert vault.store.index.count(outcome.item_id) == len(id_clip_fp)

    vault.undo(outcome.item_id)
    assert vault.store.get_item(outcome.item_id) is None
    assert vault.store.index.count(outcome.item_id) == 0
    assert vault.store.get_user(user.id).saves_count == 3  # undo takes the save back


def test_old_session_is_too_old_and_force_saves_anyway(vault, id_clip_fp):
    """AC: a tag from a set over 12 months old isn't saved unless the user taps "Save anyway"."""
    user = vault.add_user()
    old = ctx(session_release_dates=(date(2024, 6, 1), date(2024, 11, 15)))
    outcome = vault.on_failed_tag(user.id, id_clip_fp, old)
    assert outcome.kind == "too_old"
    assert outcome.message == TOO_OLD_REASON and outcome.actions == ("Save anyway",)
    assert vault.list_items(user.id) == []

    with pytest.raises(TooOldError):
        vault.save(user.id, id_clip_fp, old)
    item_id = vault.save(user.id, id_clip_fp, old, force=True)
    item = vault.store.get_item(item_id)
    assert item.set_date == date(2024, 11, 15) and item.set_date_source == "session_old_recording"


def test_too_old_is_not_auto_saved_even_with_always_save(vault, id_clip_fp):
    user = vault.add_user(always_save=True)
    outcome = vault.on_failed_tag(user.id, id_clip_fp, ctx(session_release_dates=(date(2023, 1, 1),)))
    assert outcome.kind == "too_old"
    assert vault.store.index.count() == 0


def test_recent_session_saves_with_tag_date(vault, id_clip_fp):
    user = vault.add_user()
    recent = ctx(session_release_dates=(date(2026, 12, 1), date(2026, 11, 10), date(2025, 3, 3)))
    item = vault.store.get_item(vault.save(user.id, id_clip_fp, recent))
    assert item.set_date == NOW.date() and item.set_date_source == "session_recent"


def test_soundcloud_audio_with_no_other_signal_needs_question(vault, id_clip_fp):
    user = vault.add_user()
    outcome = vault.on_failed_tag(user.id, id_clip_fp, ctx(source="app_audio", source_app="soundcloud"))
    assert outcome.kind == "prompt" and outcome.estimate.needs_question


def test_id_another_user_saved_over_a_year_ago_is_too_old(id_clip_fp):
    conn = connect()
    then = NOW - timedelta(days=400)
    early = VaultService(conn, clock=lambda: then)
    a = early.add_user()
    early.save(a.id, id_clip_fp, ctx(tagged_at=then, venue_is_live=True))

    vault = VaultService(conn, clock=lambda: NOW)
    b = vault.add_user()
    outcome = vault.on_failed_tag(b.id, id_clip_fp, ctx(user_answer="live"))
    assert outcome.kind == "too_old" and outcome.estimate.source == "first_seen"


def test_disabled_vault(vault, id_clip_fp):
    user = vault.add_user()
    vault.set_enabled(user.id, False)
    assert vault.on_failed_tag(user.id, id_clip_fp, ctx()).kind == "disabled"
    with pytest.raises(VaultDisabledError):
        vault.save(user.id, id_clip_fp, ctx())
    vault.set_enabled(user.id, True)
    assert vault.on_failed_tag(user.id, id_clip_fp, ctx()).kind == "prompt"


def test_location_is_only_stored_with_opt_in(vault, id_clip_fp):
    """AC: location is opt-in."""
    no = vault.add_user()
    yes = vault.add_user(location_opt_in=True)
    item_no = vault.store.get_item(vault.save(no.id, id_clip_fp, ctx(location=CLUB)))
    item_yes = vault.store.get_item(vault.save(yes.id, id_clip_fp, ctx(location=CLUB)))
    assert (item_no.lat, item_no.lon, item_no.place_name) == (None, None, None)
    assert (item_yes.lat, item_yes.lon, item_yes.place_name) == (52.511, 13.443, "Berghain")
    row = vault.store.conn.execute(
        "SELECT lat, lon, place_name FROM vault_items WHERE id = ?", (item_no.id,)
    ).fetchone()
    assert row == (None, None, None)


def test_delete_and_delete_all_remove_rows_and_hashes(vault, id_clip_fp):
    """AC: deleting an item removes its fingerprint."""
    user, other = vault.add_user(), vault.add_user()
    a, b, c = (vault.save(user.id, id_clip_fp, ctx(tagged_at=NOW + timedelta(minutes=m))) for m in (0, 1, 2))
    keep = vault.save(other.id, id_clip_fp, ctx())

    vault.delete(a)
    assert vault.store.get_item(a) is None and vault.store.index.count(a) == 0
    assert vault.store.index.count(b) == len(id_clip_fp)

    assert vault.delete_all(user.id) == 2
    assert vault.store.items_for_user(user.id) == []
    assert vault.store.index.count(b) == 0 and vault.store.index.count(c) == 0
    assert vault.store.index.count() == vault.store.index.count(keep) == len(id_clip_fp)


def test_items_grouped_by_night_and_place(vault, id_clip_fp):
    user = vault.add_user(location_opt_in=True)
    bar = Location(52.5, 13.4, "Club der Visionaere")
    t = lambda d, h, m=0: datetime(2026, 12, d, h, m, tzinfo=BERLIN)  # noqa: E731
    for tagged, place in [
        (t(18, 23, 40), CLUB),   # Friday night at the club
        (t(19, 2, 15), CLUB),    # 02:15 still belongs to Friday night
        (t(19, 4, 0), bar),      # same night, second place
        (t(19, 23, 10), CLUB),   # Saturday night
    ]:
        vault.save(user.id, id_clip_fp, ctx(tagged_at=tagged, location=place))

    groups = vault.list_items(user.id)
    assert [(g.night, g.place, len(g.items)) for g in groups] == [
        (date(2026, 12, 19), "Berghain", 1),
        (date(2026, 12, 18), "Berghain", 2),
        (date(2026, 12, 18), "Club der Visionaere", 1),
    ]
    assert [i.tagged_at for i in groups[1].items] == [t(18, 23, 40), t(19, 2, 15)]


def test_empty_fingerprint_is_not_saved(vault):
    user = vault.add_user()
    empty = Fingerprint(np.empty(0, np.uint32), np.empty(0, np.int32))
    with pytest.raises(ValueError):
        vault.save(user.id, empty, ctx())


def test_save_api_takes_a_fingerprint_not_audio():
    """AC: no raw audio is stored at any point; the API can't even accept it."""
    for method in (VaultService.save, VaultService.on_failed_tag):
        params = inspect.signature(method).parameters
        assert params["fp"].annotation in ("Fingerprint", Fingerprint), method.__name__
        assert not any("sample" in p or "audio" in p for p in params), method.__name__
