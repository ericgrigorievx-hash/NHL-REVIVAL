"""«Неделя подарков»: a known gift every Moscow day, taken once on its day; a timed post."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from hockey_bot.bot import announce, keyboards, texts
from hockey_bot.db.models import Pack, User
from hockey_bot.game import economy, giftweek, shop
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.paths import project_root

from .test_game_services import new_player

START = datetime.fromisoformat(economy.GIFT_WEEK_START)


def test_week_runs_from_noon_of_day_one_to_the_end_of_day_seven():
    assert START == datetime(2026, 10, 13, 9, tzinfo=UTC)  # 12:00 MSK
    assert giftweek.day_index(START - timedelta(seconds=1)) is None
    assert giftweek.day_index(START) == 0
    assert giftweek.day_index(datetime(2026, 10, 13, 21, tzinfo=UTC)) == 1  # 14.10 00:00 MSK
    assert giftweek.day_index(giftweek.end() - timedelta(seconds=1)) == 6
    assert giftweek.day_index(giftweek.end()) is None
    assert giftweek.end() == datetime(2026, 10, 19, 21, tzinfo=UTC)
    assert [giftweek.title(i) for i in (0, 6)] == ["1000 монет", "Карта Team of the Week на выбор"]


def test_post_lists_every_day_with_premium_emoji_and_waits_for_noon():
    post = next(p for p in announce.POSTS if p.code == "gift_week")
    # timed posts go last, in time order: run() sends the posts one by one and waits for each
    timed = announce.POSTS[announce.POSTS.index(post) :]
    assert all(p.at for p in timed) and [p.at for p in timed] == sorted(p.at for p in timed)
    assert post.at == economy.GIFT_WEEK_START
    text = announce.gift_week_text()
    assert text.count("<tg-emoji") == 1 + len(economy.GIFT_WEEK)
    assert "Вт 13.10" in text and "Пн 19.10" in text
    bare = re.sub(r"<tg-emoji[^>]*>.*?</tg-emoji>", "", text)
    assert not re.findall(r"[\U0001F000-\U0001FAFF☀-➿]", bare)
    assert (project_root() / "data/announce/gift_week.jpg").exists()


@pytest.mark.db
async def test_each_day_once_and_only_on_its_day(session_factory):
    sf = session_factory
    uid = await new_player(sf, 6901)
    day1 = START + timedelta(hours=1)
    day2 = START + timedelta(days=1)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        coins = user.coins
        view = await shop.view(s, user, day1)
        assert view.gift_week == (0, True)
        assert "Неделя подарков" in texts.shop_text(view, 0, day1)
        assert "shop_gw" in str(keyboards.shop(view, []))
        assert await giftweek.claim(s, user, day1)
        with pytest.raises(AlreadyDone):
            await giftweek.claim(s, user, day1)
        await s.refresh(user)
        assert user.coins == coins + 1000
        assert (await shop.view(s, user, day1)).gift_week == (0, False)
        assert (await shop.view(s, user, day2)).gift_week == (1, True)
        await giftweek.claim(s, user, day2)  # a 3-card choice
        packs = (await s.scalars(select(Pack.pack_type).where(Pack.user_id == uid))).all()
        assert "standard" in packs
        with pytest.raises(GameError):
            await giftweek.claim(s, user, giftweek.end())


@pytest.mark.db
async def test_timed_post_sleeps_until_its_moment(session_factory, monkeypatch):
    await new_player(session_factory, 6902)
    waits = []

    async def fake_sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr(announce.asyncio, "sleep", fake_sleep)
    post = announce.Post(
        "timed_test",
        "announce/gift_week.jpg",
        "hi",
        lambda bot: [],
        at=(datetime.now(UTC) + timedelta(hours=2)).isoformat(),
    )

    class Bot:
        async def send_photo(self, *a, **k):
            from types import SimpleNamespace

            return SimpleNamespace(photo=[SimpleNamespace(file_id="F")])

    sent, _ = await announce.send_post(Bot(), session_factory, post)
    assert sent >= 1 and 7100 < waits[0] <= 7200
