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

## Status

Work in progress. See [docs/ROADMAP.md](docs/ROADMAP.md) for the plan and current progress.
Results will be reported here once they are measured. No figures are estimated in advance.

## Data and licensing

The reference library uses only royalty-free or self-recorded audio. No copyrighted music is stored in this repository.
Shazam is a trademark of Apple Inc. This is an independent educational project, not affiliated with or endorsed by Apple.
