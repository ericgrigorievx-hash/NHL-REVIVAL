"""«Земля Салавата»: the event (Marat Khusnutdinov for 25 wins) and the paid bundle.

The event counts rewarded wins between economy.BS_EVENT_START and BS_EVENT_END; the card is
claimed once on the event screen. The bundle (two exclusive fire cards, the Bashkortostan theme
and coins) is on sale between the dates in economy.BS_BUNDLE_SALE; until the payment provider is
on, the seller gives it by hand (/bs_bundle). Nothing random, everything once.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import RewardGrant, User
from hockey_bot.game import economy, loot
from hockey_bot.game.errors import GameError
from hockey_bot.game.ledger import grant_once

CLAIM_KEY = "bs:event:card"


def start() -> datetime:
    return datetime.fromisoformat(economy.BS_EVENT_START)


def end() -> datetime:
    return datetime.fromisoformat(economy.BS_EVENT_END)


def is_active(now: datetime | None = None) -> bool:
    return start() <= (now or datetime.now(UTC)) < end()


@dataclass(frozen=True, slots=True)
class View:
    active: bool
    wins: int  # rewarded wins in the event window, capped at the goal
    need: int
    claimed: bool

    @property
    def ready(self) -> bool:
        return self.wins >= self.need and not self.claimed


async def _wins(session: AsyncSession, user_id: int) -> int:
    """Wins that paid a match reward (the same anti-farming limits) inside the event dates."""
    return (
        await session.scalar(
            select(func.count())
            .select_from(RewardGrant)
            .where(
                RewardGrant.user_id == user_id,
                RewardGrant.source_key.like("match:%"),
                RewardGrant.created_at >= start(),
                RewardGrant.created_at < end(),
                RewardGrant.payload["won"].as_boolean().is_(True),
            )
        )
        or 0
    )


async def view(session: AsyncSession, user: User, now: datetime) -> View:
    claimed = (
        await session.scalar(
            select(RewardGrant.id).where(
                RewardGrant.user_id == user.id, RewardGrant.source_key == CLAIM_KEY
            )
        )
    ) is not None
    need = economy.BS_EVENT_WINS
    wins = min(need, await _wins(session, user.id))
    return View(is_active(now), wins, need, claimed)


async def claim(session: AsyncSession, user: User, now: datetime) -> str:
    """Marat Khusnutdinov once the goal is reached (also after the end, wins are already in)."""
    current = await view(session, user, now)
    if current.claimed:
        raise GameError("Эта карта уже у вас.")
    if current.wins < current.need:
        raise GameError(f"Нужно {current.need} побед, у вас {current.wins}.")
    if not await grant_once(session, user.id, CLAIM_KEY):
        raise GameError("Эта карта уже у вас.")
    got = await loot.grant(session, user, "template", (economy.BS_EVENT_CARD, 0), CLAIM_KEY)
    return got.text if got else economy.BS_EVENT_CARD


@dataclass(frozen=True, slots=True)
class AdminCheck:
    user: User
    wins: int  # rewarded wins in the window, not capped
    need: int
    claimed_at: datetime | None
    has_card: bool  # the event card is in the collection now (it could be traded away)


async def admin_check(session: AsyncSession, ref: str) -> list[AdminCheck]:
    """/salavat_check: the event wins and the claim of players found by id or nick. Read-only."""
    from hockey_bot.db.models import UserCard
    from hockey_bot.game.admin import find_users

    out = []
    for user in await find_users(session, ref):
        claimed_at = await session.scalar(
            select(RewardGrant.created_at).where(
                RewardGrant.user_id == user.id, RewardGrant.source_key == CLAIM_KEY
            )
        )
        has_card = (
            await session.scalar(
                select(UserCard.id)
                .where(UserCard.user_id == user.id, UserCard.template_id == economy.BS_EVENT_CARD)
                .limit(1)
            )
        ) is not None
        out.append(
            AdminCheck(
                user, await _wins(session, user.id), economy.BS_EVENT_WINS, claimed_at, has_card
            )
        )
    return out


def bundle_state(now: datetime | None = None) -> str:
    """soon | on | over for the bundle sale."""
    now = now or datetime.now(UTC)
    a, b = (datetime.fromisoformat(x) for x in economy.BS_BUNDLE_SALE)
    return "soon" if now < a else ("on" if now < b else "over")


async def grant_bundle(session: AsyncSession, user: User, key: str) -> list[str]:
    """The two exclusives, the coins and the theme. An empty list if this key was paid before."""
    from hockey_bot.game import themes

    if not await grant_once(session, user.id, f"bs:bundle:{key}"):
        return []
    out = []
    for i, template_id in enumerate(economy.BS_BUNDLE_EXCLUSIVES):
        got = await loot.grant(session, user, "template", (template_id, 0), f"bs:bundle:{key}:x{i}")
        if got:
            out.append(f"Эксклюзив: {got.text}")
    got = await loot.grant(
        session, user, "coins", economy.BS_BUNDLE_COINS, f"bs:bundle:{key}:coins"
    )
    if got:
        out.append(got.text)
    if await themes.grant(session, user.id, "bashkortostan", f"bs:bundle:{key}"):
        out.append("Оформление «Башкортостан»")
    return out
