"""Profiles, choosing a side and the free starter line."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, LineupSlot, User, UserCard
from hockey_bot.game import economy
from hockey_bot.game.errors import AlreadyDone, GameError, NotFound
from hockey_bot.game.ledger import change_coins, grant_once, lock_user
from hockey_bot.sim.types import SLOTS

SIDES = ("NHL", "KHL")
SIDE_NAMES = {"NHL": "НХЛ", "KHL": "КХЛ"}


def clean_display_name(raw: str | None) -> str:
    name = " ".join((raw or "").split())[:32]
    return name or "Игрок"


async def get_or_create_user(
    session: AsyncSession, tg_id: int, display_name: str | None
) -> tuple[User, bool]:
    name = clean_display_name(display_name)
    stmt = (
        insert(User)
        .values(tg_id=tg_id, display_name=name)
        .on_conflict_do_nothing(index_elements=[User.tg_id])
        .returning(User.id)
    )
    created_id = await session.scalar(stmt)
    user = await session.scalar(select(User).where(User.tg_id == tg_id))
    assert user is not None
    if created_id is None and (
        user.display_name != name or user.last_seen_at < datetime.now(UTC) - timedelta(minutes=10)
    ):
        # write only when something changed, not on every button press
        await session.execute(
            update(User)
            .where(User.id == user.id)
            .values(last_seen_at=func.now(), display_name=name)
        )
        user.display_name = name
    return user, created_id is not None


async def get_user_by_tg(session: AsyncSession, tg_id: int) -> User | None:
    return await session.scalar(select(User).where(User.tg_id == tg_id))


async def get_user(session: AsyncSession, user_id: int) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise NotFound("Игрок не найден.")
    return user


@dataclass(frozen=True, slots=True)
class StarterResult:
    side: str
    card_names: list[str]
    coins: int


async def choose_side(
    session: AsyncSession, user_id: int, side: str, rng: random.Random | None = None
) -> StarterResult:
    """Pick NHL or KHL once and receive the starter line (6 cards) and starting coins."""
    if side not in SIDES:
        raise GameError("Выберите НХЛ или КХЛ.")
    user = await lock_user(session, user_id)
    if user.side is not None:
        raise AlreadyDone(f"Сторона уже выбрана: {SIDE_NAMES[user.side]}.")
    user.side = side
    await session.flush()
    names = await grant_starter_line(session, user_id, side, rng or random.SystemRandom())
    await change_coins(session, user_id, economy.STARTING_COINS, "starter", "starter_coins")
    return StarterResult(side, names, economy.STARTING_COINS)


async def start_player(
    session: AsyncSession, user_id: int, rng: random.Random | None = None
) -> StarterResult:
    """The first /start: no choice to make. The player gets a side by chance (it is his team in
    the NHL vs KHL events), a starter line of both leagues (the league of every slot by chance)
    and the starting coins. Repeating it is refused."""
    rng = rng or random.SystemRandom()
    user = await lock_user(session, user_id)
    if user.side is not None:
        raise AlreadyDone(f"Сторона уже выбрана: {SIDE_NAMES[user.side]}.")
    user.side = rng.choice(SIDES)
    await session.flush()
    names = await grant_starter_line(session, user_id, None, rng)
    await change_coins(session, user_id, economy.STARTING_COINS, "starter", "starter_coins")
    return StarterResult(user.side, names, economy.STARTING_COINS)


async def grant_starter_line(
    session: AsyncSession, user_id: int, league: str | None, rng: random.Random
) -> list[str]:
    """Six cards of the Default collection up to STARTER_MAX_OVR. `league` None: the league of
    every slot is drawn, so the line mixes the NHL and the KHL."""
    if not await grant_once(session, user_id, "starter_line", {"league": league or "mixed"}):
        raise AlreadyDone("Стартовое звено уже выдано.")
    templates = (
        await session.scalars(
            select(CardTemplate).where(
                CardTemplate.collection == "default",
                CardTemplate.league.in_([league] if league else list(SIDES)),
                CardTemplate.enabled.is_(True),
                CardTemplate.base_ovr <= economy.STARTER_MAX_OVR,
            )
        )
    ).all()
    names: list[str] = []
    for slot in SLOTS:
        slot_league = league or rng.choice(SIDES)
        pool = sorted(
            (t for t in templates if t.position == slot and t.league == slot_league),
            key=lambda t: t.id,
        )
        if not pool:
            raise GameError(f"В каталоге нет карточек для позиции {slot}.")
        # a mixed line is drawn; a line of one league keeps the fixed rule (old players, tests)
        tpl = rng.choice(pool) if league is None else pool[user_id % len(pool)]
        card = UserCard(user_id=user_id, template_id=tpl.id, level=0, source="starter")
        session.add(card)
        await session.flush()
        session.add(LineupSlot(user_id=user_id, slot=slot, user_card_id=card.id))
        names.append(f"{slot} {tpl.last_name.title()} ({tpl.base_ovr})")
    await session.flush()
    return names


def now_utc() -> datetime:
    return datetime.now(UTC)
