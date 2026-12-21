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
