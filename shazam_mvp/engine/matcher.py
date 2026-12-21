"""F03: identify a clip against the catalog using offset voting (see voting.py)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .fingerprint import Fingerprint, fingerprint
from .index import Catalog, Track
from .spectrogram import FRAME_SECONDS
from .voting import MIN_ALIGNED, MIN_LEAD, pick, score_candidates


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
