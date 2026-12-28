"""F04: run the whole harness: accuracy grid -> threshold sweep -> latency -> scaling.

Two presets: `quick` (seconds, for tests and CI) and `full` (the grid from
docs/features/F04-evaluation-harness.md). Every query comes from one master
seed, so a rerun gives the same accuracy, false-match and sweep numbers;
only timings differ.
"""

from __future__ import annotations

import tempfile
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..engine import Matcher
from .accuracy import aggregate, by_length, run_queries
from .dataset import KNOWN, UNKNOWN, CatalogBuilder, Cell, derive_seed, plan_queries, snr_label, unknown_seeds
from .latency import cold_start, summarize, time_queries
from .scaling import run_scaling
from .thresholds import ALIGNED_GRID, LEAD_GRID, score_histogram, score_summary, sweep

GRID_STREAM, LATENCY_STREAM = 1, 2  # scaling uses 3 (see scaling.py)
TOPUP = 1  # sub-stream of GRID_STREAM for min_known top-ups

# The spec's floor for the headline (H1) cell: 5 s clips at 10 dB.
HEADLINE_MIN_KNOWN = 200
HEADLINE_MIN_UNKNOWN = 300
HEADLINE_MIN_UNKNOWN_SONGS = 100


@dataclass(frozen=True)
class Preset:
    name: str
    catalog_songs: int
    unknown_songs: int
    lengths: tuple[float, ...]
    snrs: tuple[float | None, ...]
    n_known: int  # per grid cell
    n_unknown: int
    n_hard: int
    headline: Cell  # replaces the grid cell with the same length and SNR
    enforce_headline: bool = False  # the spec's sample-size floor
    long_queries: bool = True  # one full 30 s clean query per unknown and hard-unknown song
    aligned: tuple[int, ...] = ALIGNED_GRID
    leads: tuple[float, ...] = LEAD_GRID
    latency_per_length: int = 40
    latency_snr: float | None = 10.0
    warmup: int = 3
    cold_start_repeats: int = 5
    scaling_sizes: tuple[int, ...] = (10, 100, 300)
    scaling_known: int = 100
    scaling_unknown: int = 100
    scaling_hard: int = 10
    # (length, SNR, n): cells that need at least n known queries. The extra
    # queries come from their own stream and are appended, so every other
    # query in the grid stays exactly as it is.
    min_known: tuple[tuple[float, float | None, int], ...] = ()

    def __post_init__(self):
        if self.enforce_headline:
            h = self.headline
            if (
                h.n_known < HEADLINE_MIN_KNOWN
                or h.n_unknown < HEADLINE_MIN_UNKNOWN
                or min(h.n_unknown, self.unknown_songs) < HEADLINE_MIN_UNKNOWN_SONGS
            ):
                raise ValueError(
                    f"headline cell needs >= {HEADLINE_MIN_KNOWN} known and >= {HEADLINE_MIN_UNKNOWN} "
                    f"unknown queries from >= {HEADLINE_MIN_UNKNOWN_SONGS} songs"
                )

    def cells(self, n_unknown_pool: int, n_hard_pool: int) -> list[Cell]:
        h = self.headline
        out = [
            h if (L, s) == (h.length_s, h.snr_db) else Cell(L, s, self.n_known, self.n_unknown, self.n_hard)
            for L in self.lengths
            for s in self.snrs
        ]
        if h not in out:
            out.append(h)
        if self.long_queries:
            out.append(Cell(30.0, None, 0, n_unknown_pool, n_hard_pool))
        return out


PRESETS = {
    "quick": Preset(
        name="quick",
        catalog_songs=15,  # reaches seed 14, which collides with 6: exercises hard unknowns
        unknown_songs=5,
        lengths=(2.0, 5.0),
        snrs=(None, 10.0),
        n_known=4,
        n_unknown=4,
        n_hard=2,
        headline=Cell(5.0, 10.0, 6, 6, 2),
        aligned=(15, 25, 35),
        latency_per_length=4,
        warmup=1,
        cold_start_repeats=1,
        scaling_sizes=(5, 15),  # 5 on a separate catalog, 15 reuses the grid's
        scaling_known=6,
        scaling_unknown=5,
        scaling_hard=2,
    ),
    "full": Preset(
        name="full",
        catalog_songs=100,
        unknown_songs=100,
        lengths=(1.0, 2.0, 3.0, 5.0, 8.0, 10.0),
        snrs=(None, 20.0, 10.0, 5.0, 0.0, -5.0),
        n_known=20,
        n_unknown=20,
        n_hard=5,
        headline=Cell(5.0, 10.0, 200, 300, 20),
        enforce_headline=True,
        # H2 cells: n = 20 was too small in the 23 Dec trial run.
        min_known=((1.0, 0.0, 100), (1.0, -5.0, 100)),
    ),
}


@dataclass
class Results:
    preset: Preset
    master_seed: int
    queries: list[dict] = field(default_factory=list)  # one row per query
    cells: list[dict] = field(default_factory=list)  # per (length, SNR, kind)
    by_length: list[dict] = field(default_factory=list)  # per (length, kind), all SNRs
    collisions: list[dict] = field(default_factory=list)
    sweep: list[dict] = field(default_factory=list)
    scores: list[dict] = field(default_factory=list)  # top-score histogram
    score_summary: list[dict] = field(default_factory=list)
    latency: list[dict] = field(default_factory=list)
    cold_start: list[dict] = field(default_factory=list)
    scaling: list[dict] = field(default_factory=list)
    catalog_songs: int = 0
    catalog_hashes: int = 0
    stage_seconds: dict[str, float] = field(default_factory=dict)


def run(preset: Preset | str, master_seed: int = 0, progress=lambda msg: None) -> Results:
    """Run every part of the harness. Temporary databases are removed afterwards."""
    p = PRESETS[preset] if isinstance(preset, str) else preset
    res = Results(p, master_seed)
    unknown_pool = unknown_seeds(p.unknown_songs)
    clock = _stage_timer(res.stage_seconds, progress)

    with tempfile.TemporaryDirectory(prefix="f04_") as tmp:
        with clock("catalog"):
            builder = CatalogBuilder.on_disk(Path(tmp) / "catalog.db")
            builder.grow_to(p.catalog_songs)
            res.catalog_songs = len(builder.catalog_seeds)
            res.catalog_hashes = builder.catalog.index.count()
            res.collisions = [asdict(c) for c in builder.collisions]
        catalog_s_per_song = res.stage_seconds["catalog"] / max(res.catalog_songs, 1)
        try:
            matcher = Matcher(builder.catalog)
            with clock("accuracy"):
                hard_pool = builder.hard_unknown_seeds
                queries = plan_grid(p, builder.catalog_seeds, unknown_pool, hard_pool, master_seed)
                res.queries = run_queries(matcher, builder.seed_of_track, queries)
                res.cells = aggregate(res.queries)
                res.by_length = by_length(res.queries)
            with clock("sweep"):
                res.sweep = sweep(res.queries, p.aligned, p.leads)
                res.scores = score_histogram(res.queries)
                res.score_summary = score_summary(res.queries)
            with clock("latency"):
                timed = plan_queries(
                    [Cell(L, p.latency_snr, n_known=p.latency_per_length) for L in p.lengths],
                    builder.catalog_seeds, [], [],
                    derive_seed(master_seed, LATENCY_STREAM),
                )
                res.latency = summarize(time_queries(matcher, timed, p.warmup), res.catalog_hashes)
            with clock("cold start"):
                res.cold_start = cold_start(p.cold_start_repeats)
            # Last, because it grows the grid's catalog: every grid result is in by now.
            with clock("scaling"):
                res.scaling = run_scaling(
                    list(p.scaling_sizes), unknown_pool, master_seed, Path(tmp) / "scaling.db",
                    p.headline.length_s, p.headline.snr_db,
                    p.scaling_known, p.scaling_unknown, p.scaling_hard, p.warmup,
                    base=builder, base_build_s_per_song=catalog_s_per_song,
                )
        finally:
            builder.catalog.conn.close()
    return res


def plan_grid(p: Preset, catalog_seeds: list[int], unknown_pool: list[int],
              hard_pool: list[int], master_seed: int) -> list:
    """The accuracy grid's queries, plus top-ups for cells in p.min_known.

    Top-ups come from a separate stream and are appended after the grid, so
    raising one cell's n leaves every other query unchanged.
    """
    cells = p.cells(len(unknown_pool), len(hard_pool))
    queries = plan_queries(cells, catalog_seeds, unknown_pool, hard_pool,
                           derive_seed(master_seed, GRID_STREAM))
    have = {(c.length_s, c.snr_db): c.n_known for c in cells}
    topups = [Cell(L, s, n_known=n - have.get((L, s), 0)) for L, s, n in p.min_known if n > have.get((L, s), 0)]
    if topups:
        queries += plan_queries(topups, catalog_seeds, [], [], derive_seed(master_seed, GRID_STREAM, TOPUP),
                                first_qid=len(queries))
    return queries


def headline_counts(res: Results) -> dict:
    """Query and song counts in the headline cell, to check against the spec's floor."""
    h = res.preset.headline
    rows = [r for r in res.queries if (r["length_s"], r["snr"]) == (h.length_s, snr_label(h.snr_db))]
    known = [r for r in rows if r["kind"] == KNOWN]
    unknown = [r for r in rows if r["kind"] == UNKNOWN]
    return {
        "n_known": len(known),
        "n_unknown": len(unknown),
        "n_unknown_songs": len({r["seed"] for r in unknown}),
    }



def _stage_timer(out: dict, progress):
    """A context manager per stage that records its wall time in `out`."""

    @contextmanager
    def stage(name: str):
        progress(f"{name}...")
        t0 = time.perf_counter()
        yield
        out[name] = round(time.perf_counter() - t0, 2)
        progress(f"{name} done in {out[name]:.1f} s")

    return stage
