"""F10: estimate when a set was played, so expiry counts from the set, not the save.

Audio alone can't say when a set was played. The spec combines four signals:

1. The user's answer. "Live" dates the set to the tag. "Recording" says it's
   old but not how old, so the date comes from signal 2.
2. The other tracks in the session. The set can't be older than its newest
   track. A newest track over 12 months old means an old recording. Several
   tracks from the last 8 weeks mean a recent set.
3. Where the audio comes from. The mic at a live venue means a live set.
   SoundCloud or YouTube audio means a recording.
4. When anyone first saved this ID. If another user saved it over 12 months
   ago and it still isn't out, it's too old, whatever the other signals say.

Live evidence (a "live" answer, or the mic at a live venue) is checked before
the session tracks. The newest session track only puts a lower bound on when
a recording was made, so old tracks date a recording. At a live venue the set
is happening now: a DJ playing a classics set tonight still plays it tonight.
The venue shortcut is skipped when the user answered "recording".

When nothing dates the tag, the set date is the tag date and `needs_question`
asks the UI to show "Live set or recording?".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

YEAR = timedelta(days=365)  # the expiry window, and "over 12 months"
RECENT = timedelta(weeks=8)
SEVERAL = 2  # matched tracks from the last 8 weeks that make a set "recent"
RECORDING_APPS = frozenset({"soundcloud", "youtube"})


@dataclass(frozen=True)
class Location:
    lat: float
    lon: float
    place_name: str | None = None


@dataclass(frozen=True)
class TagContext:
    """Everything known about a failed tag, apart from its fingerprint."""

    tagged_at: datetime  # local time, timezone-aware (naive is taken as UTC)
    source: str = "mic"  # mic | app_audio
    source_app: str | None = None  # for app_audio, e.g. "soundcloud"
    location: Location | None = None
    # Release dates of the tracks that DID match earlier in the same session.
    session_release_dates: tuple[date, ...] = field(default_factory=tuple)
    venue_is_live: bool | None = None
    user_answer: str | None = None  # live | recording

    def __post_init__(self):
        if self.source not in ("mic", "app_audio"):
            raise ValueError(f"unknown source: {self.source!r}")
        if self.user_answer not in (None, "live", "recording"):
            raise ValueError(f"unknown answer: {self.user_answer!r}")
        if self.tagged_at.tzinfo is None:
            object.__setattr__(self, "tagged_at", self.tagged_at.replace(tzinfo=timezone.utc))
        object.__setattr__(self, "session_release_dates", tuple(self.session_release_dates))


@dataclass(frozen=True)
class SetDateEstimate:
    date: date
    source: str  # which signal decided the date
    needs_question: bool = False

    @property
    def expires_at(self) -> date:
        return self.date + YEAR

    def is_too_old(self, today: date) -> bool:
        return self.expires_at <= today


def estimate_set_date(ctx: TagContext, first_seen: datetime | None = None) -> SetDateEstimate:
    """Estimate the set date from the four signals.

    `first_seen` is the earliest time another user saved the same ID that is
    still looking (signal 4). The service looks it up in the vault index.
    """
    estimate = _from_tag(ctx)
    if first_seen is not None:
        seen = first_seen.date()
        if seen < ctx.tagged_at.date() - YEAR and seen < estimate.date:
            return SetDateEstimate(seen, "first_seen")
    return estimate


def _from_tag(ctx: TagContext) -> SetDateEstimate:
    tagged = ctx.tagged_at.date()

    # 1. The user's answer
    if ctx.user_answer == "live":
        return SetDateEstimate(tagged, "user_live")

    # 3, live half: the mic at a live venue means the set is tonight, even if
    # the DJ is playing old tracks. Checked before the session tracks.
    if ctx.source == "mic" and ctx.venue_is_live and ctx.user_answer != "recording":
        return SetDateEstimate(tagged, "live_venue")

    # 2. The other tracks in the session (future dates are ignored as bad data)
    released = [d for d in ctx.session_release_dates if d <= tagged]
    if released:
        newest = max(released)
        if newest < tagged - YEAR:
            return SetDateEstimate(newest, "session_old_recording")
        if sum(d >= tagged - RECENT for d in released) >= SEVERAL:
            return SetDateEstimate(tagged, "session_recent")

    if ctx.user_answer == "recording":
        # Already asked: it's a recording, but nothing says how old.
        return SetDateEstimate(tagged, "user_recording")

    # 3, recording half: where the audio comes from
    if ctx.source == "app_audio" and (ctx.source_app or "").lower() in RECORDING_APPS:
        return SetDateEstimate(tagged, "recording_undated", needs_question=True)

    # Nothing dates it: assume tonight, and ask.
    return SetDateEstimate(tagged, "undated", needs_question=True)
