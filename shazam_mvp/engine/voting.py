"""F03: offset voting.

Random hash collisions scatter across many deltas. The true song stacks its
hashes on a single delta. So the score of a candidate is the height of its
tallest delta bin, and a match needs both enough aligned hashes and a clear
lead over the runner-up.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

# On the generated library, unknown songs peak at ~16 aligned hashes and a
# 3 s clip at -5 dB SNR still scores ~40. F04 re-tunes these properly.
MIN_ALIGNED = 25
MIN_LEAD = 2.0


@dataclass(frozen=True)
class Candidate:
    item_id: int
    score: int  # aligned hashes
    delta: int  # frames


def score_candidates(item_ids: np.ndarray, deltas: np.ndarray) -> list[Candidate]:
    """Best aligned-hash count per item, highest first.

    A clip rarely starts exactly on a frame boundary, so the true delta can
    split across two neighbouring bins; adjacent bins are counted together.
    """
    if item_ids.size == 0:
        return []
    out = []
    for item in np.unique(item_ids):
        d = deltas[item_ids == item]
        lo = d.min()
        counts = np.bincount(d - lo)
        pair = counts.copy()
        pair[:-1] += counts[1:]
        best = int(pair.argmax())
        out.append(Candidate(int(item), int(pair[best]), int(best + lo)))
    out.sort(key=lambda c: c.score, reverse=True)
    return out


def pick(candidates: list[Candidate], min_aligned: int, min_lead: float) -> Candidate | None:
    if not candidates or candidates[0].score < min_aligned:
        return None
    runner_up = candidates[1].score if len(candidates) > 1 else 0
    if candidates[0].score < min_lead * max(runner_up, 1):
        return None
    return candidates[0]
