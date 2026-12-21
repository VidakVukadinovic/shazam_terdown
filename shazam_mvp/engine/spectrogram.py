"""F01: spectrogram and peak picking.

A song becomes a "constellation" of time-frequency points that stand out from
their neighbourhood. Peaks are what survive noise and lossy playback: quieter
detail gets masked, the loudest local points mostly don't.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter
from scipy.signal import stft

from .audio import SAMPLE_RATE

N_FFT = 1024  # ~93 ms window, ~10.8 Hz per bin
HOP = 256  # ~23 ms per frame
FRAME_SECONDS = HOP / SAMPLE_RATE

# Neighbourhood a point must dominate to count as a peak (freq bins, frames).
PEAK_NEIGHBOURHOOD = (21, 11)
# Peaks must be this many dB above the clip's median level.
PEAK_MIN_DB_ABOVE_MEDIAN = 10.0


def spectrogram(samples: np.ndarray) -> np.ndarray:
    """Log-magnitude spectrogram in dB, shape (freq_bins, frames).

    A clip shorter than one window (~93 ms), or empty, has no frames. That
    yields no peaks and no hashes, so it ends as "no match" instead of an error.
    """
    if samples.size < N_FFT:
        return np.empty((N_FFT // 2, 0), dtype=np.float32)
    _, _, z = stft(samples, fs=SAMPLE_RATE, nperseg=N_FFT, noverlap=N_FFT - HOP, boundary=None)
    mag = np.abs(z[:-1])  # drop the Nyquist bin so there are exactly 512 bins
    return 20.0 * np.log10(mag + 1e-10)


def find_peaks(spec_db: np.ndarray) -> np.ndarray:
    """Return peaks as an (N, 2) int array of (frame, freq_bin), sorted by frame then bin."""
    if spec_db.size == 0:
        return np.empty((0, 2), dtype=np.int32)
    local_max = maximum_filter(spec_db, size=PEAK_NEIGHBOURHOOD, mode="constant", cval=-np.inf)
    floor = np.median(spec_db) + PEAK_MIN_DB_ABOVE_MEDIAN
    is_peak = (spec_db == local_max) & (spec_db > floor)
    freqs, frames = np.nonzero(is_peak)
    order = np.lexsort((freqs, frames))
    return np.stack([frames[order], freqs[order]], axis=1).astype(np.int32)
