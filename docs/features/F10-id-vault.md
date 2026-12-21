# F10: ID Vault turns failed matches into release-day Apple Music listens

December 2026 · draft · background: [Heavy users: why they're worth the work](../product/heavy-user-engagement.md)

---

## Executive summary

**Problem.** When Shazam can't match a song, usually an unreleased DJ track, the user hits a dead end and leaves for other sites.

**Proposal.** Offer to save the unmatched tag's fingerprint. Re-check it against every new release, and notify the user when the track comes out, with one tap to play it.

**Why now.** Song recognition is becoming a free OS feature. Shazam's edge has to come after the tag, and no competitor keeps failed tags.

**Ask.** Build the P0 scope and run an 8–12 week beta in Germany, the UK and the Netherlands. Ship if 90-day retention and Apple Music plays per user go up with no guardrail regressions.

---

## What: save what Shazam can't find, and tell the user when it's out

When Shazam can't match a song, it offers to keep it. The user taps Save, and the song's audio fingerprint goes into their ID Vault. These are usually unreleased tracks or edits heard in a DJ set. Shazam checks every new release against the vault. When the track finally comes out, the user gets a notification and can play it in one tap.

## Why: a failed match is the worst moment in the product, and no one else fixes it

A failed match is a dead end right now. You get "No result", the moment is gone, and if you really want the track you go hunting on 1001tracklists, SoundCloud or Reddit.

DJs and selectors run into this all the time, because unreleased IDs, white labels and edits aren't in any catalog. It's one of their main complaints in reviews and on r/DJs. Each of those misses is a listen Apple Music never gets, and a small reason to trust Shazam less.

What I want from this:

- Failed matches become return visits and Apple Music listens.
- Heavy users, especially session taggers, stay longer.
- Shazam gets a new signal on which unreleased tracks people want, useful for Shazam for Artists and Apple Music editorial.

Nothing on the market does this today. 1001tracklists depends on people identifying tracks by hand, and Google and SoundHound throw failed tags away.

Out of scope for v1: storing raw audio, naming tracks before they're released, a full continuous set mode, and SoundCloud or Beatport links.

## Who: DJs and selectors first, casual users second

- **Luka (primary):** a DJ or selector who tags a lot during sets, and many of his tags fail on unreleased IDs.
- **Maja (secondary):** she misses the odd song in a loud bar, or a new niche release, and would like a second chance.

## User stories

1. When a tag fails, I can save it in one tap. Once I trust the feature, I can set it to always save.
2. I can see where and when I heard each saved track.
3. I get notified when a saved track comes out and can play it straight away.
4. I can add a photo or a note to a saved track.
5. I can delete items, or turn the whole thing off, whenever I want.
6. As an artist or label, I can see demand for an unreleased track, or opt out entirely.

## How: opt-in save, fingerprint only, matched when new tracks arrive

### Flow

1. **Tag fails.** Instead of "No result", the screen says: "Couldn't find this one. It may not be out yet. Save it and we'll let you know when it's released?" The options are **Save** and **Not now**. After someone has saved three times, Shazam offers an "Always save" setting. With that on, the prompt is skipped and a small "Saved to your ID Vault" message with Undo appears instead.
2. **Library → ID Vault.** Saved tracks are grouped by night or event, each with time, place and a status: *Still looking* or *Found*.
3. **Release.** A push notification: "The track you saved at [club] on [date] is out: [Artist – Title]." Apple Music users get Play and Add to library. Spotify users get Open in Spotify, which fits our decision to keep Spotify sync. Non-subscribers see the Apple Music trial.

### Matching

Store only the fingerprint, never audio. A fingerprint can't be turned back into sound, which avoids most of the consent and copyright problems of recording in clubs.

Check the vault when new tracks enter the catalog. Each release gets looked up against all saved fingerprints, which is much cheaper than re-scanning every vault on a schedule. DJs often play tracks 3–8% faster or slower than the original, so matching needs to tolerate pitch and tempo shifts. That's P1, and coverage will be poor without it.

### Old recordings are filtered out using four signals

Most people tag recorded sets, not live ones, and those recordings can be years old. An ID from a 2019 set that still isn't out probably never will be, so it shouldn't sit in the vault. Audio alone can't tell Shazam when a set was played, so it combines four signals:

1. **The other tracks in the session.** This is the strongest signal. Most tracks in a set do match. If the newest one is from 2019, it's an old recording. If several came out in the last few weeks, it's recent.
2. **When anyone first saved this ID.** The vault keeps a first-seen date per fingerprint across all users. If it was first saved more than a year ago and still isn't out, flag it as unlikely. This signal only gets useful after launch.
3. **Where the audio comes from.** On iPhone, Shazam can identify audio playing from other apps, even through headphones. Audio coming from SoundCloud or YouTube means a recording. The microphone at a known venue late at night (opt-in location plus Shazam's concert data) means a live set.
4. **Asking the user.** When the signals disagree, one optional question: "Live set or recording?"

The 12-month expiry counts from when the set was *played*, not when it was saved. If that's already more than a year ago, Shazam doesn't save the tag and says why ("This looks like an older set, and this track hasn't come out in over a year"). A "Save anyway" link is still there. If a saved item turns out to come from an old set, it's removed and the user is told.

On the 12 months: I couldn't find public data on how long IDs take to come out. My working assumption is that if a known DJ has played a track and it isn't released within a year, it isn't coming. The beta should measure the real gap between first save and release.

### Requirements

**Exhibit 1: Scope by priority**

| Priority | Requirement |
| --- | --- |
| P0 | Save prompt on failed match; "Always save" setting offered after 3 saves |
| P0 | Fingerprint only, never raw audio |
| P0 | Vault list with time, date, optional location and status |
| P0 | New releases checked against vaulted fingerprints |
| P0 | Notification on match: Apple Music play/add, Spotify open, trial for non-subscribers |
| P0 | 12-month expiry counted from estimated set date; old sets filtered out with a "Save anyway" option |
| P0 | Delete any item or the whole vault; location is opt-in |
| P1 | Pitch and tempo tolerance up to ±8% |
| P1 | Photo or note on an item |
| P1 | Event and DJ suggested from Shazam's concert data |
| P1 | Works with Auto Shazam and offline tags |
| P2 | Vault demand dashboard and opt-out in Shazam for Artists |
| P2 | Auto-add found tracks to the Apple Music library |
| P2 | Share a saved ID so friends get notified too |

## Acceptance criteria (MVP)

- A failed match shows the save prompt within the same screen, with no extra delay to recognition.
- A saved item appears in the vault immediately, with its time and date.
- When a matching track enters the catalog, the user is notified within 24 hours.
- A tag from a set estimated to be over 12 months old isn't saved unless the user taps "Save anyway".
- Deleting an item removes its fingerprint from the server.
- No raw audio is stored at any point.

## Success is measured by save rate and release-day plays

**Exhibit 2: Metrics and placeholder targets**

Saving is opt-in, so the save rate shows how much people actually want this.

| Metric | Placeholder target |
| --- | --- |
| Save rate (failed matches the user saves) | 25% overall, 50% for session taggers |
| Notifications followed by a play within 7 days | 40% |
| Monthly vault visits among users with a saved ID | 30% |
| 90-day retention of heavy users, vault vs no vault | +5 pts |
| Apple Music trials from vault notifications | baseline at launch |
| Saved IDs matched within 12 months | baseline in beta |
| Guardrails | no regression in recognition time or app rating; false matches under 2%; notification opt-outs watched |

## A staged beta and an A/B test will prove the case before a wider launch

Opt-in beta for heavy users, session taggers first, in three markets with big electronic scenes: Germany, the UK and the Netherlands. Then an A/B test on heavy users with failed matches. Control keeps today's "No result" screen and treatment gets ID Vault. Run it for 8–12 weeks, because releases take time. It ships if treatment shows better 90-day retention and more Apple Music plays per user, with no guardrail regressions.

## The main risks are match quality and artist pushback, and both can be mitigated

**Exhibit 3: Risks and mitigations**

| Risk | Mitigation |
| --- | --- |
| Live audio doesn't match the studio release | Pitch tolerance (P1); report coverage honestly in the beta |
| Lots of IDs never come out | Clear copy ("we'll keep looking for a year"); show how many were found |
| Artists object | Opt-out, plus a demand dashboard that gives them something back |
| Notification fatigue | Bundle into a weekly digest above 3 a week |
| "Setlist stealing" stigma | Discreet UI; frame it as remembering a night, not copying a set |
| Storage cost | Fingerprints are small, but a year of them across millions of users needs costing |
| Legal | Check with Apple legal and labels on keeping fingerprints of unreleased tracks; GDPR for EU users |

## Rollout in three releases

1. **MVP:** the P0 list, beta in three markets.
2. **v1.1:** pitch tolerance, notes and photos, event detection.
3. **v2:** artist dashboard, auto-add to Apple Music, sharing, and ShazamKit access for DJ apps.

## Decisions so far

- Saving is the user's choice, with an optional "Always save".
- Spotify users get notified too.
- Items expire after 12 months, counted from when the set was played.
- Free for everyone at launch.
