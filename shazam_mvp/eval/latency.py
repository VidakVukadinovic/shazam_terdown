"""F04: latency, split into fingerprinting, matching and cold start.

The three are reported separately and never added together. Matching takes
milliseconds; a CLI call takes seconds, mostly interpreter start and imports.

Fingerprint and match times are taken on audio that is already rendered:
clip generation (synthesis, cutting, noise) is never inside a timing.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from scipy.io import wavfile

import shazam_mvp

from ..engine import SAMPLE_RATE, Matcher
from ..engine.fingerprint import fingerprint
from .dataset import KNOWN, CatalogBuilder, Query, render

# What each cold-start command adds over the one before it.
COLD_START = (
    ("bare interpreter", ["-c", "pass"]),
    ("import numpy, scipy.signal", ["-c", "import numpy, scipy.signal"]),
    ("CLI start (--help)", ["-m", "shazam_mvp.cli", "--help"]),
    ("CLI identify, 5 s clip", None),  # filled in with a WAV and a library
)


def time_queries(matcher: Matcher, queries: list[Query], warmup: int = 3) -> list[dict]:
    """Per query: fingerprint time and lookup + voting time, in milliseconds.

    Every clip is rendered before any timing starts. The first `warmup`
    queries are run untimed to warm caches (SQLite pages, numpy, scipy).
    """
    clips = [(q, render(q)) for q in queries]
    for _, samples in clips[:warmup]:
        matcher.identify_fingerprint(fingerprint(samples))
    out = []
    for q, samples in clips:
        t0 = time.perf_counter()
        fp = fingerprint(samples)
        t1 = time.perf_counter()
        matcher.identify_fingerprint(fp)
        t2 = time.perf_counter()
        out.append({
            "qid": q.qid,
            "length_s": q.length_s,
            "n_hashes": len(fp),
            "fingerprint_ms": (t1 - t0) * 1000,
            "match_ms": (t2 - t1) * 1000,
        })
    return out


def summarize(timings: list[dict], catalog_hashes: int) -> list[dict]:
    """Median and p95 per clip length, fingerprint and match side by side, never summed."""
    out = []
    for length in sorted({t["length_s"] for t in timings}):
        ts = [t for t in timings if t["length_s"] == length]
        fp = np.array([t["fingerprint_ms"] for t in ts])
        m = np.array([t["match_ms"] for t in ts])
        out.append({
            "length_s": length,
            "n_queries": len(ts),
            "catalog_hashes": catalog_hashes,
            "fingerprint_ms_median": float(np.median(fp)),
            "fingerprint_ms_p95": float(np.percentile(fp, 95)),
            "match_ms_median": float(np.median(m)),
            "match_ms_p95": float(np.percentile(m, 95)),
        })
    return out


def match_times(matcher: Matcher, queries: list[Query], warmup: int = 3) -> dict:
    """Lookup + voting median and p95 over `queries`, with n (used by scaling)."""
    m = np.array([t["match_ms"] for t in time_queries(matcher, queries, warmup)])
    return {
        "n_timed": int(m.size),
        "match_ms_median": float(np.median(m)),
        "match_ms_p95": float(np.percentile(m, 95)),
    }


def cold_start(repeats: int = 5, library_songs: int = 3) -> list[dict]:
    """Wall time of fresh Python processes, median over `repeats` runs each.

    The last command identifies a 5 s generated clip against a small on-disk
    library, like a real CLI call. Temporary files are removed afterwards.
    """
    root = Path(shazam_mvp.__file__).resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="f04_cold_") as tmp:
        db = Path(tmp) / "library.db"
        builder = CatalogBuilder.on_disk(db)
        builder.grow_to(library_songs)
        clip = render(Query(0, KNOWN, builder.catalog_seeds[0], 5.0, None, 9.0, 0))
        wav = Path(tmp) / "clip.wav"
        wavfile.write(wav, SAMPLE_RATE, (clip * 32767).astype(np.int16))
        builder.catalog.conn.close()

        out = []
        for what, args in COLD_START:
            if args is None:
                args = ["-m", "shazam_mvp.cli", "identify", str(wav), "--db", str(db)]
            secs = []
            for _ in range(repeats):
                t0 = time.perf_counter()
                done = subprocess.run([sys.executable, *args], cwd=root, capture_output=True)
                secs.append(time.perf_counter() - t0)
                if done.returncode not in (0, 1):  # 1 is "No match", still a full run
                    raise RuntimeError(f"{what} failed: {done.stderr.decode(errors='replace')}")
            out.append({
                "command": what,
                "n_runs": repeats,
                "median_s": float(np.median(secs)),
                "min_s": float(min(secs)),
                "max_s": float(max(secs)),
            })
        return out
