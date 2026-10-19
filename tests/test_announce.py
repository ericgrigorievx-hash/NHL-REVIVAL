"""One-time post: every player once, resumable, the picture is uploaded once."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from hockey_bot.bot import announce
from hockey_bot.bot.community_sync import targets

from .test_game_services import new_player

pytestmark = pytest.mark.db


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_photo(self, chat_id, photo, caption, reply_markup, parse_mode=None):
        self.sent.append((chat_id, photo))
        return SimpleNamespace(photo=[SimpleNamespace(file_id="FILE")])


async def test_post_once(session_factory):
    for i in range(3):
        await new_player(session_factory, 7500 + i)
    bot = FakeBot()
    sent, failed = await announce.send_post(bot, session_factory, announce.POSTS[0])
    assert sent == 3 and failed == 0
    assert [p for _, p in bot.sent][1:] == ["FILE", "FILE"]
    assert await announce.send_post(bot, session_factory, announce.POSTS[0]) == (0, 0)


async def test_salavat_posts_go_to_chat_channel_and_players_five_minutes_apart(
    session_factory, monkeypatch
):
    sf = session_factory
    await new_player(sf, 7510)
    event, bundle = (p for p in announce.POSTS if p.code.startswith("salavat_"))
    bot = FakeBot()
    # the bundle never goes out before the event post
    assert await announce.send_post(bot, sf, bundle) == (0, 0) and bot.sent == []
    await announce.send_post(bot, sf, event)
    public = [chat for chat, _ in bot.sent if isinstance(chat, str)]
    assert public == targets()  # our chat and our channel, once
    waits = []

    async def fake_sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr(announce.asyncio, "sleep", fake_sleep)
    bot.sent.clear()
    await announce.send_post(bot, sf, bundle)
    assert waits and 290 < waits[0] <= 300  # five minutes after the event post started
    assert [c for c, _ in bot.sent if isinstance(c, str)] == targets()
    # a restart sends nothing twice
    bot.sent.clear()
    await announce.send_post(bot, sf, event)
    await announce.send_post(bot, sf, bundle)
    assert bot.sent == []
    started = await announce._started(sf, "salavat_event", mark=False)
    assert datetime.now(UTC) - started < timedelta(minutes=1)


async def test_newcomers_do_not_get_old_posts(session_factory):
    from sqlalchemy import update

    from hockey_bot.db.models import User

    sf = session_factory
    old = await new_player(sf, 7520)
    bot = FakeBot()
    post = announce.Post("old_post_test", "announce/chat_top.jpg", "hi", lambda bot: [])
    assert (await announce.send_post(bot, sf, post))[0] >= 1
    newcomer = await new_player(sf, 7521)
    async with sf() as s, s.begin():
        await s.execute(
            update(User)
            .where(User.id == newcomer)
            .values(created_at=datetime.now(UTC) + timedelta(minutes=5))
        )
    bot.sent.clear()
    assert await announce.send_post(bot, sf, post) == (0, 0)  # a restart later: nothing new
    assert old != newcomer


async def test_totw_posts_go_to_the_channel_only(session_factory, monkeypatch):
    import re

    from hockey_bot.game import economy

    sf = session_factory
    await new_player(sf, 7530)
    khl, nhl = (p for p in announce.POSTS if p.code in ("totw3_khl", "totw3_nhl"))
    for post in (khl, nhl):
        text = post.text()
        visible = re.sub(r"<[^>]+>", "", text)
        assert len(visible) <= 1024  # a photo caption
        bare = re.sub(r"<tg-emoji[^>]*>.*?</tg-emoji>", "", text)
        assert not re.findall(r"[\U0001F000-\U0001FAFF☀-➿]", bare)

    async def fake_sleep(seconds):
        return None

    monkeypatch.setattr(announce.asyncio, "sleep", fake_sleep)
    bot = FakeBot()
    assert await announce.send_post(bot, sf, khl) == (0, 0)
    assert await announce.send_post(bot, sf, nhl) == (0, 0)
    channel = economy.SOCIAL_CARDS["channel"][1]
    assert [chat for chat, _ in bot.sent] == [channel, channel]  # no players, no chat
    bot.sent.clear()
    await announce.send_post(bot, sf, khl)
    assert bot.sent == []  # once


async def test_totw_posts_to_players_with_the_shop_button(session_factory, monkeypatch):
    sf = session_factory
    await new_player(sf, 7540)
    khl, nhl = (p for p in announce.POSTS if p.code in ("totw3_khl_dm", "totw3_nhl_dm"))
    assert khl.public_buttons is None and nhl.public_buttons is None  # players only
    assert "packs" in khl.dm_buttons("nhlplay_bot")[0].callback_data

    async def fake_sleep(seconds):
        return None

    monkeypatch.setattr(announce.asyncio, "sleep", fake_sleep)
    bot = FakeBot()
    assert (await announce.send_post(bot, sf, khl))[0] >= 1
    assert (await announce.send_post(bot, sf, nhl))[0] >= 1
    assert all(isinstance(chat, int) for chat, _ in bot.sent)  # no chat, no channel
