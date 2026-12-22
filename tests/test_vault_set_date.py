from datetime import date, datetime, timedelta, timezone

import pytest

from shazam_mvp.vault.set_date import TagContext, estimate_set_date

BERLIN = timezone(timedelta(hours=1))
NOW = datetime(2026, 12, 20, 1, 30, tzinfo=BERLIN)
TODAY = NOW.date()


def days_ago(n):
    return TODAY - timedelta(days=n)


def test_user_says_live():
    est = estimate_set_date(TagContext(NOW, user_answer="live", session_release_dates=(days_ago(900),)))
    assert (est.date, est.source, est.needs_question) == (TODAY, "user_live", False)


def test_user_says_recording_falls_through_to_session():
    est = estimate_set_date(TagContext(NOW, user_answer="recording", session_release_dates=(days_ago(730),)))
    assert (est.date, est.source) == (days_ago(730), "session_old_recording")
    assert est.is_too_old(TODAY)


def test_user_says_recording_without_session_is_not_asked_again():
    est = estimate_set_date(TagContext(NOW, source="app_audio", source_app="SoundCloud", user_answer="recording"))
    assert (est.date, est.source, est.needs_question) == (TODAY, "user_recording", False)


def test_session_two_years_old_is_too_old():
    est = estimate_set_date(TagContext(NOW, session_release_dates=(days_ago(1100), days_ago(730))))
    assert est.date == days_ago(730)
    assert est.is_too_old(TODAY)


def test_recent_session_uses_tag_date():
    est = estimate_set_date(TagContext(NOW, session_release_dates=(days_ago(10), days_ago(30), days_ago(400))))
    assert (est.date, est.source, est.needs_question) == (TODAY, "session_recent", False)
    assert est.expires_at == TODAY + timedelta(days=365)


def test_one_recent_track_is_not_enough_to_call_it_recent():
    est = estimate_set_date(TagContext(NOW, session_release_dates=(days_ago(10),)))
    assert est.source == "undated" and est.needs_question


def test_mic_at_live_venue():
    est = estimate_set_date(TagContext(NOW, source="mic", venue_is_live=True))
    assert (est.date, est.source, est.needs_question) == (TODAY, "live_venue", False)


CLASSICS = (date(2018, 6, 1), date(2019, 3, 1))  # a DJ playing older tracks


def test_live_venue_classics_set_is_dated_tonight():
    est = estimate_set_date(TagContext(NOW, source="mic", venue_is_live=True, session_release_dates=CLASSICS))
    assert (est.date, est.source, est.needs_question) == (TODAY, "live_venue", False)
    assert not est.is_too_old(TODAY)


def test_same_classics_session_from_soundcloud_is_an_old_recording():
    est = estimate_set_date(
        TagContext(NOW, source="app_audio", source_app="soundcloud", session_release_dates=CLASSICS)
    )
    assert (est.date, est.source) == (date(2019, 3, 1), "session_old_recording")
    assert est.is_too_old(TODAY)


def test_first_seen_over_a_year_ago_beats_live_venue():
    first = NOW - timedelta(days=400)
    est = estimate_set_date(
        TagContext(NOW, source="mic", venue_is_live=True, session_release_dates=CLASSICS), first_seen=first
    )
    assert (est.date, est.source) == (first.date(), "first_seen")
    assert est.is_too_old(TODAY)


def test_user_answer_recording_beats_live_venue():
    est = estimate_set_date(
        TagContext(NOW, source="mic", venue_is_live=True, user_answer="recording", session_release_dates=CLASSICS)
    )
    assert (est.date, est.source) == (date(2019, 3, 1), "session_old_recording")


@pytest.mark.parametrize("app", ["soundcloud", "YouTube"])
def test_recording_app_with_no_other_signal_asks(app):
    est = estimate_set_date(TagContext(NOW, source="app_audio", source_app=app))
    assert (est.date, est.source, est.needs_question) == (TODAY, "recording_undated", True)


def test_no_signal_at_all_asks():
    est = estimate_set_date(TagContext(NOW))
    assert est.date == TODAY and est.needs_question


def test_first_seen_over_a_year_ago_is_too_old_even_if_live():
    first = NOW - timedelta(days=400)
    est = estimate_set_date(TagContext(NOW, user_answer="live"), first_seen=first)
    assert (est.date, est.source) == (first.date(), "first_seen")
    assert est.is_too_old(TODAY)


def test_first_seen_recently_changes_nothing():
    est = estimate_set_date(TagContext(NOW, venue_is_live=True), first_seen=NOW - timedelta(days=30))
    assert (est.date, est.source) == (TODAY, "live_venue")


def test_expiry_boundary():
    est = estimate_set_date(TagContext(NOW, user_answer="live"))
    assert not est.is_too_old(TODAY + timedelta(days=364))
    assert est.is_too_old(TODAY + timedelta(days=365))


def test_future_release_dates_are_ignored():
    est = estimate_set_date(TagContext(NOW, session_release_dates=(TODAY + timedelta(days=5),)))
    assert est.source == "undated"


def test_bad_context_values_are_rejected():
    with pytest.raises(ValueError):
        TagContext(NOW, source="radio")
    with pytest.raises(ValueError):
        TagContext(NOW, user_answer="maybe")
