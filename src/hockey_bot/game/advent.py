"""Moscow-day eligibility for the 21-day New Year calendar."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Match

MSK = timezone(timedelta(hours=3))
FIRST_DAY = date(2026, 12, 11)
LAST_DAY = date(2026, 12, 31)
MATCHES_REQUIRED = 2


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
