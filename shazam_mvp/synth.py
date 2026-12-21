"""Generated audio for tests, demos and evaluation.

The repo never stores music (see README), so test "songs" are synthesised from
a seed: random melodies and chords with harmonics and drum-like noise hits.
Different seeds give different songs; the same seed always gives the same one.
"""

from __future__ import annotations

import numpy as np

from .engine.audio import SAMPLE_RATE


def _note(freq: float, n: int, rng: np.random.Generator) -> np.ndarray:
    t = np.arange(n) / SAMPLE_RATE
    tone = np.zeros(n, dtype=np.float32)
    for k, amp in enumerate((1.0, 0.5, 0.3, 0.15), start=1):
        if freq * k < SAMPLE_RATE / 2:
            tone += amp * np.sin(2 * np.pi * freq * k * t + rng.uniform(0, 2 * np.pi))
    attack = min(n, int(0.01 * SAMPLE_RATE))
    env = np.exp(-3.0 * t / max(t[-1], 1e-3))
    env[:attack] *= np.linspace(0, 1, attack)
    return (tone * env).astype(np.float32)


def song(seed: int, seconds: float = 30.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(seconds * SAMPLE_RATE)
    out = np.zeros(n, dtype=np.float32)
    root = rng.uniform(110, 220)
    scale = root * 2 ** (np.array([0, 2, 3, 5, 7, 8, 10, 12, 14, 15, 17, 19, 20, 22, 24]) / 12)
    beat = int(rng.uniform(0.11, 0.16) * SAMPLE_RATE)
    pos = 0
    while pos < n:
        length = beat * int(rng.integers(1, 4))
        seg = min(length, n - pos)
        for _ in range(int(rng.integers(1, 4))):  # 1-3 voices at once
            out[pos : pos + seg] += _note(float(rng.choice(scale)), seg, rng)[:seg] * rng.uniform(0.3, 1.0)
        if rng.random() < 0.4:  # drum-like noise burst
            hit = min(int(0.03 * SAMPLE_RATE), seg)
            out[pos : pos + hit] += rng.normal(0, 0.4, hit).astype(np.float32) * np.linspace(1, 0, hit)
        pos += length
    return (out / np.max(np.abs(out)) * 0.9).astype(np.float32)


def clip(samples: np.ndarray, start_s: float, seconds: float) -> np.ndarray:
    a = int(start_s * SAMPLE_RATE)
    return samples[a : a + int(seconds * SAMPLE_RATE)].copy()


def add_noise(samples: np.ndarray, snr_db: float, seed: int = 0) -> np.ndarray:
    """Add white noise so the signal-to-noise ratio is `snr_db`."""
    rng = np.random.default_rng(seed)
    p_signal = float(np.mean(samples**2))
    p_noise = p_signal / (10 ** (snr_db / 10))
    noisy = samples + rng.normal(0, np.sqrt(p_noise), samples.size).astype(np.float32)
    return noisy.astype(np.float32)
