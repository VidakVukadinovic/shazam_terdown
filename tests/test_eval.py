import json
import shutil
import subprocess
import time
from collections import Counter
from dataclasses import replace

import pytest

from shazam_mvp.cli import main as cli_main
from shazam_mvp.engine import Matcher
from shazam_mvp.eval.accuracy import (
    CORRECT,
    FALSE_MATCH,
    NO_MATCH,
    aggregate,
    by_length,
    format_false_match,
    format_rate,
    run_queries,
)
from shazam_mvp.eval.dataset import (
    HARD_UNKNOWN,
    KNOWN,
    UNKNOWN,
    UNKNOWN_SEED_START,
    CatalogBuilder,
    Cell,
    grid,
    plan_queries,
    render,
    unknown_seeds,
)
from shazam_mvp.eval.latency import summarize, time_queries
from shazam_mvp.eval import report as report_module
from shazam_mvp.eval.report import CSV_PARTS, git_state, read_csv, render_report
from shazam_mvp.eval.runner import PRESETS, plan_grid
from shazam_mvp.eval.scaling import run_scaling
from shazam_mvp.eval.thresholds import outcome_at, score_histogram, score_summary, sweep

N_SONGS = 5
TINY = grid([2, 5], [None, 0.0], n_known=4, n_unknown=4)


def run_tiny(master_seed: int = 7):
    b = CatalogBuilder()
    b.grow_to(N_SONGS)
    qs = plan_queries(TINY, b.catalog_seeds, unknown_seeds(4), b.hard_unknown_seeds, master_seed)
    return b, qs, run_queries(Matcher(b.catalog), b.seed_of_track, qs)


@pytest.fixture(scope="module")
def tiny():
    start = time.perf_counter()
    result = run_tiny()
    return result, time.perf_counter() - start


def test_tiny_grid_runs_in_a_few_seconds(tiny):
    (_, qs, rows), seconds = tiny
    assert len(rows) == len(qs) == 4 * 8
    assert seconds < 15


def test_same_seed_gives_identical_rows(tiny):
    (_, _, rows), _ = tiny
    _, _, again = run_tiny()
    assert again == rows


def test_different_master_seed_gives_different_queries(tiny):
    (b, qs, _), _ = tiny
    other = plan_queries(TINY, b.catalog_seeds, unknown_seeds(4), [], master_seed=8)
    assert other != qs


def test_clean_10s_known_clips_are_all_correct(tiny):
    (b, _, _), _ = tiny
    qs = plan_queries([Cell(10, None, n_known=10)], b.catalog_seeds, [], [], 3)
    rows = run_queries(Matcher(b.catalog), b.seed_of_track, qs)
    assert {r["seed"] for r in rows} == set(b.catalog_seeds)
    assert all(r["outcome"] == CORRECT for r in rows)


def test_unknown_songs_never_count_as_correct(tiny):
    (_, _, rows), _ = tiny
    unknown = [r for r in rows if r["kind"] == UNKNOWN]
    assert unknown and not any(r["correct"] for r in unknown)
    assert all(r["seed"] >= UNKNOWN_SEED_START for r in unknown)
    for cell in aggregate(rows):
        if cell["kind"] == UNKNOWN:
            assert cell["accuracy"] is None and cell["n_correct"] == 0
            assert cell["n_false_match"] + cell["n_no_match"] == cell["n_queries"]


def test_harness_prediction_equals_matcher(tiny):
    (b, qs, rows), _ = tiny
    m = Matcher(b.catalog)
    for q, r in zip(qs, rows):
        match = m.identify(render(q))
        assert (b.seed_of_track[match.track.id] if match else None) == r["predicted_seed"]


def test_aggregate_counts_add_up(tiny):
    (_, _, rows), _ = tiny
    cells = aggregate(rows)
    assert len(cells) == 4 * 2  # 4 grid cells x known/unknown
    assert sum(c["n_queries"] for c in cells) == len(rows)
    for c in cells:
        assert c["n_correct"] + c["n_wrong_match"] + c["n_no_match"] + c["n_false_match"] == c["n_queries"]


def test_colliding_seed_is_skipped_recorded_and_becomes_hard_unknown():
    # Seeds 6 and 14 collide on full 30 s audio (found while scoping F04).
    b = CatalogBuilder()
    assert b.add_seed(6)
    assert not b.add_seed(14)
    (c,) = b.collisions
    assert (c.seed, c.matched_seed) == (14, 6)
    assert c.top_score >= 25 and c.runner_up_score < c.top_score
    assert b.catalog_seeds == [6] and b.hard_unknown_seeds == [14]

    qs = plan_queries([Cell(30, None, n_unknown=0, n_hard=1)], b.catalog_seeds, [], b.hard_unknown_seeds, 0)
    (row,) = run_queries(Matcher(b.catalog), b.seed_of_track, qs)
    assert row["kind"] == HARD_UNKNOWN and row["outcome"] == FALSE_MATCH and not row["correct"]


def test_queries_spread_over_as_many_songs_as_possible():
    pool = unknown_seeds(100)
    qs = plan_queries([Cell(5, 10.0, n_unknown=300)], [], pool, [], 0)
    assert len(qs) == 300
    assert len({q.seed for q in qs}) == 100
    assert all(0 <= q.start_s <= 25 for q in qs)
    assert len({q.noise_seed for q in qs}) == 300


def test_known_queries_only_come_from_the_catalog():
    qs = plan_queries([Cell(3, 5.0, n_known=6, n_unknown=6, n_hard=2)], [0, 1, 2], [10_000], [], 1)
    assert {q.kind for q in qs} == {KNOWN, UNKNOWN}  # no hard pool, so no hard queries
    assert {q.seed for q in qs if q.kind == KNOWN} == {0, 1, 2}


def _row(kind, seed, outcome):
    return {"length_s": 5, "snr": "10 dB", "kind": kind, "seed": seed, "outcome": outcome,
            "correct": outcome == CORRECT}


def test_false_matches_report_distinct_songs():
    # 300 queries over 100 songs; one look-alike song false-matches 3 times.
    rows = [_row(UNKNOWN, 10_000 + i % 100, NO_MATCH) for i in range(297)]
    rows += [_row(UNKNOWN, 10_007, FALSE_MATCH)] * 3
    rows += [_row(KNOWN, 1, CORRECT)]
    known, unknown = aggregate(rows)
    assert (unknown["n_false_match"], unknown["n_songs_false_match"], unknown["n_songs"]) == (3, 1, 100)
    assert unknown["false_match_rate"] == pytest.approx(0.01)
    assert format_false_match(unknown) == "1.0% (3/300 queries, 1/100 songs)"
    assert known["n_songs_false_match"] is None
    with pytest.raises(ValueError):
        format_false_match(known)


def test_hard_unknowns_are_counts_only():
    rows = [_row(HARD_UNKNOWN, 14, FALSE_MATCH)] * 4 + [_row(HARD_UNKNOWN, 14, NO_MATCH)] * 6
    (cell,) = aggregate(rows)
    assert cell["false_match_rate"] is None and cell["no_match_rate"] is None
    assert (cell["n_false_match"], cell["n_no_match"], cell["n_songs_false_match"]) == (4, 6, 1)
    assert format_false_match(cell) == "4/10 queries, 1/1 songs"


def test_false_matches_by_clip_length_pool_all_noise_levels():
    rows = [
        {**_row(UNKNOWN, 10_001, FALSE_MATCH), "length_s": 30, "snr": "clean"},
        {**_row(UNKNOWN, 10_002, NO_MATCH), "length_s": 30, "snr": "clean"},
        {**_row(UNKNOWN, 10_001, FALSE_MATCH), "length_s": 5, "snr": "10 dB"},
        {**_row(UNKNOWN, 10_003, NO_MATCH), "length_s": 5, "snr": "0 dB"},
        {**_row(HARD_UNKNOWN, 14, FALSE_MATCH), "length_s": 30, "snr": "clean"},
    ]
    five, thirty, thirty_hard = by_length(rows)
    assert (five["length_s"], five["snr"], five["n_queries"], five["n_false_match"]) == (5, "all", 2, 1)
    assert format_false_match(thirty) == "50.0% (1/2 queries, 1/2 songs)"
    assert format_false_match(thirty_hard) == "1/1 queries, 1/1 songs"


def test_format_rate_shows_the_count():
    assert format_rate(1, 300) == "0.3% (1/300)"
    assert format_rate(0, 0) == "n/a (0/0)"


# Threshold sweep


def test_sweep_at_the_defaults_reproduces_the_accuracy_grid(tiny):
    (_, _, rows), _ = tiny
    grid_cells = {(c["length_s"], c["snr"], c["kind"]): c for c in aggregate(rows)}
    defaults = [s for s in sweep(rows) if s["is_default"]]
    assert len(defaults) == 4  # one per grid cell
    for s in defaults:
        known = grid_cells[(s["length_s"], s["snr"], KNOWN)]
        unknown = grid_cells[(s["length_s"], s["snr"], UNKNOWN)]
        assert (s["n_known"], s["n_correct"], s["accuracy"]) == (
            known["n_queries"], known["n_correct"], known["accuracy"]
        )
        assert (s["n_unknown"], s["n_false_match"], s["n_songs_false_match"]) == (
            unknown["n_queries"], unknown["n_false_match"], unknown["n_songs_false_match"]
        )


def test_sweep_outcomes_match_the_recorded_outcome_at_the_defaults(tiny):
    (_, _, rows), _ = tiny
    assert all(outcome_at(r, 25, 2.0) == r["outcome"] for r in rows)


def test_sweep_is_monotonic_in_min_aligned(tiny):
    (_, _, rows), _ = tiny
    for length, snr in {(r["length_s"], r["snr"]) for r in rows}:
        accs = [s["n_correct"] for s in sweep(rows, leads=(2.0,)) if (s["length_s"], s["snr"]) == (length, snr)]
        assert accs == sorted(accs, reverse=True)


def test_sweep_keeps_hard_unknowns_as_counts_only():
    rows = [
        {**_row(HARD_UNKNOWN, 14, FALSE_MATCH), "top_seed": 6, "top_score": 28, "runner_up_score": 14},
        {**_row(UNKNOWN, 10_001, NO_MATCH), "top_seed": 3, "top_score": 12, "runner_up_score": 9},
    ]
    for s in sweep(rows, aligned=(25, 30), leads=(2.0,)):
        assert not any(k.startswith("hard") and k.endswith("rate") for k in s)
        assert s["n_hard"] == 1 and s["n_unknown"] == 1
    at25, at30 = sweep(rows, aligned=(25, 30), leads=(2.0,))
    assert (at25["n_hard_false_match"], at30["n_hard_false_match"]) == (1, 0)


def test_score_distribution_by_kind(tiny):
    (_, _, rows), _ = tiny
    hist = score_histogram(rows)
    for length in (2, 5):
        for kind in (KNOWN, UNKNOWN):
            n = sum(h["n_queries"] for h in hist if (h["length_s"], h["kind"]) == (length, kind))
            assert n == sum(1 for r in rows if (r["length_s"], r["kind"]) == (length, kind))
    summary = {(s["length_s"], s["kind"]): s for s in score_summary(rows)}
    assert summary[(5, KNOWN)]["min"] > summary[(5, UNKNOWN)]["median"]


# Latency


def test_latency_rows_are_positive_and_never_summed(tmp_path):
    disk = CatalogBuilder.on_disk(tmp_path / "catalog.db")
    disk.grow_to(3)
    qs = plan_queries(grid([2, 5], [10.0], n_known=4, n_unknown=0), disk.catalog_seeds, [], [], 5)
    timings = time_queries(Matcher(disk.catalog), qs, warmup=2)
    assert len(timings) == len(qs)
    assert all(t["fingerprint_ms"] > 0 and t["match_ms"] > 0 for t in timings)
    rows = summarize(timings, disk.catalog.index.count())
    disk.catalog.conn.close()
    assert [r["length_s"] for r in rows] == [2, 5]
    for r in rows:
        assert r["n_queries"] == 4 and r["catalog_hashes"] > 0
        assert all(v > 0 for k, v in r.items() if k.endswith(("_median", "_p95")))
        assert not any("total" in k for k in r)


# Catalog-size scaling


def test_scaling_grows_one_catalog_and_reports_counts(tmp_path):
    def run(db):
        return run_scaling([3, 6], unknown_seeds(4), 1, db, n_known=6, n_unknown=4, n_hard=2, warmup=1)

    rows = run(tmp_path / "a.db")
    small, big = rows
    assert (small["catalog_songs"], big["catalog_songs"]) == (3, 6)
    assert (small["songs_added"], big["songs_added"]) == (3, 3)  # incremental, not rebuilt
    assert big["catalog_hashes"] > small["catalog_hashes"] > 0
    for r in rows:
        assert (r["n_known"], r["n_unknown"], r["n_unknown_songs"]) == (6, 4, 4)
        assert r["n_timed"] == 6 and 0 < r["match_ms_median"] <= r["match_ms_p95"]
        assert r["build_s_per_song"] > 0 and r["n_songs_false_match"] <= r["n_false_match"]
        assert not any(k.startswith("hard") and k.endswith("rate") for k in r)

    accuracy_fields = lambda rs: [{k: v for k, v in r.items() if not k.endswith(("_ms_median", "_ms_p95", "_per_song"))} for r in rs]
    assert accuracy_fields(run(tmp_path / "b.db")) == accuracy_fields(rows)



def test_scaling_reuses_a_base_catalog_without_changing_results(tmp_path):
    args = ([3, 6, 9], unknown_seeds(4), 1)
    kw = dict(n_known=6, n_unknown=4, n_hard=2, warmup=1)
    fresh = run_scaling(*args, tmp_path / "fresh.db", **kw)

    base = CatalogBuilder.on_disk(tmp_path / "grid.db")
    base.grow_to(6)
    reused = run_scaling(*args, tmp_path / "small.db", **kw, base=base, base_build_s_per_song=0.5)
    assert len(base.catalog_seeds) == 9  # grown in place
    base.catalog.conn.close()

    assert [(r["catalog_songs"], r["catalog"], r["songs_added"]) for r in reused] == [
        (3, "separate", 3), (6, "grid", 0), (9, "grid", 3)
    ]
    assert reused[1]["build_s_per_song"] == 0.5
    timing = ("_ms_median", "_ms_p95", "_per_song")
    same = lambda r: {k: v for k, v in r.items() if k not in ("catalog", "songs_added") and not k.endswith(timing)}
    assert [same(r) for r in reused] == [same(r) for r in fresh]


# Presets


def test_full_preset_meets_the_headline_floor_and_covers_the_spec_grid():
    full = PRESETS["full"]
    assert full.lengths == (1, 2, 3, 5, 8, 10)
    assert full.snrs == (None, 20, 10, 5, 0, -5)
    assert full.scaling_sizes == (10, 100, 300)
    cells = full.cells(n_unknown_pool=100, n_hard_pool=2)
    (headline,) = [c for c in cells if (c.length_s, c.snr_db) == (5, 10)]
    assert headline.n_known >= 200 and headline.n_unknown >= 300 and full.unknown_songs >= 100
    assert Cell(30, None, 0, 100, 2) in cells  # one full-length query per unknown and hard-unknown song
    assert len(cells) == 6 * 6 + 1


def test_a_headline_cell_below_the_floor_is_refused():
    with pytest.raises(ValueError, match="headline"):
        replace(PRESETS["full"], headline=Cell(5, 10, 200, 299, 20))
    with pytest.raises(ValueError, match="headline"):
        replace(PRESETS["full"], unknown_songs=99)


# End to end: the quick preset through the CLI

OUTPUT_FILES = {f"{p}.csv" for p in CSV_PARTS} | {"meta.json", "report.md"}


def _git(repo, *args):
    return subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@invalid", *args],
        cwd=repo, capture_output=True, text=True, check=True,
    ).stdout.strip()


def make_clean_repo(path):
    """A throwaway git repo with one committed file."""
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-q")
    (path / "tracked.txt").write_text("v1\n", encoding="utf-8")
    _git(path, "add", "tracked.txt")
    _git(path, "commit", "-q", "-m", "init")
    return path


needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


@pytest.fixture(scope="module")
def quick_run(tmp_path_factory):
    """One quick run through the CLI, stamped against a clean throwaway repo
    with its results folder inside that repo, as eval/results/ is in ours."""
    repo = make_clean_repo(tmp_path_factory.mktemp("repo"))
    out = repo / "eval" / "results" / "quick_test"
    start = time.perf_counter()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(report_module, "repo_root", lambda: repo)
        code = cli_main(["eval", "--preset", "quick", "--out", str(out)])
    return code, out, time.perf_counter() - start, repo


@needs_git
def test_git_state_sees_real_uncommitted_changes(tmp_path):
    repo = make_clean_repo(tmp_path / "repo")
    commit, dirty = git_state(repo)
    assert commit == _git(repo, "rev-parse", "HEAD") and dirty is False
    (repo / "new.txt").write_text("untracked\n", encoding="utf-8")
    assert git_state(repo) == (commit, True)
    (repo / "new.txt").unlink()
    (repo / "tracked.txt").write_text("v2\n", encoding="utf-8")
    assert git_state(repo) == (commit, True)


def test_git_state_outside_a_repo_is_unknown(tmp_path, monkeypatch):
    # Stop git searching upwards: a parent folder (e.g. the home folder) may itself be a repo.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert git_state(tmp_path) == (None, None)


@needs_git
def test_results_folder_inside_the_repo_does_not_mark_the_run_dirty(quick_run):
    _, out, _, repo = quick_run
    m = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert m["git_commit"] == _git(repo, "rev-parse", "HEAD")
    assert m["git_dirty"] is False
    assert git_state(repo)[1] is True  # the results folder is there now, untracked
    assert "(uncommitted changes)" not in (out / "report.md").read_text(encoding="utf-8").splitlines()[2]


def test_cli_quick_preset_runs_end_to_end_under_30s(quick_run):
    code, out, seconds, _ = quick_run
    assert code == 0
    assert seconds < 30
    assert {p.name for p in out.iterdir()} == OUTPUT_FILES


def test_meta_stamps_the_run(quick_run):
    _, out, _, _ = quick_run
    m = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    for key in ("git_commit", "git_dirty", "date", "preset", "master_seed", "python", "numpy", "scipy", "os", "cpu"):
        assert key in m
    assert m["preset"] == "quick" and m["master_seed"] == 0 and m["run_seconds"] > 0


def test_hard_unknowns_stay_separate_and_are_counts_only(quick_run):
    _, out, _, _ = quick_run
    queries = read_csv(out / "queries.csv")
    hard = [q for q in queries if q["kind"] == HARD_UNKNOWN]
    assert hard and {q["seed"] for q in hard} == {14}  # 14 collided with 6
    for c in read_csv(out / "cells.csv"):
        same = [q for q in queries if q["length_s"] == c["length_s"] and c["snr"] in ("all", q["snr"])]
        assert c["n_queries"] == sum(q["kind"] == c["kind"] for q in same)
        if c["kind"] == HARD_UNKNOWN:
            assert c["false_match_rate"] is None and c["no_match_rate"] is None
    collisions = read_csv(out / "collisions.csv")
    assert [(c["seed"], c["matched_seed"]) for c in collisions] == [(14, 6)]


def test_every_rate_has_its_n_and_every_false_match_its_songs(quick_run):
    _, out, _, _ = quick_run
    for name in ("cells", "sweep", "scaling"):
        rows = read_csv(out / f"{name}.csv")
        assert rows
        cols = set(rows[0])
        assert not any(c.startswith(("hard", "n_hard")) and c.endswith("rate") for c in cols)
        if name == "cells":
            assert "n_queries" in cols
            for r in rows:
                if r["kind"] != KNOWN:
                    assert r["n_songs_false_match"] is not None
        else:
            assert {"n_known", "n_unknown", "n_unknown_songs", "n_songs_false_match"} <= cols


def test_sweep_at_the_defaults_matches_the_grid_in_the_files(quick_run):
    _, out, _, _ = quick_run
    cells = {(c["length_s"], c["snr"], c["kind"]): c for c in read_csv(out / "cells.csv")}
    defaults = [s for s in read_csv(out / "sweep.csv") if s["is_default"]]
    assert defaults
    for s in defaults:
        known = cells.get((s["length_s"], s["snr"], KNOWN))
        if known:
            assert (s["n_known"], s["n_correct"]) == (known["n_queries"], known["n_correct"])
        unknown = cells[(s["length_s"], s["snr"], UNKNOWN)]
        assert (s["n_false_match"], s["n_songs_false_match"]) == (
            unknown["n_false_match"], unknown["n_songs_false_match"]
        )


def test_timings_are_positive_and_the_report_never_adds_them_up(quick_run):
    _, out, _, _ = quick_run
    for r in read_csv(out / "latency.csv"):
        assert all(r[k] > 0 for k in r if k.endswith(("_median", "_p95")))
    cold = read_csv(out / "cold_start.csv")
    assert len(cold) == 4 and all(r["median_s"] > 0 for r in cold)
    report = (out / "report.md").read_text(encoding="utf-8")
    assert "on generated audio" in report.splitlines()[0]
    assert "total" not in report.lower()
    hard_lines = [l for l in report.splitlines() if "queries" in l and "%" not in l]
    assert hard_lines  # hard-unknown counts are in the report, without a percentage


def test_report_can_be_rebuilt_from_the_files(quick_run):
    _, out, _, _ = quick_run
    assert render_report(out) == (out / "report.md").read_text(encoding="utf-8")


def test_full_preset_tops_up_the_1s_low_snr_cells_and_leaves_the_rest_alone():
    full = PRESETS["full"]
    catalog, unknown, hard = list(range(100)), unknown_seeds(100), [14, 37]
    qs = plan_grid(full, catalog, unknown, hard, master_seed=0)
    known = Counter((q.length_s, q.snr_db) for q in qs if q.kind == KNOWN)
    assert known[(1, 0)] >= 100 and known[(1, -5)] >= 100
    for (length, snr), n in known.items():
        if (length, snr) not in ((1, 0), (1, -5), (5, 10)):
            assert n == 20
    assert [q.qid for q in qs] == list(range(len(qs)))

    # Every query of the grid without top-ups is unchanged, in place.
    plain = plan_grid(replace(full, min_known=()), catalog, unknown, hard, master_seed=0)
    assert qs[: len(plain)] == plain
    assert {(q.length_s, q.snr_db, q.kind) for q in qs[len(plain):]} == {(1, 0, KNOWN), (1, -5, KNOWN)}
