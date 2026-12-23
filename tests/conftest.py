import pytest

from shazam_mvp import synth
from shazam_mvp.engine import Catalog, Matcher, connect

N_SONGS = 10


@pytest.fixture(scope="session")
def songs():
    return {seed: synth.song(seed) for seed in range(N_SONGS)}


@pytest.fixture(scope="session")
def library(songs):
    """A catalog of generated songs; returns (catalog, {seed: track})."""
    catalog = Catalog(connect())
    tracks = {seed: catalog.add(f"Song {seed}", "Generated", s) for seed, s in songs.items()}
    return catalog, tracks


@pytest.fixture(scope="session")
def matcher(library):
    return Matcher(library[0])


# ID Vault (F10): songs that are NOT in the catalog fixture above, i.e. IDs
# that aren't out yet. Seeds 200+ keep them apart from the catalog's 0-9.
UNRELEASED_SEEDS = (200, 201, 202, 203)


@pytest.fixture(scope="session")
def unreleased():
    return {seed: synth.song(seed) for seed in UNRELEASED_SEEDS}


@pytest.fixture(scope="session")
def id_clip_fp(unreleased):
    """Fingerprint of a noisy 5 s clip of unreleased song 200, as tagged in a club."""
    from shazam_mvp.engine import fingerprint

    return fingerprint(synth.add_noise(synth.clip(unreleased[200], 10.0, 5.0), snr_db=5, seed=1))
