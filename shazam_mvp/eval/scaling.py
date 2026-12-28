"""F04: how lookup time and accuracy change with catalog size.

Catalogs are grown in steps rather than rebuilt, so each song is built once.
In a full run the accuracy grid's catalog is reused: its size (100 songs) is
measured as it is, then it is grown to the larger sizes (300). Sizes smaller
than the grid's catalog (10) get a small separate catalog. Building every
catalog from seeds 0, 1, 2, ... means a reused catalog holds exactly the songs
a fresh one of that size would.

At each step the same condition is measured (5 s clips at 10 dB by default):
build time per song, hash rows in the index, match time, accuracy and false
matches, each with its n.
"""

from __future__ import annotations

import time
from pathlib import Path

from ..engine import Matcher
from .accuracy import aggregate, run_queries
from .dataset import HARD_UNKNOWN, KNOWN, UNKNOWN, CatalogBuilder, Cell, derive_seed, plan_queries, snr_label
from .latency import match_times

SCALING_STREAM = 3  # keeps scaling's queries apart from the grid's for one master seed


def run_scaling(
    sizes: list[int],
    unknown_pool: list[int],
    master_seed: int,
    db_path: str | Path,
    length_s: float = 5.0,
    snr_db: float | None = 10.0,
    n_known: int = 100,
    n_unknown: int = 100,
    n_hard: int = 10,
    warmup: int = 3,
    base: CatalogBuilder | None = None,
    base_build_s_per_song: float | None = None,
) -> list[dict]:
    """One row per catalog size.

    `base` is an existing catalog (the grid's) to measure at its own size and
    grow for larger sizes; it is left open and grown. `base_build_s_per_song`
    is how long its songs took to build. Sizes below the base's size, or all
    sizes without a base, use a separate catalog at `db_path`.
    """
    separate: CatalogBuilder | None = None
    out = []
    try:
        for size in sorted(sizes):
            if base is not None and size >= len(base.catalog_seeds):
                builder, source = base, "grid"
            else:
                separate = separate or CatalogBuilder.on_disk(db_path)
                builder, source = separate, "separate"
            before = len(builder.catalog_seeds)
            t0 = time.perf_counter()
            builder.grow_to(size)
            build_s = time.perf_counter() - t0
            added = len(builder.catalog_seeds) - before
            if added:
                per_song = build_s / added
            else:
                per_song = base_build_s_per_song if builder is base else None
            out.append({
                "catalog_songs": size,
                "catalog": source,
                "songs_added": added,
                "build_s_per_song": per_song,
                **_measure(builder, size, unknown_pool, master_seed, length_s, snr_db,
                           n_known, n_unknown, n_hard, warmup),
            })
    finally:
        if separate is not None:
            separate.catalog.conn.close()
    return out


def _measure(builder, size, unknown_pool, master_seed, length_s, snr_db, n_known, n_unknown, n_hard, warmup) -> dict:
    cell = Cell(length_s, snr_db, n_known, n_unknown, n_hard)
    queries = plan_queries(
        [cell], builder.catalog_seeds, unknown_pool, builder.hard_unknown_seeds,
        derive_seed(master_seed, SCALING_STREAM, size),
    )
    matcher = Matcher(builder.catalog)
    cells = {c["kind"]: c for c in aggregate(run_queries(matcher, builder.seed_of_track, queries))}
    known, unknown, hard = cells.get(KNOWN), cells.get(UNKNOWN), cells.get(HARD_UNKNOWN)
    return {
        "catalog_hashes": builder.catalog.index.count(),
        "collisions_so_far": len(builder.collisions),
        "length_s": length_s,
        "snr": snr_label(snr_db),
        **match_times(matcher, [q for q in queries if q.kind == KNOWN], warmup),
        "n_known": known["n_queries"] if known else 0,
        "n_correct": known["n_correct"] if known else 0,
        "accuracy": known["accuracy"] if known else None,
        "n_unknown": unknown["n_queries"] if unknown else 0,
        "n_unknown_songs": unknown["n_songs"] if unknown else 0,
        "n_false_match": unknown["n_false_match"] if unknown else 0,
        "n_songs_false_match": unknown["n_songs_false_match"] if unknown else 0,
        "false_match_rate": unknown["false_match_rate"] if unknown else None,
        "n_hard": hard["n_queries"] if hard else 0,
        "n_hard_songs": hard["n_songs"] if hard else 0,
        "n_hard_false_match": hard["n_false_match"] if hard else 0,
        "n_hard_songs_false_match": hard["n_songs_false_match"] if hard else 0,
    }
