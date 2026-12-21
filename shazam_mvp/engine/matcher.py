"""F03: offset voting.

Random hash collisions scatter across many deltas. The true song stacks its
hashes on a single delta. So the score of a candidate is the height of its
tallest delta bin, and a match needs both enough aligned hashes and a clear
lead over the runner-up.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .fingerprint import Fingerprint, fingerprint
from .index import Catalog, Track
from .spectrogram import FRAME_SECONDS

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


@dataclass(frozen=True)
class Match:
    track: Track
    score: int
    offset_seconds: float  # where in the track the clip starts


class Matcher:
    def __init__(self, catalog: Catalog, min_aligned: int = MIN_ALIGNED, min_lead: float = MIN_LEAD):
        self.catalog = catalog
        self.min_aligned = min_aligned
        self.min_lead = min_lead

    def identify_fingerprint(self, fp: Fingerprint) -> Match | None:
        best = pick(score_candidates(*self.catalog.index.lookup(fp)), self.min_aligned, self.min_lead)
        if best is None:
            return None
        track = self.catalog.get(best.item_id)
        return Match(track, best.score, max(best.delta, 0) * FRAME_SECONDS)

    def identify(self, samples: np.ndarray) -> Match | None:
        """Name the track in `samples`, or return None for "no match"."""
        return self.identify_fingerprint(fingerprint(samples))
