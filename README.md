# Shazam, Decomposed

A product teardown of Shazam, rebuilt feature by feature as a working audio-recognition MVP.

Every feature is documented from three angles before any code is written:

- **What**: the capability, as the user experiences it
- **Why**: the user problem, the business reason, and the metric it should move
- **How**: the technical approach, trade-offs, and alternatives rejected

Each spec then ships as its own set of commits, so the history reads as a product development log: spec → build → measure → decide.

## Why this project

Shazam solves one job almost perfectly: *"What is this song playing right now?"* It is a useful case study because the product, the business model, and the core technology are tightly linked. The speed and accuracy of matching is the experience. This repo looks at the product decisions behind that experience and tests them on a working rebuild.

## What's inside

| Area | Contents |
|---|---|
| Product framing | Problem statement, user jobs, personas, user journey, business model |
| User research | Short interviews on how people identify songs today |
| Metrics | North Star metric, funnel, and guardrail metrics |
| Feature specs | One what / why / how document per feature, with acceptance criteria |
| Engine | Python audio fingerprinting and matching (spectrogram peaks → hashes → offset voting) |
| Evaluation | Measured accuracy and latency across clip length and noise level |
| Strategy | RICE-prioritised roadmap, A/B test design, decision log, retrospective |

## Run it

```bash
pip install -e '.[dev]'
pytest -q

shazam-mvp add --db library.db --title "Song" --artist "Artist" song.wav
shazam-mvp identify --db library.db clip.wav
```

The engine lives in `shazam_mvp/engine/`: WAV in, spectrogram peaks, peak-pair hashes, a SQLite hash index, and offset voting to pick the track. Tests run on generated audio (`shazam_mvp/synth.py`), so no music is needed or stored.

### ID Vault

When a tag finds no match, the ID Vault ([spec](docs/features/F10-id-vault.md)) can save its fingerprint, never the audio, and notify the user when the track is released. It's a library in `shazam_mvp/vault/` with no UI yet:

```python
from datetime import datetime, timezone
from shazam_mvp import synth
from shazam_mvp.engine import Catalog, connect, fingerprint
from shazam_mvp.vault import TagContext, VaultService, add_release

conn = connect("demo.db"); catalog, vault = Catalog(conn), VaultService(conn)
user = vault.add_user("spotify")
song = synth.song(200)                                  # an ID that isn't out yet
fp = fingerprint(synth.clip(song, 10.0, 5.0))           # the failed tag
ctx = TagContext(datetime.now(timezone.utc), venue_is_live=True)
print(vault.on_failed_tag(user.id, fp, ctx).message)    # the save prompt
vault.save(user.id, fp, ctx)                            # user taps Save
_, notes = add_release(catalog, vault, "Night Drive", "Nora", song)
print(notes[0].text, notes[0].links)                    # release-day notification
```

## Measured results (on generated audio)

From the official F04 run on 28 Dec 2026 ([full report](eval/results/full_2026-12-28/report.md), [spec](docs/features/F04-evaluation-harness.md)). Machine: an 11th Gen Intel Core i7-1195G7 laptop running Windows 11, with Python 3.14.7. The catalog holds 100 generated songs, and unknown queries come from 100 other generated songs.

| Measure | Result |
|---|---|
| Accuracy, 5 s clips at 10 dB SNR | 100.0% (200/200) |
| False matches, 5 s clips at 10 dB SNR (songs not in the catalog) | 4.3% (13/300 queries, 10/100 songs) |
| Accuracy, 1 s clips at 0 dB SNR | 49.0% (49/100) |
| Median match time (lookup + voting) at 10 / 100 / 300 songs | 4.1 / 19.3 / 85.8 ms (100 queries each) |
| Cold start of the CLI (`shazam-mvp --help`) | 2.03 s (median of 5 runs) |

### What we learned

- **H1 was rejected.** The matcher named every known 5 s clip correctly, but it also named a song for 13 of 300 clips of songs that aren't in the catalog. For a music-ID product a wrong answer is worse than "no match". A stricter threshold would remove those false matches: at `MIN_ALIGNED` 45 the 5 s cell has none (0/300). But it would also cut 1 s accuracy at 0 dB from 49/100 to 14/100. So the threshold stays at 25 until it has been checked on real recordings.
- **H3 was rejected.** Match time grows with catalog size and passed the 50 ms target at 300 songs (85.8 ms). It gets profiled before F05 (time to result). Starting the CLI still takes far longer than one lookup.
- **H2 was supported.** One second of noisy audio is usually too little: 49/100 correct at 0 dB and 22/100 at −5 dB.

### Limits

- Generated songs have no reverb or mastering, and they can resemble each other (six catalog seeds were refused as near-duplicates). So both accuracy and false matches may differ on real music. Every number above is on generated audio until the real-recording check.
- H2 is borderline: 49/100 is one query below the 50% line.
- Timing isn't stable on this laptop yet. Two full runs with identical queries measured the 300-song median at 41.8 ms ([first run](eval/results/full_2026-12-28_first/scaling.csv), replaced) and 85.8 ms (official). The accuracy and false-match counts were identical in both.

### Reproduce

```bash
shazam-mvp eval --preset full --seed 0
```

This writes `eval/results/full_<date>/` (CSV files, `meta.json` and `report.md`). The official run took 635 s on the machine above.

## Status

Work in progress. See [docs/ROADMAP.md](docs/ROADMAP.md) for the plan and current progress.
Only measured numbers are reported here. No figures are estimated in advance.

## Data and licensing

The reference library uses only royalty-free or self-recorded audio. No copyrighted music is stored in this repository.
Shazam is a trademark of Apple Inc. This is an independent educational project, not affiliated with or endorsed by Apple.
