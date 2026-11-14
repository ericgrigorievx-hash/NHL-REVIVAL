"""The first /start: no side to choose, a line of both leagues and the coins, once."""

from __future__ import annotations

import random

import pytest
from sqlalchemy import select

from hockey_bot.db.models import CardTemplate, LineupSlot, User, UserCard
from hockey_bot.game import economy, users
from hockey_bot.game.errors import AlreadyDone
from hockey_bot.sim.types import SLOTS


async def test_a_new_player_starts_without_a_choice(session_factory):
    sf = session_factory
    leagues = set()
    for n in range(6):
        async with sf() as s, s.begin():
            user, _ = await users.get_or_create_user(s, 9400 + n, f"Новичок {n}")
            got = await users.start_player(s, user.id, random.Random(n))
            assert got.side in users.SIDES and got.coins == economy.STARTING_COINS
            assert len(got.card_names) == len(SLOTS)
            uid = user.id
        async with sf() as s:
            user = await s.get(User, uid)
            assert user.side == got.side and user.coins == economy.STARTING_COINS
            rows = (
                await s.execute(
                    select(LineupSlot.slot, CardTemplate.league, CardTemplate.base_ovr)
                    .join(UserCard, UserCard.id == LineupSlot.user_card_id)
                    .join(CardTemplate, CardTemplate.id == UserCard.template_id)
                    .where(LineupSlot.user_id == uid)
                )
            ).all()
            assert sorted(r.slot for r in rows) == sorted(SLOTS)
            assert all(r.base_ovr <= economy.STARTER_MAX_OVR for r in rows)
            leagues |= {r.league for r in rows}
        async with sf() as s, s.begin():
            with pytest.raises(AlreadyDone):
                await users.start_player(s, uid)
    assert leagues == {"NHL", "KHL"}  # lines mix both leagues
