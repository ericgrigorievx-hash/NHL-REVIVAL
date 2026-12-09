"""One-time New Year card shared by every player, claimed 12 December–7 January MSK."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, RewardGrant, User
from hockey_bot.game import economy, loot
from hockey_bot.game.advent import MSK
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.game.ledger import grant_once, lock_user

CARD_ID = "newyear:NHL_COLORADO_29_MACKINNON"
SOURCE_KEY = "newyear:2027:gift"


def is_open(now: datetime) -> bool:
    return (
        datetime.fromisoformat(economy.NEW_YEAR_RELEASE) <= now < datetime(2027, 1, 8, tzinfo=MSK)
    )


async def claimed(session: AsyncSession, user_id: int) -> bool:
    return (
        await session.scalar(
            select(RewardGrant.id).where(
                RewardGrant.user_id == user_id, RewardGrant.source_key == SOURCE_KEY
            )
        )
    ) is not None


async def claim(session: AsyncSession, user: User, now: datetime) -> str:
    if not is_open(now):
        raise GameError("Новогодний подарок доступен с 12 декабря по 7 января.")
    user = await lock_user(session, user.id)
    if await claimed(session, user.id):
        raise AlreadyDone("Новогодний подарок уже получен.")
    template = await session.get(CardTemplate, CARD_ID)
    if template is None or not template.enabled:
        raise GameError("Праздничная карта пока готовится.")
    if not await grant_once(session, user.id, SOURCE_KEY):
        raise AlreadyDone("Новогодний подарок уже получен.")
    reward = await loot.grant(session, user, "template", (CARD_ID, 0), SOURCE_KEY)
    if reward is None:
        raise GameError("Не удалось выдать праздничную карту.")
    return reward.text
