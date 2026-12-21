"""Core recognition engine: spectrogram (F01), fingerprints (F02), matching (F03)."""

from .audio import SAMPLE_RATE, load_audio
from .fingerprint import Fingerprint, fingerprint
from .index import Catalog, DuplicateTrackError, HashIndex, Track, connect
from .matcher import Match, Matcher

__all__ = [
    "SAMPLE_RATE",
    "load_audio",
    "Fingerprint",
    "fingerprint",
    "Catalog",
    "DuplicateTrackError",
    "HashIndex",
    "connect",
    "Track",
    "Match",
    "Matcher",
]
