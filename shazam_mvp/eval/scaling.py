"""F04: how lookup time and accuracy change with catalog size.

One catalog is grown in steps (e.g. to 10, then 100, then 300 songs), so the
largest build is paid for once. At each step the same condition is measured
(5 s clips at 10 dB by default): build time per added song, hash rows in the
index, match time, accuracy and false matches, each with its n.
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
) -> list[dict]:
    builder = CatalogBuilder.on_disk(db_path)
    out = []
    try:
        for size in sorted(sizes):
            before = len(builder.catalog_seeds)
            t0 = time.perf_counter()
            builder.grow_to(size)
            build_s = time.perf_counter() - t0
            added = len(builder.catalog_seeds) - before

            cell = Cell(length_s, snr_db, n_known, n_unknown, n_hard)
            queries = plan_queries(
                [cell], builder.catalog_seeds, unknown_pool, builder.hard_unknown_seeds,
                derive_seed(master_seed, SCALING_STREAM, size),
            )
            matcher = Matcher(builder.catalog)
            cells = {c["kind"]: c for c in aggregate(run_queries(matcher, builder.seed_of_track, queries))}
            known, unknown, hard = cells.get(KNOWN), cells.get(UNKNOWN), cells.get(HARD_UNKNOWN)
            timed = match_times(matcher, [q for q in queries if q.kind == KNOWN], warmup)
            out.append({
                "catalog_songs": size,
                "songs_added": added,
                "build_s_per_song": build_s / added if added else None,
                "catalog_hashes": builder.catalog.index.count(),
                "collisions_so_far": len(builder.collisions),
                "length_s": length_s,
                "snr": snr_label(snr_db),
                **timed,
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
            })
    finally:
        builder.catalog.conn.close()
    return out

