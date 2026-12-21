# F10: ID Vault (PRD)

Dec 21, 2026 · Draft v0 · Background: [Why heavy-user engagement matters for Shazam](../product/heavy-user-engagement.md)

## 1. Summary

When Shazam can’t identify a song, usually an unreleased track or an exclusive edit played in a DJ set, it offers to save the song’s audio fingerprint to the user’s **ID Vault**. Shazam keeps checking new releases against the vault. When the song comes out, the user gets a notification with one tap to play or save it in Apple Music.

## 2. Problem

- A failed match is a dead end today. The user gets an error, the moment is lost, and they leave for 1001tracklists, SoundCloud or Reddit to hunt for the track.
- DJs and selectors hit this most: unreleased IDs, white labels and edits aren’t in any catalog (user research, 21 Dec).
- Every lost tag is a lost future listen in Apple Music, and a reason for heavy users to trust Shazam less.

## 3. Goals and non-goals

**Goals**

1. Turn failed matches into return visits and Apple Music listens.
2. Raise engagement and retention among heavy users, especially session taggers.
3. Create a new demand signal for unreleased music for Shazam for Artists and Apple Music editorial.

**Non-goals (v1)**

- Recording or storing raw audio.
- Identifying unreleased tracks *before* release (for example by crowdsourcing names like 1001tracklists).
- Full continuous set mode. That’s a separate feature, though ID Vault should work with Auto Shazam.
- Linking to SoundCloud or Beatport.

## 4. Target users

- **Primary: Luka, the session tagger.** A DJ or selector tagging many tracks during sets. Many of his tags fail on unreleased IDs.
- **Secondary: Maja, the frequent tagger.** She occasionally fails to match in noisy places or on new, niche songs and would like a second chance.

## 5. User stories

1. As a DJ, when Shazam can’t identify a track, I want the option to save it in one tap so I don’t lose it, and to choose “always save” once I trust it.
2. As a DJ, I want to see where and when I heard each saved ID (club, date, DJ), so I remember the moment.
3. As a user, I want a notification when a saved track is released, with one tap to play it in Apple Music.
4. As a user, I want to add a photo or note to a saved ID.
5. As a user, I want to see, delete or turn off my vault at any time.
6. As an artist or label, I want to see how much demand my unreleased track has, and opt out if I want it kept secret.

## 6. Requirements

| Priority | Requirement |
| --- | --- |
| P0 | On a failed match, offer “Save to ID Vault” (user’s choice); saved as fingerprints, never raw audio. After 3 saves, offer an “Always save unfound tags” setting |
| P0 | Vault list in the Library: time, date, optional location, status (“Still looking” / “Found”) |
| P0 | Each new catalog release is checked against vaulted fingerprints |
| P0 | Push notification and in-app badge on a match, with Play in Apple Music and Add to library |
| P0 | Saved items expire after 12 months, and the user can delete any item or the whole vault |
| P0 | Location and event context are opt-in |
| P1 | Matching that tolerates pitch and tempo shifts of ±8% |
| P1 | Add a photo or note to an item |
| P1 | Event and DJ suggested automatically from Shazam’s concert data |
| P1 | Works with Auto Shazam and with offline tags |
| P2 | Artist and label dashboard in Shazam for Artists showing vault demand, with an opt-out |
| P2 | “Pre-add”: a found track is added to the user’s Apple Music library automatically |
| P2 | Share a vaulted ID with friends, who get notified too |

## 7. User flow

1. **Tag fails** → instead of “No result”, the screen asks: “Couldn’t find this one. It may not be out yet. Save it and we’ll tell you when it’s released?” Buttons: Save to ID Vault, and Not now. After saving: Add note or photo. Users who turned on “Always save” skip the question and see “Saved to your ID Vault” with Undo.
2. **Library → ID Vault tab** → a list of saved IDs grouped by night or event. Each row shows a waveform thumbnail, time, place, and the status “Still looking”.
3. **Match found** → push notification: “The track you saved at \[club\] on \[date\] is out: \[Artist – Title\]. Play in Apple Music.”
4. **Tap** → the song plays in Apple Music, or a free-trial offer appears for non-subscribers. The vault item moves to “Found”.

## 8. Success metrics

Because saving is opt-in, the save rate itself is a key signal of demand.

| Type | Metric | Target (placeholder) |
| --- | --- | --- |
| North star | Vault matches that lead to an Apple Music play within 7 days | 40% of notified users |
| Engagement | Users who open the vault at least once a month | 30% of users with a saved ID |
| Retention | 90-day retention of heavy users with the vault vs without | +5 points |
| Revenue | Apple Music trial starts from vault notifications | Track from launch |
| Coverage | Share of vaulted IDs matched within 12 months | Baseline to be set in beta |
| Guardrails | Time to recognition, false-match rate (target under 2%), notification opt-out rate, app rating | No regression |
| Adoption | Save rate: share of failed matches the user chooses to save | 25% overall, 50% for session taggers |

## 9. Experiment plan

- **Beta:** an opt-in beta for heavy users (session taggers first), in 3 markets with strong electronic music scenes, for example Germany, the UK and the Netherlands.
- **A/B test:** heavy users with failed matches are split 50/50. Control sees today’s “No result” screen; treatment gets ID Vault. Run for 8 to 12 weeks, since releases take time.
- **Success:** treatment shows higher 90-day retention and more Apple Music plays per user, with no guardrail regression.

## 10. Technical and legal considerations

- **Storage:** fingerprints are small, but keeping them for 12 months across millions of users needs a cost estimate.
- **Matching:** re-checking at catalog ingestion (new release → search the vault) is cheaper than re-scanning every vault item.
- **Privacy:** fingerprints can’t be turned back into audio. Location is opt-in, and the feature needs clear consent copy. Check GDPR for EU users.
- **Rights:** confirm with Apple legal and labels that keeping fingerprints of unreleased tracks is acceptable, and support artist opt-outs.

### Live set or old recording?

Most session taggers listen to *recorded* sets, often months or years old. An ID from a 2019 recording that is still unreleased will probably never come out, so it shouldn’t sit in the vault. Audio alone can’t tell Shazam when a set was played, so it combines four signals:

1. **Other songs in the same session (strongest).** In a DJ session most tracks *do* match. If the newest matched track came out years ago, the set is probably an old recording. If several matched tracks came out in the last few weeks, it’s probably recent.
2. **First-seen date across all users.** The vault records the first time anyone saved a fingerprint. If the same ID was first saved more than 12 months ago and is still unreleased, it’s flagged as unlikely to come out. This signal grows stronger after launch.
3. **Where the sound comes from.** On iPhone, Shazam can identify songs playing in other apps, even through headphones. Audio from SoundCloud or YouTube on the device points to a recording. Microphone audio late at night at a known venue (opt-in location plus Shazam’s concert data) points to live.
4. **Ask when unsure.** One optional tap: “Live set or recording?”

**Rules**

- The 12-month clock starts at the *estimated date the set was played*, not the date the user saved it.
- If the estimate is already more than 12 months old, Shazam doesn’t save the tag and says why: “This looks like an older set. This track hasn’t been released in over a year and probably won’t be.” A “Save anyway” link remains.
- Saved items whose set turns out to be old are removed automatically, and the user is told why.

**Why 12 months:** no public data shows how long DJ IDs take to come out; label promo practice only says forthcoming tracks have an agreed release date. Assumption: if a known DJ has played a track and it isn’t out within 12 months, it never will be. The beta should measure the real time from first save to release and adjust.

## 11. Risks

| Risk | Mitigation |
| --- | --- |
| Live audio doesn’t match the studio release | Pitch-tolerant matching (P1); report coverage honestly in beta |
| Many IDs never release, users feel let down | Clear “we’ll look for 12 months” copy; show the share of found items |
| Artists object | Opt-out and a demand dashboard that gives them value |
| Too many notifications | Bundle matches into a weekly digest if more than 3 a week |
| “Setlist stealing” stigma | Discreet UI; position it as remembering a moment, not copying |

## 12. Rollout

1. **MVP (P0 only):** vault, re-matching and notifications. Beta in 3 markets.
2. **v1.1:** pitch tolerance, notes and photos, event detection.
3. **v2:** artist dashboard, pre-add to Apple Music, sharing, ShazamKit access for DJ apps.

## 13. Open questions

1. Decided (21 Dec): saving is the user’s choice. Shazam offers to save each unfound tag, with an optional “Always save” setting.
2. Decided: yes, Spotify users get notified too, with a link to open the track in Spotify (in line with keeping Spotify sync).
3. Decided: 12 months, counted from when the set was played, with old recordings filtered out (see section 10).
4. Decided: ID Vault launches free for everyone.
