"""F02: fingerprints from peak pairs.

Each peak (the anchor) is paired with a few peaks shortly after it. A pair is
hashed from (anchor freq, target freq, time gap), which does not depend on
where in the song the clip starts. The anchor's time is kept next to the hash
so matching can check that the hashes line up in time (F03).

Only these hashes are ever stored, never audio. They can't be turned back into
sound, which is what makes ID Vault (F10) workable.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .spectrogram import find_peaks, spectrogram

FAN_OUT = 10  # targets paired with each anchor
MIN_DT = 1  # frames
MAX_DT = 63  # frames, ~1.5 s; fits in 6 bits
MAX_DF = 100  # bins, ~1 kHz either side of the anchor

FREQ_BITS = 9  # 512 bins
DT_BITS = 6


@dataclass(frozen=True)
class Fingerprint:
    """Hashes and the anchor frame each one came from, as parallel arrays."""

    hashes: np.ndarray  # uint32
    offsets: np.ndarray  # int32, frames

    def __len__(self) -> int:
        return int(self.hashes.size)


def pack_hash(f1: np.ndarray, f2: np.ndarray, dt: np.ndarray) -> np.ndarray:
    return (
        (f1.astype(np.uint32) << (FREQ_BITS + DT_BITS))
        | (f2.astype(np.uint32) << DT_BITS)
        | dt.astype(np.uint32)
    )


def unpack_hash(h: int) -> tuple[int, int, int]:
    dt = h & ((1 << DT_BITS) - 1)
    f2 = (h >> DT_BITS) & ((1 << FREQ_BITS) - 1)
    f1 = h >> (FREQ_BITS + DT_BITS)
    return f1, f2, dt


def hashes_from_peaks(peaks: np.ndarray) -> Fingerprint:
    f1s, f2s, dts, offs = [], [], [], []
    n = len(peaks)
    for i in range(n):
        t1, f1 = peaks[i]
        paired = 0
        for j in range(i + 1, n):
            t2, f2 = peaks[j]
            dt = t2 - t1
            if dt < MIN_DT:
                continue
            if dt > MAX_DT:
                break
            if abs(int(f2) - int(f1)) > MAX_DF:
                continue
            f1s.append(f1)
            f2s.append(f2)
            dts.append(dt)
            offs.append(t1)
            paired += 1
            if paired >= FAN_OUT:
                break
    if not f1s:
        return Fingerprint(np.empty(0, np.uint32), np.empty(0, np.int32))
    return Fingerprint(
        pack_hash(np.array(f1s), np.array(f2s), np.array(dts)),
        np.array(offs, dtype=np.int32),
    )


def fingerprint(samples: np.ndarray) -> Fingerprint:
    """Samples (mono float32 at SAMPLE_RATE) to a fingerprint."""
    return hashes_from_peaks(find_peaks(spectrogram(samples)))
