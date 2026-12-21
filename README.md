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

## Status

Work in progress. See [docs/ROADMAP.md](docs/ROADMAP.md) for the plan and current progress.
Results will be reported here once they are measured. No figures are estimated in advance.

## Data and licensing

The reference library uses only royalty-free or self-recorded audio. No copyrighted music is stored in this repository.
Shazam is a trademark of Apple Inc. This is an independent educational project, not affiliated with or endorsed by Apple.
