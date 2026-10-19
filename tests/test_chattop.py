"""Daily chat top-3: counting, only bot players, admins excluded, paid once."""

from __future__ import annotations

from datetime import date

import pytest

from hockey_bot.bot.chattop import top_text
from hockey_bot.db.models import User
from hockey_bot.game import chattop, economy

from .test_game_services import new_player

pytestmark = pytest.mark.db


@pytest.fixture(autouse=True)
def _message_mechanics_on(monkeypatch):
    """The message-based mechanics are off in production (economy.CHAT_MESSAGE_TOP); the code
    stays and these tests keep checking it."""
    monkeypatch.setattr(economy, "CHAT_MESSAGE_TOP", True)


async def test_top3_paid_once(session_factory):
    sf = session_factory
    ids = [await new_player(sf, 7400 + i) for i in range(5)]
    day = date(2026, 10, 6)
    async with sf() as s, s.begin():
        tg = {uid: (await s.get(User, uid)).tg_id for uid in ids}
        plan = {ids[0]: 30, ids[1]: 25, ids[2]: 20, ids[3]: 5, ids[4]: 40}  # ids[4] is an admin
        for uid, n in plan.items():
            for _ in range(n):
                await chattop.record(s, tg[uid], f"p{uid}", day)
        for _ in range(50):
            await chattop.record(s, 999_000_111, "not a player", day)
        coins = {uid: (await s.get(User, uid)).coins for uid in ids}
    async with sf() as s, s.begin():
        top = await chattop.finish(s, day, {tg[ids[4]]})
        assert [p.user.id for p in top] == ids[:3]
        assert [p.messages for p in top] == [30, 25, 20]
        assert await chattop.finish(s, day, {tg[ids[4]]}) is None  # never twice
    async with sf() as s:
        for place, uid in enumerate(ids[:3], 1):
            reward = dict(economy.CHAT_TOP_REWARDS[place])["coins"]
            assert (await s.get(User, uid)).coins == coins[uid] + reward
        assert (await s.get(User, ids[3])).coins == coins[ids[3]]
    assert "Топ чата" in top_text(day, top, final=True)
    assert "Никто" in top_text(day, [], final=True)


def test_counts_filter():
    assert not chattop.counts("ок", False)
    assert chattop.counts("привет", False)
    assert chattop.counts(None, True)


async def test_board_top20(session_factory):
    from hockey_bot.bot.chattop import board_text

    day = date(2026, 10, 7)
    async with session_factory() as s, s.begin():
        for i in range(25):
            for _ in range(i + 1):
                await chattop.record(s, 880_000 + i, f"user{i}", day)
        rows = await chattop.board(s, day, 20)
    assert len(rows) == 20 and rows[0][1] == 25 and rows[-1][1] == 6
    text = board_text(day, rows, [])
    assert "Топ-20" in text and "user24 — 25" in text


def test_position_icons():
    from hockey_bot.bot import texts

    assert texts.pos_key("G") == "goalie"
    assert texts.pos_key("LD") == "defense" and texts.pos_key("RD") == "defense"
    assert texts.pos_key("C") == "forward" and texts.pos_key("RW") == "forward"
    assert "tg-emoji" in texts.pos_icon("G")


def test_awards_post():
    from types import SimpleNamespace as N

    from hockey_bot.bot.chattop import awards_text

    top = [N(place=1, user=N(tg_id=5), name="Анна <b>", messages=21)]
    text = awards_text(date(2026, 10, 6), top)
    assert "Награды за 06.10 выданы" in text and "tg://user?id=5" in text
    assert "21 сообщение" in text and "&lt;b&gt;" in text
