"""F04: accuracy and false-match grid.

Each query goes through the same lookup -> score_candidates -> pick steps as
Matcher.identify_fingerprint, with the matcher's thresholds. The top and
runner-up scores are recorded too: pick() reads nothing else, so a threshold
sweep can re-apply any MIN_ALIGNED / MIN_LEAD to these rows without new lookups.
"""

from __future__ import annotations

from collections import defaultdict

from ..engine import Matcher
from ..engine.fingerprint import fingerprint
from ..engine.voting import pick, score_candidates
from .dataset import HARD_UNKNOWN, KNOWN, SONG_SECONDS, UNKNOWN, Query, render, snr_label

CORRECT = "correct"
WRONG = "wrong_match"  # known query, wrong song named
NO_MATCH = "no_match"
FALSE_MATCH = "false_match"  # unknown query, some song named anyway


def run_query(matcher: Matcher, seed_of_track: dict[int, int], q: Query,
              song_seconds: float = SONG_SECONDS) -> dict:
    cands = score_candidates(*matcher.catalog.index.lookup(fingerprint(render(q, song_seconds))))
    best = pick(cands, matcher.min_aligned, matcher.min_lead)
    predicted = seed_of_track[best.item_id] if best else None
    if best is None:
        outcome = NO_MATCH
    elif q.kind == KNOWN:
        outcome = CORRECT if predicted == q.seed else WRONG
    else:
        outcome = FALSE_MATCH
    return {
        "qid": q.qid,
        "kind": q.kind,
        "seed": q.seed,
        "length_s": q.length_s,
        "snr": snr_label(q.snr_db),
        "start_s": q.start_s,
        "noise_seed": q.noise_seed,
        "predicted_seed": predicted,
        "top_seed": seed_of_track[cands[0].item_id] if cands else None,
        "top_score": cands[0].score if cands else 0,
        "runner_up_score": cands[1].score if len(cands) > 1 else 0,
        "outcome": outcome,
        "correct": outcome == CORRECT,
    }


def run_queries(matcher: Matcher, seed_of_track: dict[int, int], queries: list[Query],
                song_seconds: float = SONG_SECONDS) -> list[dict]:
    """One row per query, in qid order. Queries are run grouped by song so
    each song is synthesised once while it is in the cache."""
    order = sorted(queries, key=lambda q: (q.seed, q.qid))
    rows = [run_query(matcher, seed_of_track, q, song_seconds) for q in order]
    return sorted(rows, key=lambda r: r["qid"])


def _rate(k: int, n: int) -> float | None:
    return k / n if n else None


def aggregate(rows: list[dict]) -> list[dict]:
    """One row per (clip length, SNR, query kind), with counts and rates.

    Known: accuracy, wrong-match and no-match rates. Unknown: false-match and
    no-match rates, plus how many different songs false-matched (false matches
    cluster on a few look-alike songs). Hard-unknown: counts only, every rate
    None, because the set is too small for percentages. Rates that don't apply
    are None.
    """
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        groups[(r["length_s"], r["snr"], r["kind"])].append(r)
    out = []
    for (length, snr, kind), rs in groups.items():
        n = len(rs)
        count = {o: sum(r["outcome"] == o for r in rs) for o in (CORRECT, WRONG, NO_MATCH, FALSE_MATCH)}
        known = kind == KNOWN
        rates = kind != HARD_UNKNOWN
        out.append({
            "length_s": length,
            "snr": snr,
            "kind": kind,
            "n_queries": n,
            "n_songs": len({r["seed"] for r in rs}),
            "n_correct": count[CORRECT],
            "n_wrong_match": count[WRONG],
            "n_no_match": count[NO_MATCH],
            "n_false_match": count[FALSE_MATCH],
            "n_songs_false_match": None if known else len({r["seed"] for r in rs if r["outcome"] == FALSE_MATCH}),
            "accuracy": _rate(count[CORRECT], n) if known else None,
            "wrong_match_rate": _rate(count[WRONG], n) if known else None,
            "no_match_rate": _rate(count[NO_MATCH], n) if rates else None,
            "false_match_rate": _rate(count[FALSE_MATCH], n) if rates and not known else None,
        })
    kind_order = {KNOWN: 0, UNKNOWN: 1, HARD_UNKNOWN: 2}
    out.sort(key=lambda c: (c["length_s"], _snr_order(c["snr"]), kind_order[c["kind"]]))
    return out


def by_length(rows: list[dict]) -> list[dict]:
    """aggregate() over all noise levels, one row per (clip length, kind).

    MIN_ALIGNED doesn't grow with query length, so false matches are worth
    reading by length. The SNR column says "all".
    """
    return aggregate([{**r, "snr": "all"} for r in rows])


def _snr_order(label: str) -> float:
    if label == "all":
        return float("-inf")
    """Clean first, then from least to most noise (20 dB ... -5 dB)."""
    return float("-inf") if label == "clean" else -float(label.split()[0])


def format_rate(k: int, n: int) -> str:
    """A rate with its count, e.g. '0.3% (1/300)'."""
    return f"{100 * k / n:.1f}% ({k}/{n})" if n else "n/a (0/0)"


def format_false_match(cell: dict) -> str:
    """An unknown cell's false matches, e.g. '1.0% (3/300 queries, 1/100 songs)'.

    Hard-unknown cells get counts only: '4/10 queries, 1/1 songs'.
    """
    k, n = cell["n_false_match"], cell["n_queries"]
    counts = f"{k}/{n} queries, {cell['n_songs_false_match']}/{cell['n_songs']} songs"
    if cell["kind"] == HARD_UNKNOWN:
        return counts
    if cell["kind"] != UNKNOWN:
        raise ValueError("false matches apply to unknown and hard-unknown queries only")
    return f"{100 * k / n:.1f}% ({counts})" if n else f"n/a ({counts})"
