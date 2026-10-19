"""Community event: the whole chat collects messages, every player gets each reached step.

Messages are counted in chat_activity.raw (any message of 2+ characters or media, 3 s apart,
no repeats of one's own previous message). Steps are paid through grant_once, to every player
of the bot — also to players who join later, for the event's grace days after the end.
Several events are listed in economy.COMMUNITY_EVENTS; the current one is the one shown now,
otherwise the next one. Every grant and setting key starts with the event's own `key`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import ChatActivity, RewardGrant, User
from hockey_bot.game import economy, loot
from hockey_bot.game.ledger import grant_once

MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)


def _bounds(ev: dict) -> tuple[datetime, datetime, datetime]:
    a, b = datetime.fromisoformat(ev["start"]), datetime.fromisoformat(ev["end"])
    return a, b, b + timedelta(days=ev["grace"])


def current(now: datetime | None = None) -> dict:
    """The event shown now; between events the next one; after all of them the last one."""
    now = now or datetime.now(UTC)
    events = sorted(economy.COMMUNITY_EVENTS, key=lambda e: e["start"])
    for ev in events:
        if now < _bounds(ev)[2]:
            return ev
    return events[-1]


def steps(now: datetime | None = None) -> tuple:
    return current(now)["steps"]


def goal(now: datetime | None = None) -> int:
    return steps(now)[-1][0]


def title(now: datetime | None = None) -> str:
    return current(now)["title"]


def key(suffix: str, now: datetime | None = None) -> str:
    return f"{current(now)['key']}:{suffix}"


def start(now: datetime | None = None) -> datetime:
    return _bounds(current(now))[0]


def end(now: datetime | None = None) -> datetime:
    return _bounds(current(now))[1]


def is_active(now: datetime) -> bool:
    if not economy.CHAT_MESSAGE_EVENTS:  # message events are switched off
        return False
    a, b, _ = _bounds(current(now))
    return a <= now < b


def is_visible(now: datetime) -> bool:
    """Shown in the menu from the start until the grace period is over."""
    if not economy.CHAT_MESSAGE_EVENTS:
        return False
    a, _, c = _bounds(current(now))
    return a <= now < c


def _days() -> tuple[date, date]:
    return (start() + MSK).date(), (end() + MSK - timedelta(seconds=1)).date()


def counts(text: str | None, has_media: bool) -> bool:
    return has_media or len((text or "").strip()) >= 2


async def record(session: AsyncSession, tg_id: int, name: str, day: date) -> None:
    stmt = insert(ChatActivity).values(day=day, tg_id=tg_id, name=name[:128], raw=1)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["day", "tg_id"],
            set_={"raw": ChatActivity.raw + 1, "name": stmt.excluded.name},
        )
    )


async def total(session: AsyncSession) -> int:
    first, last = _days()
    value = await session.scalar(
        select(func.coalesce(func.sum(_counted()), 0)).where(
            ChatActivity.day >= first, ChatActivity.day <= last
        )
    )
    return int(value or 0)


def _counted():
    # raw counts only while an event runs; the daily-top counter runs always (stricter), so the
    # larger of the two keeps the messages written on the first day before the event went live
    return func.greatest(ChatActivity.raw, ChatActivity.messages)


async def contribution(session: AsyncSession, tg_id: int) -> int:
    first, last = _days()
    value = await session.scalar(
        select(func.coalesce(func.sum(_counted()), 0)).where(
            ChatActivity.tg_id == tg_id, ChatActivity.day >= first, ChatActivity.day <= last
        )
    )
    return int(value or 0)


def reached(count: int) -> list[int]:
    """Indexes of the reached steps."""
    return [i for i, (need, _) in enumerate(steps()) if count >= need]


def reward_text(rewards) -> str:
    parts = []
    for kind, value in rewards:
        if kind == "coins":
            parts.append(f"{value} монет")
        elif kind == "pack":
            parts.append(
                {
                    "standard": "3 карты на выбор",
                    "bye5": "Bye Bye Pack: 5 карт",
                    "pick72": "карта на выбор до 72",
                }.get(str(value), "карта на выбор")
            )
        elif kind == "card":
            parts.append(
                {"first_line": "карта First Line", "totw": "карта Team of the Week"}.get(
                    str(value), "карта"
                )
            )
        elif kind == "plus":
            parts.append(f"FACEOFF+ на {value} дней")
        elif kind == "community_card":
            parts.append("эксклюзивная карта ивента")
    return " + ".join(parts)


def prose(rewards) -> str:
    """Rewards for a sentence: «a, b и c»."""
    parts = reward_text(rewards).split(" + ")
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " и " + parts[-1]


async def _grant_step(session: AsyncSession, user: User, index: int) -> bool:
    need, rewards = steps()[index]
    grant_key = key(str(need))
    if not await grant_once(session, user.id, grant_key):
        return False
    for i, (kind, value) in enumerate(rewards):
        sub = f"{grant_key}:{i}"
        if kind == "community_card":
            card = current()["card"]
            if card:
                await loot.grant(session, user, "template", (card, 0), sub)
            continue
        await loot.grant(session, user, kind, value, sub)
    return True


async def pending_users(session: AsyncSession, index: int, limit: int = 500) -> list[User]:
    """Players who have not got this step yet."""
    got = select(RewardGrant.user_id).where(RewardGrant.source_key == key(str(steps()[index][0])))
    return list(
        (
            await session.scalars(
                select(User)
                .where(User.is_bot.is_(False), User.is_banned.is_(False), User.id.not_in(got))
                .order_by(User.id)
                .limit(limit)
            )
        ).all()
    )


async def grant(session: AsyncSession, user: User, index: int) -> bool:
    return await _grant_step(session, user, index)


@dataclass(frozen=True, slots=True)
class View:
    total: int
    mine: int
    reached: list[int]
    active: bool
    ends_at: datetime


async def view(session: AsyncSession, tg_id: int, now: datetime) -> View:
    count = await total(session)
    return View(count, await contribution(session, tg_id), reached(count), is_active(now), end())
