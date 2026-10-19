"""Event «Охота за элитой» (economy.HUNT_*): a week of tokens for playing.

Tokens: a rewarded ranked win (HUNT_TOKENS_WIN, from rewards.finalize_match), a game in
«Вечерний кубок FACEOFF» (HUNT_TOKENS_CUP, at its start) and winning it (HUNT_TOKENS_CUP_WIN).
Every grant is keyed (grant_once «hunt:…»), so nothing is counted twice. Reached steps
(HUNT_STEPS) are claimed on the event screen: coins or a free pack with chances. After the end
the top HUNT_TOP players by tokens (ties: who reached the number first) get HUNT_TOP_REWARD once.
Nothing here is sold for money.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, HuntTokens, User
from hockey_bot.game import coinpacks, economy, loot
from hockey_bot.game.errors import AlreadyDone, Forbidden
from hockey_bot.game.ledger import change_coins, grant_once

START = datetime.fromisoformat(economy.HUNT_START)
END = datetime.fromisoformat(economy.HUNT_END)


def is_active(now: datetime) -> bool:
    return START <= now < END


def is_visible(now: datetime) -> bool:
    """The screen stays a day after the end: the results and the last claims."""
    from datetime import timedelta

    return START <= now < END + timedelta(days=1)


async def add(session: AsyncSession, user_id: int, tokens: int, key: str, now: datetime) -> bool:
    """Give tokens once per key while the event runs. Returns True if they were added."""
    if not is_active(now) or tokens <= 0:
        return False
    if not await grant_once(session, user_id, key, {"tokens": tokens}):
        return False
    stmt = insert(HuntTokens).values(user_id=user_id, tokens=tokens, reached_at=now)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[HuntTokens.user_id],
            set_={"tokens": HuntTokens.tokens + tokens, "reached_at": now},
        )
    )
    return True


async def tokens_of(session: AsyncSession, user_id: int) -> int:
    row = await session.get(HuntTokens, user_id)
    return row.tokens if row else 0


@dataclass(frozen=True, slots=True)
class Step:
    tokens: int
    kind: str
    value: object
    claimed: bool

    @property
    def title(self) -> str:
        if self.kind == "coins":
            return f"{self.value} монет"
        return economy.COIN_PACKS[str(self.value)]["title"]


async def steps(session: AsyncSession, user_id: int) -> list[Step]:
    from hockey_bot.db.models import RewardGrant

    taken = set(
        (
            await session.scalars(
                select(RewardGrant.source_key).where(
                    RewardGrant.user_id == user_id,
                    or_(
                        RewardGrant.source_key.like("hunt:step:%"),
                        RewardGrant.source_key.like(f"cpack:{user_id}:hunt:step:%"),
                    ),
                )
            )
        ).all()
    )
    # coin steps are granted as «hunt:step:N», free packs as «cpack:<user>:hunt:step:N»
    taken = {key.removeprefix(f"cpack:{user_id}:") for key in taken}
    return [
        Step(n, kind, value, f"hunt:step:{n}" in taken) for n, kind, value in economy.HUNT_STEPS
    ]


async def claim(session: AsyncSession, user_id: int, step_tokens: int, now: datetime):
    """Take a reached step: coins, or a free pack with chances (returns coinpacks.Opened)."""
    if not is_visible(now):
        raise Forbidden("Ивент закончился.")
    step = next((s for s in economy.HUNT_STEPS if s[0] == step_tokens), None)
    if step is None:
        raise Forbidden("Такой ступени нет.")
    if await tokens_of(session, user_id) < step_tokens:
        raise Forbidden(f"Нужно {step_tokens} жетонов.")
    key = f"hunt:step:{step_tokens}"
    _, kind, value = step
    if kind == "coins":
        if not await grant_once(session, user_id, key):
            raise AlreadyDone("Награда уже получена.")
        await change_coins(session, user_id, int(value), "hunt", key)
        return int(value)
    return await coinpacks.open_pack(session, user_id, str(value), f"{user_id}:{key}", free=True)


@dataclass(frozen=True, slots=True)
class Place:
    place: int
    user_id: int
    name: str
    tokens: int


async def top(session: AsyncSession, limit: int = economy.HUNT_TOP) -> list[Place]:
    rows = (
        await session.execute(
            select(HuntTokens, User)
            .join(User, User.id == HuntTokens.user_id)
            .where(HuntTokens.tokens > 0, User.is_bot.is_(False), User.is_banned.is_(False))
            .order_by(HuntTokens.tokens.desc(), HuntTokens.reached_at, HuntTokens.user_id)
            .limit(limit)
        )
    ).all()
    return [Place(i, u.id, u.display_name, h.tokens) for i, (h, u) in enumerate(rows, start=1)]


async def place_of(session: AsyncSession, user_id: int) -> int | None:
    mine = await session.get(HuntTokens, user_id)
    if mine is None or mine.tokens <= 0:
        return None
    ahead = await session.scalar(
        select(func.count())
        .select_from(HuntTokens)
        .where(
            (HuntTokens.tokens > mine.tokens)
            | ((HuntTokens.tokens == mine.tokens) & (HuntTokens.reached_at < mine.reached_at))
        )
    )
    return int(ahead or 0) + 1


async def finish(session: AsyncSession, now: datetime) -> list[Place] | None:
    """After the end: reward the top once (None if not yet or already done)."""
    if now < END:
        return None
    done = await session.execute(
        insert(AppSetting)
        .values(key="hunt:finished", value={"at": now.isoformat()})
        .on_conflict_do_nothing(index_elements=["key"])
        .returning(AppSetting.key)
    )
    if done.first() is None:
        return None
    winners = await top(session)
    kind, value = economy.HUNT_TOP_REWARD
    from hockey_bot.game import notices

    for p in winners:
        user = await session.get(User, p.user_id)
        await loot.grant(session, user, kind, value, f"hunt:top:{p.place}")
        await notices.push(session, p.user_id, "hunt_top", place=p.place, tokens=p.tokens)
    return winners
