"""«Элита FACEOFF»: the pink avatar check, joining, 🩷 from matches and the day, the shop, the
shared goals, the top and the cards of the event."""

from __future__ import annotations

import json
import random
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import func, select

from hockey_bot.bot import announce
from hockey_bot.bot.handlers import elite as screens
from hockey_bot.db.models import Notice, User, UserCard
from hockey_bot.game import economy, elite, themes
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError

from .test_game_services import TIMING, new_player, play_match_to_end

ROOT = Path(__file__).resolve().parents[1]


def picture(*colors: tuple[int, int, int]) -> bytes:
    """A 160 px picture of equal vertical stripes of the colours."""
    image = Image.new("RGB", (160, 160))
    width = 160 // len(colors)
    for i, color in enumerate(colors):
        image.paste(color, (i * width, 0, (i + 1) * width, 160))
    out = BytesIO()
    image.save(out, "JPEG")
    return out.getvalue()


@pytest.fixture
def running(monkeypatch):
    """Shift the event so that the real clock is inside it (matches use the real clock)."""
    now = datetime.now(UTC)
    monkeypatch.setattr(elite, "START", now - timedelta(hours=1))
    monkeypatch.setattr(elite, "END", now + timedelta(hours=20))
    monkeypatch.setattr(elite, "CLOSE", now + timedelta(hours=44))
    return now


def test_pink_avatars():
    hot, light, magenta = (255, 79, 163), (255, 192, 203), (230, 40, 200)
    pastel = (248, 213, 219)  # the pale hoodie of the community avatar
    for pink in (hot, light, magenta, pastel):
        assert elite.pink_share(picture(pink)) > 0.95, pink
    crimson, skin, light_skin = (200, 16, 46), (224, 172, 150), (240, 200, 190)
    for other in (crimson, skin, light_skin, (220, 30, 30), (40, 90, 220), (128, 128, 128)):
        assert elite.pink_share(picture(other)) < 0.05, other
    for other in ((250, 250, 250), (20, 5, 10)):
        assert elite.pink_share(picture(other)) < 0.05, other
    assert 0.4 < elite.pink_share(picture(hot, (40, 90, 220))) < 0.6
    # a pink hoodie on a fifth of the picture is enough, a pink detail on a tenth is not
    assert elite.is_pink(picture(pastel, skin, (40, 90, 220), (20, 20, 20), (250, 250, 250)))
    tenth = [skin] * 9 + [hot]
    assert not elite.is_pink(picture(*tenth))


def test_cards_of_the_event_are_in_the_catalog():
    cards = {
        c["id"]: c
        for c in json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    }
    assert cards[economy.ELITE_START_CARD]["base_ovr"] == 74
    assert cards[economy.ELITE_GOAL_CARD]["base_ovr"] == 80
    assert cards[economy.ELITE_TOP_CARD]["base_ovr"] == 82
    picks = [c for c in cards.values() if c["collection"] == "elite_pick"]
    assert len(picks) == 3 and {c["base_ovr"] for c in picks} == {77}
    for col in ("elite", "elite_pick", "elite_gold", "elite_crown"):
        assert col in economy.TRADE_LOCKED_COLLECTIONS
    assert economy.ELITE_THEME in themes.THEMES


async def test_join_once_with_a_pink_avatar(session_factory, running):
    sf = session_factory
    uid = await new_player(sf, 8101)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        got = await elite.check(s, user, False, running)
        assert not got.pink and not got.joined
        assert await elite.member(s, uid) is None
        got = await elite.check(s, user, True, running)
        assert got.joined and "Gauthier".upper() in got.card.upper() or "Готье" in got.card
        again = await elite.check(s, user, True, running)
        assert not again.joined
        owned = await s.scalar(
            select(func.count()).where(
                UserCard.user_id == uid, UserCard.template_id == economy.ELITE_START_CARD
            )
        )
        assert owned == 1
        assert await elite.count(s) == 1
        await elite.check(s, user, False, running)  # took the avatar off
        assert await elite.count(s) == 0
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        with pytest.raises(Forbidden):
            await elite.check(s, user, True, elite.CLOSE + timedelta(minutes=1))


async def test_hearts_from_a_match_and_the_day(session_factory, running):
    sf = session_factory
    uid = await new_player(sf, 8111)
    outsider = await new_player(sf, 8112)
    async with sf() as s, s.begin():
        await elite.check(s, await s.get(User, uid), True, running)
        from hockey_bot.game import bots

        mid = (await bots.start_match(s, uid, TIMING, running, random.Random(5))).id
        other = (await bots.start_match(s, outsider, TIMING, running, random.Random(6))).id
    done = await play_match_to_end(sf, mid, running)
    side = "home" if done.home_user_id == uid else "away"
    assert done.rewards[side]["elite"] == economy.ELITE_HEARTS_BOT
    done = await play_match_to_end(sf, other, running)
    side = "home" if done.home_user_id == outsider else "away"
    assert "elite" not in done.rewards[side]  # not in the elite: no 🩷
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        assert await elite.daily(s, user, running) == economy.ELITE_HEARTS_DAILY
        with pytest.raises(AlreadyDone):
            await elite.daily(s, user, running)
        m = await elite.member(s, uid)
        assert m.hearts == m.earned == economy.ELITE_HEARTS_BOT + economy.ELITE_HEARTS_DAILY
        m.checked_at = running - timedelta(hours=1)  # the check is stale: check again first
        m.daily_on = None
        with pytest.raises(Forbidden):
            await elite.daily(s, user, running)


async def test_shop_needs_hearts_and_a_pink_avatar(session_factory, running):
    sf = session_factory
    uid = await new_player(sf, 8121)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        await elite.check(s, user, True, running)
        with pytest.raises(GameError, match="Не хватает"):
            await elite.buy(s, user, "coins", running)
        m = await elite.member(s, uid)
        m.hearts = 25
        coins = user.coins
        got = await elite.buy(s, user, "coins", running)
        assert got == "500 монет" and (await s.get(User, uid)).coins == coins + 500
        await s.refresh(m)
        assert m.hearts == 15 and m.earned == 0  # spending never lowers the top
        assert await elite.buy(s, user, "xp", running)
        goods = {g.code: g for g in await elite.goods(s, uid)}
        assert goods["coins"].bought == 1 and goods["xp"].left == goods["xp"].limit - 1
        with pytest.raises(GameError):
            await elite.buy(s, user, "nothing", running)
        await s.refresh(m)
        m.hearts = 100
        await elite.buy(s, user, "pick77", running)
        with pytest.raises(GameError, match="Лимит"):
            await elite.buy(s, user, "pick77", running)
        m.pink = False
        with pytest.raises(Forbidden, match="розовой авой"):
            await elite.buy(s, user, "coins", running)


async def test_shared_goals_for_every_pink_member(session_factory, running, monkeypatch):
    sf = session_factory
    monkeypatch.setattr(
        economy,
        "ELITE_GOALS",
        (
            (2, "coins", 500, "500 монет"),
            (3, "template", economy.ELITE_GOAL_CARD, "Пастрняк 80"),
        ),
    )
    a, b = await new_player(sf, 8131), await new_player(sf, 8132)
    async with sf() as s, s.begin():
        assert (await elite.check(s, await s.get(User, a), True, running)).goals == []
        got = await elite.check(s, await s.get(User, b), True, running)
        assert got.goals == [2]
        assert await elite.reached_goals(s) == {2}
        notices = await s.scalar(select(func.count()).where(Notice.kind == "elite_goal"))
        assert notices == 2
        user = await s.get(User, a)
        coins = user.coins
        assert await elite.claim_goal(s, user, 2, running) == "500 монет"
        assert (await s.get(User, a)).coins == coins + 500
        with pytest.raises(AlreadyDone):
            await elite.claim_goal(s, user, 2, running)
        assert await elite.claimed_goals(s, a) == {2}
        with pytest.raises(Forbidden, match="ещё не взята"):
            await elite.claim_goal(s, user, 3, running)
        await elite.check(s, await s.get(User, b), False, running)  # b took it off
        assert await elite.reached_goals(s) == {2}  # a reached goal stays reached
        with pytest.raises(Forbidden):
            await elite.claim_goal(s, await s.get(User, b), 2, running)


async def test_top_rewards_once(session_factory, running):
    sf = session_factory
    uids = [await new_player(sf, 8141 + i) for i in range(3)]
    async with sf() as s, s.begin():
        for i, uid in enumerate(uids):
            await elite.check(s, await s.get(User, uid), True, running)
            await elite.add(s, uid, 30 - i * 10, f"test:{i}", running)
        assert [p.user_id for p in await elite.top(s)] == uids
        assert await elite.place_of(s, uids[1]) == 2
        assert await elite.finish(s, elite.END - timedelta(minutes=1)) is None
        paid = await elite.finish(s, elite.END + timedelta(minutes=1))
        assert [p.place for p in paid] == [1, 2, 3]
        assert await elite.finish(s, elite.END + timedelta(minutes=2)) is None
        crown = await s.scalar(
            select(func.count()).where(UserCard.template_id == economy.ELITE_TOP_CARD)
        )
        assert crown == 1
        assert await s.scalar(select(func.count()).where(Notice.kind == "elite_top")) == 3
        assert elite.top_reward(5)[1] == "elite_pick" and elite.top_reward(21) is None


async def test_screen_and_posts(session_factory, running):
    sf = session_factory
    uid = await new_player(sf, 8151)
    async with sf() as s, s.begin():
        await elite.check(s, await s.get(User, uid), True, running)
        await elite.add(s, uid, 70, "test:screen", running)
    view = await screens._view(sf, await _user(sf, uid))
    text = screens.screen_text(view)
    assert "Вы в элите" in text and "Нас в элите: 1" in text
    labels = [b.text for row in screens.screen_kb(view).inline_keyboard for b in row]
    assert any(t.startswith("Отметиться") for t in labels)
    assert any("Карта Элиты 77" in t for t in labels)
    assert "Проверить аву" not in labels  # the check is fresh
    assert "72 часа" in announce.elite_text() and "Пастрняк 80" in announce.elite_text()
    assert "последние 2 часа" in announce.elite_last_text()
    assert (ROOT / "data/announce/elite.jpg").exists()


async def _user(sf, uid: int) -> User:
    async with sf() as s:
        return await s.get(User, uid)


async def test_the_premium_heart_is_made_once(monkeypatch):
    from types import SimpleNamespace

    from hockey_bot.bot import elite_emoji, texts
    from hockey_bot.game import realsources

    monkeypatch.setattr(realsources, "_ui_map", lambda cache={}: cache)  # a clean map
    made: list[int] = []

    class FakeBot:
        async def get_sticker_set(self, name):
            if not made:
                raise RuntimeError("STICKERSET_INVALID")
            return SimpleNamespace(stickers=[SimpleNamespace(custom_emoji_id="555")])

        async def create_new_sticker_set(self, user_id, **kwargs):
            if user_id == 1:  # this admin never started the bot
                raise RuntimeError("PEER_ID_INVALID")
            made.append(user_id)

    assert texts.heart() == "🩷"
    assert await elite_emoji.ensure_heart(FakeBot(), "nhlplay_bot", frozenset({1, 2})) == "555"
    assert made == [2]
    assert texts.heart() == '<tg-emoji emoji-id="555">🩷</tg-emoji>'
    assert await elite_emoji.ensure_heart(FakeBot(), "nhlplay_bot", frozenset({1, 2})) == "555"
    assert made == [2]  # registered: never made twice
    assert elite_emoji.heart_png().startswith(b"\x89PNG")


async def test_admin_stats(session_factory, running):
    sf = session_factory
    a, b = await new_player(sf, 8161), await new_player(sf, 8162)
    async with sf() as s, s.begin():
        await elite.check(s, await s.get(User, a), True, running)
        await elite.check(s, await s.get(User, b), True, running)
        await elite.add(s, a, 30, "test:stats", running)
        await elite.buy(s, await s.get(User, a), "coins", running)
        await elite.check(s, await s.get(User, b), False, running)
    async with sf() as s:
        st = await elite.stats(s)
    assert (st.joined, st.pink, st.earned, st.spent) == (2, 1, 30, 10)
    assert [p.user_id for p in st.top] == [a]
