"""F10: the ID Vault service, a library API for the app (no UI here).

    vault = VaultService(conn)
    outcome = vault.on_failed_tag(user_id, fp, ctx)   # what to show after "no match"
    item_id = vault.save(user_id, fp, ctx)            # user tapped Save

The UI decides what to render from `TagOutcome.kind`:

- prompt: "Couldn't find this one..." with Save and Not now
- auto_saved: always_save is on; saved already, offer Undo
- too_old: the set looks over 12 months old; not saved, offer "Save anyway"
- disabled: the user turned the vault off

When a track is released, `add_release(catalog, vault, ...)` adds it to the
catalog and calls `vault.on_release`, which notifies everyone who saved it.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from urllib.parse import quote, quote_plus

import numpy as np

from ..engine.fingerprint import Fingerprint, fingerprint
from ..engine.index import Catalog, Track
from ..engine.voting import MIN_ALIGNED, score_candidates
from .set_date import YEAR, SetDateEstimate, TagContext, estimate_set_date
from .store import Notification, VaultItem, VaultStore, VaultUser

SAVE_PROMPT = (
    "Couldn't find this one. It may not be out yet. "
    "Save it and we'll let you know when it's released?"
)
TOO_OLD_REASON = "This looks like an older set, and this track hasn't come out in over a year"
AUTO_SAVED_MESSAGE = "Saved to your ID Vault"
OFFER_ALWAYS_SAVE_AFTER = 3  # saves

APPLE_MUSIC_SEARCH = "https://music.apple.com/search?term="
SPOTIFY_SEARCH = "https://open.spotify.com/search/"
APPLE_MUSIC_TRIAL = "https://www.apple.com/apple-music/"


class VaultError(Exception):
    pass


class VaultDisabledError(VaultError):
    pass


class TooOldError(VaultError):
    """The set looks over 12 months old. Save again with force=True for "Save anyway"."""

    def __init__(self, estimate: SetDateEstimate):
        self.estimate = estimate
        super().__init__(TOO_OLD_REASON)


@dataclass(frozen=True)
class TagOutcome:
    kind: str  # prompt | auto_saved | too_old | disabled
    message: str | None = None
    actions: tuple[str, ...] = ()
    item_id: int | None = None  # set for auto_saved, so the UI can offer Undo
    estimate: SetDateEstimate | None = None
    offer_always_save: bool = False


@dataclass(frozen=True)
class VaultGroup:
    """Items heard on the same night at the same place."""

    night: date
    place: str | None
    items: tuple[VaultItem, ...]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class VaultService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        clock: Callable[[], datetime] = _utc_now,
        min_aligned: int = MIN_ALIGNED,
    ):
        self.store = VaultStore(conn)
        self.clock = clock
        self.min_aligned = min_aligned

    def today(self) -> date:
        return self.clock().date()

    # Users and settings

    def add_user(self, streaming_service: str = "apple_music", **settings) -> VaultUser:
        return self.store.add_user(streaming_service, **settings)

    def set_always_save(self, user_id: int, on: bool) -> None:
        self.store.update_user(user_id, always_save=int(on))

    def set_enabled(self, user_id: int, on: bool) -> None:
        """Turn the vault off or on. Off stops new saves and notifications; items stay until deleted."""
        self.store.update_user(user_id, vault_enabled=int(on))

    # Failed tag flow

    def on_failed_tag(self, user_id: int, fp: Fingerprint, ctx: TagContext) -> TagOutcome:
        """Decide what to show after a tag found no match."""
        user = self.store.get_user(user_id)
        if not user.vault_enabled:
            return TagOutcome("disabled")

        estimate = self.estimate(user_id, fp, ctx)
        if estimate.is_too_old(self.today()):
            return TagOutcome(
                "too_old",
                TOO_OLD_REASON,
                ("Save anyway",),
                estimate=estimate,
                offer_always_save=self._offer_always_save(user_id),
            )

        if user.always_save:
            item_id = self._save(user, fp, ctx, estimate)
            return TagOutcome("auto_saved", AUTO_SAVED_MESSAGE, ("Undo",), item_id, estimate)

        return TagOutcome(
            "prompt",
            SAVE_PROMPT,
            ("Save", "Not now"),
            estimate=estimate,
            offer_always_save=self._offer_always_save(user_id),
        )

    def save(self, user_id: int, fp: Fingerprint, ctx: TagContext, force: bool = False) -> int:
        """Save a failed tag's fingerprint. Returns the vault item id.

        Raises TooOldError for a set over 12 months old unless force=True.
        """
        user = self.store.get_user(user_id)
        if not user.vault_enabled:
            raise VaultDisabledError(f"user {user_id} has turned the vault off")
        estimate = self.estimate(user_id, fp, ctx)
        if not estimate.is_too_old(self.today()):
            return self._save(user, fp, ctx, estimate)
        if not force:
            raise TooOldError(estimate)
        # "Save anyway": the user overrides the estimate. Keep the estimated set
        # date for the record, but give the item 12 months from the tag, or the
        # next expire() run would remove it straight away.
        return self._save(user, fp, ctx, estimate, expires_at=ctx.tagged_at.date() + YEAR)

    def estimate(self, user_id: int, fp: Fingerprint, ctx: TagContext) -> SetDateEstimate:
        return estimate_set_date(ctx, first_seen=self._first_seen_by_others(user_id, fp))

    def _save(
        self,
        user: VaultUser,
        fp: Fingerprint,
        ctx: TagContext,
        estimate: SetDateEstimate,
        expires_at: date | None = None,
    ) -> int:
        if len(fp) == 0:
            raise ValueError("empty fingerprint: nothing to save")
        loc = ctx.location if user.location_opt_in else None
        return self.store.add_item(
            user.id,
            fp,
            tagged_at=ctx.tagged_at,
            set_date=estimate.date,
            set_date_source=estimate.source,
            expires_at=expires_at or estimate.expires_at,
            source=ctx.source,
            source_app=ctx.source_app,
            lat=loc.lat if loc else None,
            lon=loc.lon if loc else None,
            place_name=loc.place_name if loc else None,
        )

    def _offer_always_save(self, user_id: int) -> bool:
        user = self.store.get_user(user_id)
        return user.saves_count >= OFFER_ALWAYS_SAVE_AFTER and not user.always_save

    def _matching_items(self, fp: Fingerprint) -> list[VaultItem]:
        """Vault items this fingerprint matches, with no lead test.

        The matcher's pick() needs a 2x lead over the runner-up. In the vault,
        many users can save the same ID; their items tie, and the lead test
        would reject them all. Every item with enough aligned hashes counts.
        """
        ids, deltas = self.store.index.lookup(fp)
        matched = [c.item_id for c in score_candidates(ids, deltas) if c.score >= self.min_aligned]
        return self.store.get_items(matched)

    def _first_seen_by_others(self, user_id: int, fp: Fingerprint) -> datetime | None:
        """When another user first saved this ID, if it's still looking (signal 4)."""
        times = [
            item.tagged_at
            for item in self._matching_items(fp)
            if item.user_id != user_id and item.status == "looking"
        ]
        return min(times) if times else None

    # Managing the vault

    def undo(self, item_id: int) -> None:
        """Take back a save: the item, its hashes and the save count."""
        self.store.delete_item(item_id, uncount=True)

    def delete(self, item_id: int) -> None:
        self.store.delete_item(item_id)

    def delete_all(self, user_id: int) -> int:
        return self.store.delete_items_for_user(user_id)

    # Releases and expiry

    def on_release(self, track: Track, fp: Fingerprint) -> list[Notification]:
        """Check a new catalog track against every saved fingerprint, once.

        Each matching item is marked found and leaves the vault index. Each
        owner gets one notification per release (unless they turned the vault
        off), even if they saved the same ID several times, e.g. two tags of
        one track in a set. The text uses their earliest save.
        """
        now = self.clock()
        earliest: dict[int, VaultItem] = {}
        for item in self._matching_items(fp):
            if item.status != "looking":
                continue
            self.store.mark_found(item.id, track.id, now)
            first = earliest.get(item.user_id)
            if first is None or (item.tagged_at, item.id) < (first.tagged_at, first.id):
                earliest[item.user_id] = item
        out = []
        for user_id, item in sorted(earliest.items()):
            user = self.store.get_user(user_id)
            if not user.vault_enabled:
                continue
            out.append(
                self.store.add_notification(
                    user.id,
                    item.id,
                    now,
                    notification_text(item, track),
                    release_links(user.streaming_service, track.artist, track.title),
                )
            )
        return out

    def expire(self, today: date | None = None) -> int:
        """Expire looking items whose expiry date is today or earlier. Returns how many."""
        ids = self.store.expirable(today or self.today())
        self.store.mark_expired(ids)
        return len(ids)

    def list_items(self, user_id: int) -> list[VaultGroup]:
        """The user's vault grouped by night (06:00 to 06:00 local) and place, newest night first."""
        groups: dict[tuple[date, str | None], list[VaultItem]] = {}
        for item in self.store.items_for_user(user_id):
            groups.setdefault((item.night, item.place_name), []).append(item)
        out = [VaultGroup(night, place, tuple(items)) for (night, place), items in groups.items()]
        # Newest night first; within a night, places in the order they were visited.
        out.sort(key=lambda g: g.items[0].tagged_at)
        out.sort(key=lambda g: g.night, reverse=True)
        return out


def notification_text(item: VaultItem, track: Track) -> str:
    # The night (06:00 to 06:00 local), as in the vault list: a 01:30 tag on
    # 20 Dec was heard on the night of 19 Dec.
    d = item.night
    when = f"{d.day} {d:%b %Y}"
    where = f" at {item.place_name}" if item.place_name else ""
    return f"The track you saved{where} on {when} is out: {track.artist} – {track.title}"


def release_links(streaming_service: str, artist: str, title: str) -> tuple[dict, ...]:
    """One-tap links for the user's streaming service."""
    term = f"{artist} {title}"
    apple = APPLE_MUSIC_SEARCH + quote_plus(term)
    if streaming_service == "apple_music":
        return ({"label": "Play", "url": apple}, {"label": "Add to library", "url": apple})
    if streaming_service == "spotify":
        return ({"label": "Open in Spotify", "url": SPOTIFY_SEARCH + quote(term, safe="")},)
    return (
        {"label": "Listen on Apple Music", "url": apple},
        {"label": "Try Apple Music free", "url": APPLE_MUSIC_TRIAL},
    )


def add_release(
    catalog: Catalog,
    vault: VaultService,
    title: str,
    artist: str,
    samples: np.ndarray,
    release_date: date | None = None,
) -> tuple[Track, list[Notification]]:
    """Add a released track to the catalog, then check it against the vault.

    The audio is fingerprinted once and used for both. Raises the catalog's
    DuplicateTrackError, before touching the vault, if the track is already in.
    """
    fp = fingerprint(samples)
    track = catalog.add(title, artist, fp=fp, release_date=release_date)
    return track, vault.on_release(track, fp)
