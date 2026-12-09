"""Read-only personal calendar-year recap from completed match history."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Match, User

MSK = timezone(timedelta(hours=3))


def year_bounds(year: int) -> tuple[datetime, datetime]:
    if not 2026 <= year <= datetime.now(MSK).year:
        raise ValueError("unsupported year")
    return datetime(year, 1, 1, tzinfo=MSK).astimezone(UTC), datetime(
        year + 1, 1, 1, tzinfo=MSK
    ).astimezone(UTC)


async def personal(session: AsyncSession, user_id: int, year: int) -> dict:
    """All finished games, ordered by finish time; cancelled games never count."""
    start, end = year_bounds(year)
    matches = (
        await session.scalars(
            select(Match)
            .where(
                Match.status == "finished",
                Match.finished_at >= start,
                Match.finished_at < end,
                or_(Match.home_user_id == user_id, Match.away_user_id == user_id),
            )
            .order_by(Match.finished_at, Match.id)
        )
    ).all()
    wins = goals = conceded = streak = best_streak = 0
    opponents: Counter[int] = Counter()
    best: tuple[int, int, int] | None = None  # margin, goals, match ID
    for match in matches:
        home = match.home_user_id == user_id
        mine = match.home_score if home else match.away_score
        theirs = match.away_score if home else match.home_score
        goals += mine
        conceded += theirs
        opponent_id = match.away_user_id if home else match.home_user_id
        opponents[opponent_id] += 1
        if match.winner_user_id == user_id:
            wins += 1
            streak += 1
            best_streak = max(best_streak, streak)
            candidate = (mine - theirs, mine, match.id)
            if best is None or candidate[:2] > best[:2]:
                best = candidate
        else:
            streak = 0
    rival = None
    if opponents:
        rival_id, count = sorted(opponents.items(), key=lambda item: (-item[1], item[0]))[0]
        rival_user = await session.get(User, rival_id)
        rival = {"name": rival_user.display_name if rival_user else "Игрок", "games": count}
    return {
        "year": year,
        "provisional": datetime.now(UTC) < end,
        "matches": len(matches),
        "wins": wins,
        "losses": len(matches) - wins,
        "win_rate": round(wins * 100 / len(matches)) if matches else 0,
        "goals": goals,
        "conceded": conceded,
        "best_streak": best_streak,
        "best_win": {"score": f"{best[1]}:{best[1] - best[0]}", "match_id": best[2]}
        if best
        else None,
        "rival": rival,
    }
