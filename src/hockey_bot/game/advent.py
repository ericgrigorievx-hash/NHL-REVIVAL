"""Moscow-day eligibility for the 21-day New Year calendar."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, Match, RewardGrant, User
from hockey_bot.game import loot
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.game.ledger import grant_once, lock_user

MSK = timezone(timedelta(hours=3))
FIRST_DAY = date(2026, 12, 11)
LAST_DAY = date(2026, 12, 31)
MATCHES_REQUIRED = 2
# Fixed, visible rewards. The three MAKE collections are catalogued separately.
REWARDS: tuple[tuple[str, object], ...] = (
    ("card", "make_iceos"),
    ("pack", "pick72"),
    ("card", "make_snowglobe"),
    ("pack", "standard"),
    ("card", "make_iceos"),
    ("pack", "pick74"),
    ("card", "make_snowglobe"),
    ("pack", "standard"),
    ("card", "make_iceos"),
    ("pack", "pick74"),
    ("card", "make_snowglobe"),
    ("pack", "standard"),
    ("card", "make_iceos"),
    ("pack", "pick75"),
    ("card", "make_snowglobe"),
    ("pack", "standard"),
    ("card", "make_iceos"),
    ("pack", "pick75"),
    ("card", "make_snowglobe"),
    ("card", "make_iceos"),
    ("template", ("make_snowglobe:KHL_TRAKTOR_29_LEGARE", 0)),
)


def day_number(now: datetime) -> int | None:
    """The visible cell, 1..21; never unlock a future or past cell."""
    today = now.astimezone(MSK).date()
    if not FIRST_DAY <= today <= LAST_DAY:
        return None
    return (today - FIRST_DAY).days + 1


def day_bounds(now: datetime) -> tuple[datetime, datetime] | None:
    if day_number(now) is None:
        return None
    today = now.astimezone(MSK).date()
    start = datetime.combine(today, time.min, tzinfo=MSK)
    return start.astimezone(UTC), (start + timedelta(days=1)).astimezone(UTC)


async def completed_today(session: AsyncSession, user_id: int, now: datetime) -> int:
    """Only finished matches in the current Moscow day count."""
    bounds = day_bounds(now)
    if bounds is None:
        return 0
    start, end = bounds
    count = await session.scalar(
        select(func.count(Match.id)).where(
            Match.status == "finished",
            Match.finished_at >= start,
            Match.finished_at < end,
            or_(Match.home_user_id == user_id, Match.away_user_id == user_id),
        )
    )
    return min(int(count or 0), MATCHES_REQUIRED)


def source_key(day: int) -> str:
    if not 1 <= day <= 21:
        raise ValueError("advent day out of range")
    return f"advent:2026:{day:02d}"


async def claimed_today(session: AsyncSession, user_id: int, now: datetime) -> bool:
    day = day_number(now)
    if day is None:
        return False
    return (
        await session.scalar(
            select(RewardGrant.id).where(
                RewardGrant.user_id == user_id, RewardGrant.source_key == source_key(day)
            )
        )
    ) is not None


async def claim(session: AsyncSession, user: User, now: datetime) -> str:
    """Claim within the caller's transaction; lock serializes competing taps."""
    day = day_number(now)
    if day is None:
        raise GameError("Новогодний календарь открыт с 11 по 31 декабря.")
    user = await lock_user(session, user.id)
    if await claimed_today(session, user.id, now):
        raise AlreadyDone("Награда этого дня уже получена.")
    if await completed_today(session, user.id, now) < MATCHES_REQUIRED:
        raise GameError("Сыграйте два матча сегодня, чтобы открыть награду.")
    kind, value = REWARDS[day - 1]
    if kind == "card":
        available = await session.scalar(
            select(CardTemplate.id)
            .where(CardTemplate.collection == value, CardTemplate.enabled.is_(True))
            .limit(1)
        )
        if available is None:
            raise GameError("Карты этого дня пока готовятся. Награда сохранится до конца дня.")
    elif kind == "template":
        available = await session.scalar(
            select(CardTemplate.id).where(
                CardTemplate.id == value[0], CardTemplate.enabled.is_(True)
            )
        )
        if available is None:
            raise GameError("Карта этого дня пока готовится. Награда сохранится до конца дня.")
    key = source_key(day)
    if not await grant_once(session, user.id, key, {"day": day}):
        raise AlreadyDone("Награда этого дня уже получена.")
    reward = await loot.grant(session, user, kind, value, key)
    if reward is None:
        raise GameError("Награда пока недоступна.")
    return reward.text
