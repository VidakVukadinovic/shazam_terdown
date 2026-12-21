"""F01: audio input. Everything is converted to mono float32 at one sample rate."""

from __future__ import annotations

from math import gcd
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

# 11,025 Hz keeps everything up to ~5.5 kHz, where most of the energy that
# survives a phone mic and a noisy room lives, and halves the work of 22 kHz.
SAMPLE_RATE = 11_025


def to_mono_float(samples: np.ndarray) -> np.ndarray:
    """Convert integer or float PCM, mono or multichannel, to mono float32 in [-1, 1]."""
    x = np.asarray(samples)
    if np.issubdtype(x.dtype, np.integer):
        x = x.astype(np.float32) / float(np.iinfo(x.dtype).max)
    else:
        x = x.astype(np.float32)
    if x.ndim == 2:
        x = x.mean(axis=1)
    return x


def resample(samples: np.ndarray, from_rate: int, to_rate: int = SAMPLE_RATE) -> np.ndarray:
    if from_rate == to_rate:
        return samples.astype(np.float32, copy=False)
    g = gcd(from_rate, to_rate)
    return resample_poly(samples, to_rate // g, from_rate // g).astype(np.float32)


def load_audio(path: str | Path) -> np.ndarray:
    """Read a WAV file and return mono float32 samples at SAMPLE_RATE."""
    rate, data = wavfile.read(str(path))
    return resample(to_mono_float(data), rate)
