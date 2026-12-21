# Shazam should turn heavy users' tags into Apple Music listens, starting with failed matches

December 2026 · draft · leads into [F10: ID Vault](../features/F10-id-vault.md)

---

## Executive summary

**Situation.** Shazam has 300M+ monthly users and handles more than 1B recognitions a month. It makes no money directly. Its value to Apple comes from sending people to Apple Music, plus data and ecosystem lock-in.

**Complication.** Most tags end on the result screen. Users identify the song and leave in under 30 seconds, so the step that creates value, a listen or a trial, rarely happens. Meanwhile Google is building song recognition into Android for free, so recognition alone is no longer a moat.

**Recommendation.** Focus on heavy users, who make up a minority of users but most of the intent. Win the moment after the tag, and the moment the tag fails. Three moves:

1. **Fix the basics.** Stop losing tags and fix Spotify sync. Trust comes first.
2. **Make the next step light.** Add a skippable post-tag card and a weekly recap that lead into Apple Music.
3. **Lead with ID Vault.** Save unmatched tags and notify users when the track is released. Nobody else does this, and it turns the product's worst moment into a reason to come back.

**Prize.** Roughly $8M–97M a year in added Apple Music lifetime revenue, with a base case of about $32M. Retention, ticket and data upside come on top.

---

## 1. Shazam earns through Apple Music, not through the app itself

Shazam has had no ads or paid tier since Apple bought it in 2017 for about $400M. Apple Music sign-ups are the main lever. Everything else is indirect or strategic.

**Exhibit 1: Where Shazam's value goes**

| Stream | Mechanism | Weight |
| --- | --- | --- |
| Apple Music sign-ups | Every result links to Apple Music; extended free trials; $11.99/month in the US | Primary |
| Apple Music retention | Tags sync to the "My Shazam Tracks" playlist | Indirect |
| Concert tickets | Listings and ticket links for tagged artists | Minor |
| Data | Early hit detection; feeds charts, editorial, Shazam for Artists | Strategic |
| Ecosystem | Built into Control Center, Siri, macOS | Strategic |
| ShazamKit | Recognition API; Apple pays affiliates for new Apple Music sign-ups | Strategic |

*Source: Productmint; Apple Developer; Digital Music News. Apple does not disclose Shazam revenue, so the weights are my estimates.*

## 2. The value leaks between the tag and the next action

Acquisition and activation are solved: Shazam is preinstalled and the first tag usually works. The losses come later, in retention and revenue.

**Exhibit 2: AARRR funnel for heavy users**

| Stage | Status | Issue |
| --- | --- | --- |
| Acquisition | Strong | Preinstalled, in Control Center |
| Activation | Strong | First tag works |
| Retention | **Weak** | Users tag often but rarely revisit what they tagged |
| Referral | Unused | Heavy users are natural tastemakers, but sharing is buried |
| Revenue | **Weak** | Most tags end on the result screen |

**Exhibit 3: Where the journey breaks**

| Stage | Frequent tagger | Session tagger | Break point |
| --- | --- | --- | --- |
| Hears a song | Shop, car, TV | Club, record shop, a mix | Short moment |
| Tags | Control Center, widget | Repeated tags, Auto Shazam | Repeated taps in loud rooms |
| Result | Reads the title and leaves | Moves to the next tag | **Biggest drop-off** |
| Next step | Sometimes opens a streaming app | Wants the exact remix | Wrong version, or not in catalog |
| Later | Rarely opens the library | Rebuilds the list elsewhere | Tags forgotten |

## 3. Heavy users are the right segment because they carry most of the intent

A user counts as heavy if they hit either bar: tags per week or session length. The thresholds are placeholders until there's real data.

**Exhibit 4: Two heavy-user segments**

| | Frequent tagger ("Maja") | Session tagger ("Luka") |
| --- | --- | --- |
| Definition | 10+ tags a week | 5+ tags or 10+ min in one sitting |
| Who | Casual listener: shops, bars, car | DJ, selector, mix digger |
| Job to be done | "Catch it before it ends, find it later" | "Give me the tracklist so I can buy the exact versions" |
| Behaviour | In and out in under 30 seconds | Tags track after track |
| Main pains | Lost tags, broken Spotify sync, clutter | Misses on live audio, unreleased IDs, no DJ-platform links |
| Goes next to | Apple Music, Spotify, YouTube | Beatport, SoundCloud, 1001tracklists |

*Source: desk research across app store reviews, r/DJs, UX studies and market reports. Single reviews are anecdotes. The under-30-second median and the 4.8 vs 1.5 rating gap still need checking.*

Three implications:

- Reliability comes before new features.
- Frequent taggers won't accept clutter, so anything new has to be skippable.
- Session taggers leave because Shazam fails them, which is the gap ID Vault fills.

## 4. Recognition is becoming a commodity, so the edge has to come after the tag

**Exhibit 5: Competitive landscape**

| Product | Ahead of Shazam on | Behind Shazam on |
| --- | --- | --- |
| Google Circle to Search / hum to search | Preinstalled on Android, humming, audio inside other apps | No library, no follow-up |
| Pixel Now Playing | No tap needed | Pixel only, weak on niche tracks |
| SoundHound | Humming, live lyrics | Ads, ratings, streaming links |
| YouTube Music | Instantly playable, deep remix catalog | Slower, locked to YouTube Music |
| SoundCloud | Underground depth | No recognition |

*Source: Best for Android; Apple Support.*

Shazam already passes tags to Spotify, through account sync to a "My Shazam Tracks" playlist. Users value that, so it stays. The aim is to make the next step inside Shazam worth taking, not to block other apps.

## 5. Three moves rise to the top, and ID Vault leads on strategy

**Exhibit 6: Initiatives ranked by RICE**

| Initiative | Reach | Impact | Conf. | Effort | RICE |
| --- | --- | --- | --- | --- | --- |
| Post-tag card into Apple Music | 20M | 2 | 70% | 3 | 9.3M |
| Fix lost tags and Spotify sync | 30M | 1 | 80% | 3 | 8.0M |
| Weekly "your Shazams" recap | 15M | 1.5 | 60% | 2 | 6.8M |
| Share card | 10M | 0.5 | 50% | 1 | 2.5M |
| Concert alerts | 8M | 1 | 50% | 2 | 2.0M |
| Smart library (place and time) | 10M | 1 | 60% | 4 | 1.5M |
| **ID Vault** | 5M | 2 | 50% | 5 | 1.0M |
| Set mode with timestamped tracklist | 3M | 2 | 50% | 4 | 0.75M |

*Reach is heavy users per quarter; impact is on a 0.25–3 scale; effort is in person-months. All values are placeholders.*

RICE favours the first three. I'm still putting ID Vault forward as the lead feature, for three reasons:

- No competitor offers it.
- It fixes the worst moment in the product.
- It's the clearest way to win the DJ segment.

The other two moves run alongside it. Spec: [F10](../features/F10-id-vault.md).

## 6. Even conservative assumptions justify the investment

**Exhibit 7: Added Apple Music revenue per year**

| Driver | Low | Base | High |
| --- | --- | --- | --- |
| Monthly users | 300M | 300M | 300M |
| Heavy-user share | 5% | 10% | 15% |
| Not yet on Apple Music | 75% | 75% | 75% |
| Extra yearly conversion | +0.5 pt | +1 pt | +2 pt |
| Revenue / subscriber / month | $8 | $8 | $8 |
| Average lifetime | 18 mo | 18 mo | 18 mo |
| **New subscribers / year** | **56k** | **225k** | **675k** |
| **Lifetime revenue / year** | **~$8M** | **~$32M** | **~$97M** |

*Source: user count from AHA Music; price from Digital Music News. All other drivers are assumptions.*

The base case is about 8% of Shazam's purchase price, every year. Retention, tickets and data are excluded.

## 7. Success should be measured on listens, not time in app

- **North star:** weekly recognitions followed by an Apple Music listen within 24 hours.
- **Supporting:** tag-to-action rate, library revisits, trials from Shazam, trial-to-paid rate, 90-day retention of Shazam-sourced subscribers.
- **Guardrails:** time to recognition, match success rate, app rating.

---

## Appendix

**A. Problem framing (CIRCLES)**

- **Comprehend:** most tags produce nothing.
- **Identify the customer:** heavy users, in two segments.
- **Report needs:** remember, listen later, find the exact version, hear about gigs.
- **Cut:** focus on the post-tag and failed-tag moments.
- **List solutions:** Exhibit 6.
- **Evaluate:** speed must never regress, and anything new is optional.
- **Summarize:** a tag should start something.

**B. Integrations today:**
- Apple Music: playback, sync, playlists and trial.
- Spotify: account sync and open in app.
- YouTube Music, Amazon, Deezer, Audiomack: open in app, iOS only.
- SoundCloud: none, though third-party tools like Soundiiz fill the gap.

**C. ShazamKit:** catalog matching, custom catalogs (for example DJ sets), read and write access to the user's Shazam library, on Apple platforms and Android.

**D. Decisions so far:**
- A heavy user is defined by tags per week *or* session length.
- Spotify sync stays.
- Public data only.
- ID Vault is the lead feature.

**E. Sources**

- [Productmint: Shazam business model](https://productmint.com/shazam-business-model-how-does-shazam-make-money/)
- [Hypebot: Apple Music and Shazam report record growth (Jan 2026)](https://www.hypebot.com/hypebot/2026/01/apple-music-and-shazam-report-record-growth.html)
- [Apple Newsroom: Shazam hits 100 billion recognitions (Nov 2024)](https://www.apple.com/gq/newsroom/2024/11/shazam-hits-100-billion-song-recognitions/)
- [AHA Music: music recognition statistics](https://aha-music.com/music-recognition-statistics)
- [Apple Support: Shazam with Apple Music, Spotify and more](https://support.apple.com/HT210237)
- [Spotify Community: Shazam and Spotify](https://community.spotify.com/t5/FAQs/Shazam-and-Spotify/ta-p/5162078)
- [Soundiiz: Shazam to SoundCloud](https://soundiiz.com/tutorial/shazam-to-soundcloud)
- [Apple Developer: ShazamKit](https://developer.apple.com/shazamkit)
- [Digital Music News: Apple Music price increase (Jul 2026)](https://www.digitalmusicnews.com/2026/07/17/apple-music-price-increase-2026/)
- [Best for Android: music recognition apps compared](https://bestforandroid.com/music-recognition-apps/)
