"""F04: a seeded dataset of catalog songs and query clips.

Catalog songs are generated from seeds 0, 1, 2, ... and unknown songs from a
disjoint range starting at UNKNOWN_SEED_START. A catalog seed whose audio
already matches an earlier catalog song is skipped (Catalog.add refuses it);
the skip is recorded as a Collision and the song becomes a "hard unknown".

Queries are planned from one master seed: which song, where the clip starts,
and the noise seed. The same master seed always gives the same queries.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from .. import synth
from ..engine import Catalog, DuplicateTrackError, connect
from ..engine.fingerprint import fingerprint
from ..engine.voting import score_candidates

SONG_SECONDS = 30.0
UNKNOWN_SEED_START = 10_000

KNOWN = "known"
UNKNOWN = "unknown"
HARD_UNKNOWN = "hard_unknown"


@dataclass(frozen=True)
class Collision:
    """A catalog seed that was skipped because it matched an earlier song."""

    seed: int
    matched_seed: int
    top_score: int
    runner_up_score: int


@dataclass(frozen=True)
class Cell:
    """One grid cell and how many queries of each kind to draw for it."""

    length_s: float
    snr_db: float | None  # None means clean
    n_known: int = 0
    n_unknown: int = 0
    n_hard: int = 0


@dataclass(frozen=True)
class Query:
    qid: int
    kind: str  # KNOWN, UNKNOWN or HARD_UNKNOWN
    seed: int  # the song the clip is cut from
    length_s: float
    snr_db: float | None
    start_s: float
    noise_seed: int


def snr_label(snr_db: float | None) -> str:
    return "clean" if snr_db is None else f"{snr_db:g} dB"


@dataclass
class CatalogBuilder:
    """Builds the catalog incrementally, so a 300-song build also gives 10 and 100."""

    song_seconds: float = SONG_SECONDS
    catalog: Catalog = field(default_factory=lambda: Catalog(connect()))
    seed_of_track: dict[int, int] = field(default_factory=dict)
    catalog_seeds: list[int] = field(default_factory=list)
    collisions: list[Collision] = field(default_factory=list)
    _next_seed: int = 0

    @classmethod
    def on_disk(cls, path, song_seconds: float = SONG_SECONDS) -> "CatalogBuilder":
        """A builder whose catalog is an SQLite file, as the CLI uses (for timing)."""
        return cls(song_seconds, Catalog(connect(str(path))))

    def grow_to(self, n_songs: int) -> None:
        """Add the next seeds until the catalog holds n_songs songs."""
        while len(self.catalog_seeds) < n_songs:
            self.add_seed(self._next_seed)
            self._next_seed += 1

    def add_seed(self, seed: int) -> bool:
        """Add one song; False (and a Collision recorded) if it's a duplicate."""
        if seed >= UNKNOWN_SEED_START:
            raise ValueError("catalog seeds ran into the unknown range")
        fp = fingerprint(song(seed, self.song_seconds))
        try:
            track = self.catalog.add(f"Song {seed}", "Generated", fp=fp)
        except DuplicateTrackError as e:
            cands = score_candidates(*self.catalog.index.lookup(fp))
            self.collisions.append(
                Collision(
                    seed,
                    self.seed_of_track[e.existing.id],
                    cands[0].score,
                    cands[1].score if len(cands) > 1 else 0,
                )
            )
            return False
        self.seed_of_track[track.id] = seed
        self.catalog_seeds.append(seed)
        return True

    @property
    def hard_unknown_seeds(self) -> list[int]:
        return [c.seed for c in self.collisions]


@lru_cache(maxsize=32)
def song(seed: int, seconds: float = SONG_SECONDS) -> np.ndarray:
    s = synth.song(seed, seconds)
    s.setflags(write=False)  # cached: callers must not modify it
    return s


def unknown_seeds(n: int) -> list[int]:
    return list(range(UNKNOWN_SEED_START, UNKNOWN_SEED_START + n))


def _spread(rng: np.random.Generator, pool: list[int], n: int) -> list[int]:
    """n songs from pool, using as many different songs as possible."""
    if n == 0:
        return []
    if not pool:
        raise ValueError("no songs to draw queries from")
    out: list[int] = []
    while len(out) < n:
        out.extend(int(pool[i]) for i in rng.permutation(len(pool)))
    return out[:n]


def plan_queries(
    cells: list[Cell],
    known_pool: list[int],
    unknown_pool: list[int],
    hard_pool: list[int],
    master_seed: int,
    song_seconds: float = SONG_SECONDS,
    first_qid: int = 0,
) -> list[Query]:
    """Every query for every cell, deterministic from master_seed.

    Cells asking for hard unknowns get none when hard_pool is empty. qids
    start at first_qid, so a second plan can be appended to a first one.
    """
    rng = np.random.default_rng(master_seed)
    queries: list[Query] = []
    for cell in cells:
        if cell.length_s > song_seconds:
            raise ValueError(f"clip of {cell.length_s} s is longer than the songs")
        n_hard = cell.n_hard if hard_pool else 0
        for kind, pool, n in (
            (KNOWN, known_pool, cell.n_known),
            (UNKNOWN, unknown_pool, cell.n_unknown),
            (HARD_UNKNOWN, hard_pool, n_hard),
        ):
            for seed in _spread(rng, pool, n):
                start = float(rng.uniform(0, song_seconds - cell.length_s))
                queries.append(
                    Query(
                        first_qid + len(queries), kind, seed, cell.length_s, cell.snr_db,
                        round(start, 3), int(rng.integers(2**31)),
                    )
                )
    return queries


def derive_seed(master_seed: int, *parts: int) -> int:
    """A seed for one part of a run (e.g. scaling at 100 songs), fixed by the master seed."""
    return int(np.random.SeedSequence([master_seed, *parts]).generate_state(1)[0])


def render(q: Query, song_seconds: float = SONG_SECONDS) -> np.ndarray:
    """The query's audio: a clip of its song, with noise unless clean."""
    c = synth.clip(song(q.seed, song_seconds), q.start_s, q.length_s)
    if q.snr_db is not None:
        c = synth.add_noise(c, q.snr_db, q.noise_seed)
    return c


def grid(
    lengths: list[float],
    snrs: list[float | None],
    n_known: int,
    n_unknown: int,
    n_hard: int = 0,
) -> list[Cell]:
    return [Cell(L, s, n_known, n_unknown, n_hard) for L in lengths for s in snrs]
