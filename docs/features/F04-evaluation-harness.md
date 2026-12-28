# F04: Evaluation harness, so every number we quote is measured

December 2026 · harness built, measured on generated audio; real recordings next

---

## What: a repeatable benchmark for accuracy, false matches and latency

A package, `shazam_mvp/eval/`, and a `shazam-mvp eval` command. Together they build a seeded dataset of generated songs, run query clips through the matcher and write the results to `eval/results/`. The same seed always gives the same accuracy numbers.

## Why: we have no measured numbers, and later decisions depend on them

- The README and CV may only quote measured numbers. Right now there are none.
- `voting.py` says `MIN_ALIGNED = 25` and `MIN_LEAD = 2.0` were picked by hand and that "F04 re-tunes these properly". This is already visible: while scoping this spec, the full 30 s audio of generated song 14 scored 28 aligned hashes against song 6 (runner-up 14). That passes both thresholds, so `Catalog.add` rejected song 14 as a duplicate. The fixed `MIN_ALIGNED` doesn't grow with query length.
- F05 (time to result) needs accuracy against clip length. F10 P1 (tempo tolerance) needs a baseline to beat.

## Questions it answers

1. **Accuracy by clip length × noise.** Lengths 1, 2, 3, 5, 8 and 10 s, crossed with clean, 20, 10, 5, 0 and −5 dB SNR. The catalog is generated songs, and each query starts at a random offset.
2. **False-match rate.** Queries from songs *not* in the catalog that still return a song. A wrong answer is worse than "no match" for a music-ID product, so this is always reported next to accuracy and never folded into it. Known queries are split into correct, wrong song and no match.
   - **Hard unknowns.** Seeds skipped from the catalog because they collided with a catalog song are queried as their own set. Their results are reported on their own and never mixed into the main false-match rate. The set is small, so it's shown as counts only, never as percentages (e.g. "4/10 queries, 1/1 songs false-matched").
   - **Long queries.** `MIN_ALIGNED` doesn't grow with query length, so unknown and hard-unknown songs are also queried as full 30 s clean clips. False matches are reported by clip length.
3. **Score distributions and threshold trade-off.** Top-score histograms for known vs unknown queries, plus a sweep of `MIN_ALIGNED` × `MIN_LEAD` showing accuracy against false-match rate. `pick()` only reads the top two candidates, so the runner records the top track, top score and runner-up score per query, and the sweep re-applies thresholds without re-running lookups. **Changing the defaults is a product decision Vido makes after seeing the data. The harness never changes them.** One possible matcher change is a `MIN_ALIGNED` that grows with query length. It will be decided after the sweep and the real-recording check, and isn't part of F04.
4. **Latency, as separate numbers.** These are never summed into one figure. Today matching takes milliseconds while a CLI call takes 2–4 s, mostly startup, so mixing them would mislead.
   - fingerprinting time per query (median, p95)
   - lookup + voting time per query (median, p95)
   - cold start of a CLI process (Python + numpy/scipy import), measured as subprocess wall time

   Fingerprinting and lookup + voting are timed on audio that's already rendered. Clip generation (synthesis, cutting, noise) is never part of a timing.
5. **Catalog size.** Lookup latency and accuracy at 10, 100 and 300 songs, with 5 s clips at 10 dB. The 100-song point reuses the accuracy grid's own catalog, which is then grown to 300, so no song is built twice. The 10-song point uses a small separate catalog. Every catalog is built from seeds 0, 1, 2, …, so a reused catalog holds exactly what a fresh one would, and scaling runs last so it can't change any grid result.

**Sample size.** "Under 1% false matches" can't be shown with a few dozen queries. The 5 s / 10 dB cell gets at least 300 unknown queries from at least 100 different songs, and at least 200 known queries. The 1 s cells at 0 dB and −5 dB (the H2 cells) get at least 100 known queries each. They had 20 at first, and a trial run showed n = 20 was too small to judge H2. Their extra queries come from a separate seeded stream and are appended, so every other query in the grid is unchanged. Other cells can use fewer. Every rate is shown next to its query count (e.g. `0.3% (1/300)`). False matches tend to cluster on a few songs that resemble a catalog song, so each false-match rate also shows how many different songs false-matched (e.g. `1.0% (3/300 queries, 1/100 songs)`).

## How

- **`eval/dataset.py`:** the catalog is seeds 0..N−1 (30 s songs). Unknown songs come from a disjoint range (10 000+). Queries take a random start, a given length and noise via `synth.add_noise`, with a separate noise seed per query. Everything derives from one master seed. If a catalog seed collides with an earlier one (as song 14 did), the builder skips it and takes the next seed. Each skip is recorded with the seed, the catalog song it matched, the top score and the runner-up score, and the skipped song joins the hard-unknown set.
- **`eval/accuracy.py`:** per-query rows, aggregated per grid cell.
- **`eval/latency.py`, `eval/report.py`:** timing, plus a CSV and generated markdown writer.
- **CLI:** `shazam-mvp eval --preset quick` runs a tiny grid for CI and tests. `shazam-mvp eval --preset full` runs the full grid. Output goes to `eval/results/<preset>_<date>/`: `queries.csv`, `cells.csv`, `collisions.csv`, `sweep.csv`, `scores.csv`, `latency.csv`, `cold_start.csv`, `scaling.csv`, `meta.json` and `report.md`. Only full runs are committed.
- **Master seed:** 0, for the full run and every rerun of it.
- **Time budget:** if the full run goes over 20 minutes, queries in the other cells are cut first. The 5 s / 10 dB cell keeps its sample size.
- **Run stamp:** every run records git commit (and dirty flag), date, Python, numpy and scipy versions, CPU, master seed and grid.
- **Charts (optional):** matplotlib in an optional `[eval]` extra, never a core dependency. Core stays numpy + scipy.

**Honesty note.** Generated audio is easier than real music: clean synthetic tones, no reverb, no mastering. Every number is labelled **"on generated audio"** until the real-recording check (planned for 27 Dec, not done yet, and next on the roadmap). Real audio stays out of git, with a manifest listing each source URL and licence.

## Hypotheses (to confirm or reject, not results)

These stay as written whatever the data shows. A rejected hypothesis is reported as rejected, not reworded.

- **H1:** 5 s clips at 10 dB SNR are identified ≥ 95% of the time, with < 1% false matches on unknown songs.
- **H2:** Accuracy falls below 50% for 1 s clips at 0 dB or worse. The score needs more hashes than a 1 s noisy clip yields.
- **H3:** Lookup + voting time grows with catalog size but stays under 50 ms (median) at 300 songs. Cold start is over 10× the match time.

## Results and decisions

Official run: `shazam-mvp eval --preset full --seed 0` on 28 Dec 2026, at commit `ce6d7e5` with a clean tree. Results are in [`eval/results/full_2026-12-28/`](../../eval/results/full_2026-12-28/report.md). It ran on an 11th Gen Intel Core i7-1195G7 laptop with Windows 11 and Python 3.14.7, with a catalog of 100 generated songs. All numbers are on generated audio.

**Two full runs.** The final code was run in full twice on 28 Dec, both with master seed 0. The first run, at `c2a890f`, was replaced because its stamp wrongly said the tree was dirty. The harness read git status after creating its own results folder inside the repo, which `ce6d7e5` fixes. The official run is the rerun. The two runs' query, cell, collision, sweep and score files are byte-identical, so every accuracy and false-match count is the same in both. Only the timings differ. (A sizing trial on 23 Dec used an earlier preset, and none of its numbers are used here.)

**Verdicts**

- **H1: rejected.** At 5 s and 10 dB, accuracy was 100.0% (200/200), but false matches on unknown songs were 4.3% (13/300 queries, 10/100 songs), with a 95% upper bound of 7.3%. The hypothesis needs < 1%.
- **H2: supported, but borderline.** At 1 s, accuracy was 49.0% (49/100) at 0 dB and 22.0% (22/100) at −5 dB. Both are below 50%, but 49/100 is one query under the line.
- **H3: rejected in the official run.** The median match time was 4.1 ms at 10 songs, 19.3 ms at 100 and 85.8 ms at 300 (100 timed queries each), above the 50 ms limit. CLI start (2.03 s, median of 5) is 24× the 300-song median, so that half held. In the replaced first run ([`scaling.csv`](../../eval/results/full_2026-12-28_first/scaling.csv)), the 300-song median was 41.8 ms and H3 passed. With identical queries, that gap comes from the machine, not the code.

**Other findings**

- Known queries never named the wrong song: 0 wrong matches across all 1,060 known queries.
- False matches come from clips of all lengths except 1 s. Full-length 30 s clean queries false-matched 4/100 queries (4/100 songs).
- Six catalog seeds collided with earlier songs and became hard unknowns. As full 30 s clean clips, they false-matched 3/6 queries (3/6 songs).
- Sweep at `MIN_LEAD` 2.0: raising `MIN_ALIGNED` to 45 removes every false match in the 5 s / 10 dB cell (0/300 queries) and keeps accuracy at 200/200. But it cuts 1 s / 0 dB accuracy from 49/100 to 14/100.

**Decisions**

- `MIN_ALIGNED` stays at 25 (and `MIN_LEAD` at 2.0) until the real recordings have been measured. Any new or length-dependent threshold is then checked on a new master seed.
- Match time gets profiled before F05, and every timing comparison is measured before and after in the same session. The 300-song median differed by about 2× between two runs on the same day, so timings from different sessions can't be compared.

## Acceptance criteria

- The same master seed gives identical accuracy, false-match and sweep numbers on a rerun. Timings are allowed to differ. **Met:** the two full runs on 28 Dec gave byte-identical query, cell, collision, sweep and score files.
- `--preset quick` runs in under 30 s and is covered by a test. **Met, but fragile:** the test passes, but on this laptop the quick run sits close to 30 s and the test has failed intermittently when the machine runs slow.
- `--preset full` finishes in under 20 minutes on Vido's laptop (raised from 15 before the first committed run, for headroom). If it doesn't, queries outside the 5 s / 10 dB cell are cut and this spec says how. **Met:** the official run took 635 s.
- The 5 s / 10 dB cell has at least 300 unknown queries from at least 100 songs and at least 200 known queries. The 1 s cells at 0 dB and −5 dB have at least 100 known queries each. Every rate is shown with its query count, and every false-match rate also with its distinct-song count. Hard-unknown results are counts only. **Met:** 200 known and 300 unknown queries from 100 songs in the 5 s / 10 dB cell, and 100 known queries in each 1 s cell at 0 dB and −5 dB.
- Latency numbers never include clip generation. **Met:** clips are generated before any timer starts.
- Known, unknown and hard-unknown queries are reported separately. A known query counts as correct only when the predicted track is the source song. **Met.**
- The README quotes only numbers that appear in a committed `eval/results/` file, labelled "on generated audio". **Met:** the README's numbers come from the official run, except the first run's 300-song median (41.8 ms), which shows the timing spread. That run was replaced, and its `scaling.csv` is committed in `eval/results/full_2026-12-28_first/` for that purpose only.

## Follow-ups outside F04

- **Match time growing with catalog size.** Profile and fix it before F05 (time to result), using the committed full run as the baseline. It's an engine change, so it's out of F04's scope.
- **A length-dependent `MIN_ALIGNED`.** Decide after the real-recording check. Check any new threshold on a new master seed, not on seed 0, so it isn't tuned to the queries it was chosen on.

## Out of scope

Real recordings (the next check), tempo and pitch shift, and changing the matching defaults.
