import numpy as np
import pytest

from shazam_mvp import synth
from shazam_mvp.engine import Catalog, DuplicateTrackError, Matcher, connect


@pytest.mark.parametrize("seed", range(10))
def test_clean_5s_clip_matches(seed, songs, library, matcher):
    match = matcher.identify(synth.clip(songs[seed], 4.0 + seed, 5.0))
    assert match is not None and match.track == library[1][seed]


@pytest.mark.parametrize("snr_db", [10, 0, -5])
def test_noisy_3s_clip_matches(snr_db, songs, library, matcher):
    for seed in (0, 4, 8):
        noisy = synth.add_noise(synth.clip(songs[seed], 12.3, 3.0), snr_db, seed=seed)
        match = matcher.identify(noisy)
        assert match is not None and match.track == library[1][seed], (seed, snr_db)


def test_offset_is_estimated(songs, matcher):
    match = matcher.identify(synth.clip(songs[3], 17.25, 5.0))
    assert match.offset_seconds == pytest.approx(17.25, abs=0.1)


def test_unknown_songs_do_not_match(matcher):
    for seed in range(100, 130):
        assert matcher.identify(synth.clip(synth.song(seed), 5.0, 5.0)) is None, seed


def test_empty_catalog_returns_no_match(songs):
    assert Matcher(Catalog(connect())).identify(synth.clip(songs[0], 2.0, 5.0)) is None


def test_catalog_persists_to_disk(tmp_path, songs):
    db = str(tmp_path / "lib.db")
    Catalog(connect(db)).add("Kept", "Disk", songs[5])
    match = Matcher(Catalog(connect(db))).identify(synth.clip(songs[5], 8.0, 4.0))
    assert match is not None and match.track.title == "Kept"


def test_adding_the_same_audio_twice_is_refused(songs):
    catalog = Catalog(connect())
    first = catalog.add("Original", "Gen", songs[7])
    with pytest.raises(DuplicateTrackError) as err:
        catalog.add("Copy", "Gen", songs[7])
    assert err.value.existing == first
    assert len(catalog) == 1
    # The original stays recognisable.
    match = Matcher(catalog).identify(synth.clip(songs[7], 6.0, 5.0))
    assert match is not None and match.track == first


def test_distinct_songs_are_not_flagged_as_duplicates(library):
    catalog, tracks = library
    assert len(catalog) == len(tracks)


@pytest.mark.parametrize("n_samples", [0, 1, 500, 1023])
def test_too_short_clip_is_no_match(n_samples, matcher):
    assert matcher.identify(np.zeros(n_samples, dtype=np.float32)) is None
    assert matcher.identify(np.ones(n_samples, dtype=np.float32) * 0.5) is None
