"""F10: the ID Vault service, a library API for the app (no UI here).

    vault = VaultService(conn)
    outcome = vault.on_failed_tag(user_id, fp, ctx)   # what to show after "no match"
    item_id = vault.save(user_id, fp, ctx)            # user tapped Save

The UI decides what to render from `TagOutcome.kind`:

- prompt: "Couldn't find this one..." with Save and Not now
- auto_saved: always_save is on; saved already, offer Undo
- too_old: the set looks over 12 months old; not saved, offer "Save anyway"
- disabled: the user turned the vault off
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone

from ..engine.fingerprint import Fingerprint
from ..engine.voting import MIN_ALIGNED, score_candidates
from .set_date import SetDateEstimate, TagContext, estimate_set_date
from .store import VaultItem, VaultStore, VaultUser

SAVE_PROMPT = (
    "Couldn't find this one. It may not be out yet. "
    "Save it and we'll let you know when it's released?"
)
TOO_OLD_REASON = "This looks like an older set, and this track hasn't come out in over a year"
AUTO_SAVED_MESSAGE = "Saved to your ID Vault"
OFFER_ALWAYS_SAVE_AFTER = 3  # saves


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
        if estimate.is_too_old(self.today()) and not force:
            raise TooOldError(estimate)
        return self._save(user, fp, ctx, estimate)

    def estimate(self, user_id: int, fp: Fingerprint, ctx: TagContext) -> SetDateEstimate:
        return estimate_set_date(ctx, first_seen=self._first_seen_by_others(user_id, fp))

    def _save(self, user: VaultUser, fp: Fingerprint, ctx: TagContext, estimate: SetDateEstimate) -> int:
        if len(fp) == 0:
            raise ValueError("empty fingerprint: nothing to save")
        loc = ctx.location if user.location_opt_in else None
        return self.store.add_item(
            user.id,
            fp,
            tagged_at=ctx.tagged_at,
            set_date=estimate.date,
            set_date_source=estimate.source,
            expires_at=estimate.expires_at,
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
