"""/ledger: the last coin changes, cards and choices of a player for support."""

from __future__ import annotations

import pytest

from hockey_bot.game import admin, coinpacks
from hockey_bot.game.ledger import change_coins

from .test_game_services import new_player

pytestmark = pytest.mark.db


async def test_activity_shows_a_pack_purchase(session_factory):
    sf = session_factory
    uid = await new_player(sf, 7801)
    async with sf() as s, s.begin():
        await change_coins(s, uid, 5000, "test", "test:ledger")
        opened = await coinpacks.open_pack(s, uid, "rare", "k1")
    async with sf() as s:
        a = await admin.activity(s, "7801")
    assert a.user.id == uid
    assert a.ledger[0].reason == "coin_pack" and a.ledger[0].delta == -1200
    assert {c.id for c, _ in a.cards} >= {c.id for c in opened.cards}
    assert all(c.source == "cpack:rare" for c, _ in a.cards[: len(opened.cards)])
