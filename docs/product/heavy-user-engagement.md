# Heavy users: why they're worth the work

December 2026 · draft · leads into [F10: ID Vault](../features/F10-id-vault.md)

Frameworks used: CIRCLES for the problem, AARRR to find the leak, RICE to rank ideas. Public data only.

## The problem

People open Shazam, get the song name and leave. That's the product working as designed, but it also means most recognitions go nowhere. Nobody plays the song, saves it or subscribes to anything, and for Apple that next step is where the value is.

I don't think "more time in app" is the right goal. Shazam is a utility, and padding out the session would only make it slower. What I want is for more tags to turn into something: a listen, a save, a trial. I'm starting with heavy users because they tag the most and care the most about music.

## How Shazam makes money

It doesn't make money directly. Shazam has had no ads or paid tier since Apple bought it in 2017 for roughly $400M. Apple doesn't report Shazam revenue, so this table is my reading of where the value goes:

| Stream | How | Weight |
| --- | --- | --- |
| Apple Music sign-ups | Every result links to Apple Music, and Shazam regularly offers extended free trials. US price is $11.99/month. | Main lever |
| Apple Music retention | Tags sync to a "My Shazam Tracks" playlist, one more reason to keep paying | Indirect |
| Concert tickets | Listings and ticket links for artists you've tagged | Small |
| Data | Tag data spots hits early. It feeds Shazam charts, Apple Music editorial and Shazam for Artists. | Strategic |
| Ecosystem | Built into Control Center, Siri and macOS | Strategic |
| ShazamKit | Recognition API for other apps; Apple pays affiliates for new Apple Music sign-ups | Strategic |

Before Apple, Shazam ran ads, sold a paid app (Encore) and took referral fees from Spotify, Deezer and others.

For scale: 300M+ monthly users, 100B recognitions by November 2024, and more than 1B a month in 2025.

## What we'd gain

- **Apple Music conversion** is the real business case. Heavy users already show strong music intent, and they see the Apple Music button many times a week.
- **Lower churn**, but mostly on the Apple Music side. Shazam itself is free and preinstalled, so losing a Shazam user costs little. Losing a paying subscriber costs a lot.
- **More songs found** is a good leading indicator. It isn't the goal.

There are smaller wins too: better chart and artist data, more ticket clicks, and a stronger habit at a time when Google is building recognition into Android.

## Who counts as a heavy user

A user counts if they hit either bar. These thresholds are my placeholders until there's real data:

- **Frequent taggers:** 10+ tags a week. They come back often, but each visit is short.
- **Session taggers:** 5+ tags or 10+ minutes in one sitting. These are mostly DJs, selectors and people digging through mixes or record shops. They have the most intent and hit the edges of the catalog most often.

## Where Shazam sends people today

| Service | Integration |
| --- | --- |
| Apple Music | Full playback, auto-sync to "My Shazam Tracks", add to any playlist, free trial offer |
| Spotify | Account link with auto-sync to a "My Shazam Tracks" playlist, plus Open in Spotify |
| YouTube Music, Amazon, Deezer, Audiomack | Open in app only (iOS) |
| SoundCloud | Nothing built in. Third-party tools like Soundiiz can copy the library over. |

As far as I can find, Shazam doesn't feed Spotify's or Apple Music's recommendations directly. My guess is that it does indirectly, because synced tags end up in a playlist and streaming apps learn from playlists.

So for heavy users who sync to Spotify, Shazam does the discovery and Spotify gets the listen. I'm keeping Spotify sync because users like it. The plan is to make the next step inside Shazam worth taking, not to block anything.

SoundCloud matters for DJs, since that's where remixes, edits and unreleased tracks live. A SoundCloud integration probably isn't something Apple would do. The underlying need is "I tagged a remix, let me find and keep that exact version", and that can be solved inside Shazam.

## Competitors

| Product | Better than Shazam at | Worse at |
| --- | --- | --- |
| Google Circle to Search / hum to search | Preinstalled on Android, works on humming and audio inside other apps | Results are a search page, with no library and no follow-up |
| Pixel Now Playing | Background recognition with no tap at all | Pixel only, weak on new and niche tracks |
| SoundHound | Humming, live lyrics | Ads, lower ratings, weak streaming links |
| YouTube Music | A match is instantly playable; remixes and live versions in the catalog | Slower; only useful if you already use YouTube Music |
| SoundCloud | Underground catalog depth | No recognition at all |

Recognition is turning into a free OS feature. What Shazam has that the others don't is everything after the tag: the library, sync, Apple Music and concerts. That's the part worth investing in.

## Journey

| Stage | Frequent tagger | Session tagger | Where it breaks |
| --- | --- | --- | --- |
| Hears a song | Shop, car, TV | Club, record shop, a mix | The moment is short |
| Tags | Control Center, widget, Siri | Opens the app and tags again and again, or uses Auto Shazam | Repeated taps in loud rooms |
| Result | Reads the title and leaves | Moves on to the next tag | **Biggest drop-off: nothing happens next** |
| Next step | Sometimes opens Apple Music or Spotify | Wants the exact remix or edit | Wrong version, or not in the catalog |
| Later | Rarely opens the library | Rebuilds the list in DJ software or SoundCloud | Tags get forgotten |

## Personas

These come from a desk-research pass over app store reviews, r/DJs threads, UX studies and market reports. Single reviews are anecdotes. A few headline numbers need checking before anyone quotes them: the under-30-second median session, and the 4.8/5 usability score against 1.5/5 on Trustpilot.

**Maja, frequent tagger.** She tags in shops, bars and the car. Her job to be done: "Catch the song before it ends, and let me find it later in my music app." She's in and out in under 30 seconds. She wants speed, Auto Shazam, reliable sync and a clean screen. What bothers her: tags lost from Control Center or offline, Spotify sync breaking, the app filling up with tickets, lyrics and charts, and up to four taps to reach lyrics.

**Luka, DJ / selector.** He tags track after track through sets and mixes. His job to be done: "Give me the tracklist so I can find and buy the exact versions." He wants hands-free scanning across a 30 to 90 minute set, matching on tracks pitched ±3 to 8%, recognition of drum-only intros, and something discreet. What bothers him: misses on live dance audio, unreleased IDs that aren't in any catalog, the "setlist stealing" stigma, and no link to Beatport, SoundCloud or 1001tracklists. When Shazam fails, he goes to those sites instead.

What this changes:

1. Reliability comes first. Lost tags and broken sync cost trust before any new feature can win it back.
2. Maja doesn't want more on screen. Anything after the tag has to be light and skippable.
3. Luka leaves because Shazam fails him, not because he's done. That's the opening for ID Vault.

## AARRR

Acquisition and activation are fine, since Shazam comes preinstalled and the first tag usually works. The leak is in retention and revenue. Heavy users tag often but rarely go back to what they tagged, and they're the segment most likely to convert, but most tags end on the result screen. Referral is barely used, even though heavy users are natural tastemakers.

## CIRCLES, briefly

- **Comprehend:** users leave right after the tag, and most recognitions produce nothing.
- **Customer:** heavy users, split into frequent and session taggers.
- **Needs:** remember what I found, listen properly later, find the exact version, know when the artist plays nearby.
- **Cut:** focus on the moment after the result, and on the failed match.
- **List:** see the ideas below.
- **Evaluate:** recognition speed can never get worse. Anything new is optional.
- **Summarize:** a tag should start something, not end the session.

## Ideas, ranked with RICE

Placeholder numbers to argue with. Reach is heavy users per quarter, impact is on a 0.25–3 scale, effort is in person-months.

| Idea | Reach | Impact | Conf. | Effort | RICE |
| --- | --- | --- | --- | --- | --- |
| Post-tag card: full track in Apple Music, artist radio, 3 similar songs | 20M | 2 | 70% | 3 | 9.3M |
| Fix lost tags and Spotify sync | 30M | 1 | 80% | 3 | 8.0M |
| Weekly "your Shazams" recap playlist | 15M | 1.5 | 60% | 2 | 6.8M |
| Share card for found songs | 10M | 0.5 | 50% | 1 | 2.5M |
| Concert alerts for artists tagged twice or more | 8M | 1 | 50% | 2 | 2.0M |
| Smart library grouped by place and time | 10M | 1 | 60% | 4 | 1.5M |
| ID Vault: save unfound tags, notify on release | 5M | 2 | 50% | 5 | 1.0M |
| Set mode: continuous tagging with a timestamped tracklist | 3M | 2 | 50% | 4 | 0.75M |

On RICE alone, the post-tag card, the sync fixes and the recap win. I'm still taking ID Vault forward as the lead feature. Nobody else does it, it fixes the worst moment in the product (the failed match), and it's the clearest way to win over the DJ segment. Spec: [F10](../features/F10-id-vault.md).

## Opportunity sizing

This is a rough estimate of extra Apple Music revenue per year from a better post-tag experience for heavy users. Only the user count and price are public. The rest are my assumptions.

| Input | Low | Base | High |
| --- | --- | --- | --- |
| Monthly users | 300M | 300M | 300M |
| Share who are heavy users | 5% | 10% | 15% |
| Not yet on Apple Music | 75% | 75% | 75% |
| Extra yearly conversion | +0.5 pt | +1 pt | +2 pt |
| Blended revenue / subscriber / month | $8 | $8 | $8 |
| Average lifetime | 18 mo | 18 mo | 18 mo |
| New subscribers per year | 56k | 225k | 675k |
| Lifetime revenue added per year | ~$8M | ~$32M | ~$97M |

Even the low case pays for a small team. The base case is about 8% of what Apple paid for Shazam, every year. And it ignores retention, tickets and data.

## Metrics

- **North star:** weekly recognitions followed by an Apple Music listen within 24 hours.
- **Supporting:** tag-to-action rate, library revisits, Apple Music trials from Shazam, trial-to-paid rate, 90-day retention of Shazam-sourced subscribers.
- **Guardrails:** time to recognition, match success rate, app rating.

## Decisions so far

- A heavy user is defined by tags per week *or* session length.
- Spotify sync stays.
- "Hand-off to Apple Music" means listening to or downloading the song there.
- Public data only.
- ID Vault is the lead feature.

## Sources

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
