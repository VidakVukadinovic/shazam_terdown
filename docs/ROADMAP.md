# Roadmap

Each feature follows the same loop: **spec (what / why / how + acceptance criteria) → build → measure → decide**.
Specs live in `docs/features/NN-name.md`. Commits use the prefixes `docs(fNN)`, `feat(fNN)`, `test(fNN)` and `eval(fNN)`.

Status: ⬜ not started · 🟨 in progress · ✅ done

## Phase 0: Framing (product docs)

| # | Deliverable | Output | Status |
|---|---|---|---|
| 0.1 | Repo setup, README, roadmap | `README.md`, `docs/ROADMAP.md` | ✅ |
| 0.2 | Product teardown: problem, user jobs, personas, journey, business model | `docs/product/teardown.md` | ⬜ |
| 0.3 | Metrics framework: North Star, funnel (open → listen → match → action), guardrails | `docs/product/metrics.md` | ⬜ |
| 0.4 | User research: 5 short interviews on how people identify songs | `docs/research/interviews.md` | ⬜ |
| 0.5 | Heavy-user case: business model, sizing, competitors, journey, personas, RICE | `docs/product/heavy-user-engagement.md` | 🟨 |

## Phase 1: Core engine

| # | Feature | Why it matters | Status |
|---|---|---|---|
| F01 | Audio input and spectrogram (`shazam_mvp/engine/audio.py`, `spectrogram.py`) | Turns sound into something we can match | ✅ |
| F02 | Fingerprinting (peak constellation → hashes, `fingerprint.py`) | Holds up under noise; compact enough to search fast | ✅ |
| F03 | Matching engine (SQLite hash index + offset voting, `index.py`, `matcher.py`) | The core promise: name the song | ✅ |
| F04 | Evaluation harness (accuracy against clip length and noise level; latency) ([spec](features/F04-evaluation-harness.md)). Harness built and measured on generated audio; next: the real-recording check | Gives measured evidence for every later product decision | 🟨 |

## Phase 2: Product features

| # | Feature | Product trade-off | Status |
|---|---|---|---|
| F05 | Time to result | Speed against accuracy: when is it confident enough to answer? | ⬜ |
| F06 | No-match handling and offline queue | Graceful failure, and keeping the user who has no signal | ⬜ |
| F07 | Match history | Retention: a reason to come back | ⬜ |
| F08 | Post-match action (open in streaming service) | Monetisation via referrals | ⬜ |
| F09 | Demo UI (Streamlit) | Makes the product testable by real users | ⬜ |
| F10 | ID Vault: save unfound tags, notify on release ([PRD](features/F10-id-vault.md)); backend (P0) in `shazam_mvp/vault/` | Turns failed matches into return visits and Apple Music listens | 🟨 |

## Phase 3: Strategy and wrap-up

| # | Deliverable | Output | Status |
|---|---|---|---|
| 3.1 | RICE-prioritised backlog of features not built | `docs/strategy/prioritisation.md` | ⬜ |
| 3.2 | A/B test design (e.g. auto-listen on app open): hypothesis, metric, sample size | `docs/strategy/experiment.md` | ⬜ |
| 3.3 | Decision log | `docs/decisions/` | ⬜ |
| 3.4 | Retrospective: what worked, what I'd change, what I learned | `docs/retrospective.md` | ⬜ |

## Milestones

- **CV-ready:** Phase 0 and Phase 1 done, with measured accuracy and latency in the README.
- **Complete:** all phases done, with a demo GIF in the README.
