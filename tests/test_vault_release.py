from datetime import date, datetime, timedelta, timezone

import pytest

from shazam_mvp import synth
from shazam_mvp.engine import Catalog, DuplicateTrackError, connect, fingerprint
from shazam_mvp.vault import Location, TagContext, VaultService, add_release

BERLIN = timezone(timedelta(hours=1))
TAGGED = datetime(2026, 12, 20, 1, 30, tzinfo=BERLIN)
RELEASED = datetime(2027, 3, 5, 9, 0, tzinfo=timezone.utc)
CLUB = Location(52.511, 13.443, "Berghain")


class Clock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def env():
    """A catalog and a vault on one database, with a clock the test can move."""
    conn = connect()
    clock = Clock(TAGGED)
    return Catalog(conn), VaultService(conn, clock=clock), clock


def live(**kw):
    return TagContext(kw.pop("tagged_at", TAGGED), venue_is_live=True, **kw)


EXPECTED_LINKS = {
    "apple_music": [
        ("Play", "https://music.apple.com/search?term=Nora+K%C3%B6nig+Night+Drive+%28Edit%29"),
        ("Add to library", "https://music.apple.com/search?term=Nora+K%C3%B6nig+Night+Drive+%28Edit%29"),
    ],
    "spotify": [
        ("Open in Spotify", "https://open.spotify.com/search/Nora%20K%C3%B6nig%20Night%20Drive%20%28Edit%29"),
    ],
    "none": [
        ("Listen on Apple Music", "https://music.apple.com/search?term=Nora+K%C3%B6nig+Night+Drive+%28Edit%29"),
        ("Try Apple Music free", "https://www.apple.com/apple-music/"),
    ],
}


@pytest.mark.parametrize("service", ["apple_music", "spotify", "none"])
def test_saved_id_found_on_release_with_one_notification(env, unreleased, id_clip_fp, service):
    """AC: when a matching track enters the catalog, the user is notified (with the right links)."""
    catalog, vault, clock = env
    user = vault.add_user(service, location_opt_in=True)
    item_id = vault.save(user.id, id_clip_fp, live(location=CLUB))

    clock.now = RELEASED
    track, notes = add_release(catalog, vault, "Night Drive (Edit)", "Nora König", unreleased[200], date(2027, 3, 5))

    item = vault.store.get_item(item_id)
    assert item.status == "found" and item.found_track_id == track.id and item.found_at == RELEASED
    assert vault.store.index.count(item_id) == 0  # nothing left to look for
    assert len(notes) == 1 and vault.store.notifications_for_user(user.id) == notes
    note = notes[0]
    assert note.item_id == item_id
    assert note.text == "The track you saved at Berghain on 19 Dec 2026 is out: Nora König – Night Drive (Edit)"
    assert [(link["label"], link["url"]) for link in note.links] == EXPECTED_LINKS[service]


def test_text_drops_place_when_there_is_none(env, unreleased, id_clip_fp):
    catalog, vault, _ = env
    user = vault.add_user()  # no location opt-in
    vault.save(user.id, id_clip_fp, live(location=CLUB))
    _, [note] = add_release(catalog, vault, "Night Drive", "Nora", unreleased[200])
    assert note.text == "The track you saved on 19 Dec 2026 is out: Nora – Night Drive"


def test_two_users_who_saved_the_same_id_are_both_notified(env, unreleased, id_clip_fp):
    """Guards the no-lead-test rule: equal items must not cancel each other out."""
    catalog, vault, _ = env
    a, b = vault.add_user("apple_music"), vault.add_user("spotify")
    item_a = vault.save(a.id, id_clip_fp, live())
    # B heard a different part of the same track, in a louder room, half an hour later.
    clip_b = synth.add_noise(synth.clip(unreleased[200], 21.0, 5.0), snr_db=0, seed=7)
    item_b = vault.save(b.id, fingerprint(clip_b), live(tagged_at=TAGGED + timedelta(minutes=30)))

    _, notes = add_release(catalog, vault, "Night Drive", "Nora", unreleased[200])
    assert sorted((n.user_id, n.item_id) for n in notes) == [(a.id, item_a), (b.id, item_b)]
    assert vault.store.index.count() == 0


def test_one_user_who_saved_the_same_id_twice_gets_one_notification(env, unreleased, id_clip_fp):
    """Two tags of the same track in one set: both found, one notification, from the earlier save."""
    catalog, vault, _ = env
    user = vault.add_user()
    first = vault.save(user.id, id_clip_fp, live())
    clip = synth.add_noise(synth.clip(unreleased[200], 21.0, 5.0), snr_db=5, seed=3)
    second = vault.save(user.id, fingerprint(clip), live(tagged_at=TAGGED + timedelta(minutes=40)))

    _, notes = add_release(catalog, vault, "Night Drive", "Nora", unreleased[200])
    assert vault.store.get_item(first).status == "found"
    assert vault.store.get_item(second).status == "found"
    assert [(n.user_id, n.item_id) for n in notes] == [(user.id, first)]
    assert vault.store.notifications_for_user(user.id) == notes
    assert vault.store.index.count() == 0


def test_unrelated_release_marks_nothing_found(env, songs, unreleased, id_clip_fp):
    catalog, vault, _ = env
    user = vault.add_user()
    saved = [
        vault.save(user.id, id_clip_fp, live()),
        vault.save(user.id, fingerprint(synth.clip(unreleased[201], 3.0, 5.0)), live()),
    ]
    hashes = vault.store.index.count()

    for seed in (202, 203):
        _, notes = add_release(catalog, vault, f"Other {seed}", "Someone", unreleased[seed])
        assert notes == []
    for seed in range(4):  # plus some unrelated catalog songs
        _, notes = add_release(catalog, vault, f"Song {seed}", "Generated", songs[seed])
        assert notes == []

    assert [vault.store.get_item(i).status for i in saved] == ["looking", "looking"]
    assert vault.store.index.count() == hashes
    assert vault.store.notifications_for_user(user.id) == []


def test_already_found_item_is_not_notified_twice(env, unreleased, id_clip_fp):
    catalog, vault, _ = env
    user = vault.add_user()
    vault.save(user.id, id_clip_fp, live())
    add_release(catalog, vault, "Night Drive", "Nora", unreleased[200])
    # The same audio again (say, a re-release under another title) is refused by the catalog.
    with pytest.raises(DuplicateTrackError):
        add_release(catalog, vault, "Night Drive (Remaster)", "Nora", unreleased[200])
    # And calling on_release directly finds nothing: the found item left the index.
    track = catalog.get(1)
    assert vault.on_release(track, fingerprint(unreleased[200])) == []
    assert len(vault.store.notifications_for_user(user.id)) == 1


def test_disabled_vault_is_marked_found_but_not_notified(env, unreleased, id_clip_fp):
    catalog, vault, _ = env
    user = vault.add_user()
    item_id = vault.save(user.id, id_clip_fp, live())
    vault.set_enabled(user.id, False)
    _, notes = add_release(catalog, vault, "Night Drive", "Nora", unreleased[200])
    assert notes == []
    assert vault.store.get_item(item_id).status == "found"


def test_expire_after_365_days_from_set_date(env, id_clip_fp):
    """AC: items expire 12 months after the estimated set date, not the save date."""
    _, vault, _ = env
    user = vault.add_user()
    set_day = TAGGED.date()
    old = vault.save(user.id, id_clip_fp, live())
    newer = vault.save(user.id, id_clip_fp, live(tagged_at=TAGGED + timedelta(days=2)))
    today = set_day + timedelta(days=366)  # 366 days after `old`, 364 after `newer`

    assert vault.expire(today) == 1
    assert vault.store.get_item(old).status == "expired"
    assert vault.store.index.count(old) == 0
    assert vault.store.get_item(newer).status == "looking"
    assert vault.store.index.count(newer) == len(id_clip_fp)
    assert vault.expire(today) == 0  # already expired items aren't counted again


def test_save_anyway_survives_the_next_expiry_run(env, id_clip_fp):
    """A forced save keeps its estimated set date but gets 12 months from the tag."""
    _, vault, _ = env
    user = vault.add_user()
    old_set = TagContext(TAGGED, session_release_dates=(date(2024, 11, 15),))
    item_id = vault.save(user.id, id_clip_fp, old_set, force=True)
    item = vault.store.get_item(item_id)
    assert item.set_date == date(2024, 11, 15)
    assert item.expires_at == TAGGED.date() + timedelta(days=365)
    assert vault.expire(TAGGED.date() + timedelta(days=1)) == 0
    assert vault.expire(TAGGED.date() + timedelta(days=365)) == 1


def test_expired_item_is_not_found_by_a_later_release(env, unreleased, id_clip_fp):
    catalog, vault, _ = env
    user = vault.add_user()
    item_id = vault.save(user.id, id_clip_fp, live())
    vault.expire(TAGGED.date() + timedelta(days=400))
    _, notes = add_release(catalog, vault, "Night Drive", "Nora", unreleased[200])
    assert notes == [] and vault.store.get_item(item_id).status == "expired"


@pytest.mark.parametrize(
    "tagged_at, night_text",
    [
        (datetime(2026, 12, 20, 1, 30, tzinfo=BERLIN), "19 Dec 2026"),  # after midnight: the night before
        (datetime(2026, 12, 19, 23, 45, tzinfo=BERLIN), "19 Dec 2026"),  # same night, before midnight
        (datetime(2026, 12, 20, 6, 30, tzinfo=BERLIN), "20 Dec 2026"),  # after 06:00: a new night
    ],
)
def test_notification_date_is_the_vault_night(env, unreleased, id_clip_fp, tagged_at, night_text):
    """The notification names the same night the vault list groups the tag under."""
    catalog, vault, clock = env
    clock.now = tagged_at
    user = vault.add_user()
    vault.save(user.id, id_clip_fp, live(tagged_at=tagged_at))
    [group] = vault.list_items(user.id)

    _, [note] = add_release(catalog, vault, "Night Drive", "Nora", unreleased[200])
    assert f"{group.night.day} {group.night:%b %Y}" == night_text
    assert note.text == f"The track you saved on {night_text} is out: Nora – Night Drive"
