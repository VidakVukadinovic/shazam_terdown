"""F04: threshold sweep from recorded scores.

pick() reads only the top candidate's score and the runner-up's score, so each
query row from accuracy.run_queries is enough to say what any MIN_ALIGNED /
MIN_LEAD pair would have answered. Nothing is re-run here, and the defaults in
engine/voting.py are never changed: that is a product decision.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from ..engine.voting import MIN_ALIGNED, MIN_LEAD
from .accuracy import CORRECT, FALSE_MATCH, NO_MATCH, WRONG, _snr_order, aggregate
from .dataset import HARD_UNKNOWN, KNOWN, UNKNOWN

ALIGNED_GRID = tuple(range(10, 61, 5))
LEAD_GRID = (1.5, 2.0, 3.0)
SCORE_BINS = (0, 5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 150, 200, 300, 500, 1000)


def outcome_at(row: dict, min_aligned: int, min_lead: float) -> str:
    """The outcome this query would have had with these thresholds (same test as pick())."""
    top, runner_up = row["top_score"], row["runner_up_score"]
    if row["top_seed"] is None or top < min_aligned or top < min_lead * max(runner_up, 1):
        return NO_MATCH
    if row["kind"] != KNOWN:
        return FALSE_MATCH
    return CORRECT if row["top_seed"] == row["seed"] else WRONG


def sweep(
    rows: list[dict],
    aligned: tuple[int, ...] = ALIGNED_GRID,
    leads: tuple[float, ...] = LEAD_GRID,
) -> list[dict]:
    """One row per (clip length, SNR, MIN_ALIGNED, MIN_LEAD).

    Known: accuracy with n. Unknown: false-match rate with n and distinct songs.
    Hard unknown: counts only.
    """
    out = []
    for a in aligned:
        for lead in leads:
            redone = []
            for r in rows:
                o = outcome_at(r, a, lead)
                redone.append({**r, "outcome": o, "correct": o == CORRECT})
            cells: dict[tuple, dict] = defaultdict(dict)
            for c in aggregate(redone):
                cells[(c["length_s"], c["snr"])][c["kind"]] = c
            for (length, snr), kinds in cells.items():
                k, u, h = kinds.get(KNOWN), kinds.get(UNKNOWN), kinds.get(HARD_UNKNOWN)
                out.append({
                    "length_s": length,
                    "snr": snr,
                    "min_aligned": a,
                    "min_lead": lead,
                    "is_default": a == MIN_ALIGNED and lead == MIN_LEAD,
                    "n_known": k["n_queries"] if k else 0,
                    "n_correct": k["n_correct"] if k else 0,
                    "n_wrong_match": k["n_wrong_match"] if k else 0,
                    "accuracy": k["accuracy"] if k else None,
                    "n_unknown": u["n_queries"] if u else 0,
                    "n_unknown_songs": u["n_songs"] if u else 0,
                    "n_false_match": u["n_false_match"] if u else 0,
                    "n_songs_false_match": u["n_songs_false_match"] if u else 0,
                    "false_match_rate": u["false_match_rate"] if u else None,
                    "n_hard": h["n_queries"] if h else 0,
                    "n_hard_songs": h["n_songs"] if h else 0,
                    "n_hard_false_match": h["n_false_match"] if h else 0,
                    "n_hard_songs_false_match": h["n_songs_false_match"] if h else 0,
                })
    out.sort(key=lambda s: (s["length_s"], _snr_order(s["snr"]), s["min_aligned"], s["min_lead"]))
    return out


def score_histogram(rows: list[dict], bins: tuple[int, ...] = SCORE_BINS) -> list[dict]:
    """Top-score counts per (clip length, kind, bin), across all noise levels."""
    groups: dict[tuple, list[int]] = defaultdict(list)
    for r in rows:
        groups[(r["length_s"], r["kind"])].append(r["top_score"])
    edges = list(bins) + [float("inf")]
    out = []
    for (length, kind), scores in sorted(groups.items(), key=lambda g: (g[0][0], _KINDS[g[0][1]])):
        counts, _ = np.histogram(scores, bins=edges)
        for lo, hi, n in zip(edges[:-1], edges[1:], counts):
            out.append({
                "length_s": length,
                "kind": kind,
                "score_from": lo,
                "score_to": "" if hi == float("inf") else hi,  # half-open: from <= score < to
                "n_queries": int(n),
            })
    return out


def score_summary(rows: list[dict]) -> list[dict]:
    """Min, median, p95 and max top score per (clip length, kind), with n."""
    groups: dict[tuple, list[int]] = defaultdict(list)
    for r in rows:
        groups[(r["length_s"], r["kind"])].append(r["top_score"])
    out = []
    for (length, kind), scores in sorted(groups.items(), key=lambda g: (g[0][0], _KINDS[g[0][1]])):
        s = np.asarray(scores)
        out.append({
            "length_s": length,
            "kind": kind,
            "n_queries": int(s.size),
            "min": int(s.min()),
            "median": float(np.median(s)),
            "p95": float(np.percentile(s, 95)),
            "max": int(s.max()),
        })
    return out


_KINDS = {KNOWN: 0, UNKNOWN: 1, HARD_UNKNOWN: 2}

