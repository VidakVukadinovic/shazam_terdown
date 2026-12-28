"""F04: write a run to CSV, a metadata stamp, and a markdown report.

    eval/results/<preset>_<YYYY-MM-DD>/
        queries.csv  cells.csv  collisions.csv  sweep.csv  scores.csv
        latency.csv  cold_start.csv  scaling.csv  meta.json  report.md

report.md is built by reading the CSVs and meta.json back, so every number in
it comes from those files and the report can be rebuilt from a committed run.
Hard-unknown results are counts only, and latency parts are never added up.
"""

from __future__ import annotations

import csv
import json
import math
import platform
import subprocess
import sys
from collections import defaultdict
from dataclasses import asdict
from datetime import date
from pathlib import Path

import numpy as np
import scipy

import shazam_mvp

from .accuracy import format_false_match, format_rate
from .dataset import HARD_UNKNOWN, UNKNOWN
from .runner import Results, headline_counts

CSV_PARTS = ("queries", "cells", "collisions", "sweep", "scores", "latency", "cold_start", "scaling")


def default_out_dir(preset: str, day: date | None = None) -> Path:
    return Path("eval") / "results" / f"{preset}_{(day or date.today()).isoformat()}"


GitState = tuple[str | None, bool | None]  # (commit, dirty); (None, None) outside git


def write_run(
    res: Results, out_dir: str | Path, run_seconds: float | None = None, git: GitState | None = None
) -> Path:
    """Write every file of a run. `git` is the repo state from before the run
    started (see git_state); without it, the state is read here, still before
    any output exists, so a results folder inside the repo can't mark it dirty."""
    if git is None:
        git = git_state()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    parts = {
        "queries": res.queries,
        "cells": res.cells + res.by_length,  # by-length rows have snr "all"
        "collisions": res.collisions,
        "sweep": res.sweep,
        "scores": res.scores,
        "latency": res.latency,
        "cold_start": res.cold_start,
        "scaling": res.scaling,
    }
    for name, rows in parts.items():
        write_csv(out / f"{name}.csv", rows)
    (out / "meta.json").write_text(json.dumps(meta(res, run_seconds, git), indent=2), encoding="utf-8")
    (out / "report.md").write_text(render_report(out), encoding="utf-8")
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(rows[0]) if rows else []
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: "" if v is None else v for k, v in r.items()})


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return [{k: _parse(v) for k, v in r.items()} for r in csv.DictReader(f)]


def _parse(v: str):
    if v == "":
        return None
    if v in ("True", "False"):
        return v == "True"
    for cast in (int, float):
        try:
            return cast(v)
        except ValueError:
            pass
    return v


# Run stamp


def meta(res: Results, run_seconds: float | None = None, git: GitState | None = None) -> dict:
    commit, dirty = git if git is not None else git_state()
    return {
        "preset": res.preset.name,
        "date": date.today().isoformat(),
        "master_seed": res.master_seed,
        "git_commit": commit,
        "git_dirty": dirty,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "os": platform.platform(),
        "cpu": cpu_name(),
        "catalog_songs": res.catalog_songs,
        "catalog_hashes": res.catalog_hashes,
        "headline": headline_counts(res),
        "stage_seconds": res.stage_seconds,
        "run_seconds": run_seconds,
        "preset_settings": asdict(res.preset),
    }


def repo_root() -> Path:
    """The checkout the harness code runs from, whose commit a run is stamped with."""
    return Path(shazam_mvp.__file__).resolve().parent.parent


def git_state(root: str | Path | None = None) -> GitState:
    """HEAD commit and whether the tree has uncommitted or untracked changes.

    Read it before a run creates any output: a results folder inside the repo
    is itself untracked and would mark every run dirty.
    """
    root = repo_root() if root is None else Path(root)
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True
        ).stdout.strip()
        status = subprocess.run(
            ["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True, check=True
        ).stdout
        return commit, bool(status.strip())
    except (OSError, subprocess.CalledProcessError):
        return None, None


def cpu_name() -> str:
    """A readable CPU name on Windows, Linux and macOS, else platform.processor()."""
    try:
        if sys.platform == "win32":
            import winreg

            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        if sys.platform.startswith("linux"):
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
        if sys.platform == "darwin":
            return subprocess.run(
                ["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True, check=True
            ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    return platform.processor() or "unknown"


# Markdown report


def render_report(out_dir: str | Path) -> str:
    d = Path(out_dir)
    m = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    t = {name: read_csv(d / f"{name}.csv") for name in CSV_PARTS}
    cells = [c for c in t["cells"] if c["snr"] != "all"]
    lengths = [c for c in t["cells"] if c["snr"] == "all"]
    snrs = _ordered_snrs(cells)

    commit = (m["git_commit"] or "unknown")[:7] + (" (uncommitted changes)" if m["git_dirty"] else "")
    lines = [
        f"# F04 evaluation results, on generated audio ({m['preset']} preset)",
        "",
        f"Run {m['date']} · commit {commit} · master seed {m['master_seed']} · "
        f"Python {m['python']}, numpy {m['numpy']}, scipy {m['scipy']} · {m['cpu']} · {m['os']}",
        "",
        "All numbers are on generated audio (`shazam_mvp/synth.py`), which is easier than real music. "
        f"Catalog: {m['catalog_songs']} songs, {m['catalog_hashes']} hashes. "
        "Generated by `shazam-mvp eval` from the CSV files next to this report.",
        "",
    ]
    lines += _hypotheses(t, cells, m)

    lines += ["## Accuracy on known songs", "", "Correct song named, by clip length and noise. Each cell: rate (correct/n).", ""]
    lines += _pivot(cells, snrs, "known", lambda c: _rate(c["n_correct"], c["n_queries"]))
    lines += ["", "Wrong song named (wrong/n):", ""]
    lines += _pivot(cells, snrs, "known", lambda c: _rate(c["n_wrong_match"], c["n_queries"]))

    lines += ["", "## False matches on unknown songs", "",
              "A song named for a query whose song is not in the catalog. Each cell: rate (queries, distinct songs).", ""]
    lines += _pivot(cells, snrs, "unknown", _false_match)

    lines += ["", "### By clip length (all noise levels)", ""]
    rows = [[_secs(c["length_s"]), _false_match(c)] for c in lengths if c["kind"] == "unknown"]
    lines += _table(["clip", "unknown songs: false matches"], rows)
    rows = [[_secs(c["length_s"]), _false_match(c)] for c in lengths if c["kind"] == "hard_unknown"]
    if rows:
        lines += ["", "Hard unknowns (counts only):", ""]
        lines += _table(["clip", "hard unknowns: false matches"], rows)

    lines += ["", "## Hard unknowns", "",
              "Seeds skipped from the catalog because `Catalog.add` refused them as duplicates. "
              "Queried as their own set; counts only.", ""]
    if t["collisions"]:
        lines += _table(
            ["skipped seed", "matched catalog seed", "top score", "runner-up score"],
            [[c["seed"], c["matched_seed"], c["top_score"], c["runner_up_score"]] for c in t["collisions"]],
        )
        hard = [c for c in cells if c["kind"] == "hard_unknown"]
        if hard:
            lines += ["", "False matches per cell:", ""]
            lines += _pivot(cells, snrs, "hard_unknown", _false_match)
    else:
        lines += ["No seed collided in this catalog, so there are no hard-unknown queries."]

    lines += _sweep_section(t["sweep"], m)
    lines += _score_section(t["queries"])

    lines += ["", "## Latency", "",
              "Fingerprinting and lookup + voting, timed separately on audio that is already generated. "
              "They are separate steps and are not added together.", ""]
    lines += _table(
        ["clip", "n", "fingerprint median (ms)", "fingerprint p95 (ms)", "match median (ms)", "match p95 (ms)", "catalog hashes"],
        [[_secs(r["length_s"]), r["n_queries"], _ms(r["fingerprint_ms_median"]), _ms(r["fingerprint_ms_p95"]),
          _ms(r["match_ms_median"]), _ms(r["match_ms_p95"]), r["catalog_hashes"]] for r in t["latency"]],
    )
    lines += ["", "### Cold start", "", "Fresh Python processes, wall time. Each command does more than the one above it, so the differences show where the time goes.", ""]
    lines += _table(
        ["command", "runs", "median (s)", "min (s)", "max (s)"],
        [[r["command"], r["n_runs"], f"{r['median_s']:.2f}", f"{r['min_s']:.2f}", f"{r['max_s']:.2f}"] for r in t["cold_start"]],
    )

    lines += ["", "## Catalog size", ""]
    if t["scaling"]:
        s0 = t["scaling"][0]
        lines += [f"Clips: {_condition(s0['length_s'], s0['snr'])}. \"grid\" rows reuse the accuracy grid's catalog, grown in place; \"separate\" rows use a small catalog of their own. Both are built from seeds 0, 1, 2, ...", ""]
    lines += _table(
        ["songs", "catalog", "hashes", "build s/song", "match median (ms)", "match p95 (ms)", "accuracy", "false matches", "hard unknowns"],
        [[r["catalog_songs"], r["catalog"], r["catalog_hashes"], _per_song(r["build_s_per_song"]), _ms(r["match_ms_median"]),
          _ms(r["match_ms_p95"]) + f" (n={r['n_timed']})", _rate(r["n_correct"], r["n_known"]),
          _fm(r["n_false_match"], r["n_unknown"], r["n_songs_false_match"], r["n_unknown_songs"]),
          _counts(r["n_hard_false_match"], r["n_hard"], r["n_hard_songs_false_match"], r["n_hard_songs"])]
         for r in t["scaling"]],
    )
    return "\n".join(lines) + "\n"


def _hypotheses(t: dict, cells: list[dict], m: dict) -> list[str]:
    """A mechanical check of H1-H3 as written in the spec. The hypotheses are not reworded."""
    out = ["## Hypotheses", "", "Checked mechanically against the spec's wording.", ""]
    h = m["preset_settings"]["headline"]
    hl = {c["kind"]: c for c in cells if c["length_s"] == h["length_s"] and c["snr"] == _snr(h["snr_db"])}
    k, u = hl.get("known"), hl.get("unknown")
    if k and u:
        acc = k["n_correct"] / k["n_queries"]
        fm = u["n_false_match"] / u["n_queries"]
        verdict = "supported" if acc >= 0.95 and fm < 0.01 else "rejected"
        out.append(
            f"- **H1** (5 s at 10 dB: ≥ 95% identified, < 1% false matches): **{verdict}**. "
            f"Accuracy {_rate(k['n_correct'], k['n_queries'])}; false matches {_false_match(u)}, "
            f"95% upper bound {100 * _wilson_upper(u['n_false_match'], u['n_queries']):.1f}%."
        )
    else:
        out.append("- **H1**: not measured in this preset.")

    low = [c for c in cells if c["kind"] == "known" and c["length_s"] == 1 and c["snr"] in ("0 dB", "-5 dB")]
    if low:
        verdict = "supported" if all(c["n_correct"] / c["n_queries"] < 0.5 for c in low) else "rejected"
        detail = "; ".join(f"{c['snr']}: {_rate(c['n_correct'], c['n_queries'])}" for c in low)
        out.append(f"- **H2** (1 s clips at 0 dB or worse: accuracy below 50%): **{verdict}**. {detail}.")
    else:
        out.append("- **H2**: not measured in this preset (needs 1 s clips at 0 and -5 dB).")

    sc = t["scaling"]
    cli = next((r for r in t["cold_start"] if r["command"].startswith("CLI start")), None)
    if sc and cli:
        meds = [r["match_ms_median"] for r in sc]
        grows = all(b > a for a, b in zip(meds, meds[1:]))
        last = sc[-1]
        ratio = cli["median_s"] * 1000 / last["match_ms_median"]
        ok = grows and last["match_ms_median"] < 50 and ratio > 10
        out.append(
            f"- **H3** (match time grows with catalog size, < 50 ms median at the largest catalog; cold start > 10× match): "
            f"**{'supported' if ok else 'rejected'}**. Match median "
            + " → ".join(f"{_ms(r['match_ms_median'])} ms at {r['catalog_songs']}" for r in sc)
            + f" songs; CLI start {cli['median_s']:.2f} s = {ratio:.0f}× the match median at {last['catalog_songs']} songs."
        )
    out.append("")
    return out


def _sweep_section(sweep: list[dict], m: dict) -> list[str]:
    h = m["preset_settings"]["headline"]
    out = ["", "## Threshold sweep", "",
           "What each MIN_ALIGNED / MIN_LEAD pair would have answered, recomputed from the recorded top and "
           "runner-up scores. The defaults in `engine/voting.py` are unchanged.", ""]
    for length, snr, title in ((h["length_s"], _snr(h["snr_db"]), "Headline cell"), (30.0, "clean", "Full-length clean queries")):
        rows = [s for s in sweep if s["length_s"] == length and s["snr"] == snr]
        if not rows:
            continue
        out += [f"### {title}: {_condition(length, snr)}", ""]
        out += _table(
            ["MIN_ALIGNED", "MIN_LEAD", "accuracy", "false matches", "hard unknowns"],
            [[f"{s['min_aligned']}" + (" (default)" if s["is_default"] else ""), s["min_lead"],
              _rate(s["n_correct"], s["n_known"]) if s["n_known"] else "-",
              _fm(s["n_false_match"], s["n_unknown"], s["n_songs_false_match"], s["n_unknown_songs"]),
              _counts(s["n_hard_false_match"], s["n_hard"], s["n_hard_songs_false_match"], s["n_hard_songs"])]
             for s in rows],
        )
        out.append("")
    return out


def _score_section(queries: list[dict]) -> list[str]:
    groups = defaultdict(list)
    for q in queries:
        groups[(q["length_s"], q["kind"])].append(q["top_score"])
    kinds = {"known": 0, "unknown": 1, "hard_unknown": 2}
    rows = []
    for (length, kind), scores in sorted(groups.items(), key=lambda g: (g[0][0], kinds[g[0][1]])):
        s = np.asarray(scores)
        rows.append([_secs(length), kind, s.size, int(s.min()), f"{np.median(s):g}", f"{np.percentile(s, 95):g}", int(s.max())])
    return ["## Top-score distribution", "",
            "Aligned hashes of the best candidate, all noise levels together (histogram in `scores.csv`).", ""] + _table(
        ["clip", "kind", "n", "min", "median", "p95", "max"], rows)


# Formatting


def _pivot(cells: list[dict], snrs: list[str], kind: str, fmt) -> list[str]:
    by = {(c["length_s"], c["snr"]): c for c in cells if c["kind"] == kind}
    lens = sorted({c["length_s"] for c in cells if c["kind"] == kind})
    cols = [s for s in snrs if any((L, s) in by for L in lens)]
    return _table(["clip"] + cols, [[_secs(L)] + [fmt(by[(L, s)]) if (L, s) in by else "" for s in cols] for L in lens])


def _table(head: list[str], rows: list[list]) -> list[str]:
    if not rows:
        return ["(none)"]
    return ["| " + " | ".join(map(str, head)) + " |", "|" + "---|" * len(head)] + [
        "| " + " | ".join(map(str, r)) + " |" for r in rows
    ]


def _false_match(c: dict) -> str:
    """A cells.csv row: rate with queries and songs, or counts only for hard unknowns."""
    return format_false_match(c) if c["n_queries"] else "-"


def _fm(k, n, ks, ns) -> str:
    return _false_match({"kind": UNKNOWN, "n_false_match": k, "n_queries": n, "n_songs_false_match": ks, "n_songs": ns})


def _counts(k, n, ks, ns) -> str:
    return _false_match({"kind": HARD_UNKNOWN, "n_false_match": k, "n_queries": n, "n_songs_false_match": ks, "n_songs": ns})


def _rate(k, n) -> str:
    return format_rate(k, n) if n else "-"


def _per_song(v) -> str:
    return "-" if v is None else f"{v:.2f}"


def _ms(v) -> str:
    return f"{v:.2f}" if v < 10 else f"{v:.1f}"


def _secs(v) -> str:
    return f"{v:g} s"


def _condition(length, snr: str) -> str:
    return f"{_secs(length)}, clean" if snr == "clean" else f"{_secs(length)} at {snr}"


def _snr(snr_db) -> str:
    return "clean" if snr_db is None else f"{snr_db:g} dB"


def _ordered_snrs(cells: list[dict]) -> list[str]:
    return sorted({c["snr"] for c in cells}, key=lambda s: float("-inf") if s == "clean" else -float(s.split()[0]))


def _wilson_upper(k: int, n: int, z: float = 1.96) -> float:
    """Upper end of the 95% Wilson interval: how high the true rate could plausibly be."""
    if n == 0:
        return 1.0
    p = k / n
    centre = p + z * z / (2 * n)
    spread = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre + spread) / (1 + z * z / n)
