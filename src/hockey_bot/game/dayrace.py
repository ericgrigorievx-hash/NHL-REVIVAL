"""«Топ дня»: counted matches per Moscow day, the leader of the day, the 00:00 MSK prizes.

A match counts (counts()) when the bot pays its match reward (rewards.finalize_match `granted`:
daily and same-opponent limits passed, the human check is required before any match starts),
it is not a friendly one and it lasted at least economy.RACE_MIN_MATCH_SECONDS. There is no
surrender in the game; cancelled matches pay nothing and never get here.

on_match() runs in the transaction that finishes the match. A transaction-level advisory lock
per Moscow day serialises the counter update and the leader check, so two matches finishing at
once can never both make «a new leader». Of two players with the same number the one who
reached it first (reached_at) is higher. A new leader is written to race_events (plain user ids,
no foreign keys: no locks on other players' rows inside finalize) and sent by bot/dayrace.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, DailyMatches, Match, RaceEvent, User
from hockey_bot.game import economy, loot

MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
LOCK_BASE = 7_700_000_000  # advisory lock key space of the race: LOCK_BASE + day ordinal


def day_of(now: datetime) -> date:
    return (now + MSK).date()


def counts(match: Match, now: datetime) -> bool:
    """Whether a rewarded match counts for the top (friendly and too short ones do not)."""
    if match.mode == "friendly":
        return False
    return (now - match.created_at).total_seconds() >= economy.RACE_MIN_MATCH_SECONDS


def _leader_key(day: date) -> str:
    return f"race:leader:{day.isoformat()}"


@dataclass(frozen=True, slots=True)
class Row:
    place: int
    user_id: int
    tg_id: int
    name: str
    matches: int


def _order():
    return (DailyMatches.matches.desc(), DailyMatches.reached_at, DailyMatches.user_id)


def _visible():
    return and_(User.is_bot.is_(False), User.is_banned.is_(False))


async def standings(
    session: AsyncSession,
    day: date,
    limit: int | None = None,
    exclude_tg: set[int] = frozenset(),
    min_matches: int = 1,
) -> list[Row]:
    query = (
        select(DailyMatches, User)
        .join(User, User.id == DailyMatches.user_id)
        .where(DailyMatches.day == day, DailyMatches.matches >= min_matches, _visible())
        .order_by(*_order())
    )
    if exclude_tg:
        query = query.where(User.tg_id.not_in(exclude_tg))
    rows = (await session.execute(query.limit(limit or economy.RACE_TOP_SIZE))).all()
    return [
        Row(i, u.id, u.tg_id, u.display_name, d.matches) for i, (d, u) in enumerate(rows, start=1)
    ]


async def place_of(session: AsyncSession, day: date, user_id: int) -> Row | None:
    """The player's place today (also outside the top), or None before his first match."""
    mine = await session.get(DailyMatches, (day, user_id))
    if mine is None or mine.matches <= 0:
        return None
    ahead = await session.scalar(
        select(func.count())
        .select_from(DailyMatches)
        .join(User, User.id == DailyMatches.user_id)
        .where(
            DailyMatches.day == day,
            _visible(),
            or_(
                DailyMatches.matches > mine.matches,
                and_(
                    DailyMatches.matches == mine.matches,
                    or_(
                        DailyMatches.reached_at < mine.reached_at,
                        and_(
                            DailyMatches.reached_at == mine.reached_at,
                            DailyMatches.user_id < user_id,
                        ),
                    ),
                ),
            ),
        )
    )
    user = await session.get(User, user_id)
    return Row(int(ahead or 0) + 1, user_id, user.tg_id, user.display_name, mine.matches)


async def leader(
    session: AsyncSession, day: date, exclude_tg: set[int] = frozenset()
) -> Row | None:
    top = await standings(session, day, 1, exclude_tg)
    return top[0] if top else None


async def on_match(session: AsyncSession, user: User, match: Match, now: datetime) -> int | None:
    """Count one rewarded match (called in the match's transaction). Returns the player's count
    today, or None if the match does not count."""
    if user.is_bot or not counts(match, now):
        return None
    day = day_of(now)
    await session.execute(
        text("SELECT pg_advisory_xact_lock(:key)"), {"key": LOCK_BASE + day.toordinal()}
    )
    # the order of arrival is the database clock under the lock, not the caller's `now`:
    # matches finishing «at the same moment» still get distinct times in the order they count
    reached = func.clock_timestamp()
    stmt = insert(DailyMatches).values(day=day, user_id=user.id, matches=1, reached_at=reached)
    count = await session.scalar(
        stmt.on_conflict_do_update(
            index_elements=["day", "user_id"],
            set_={"matches": DailyMatches.matches + 1, "reached_at": reached},
        ).returning(DailyMatches.matches)
    )
    await session.flush()
    top = await leader(session, day)
    if top is None:
        return count
    row = await session.get(AppSetting, _leader_key(day))
    previous = (row.value or {}).get("user_id") if row else None
    if previous != top.user_id:
        value = {"user_id": top.user_id, "at": now.isoformat()}
        await session.execute(
            insert(AppSetting)
            .values(key=_leader_key(day), value=value)
            .on_conflict_do_update(index_elements=[AppSetting.key], set_={"value": value})
        )
        session.add(
            RaceEvent(day=day, leader_id=top.user_id, prev_leader_id=previous, matches=top.matches)
        )
        await session.flush()
    return count


# --- 00:00 MSK prizes ---------------------------------------------------------------------------


def reward_text(place: int) -> str:
    parts = []
    for kind, value in economy.CHAT_TOP_REWARDS[place]:
        if kind == "coins":
            parts.append(f"{value} монет")
        elif value == "standard":
            parts.append("3 карты на выбор")
        else:
            parts.append("карточка")
    return " + ".join(parts)


async def finish(session: AsyncSession, day: date, exclude_tg: set[int] = frozenset()):
    """Pay the day's top-3 by matches once. None if this day was already finished (the same
    marker as the old message top, so a day is never paid twice across the switch)."""
    done = await session.execute(
        insert(AppSetting)
        .values(key=f"chattop_done:{day.isoformat()}", value={"at": day.isoformat()})
        .on_conflict_do_nothing(index_elements=["key"])
        .returning(AppSetting.key)
    )
    if done.first() is None:
        return None
    top = await standings(session, day, 3, exclude_tg, economy.RACE_MIN_MATCHES)
    for p in top:
        user = await session.get(User, p.user_id)
        for i, (kind, value) in enumerate(economy.CHAT_TOP_REWARDS[p.place]):
            await loot.grant(session, user, kind, value, f"chattop:{day.isoformat()}:{p.place}:{i}")
    return top


# --- notices settings ---------------------------------------------------------------------------


async def toggle_notices(session: AsyncSession, user_id: int) -> bool:
    user = await session.get(User, user_id, with_for_update=True)
    user.race_notify = not user.race_notify
    await session.flush()
    return user.race_notify
