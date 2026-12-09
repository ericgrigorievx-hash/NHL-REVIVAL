"""FACEOFF Pass tracks and FACEOFF+ perks."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from hockey_bot.db.models import RewardGrant, User, UserCard
from hockey_bot.game import admin, economy, nhlpass, packs, plus, users
from hockey_bot.game.rewards import daily_trophy

IN_SEASON = datetime(2026, 10, 10, 12, 0, tzinfo=UTC)


async def player(sf, tg_id: int) -> int:
    async with sf() as s, s.begin():
        user, _ = await users.get_or_create_user(s, tg_id, f"Игрок {tg_id}")
        await users.choose_side(s, user.id, "NHL", random.Random(tg_id))
        return user.id


async def test_free_track_then_plus_catches_up(session_factory):
    sf = session_factory
    uid = await player(sf, 8001)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        added, texts = await nhlpass.add_xp(s, user, economy.PASS_LEVEL_XP * 10, IN_SEASON)
        assert added == economy.PASS_LEVEL_XP * 10
        assert texts == ["FACEOFF Pass · уровень 10: награда ждёт, заберите её в «Пассе»"]
        assert len(await nhlpass.pending(s, uid, IN_SEASON)) == 10  # nothing paid by itself
        got = await nhlpass.claim(s, user, IN_SEASON)
        assert len(got) == 10 and all(t.startswith("FACEOFF Pass ·") for t in got)
        assert await nhlpass.claim(s, user, IN_SEASON) == []  # idempotent
        until = await plus.grant(s, user, 30, IN_SEASON, "test:plus")
        assert until == IN_SEASON + timedelta(days=30)
        assert len(await nhlpass.pending(s, uid, IN_SEASON)) == 10  # Pass+ levels wait
        assert len(await nhlpass.claim(s, user, IN_SEASON)) == 10
        from .picks import take_all

        await take_all(s, uid)  # season cards are a choice now
        exclusive = (
            await s.scalars(
                select(UserCard).where(
                    UserCard.user_id == uid, UserCard.template_id.like("pass_plus:%")
                )
            )
        ).all()
        assert len(exclusive) == 1  # Pass+ level 10: Boeser 77, caught up after subscribing
        assert economy.pass_reward("plus", 30) == ("template", (economy.PASS_PLUS_CARDS[30], 0))
        plus_cards = sum(
            economy.pass_reward("plus", lvl)[0] in ("pack", "card", "template")
            for lvl in range(1, economy.PASS_MAX_LEVEL + 1)
        )
        assert plus_cards == 17
        view = await nhlpass.view(s, uid, IN_SEASON)
        assert view.is_plus and view.level == 10
    async with sf() as s:
        assert (await s.get(User, uid)).coins > economy.STARTING_COINS + economy.PLUS_MONTHLY_COINS


async def test_plus_perks_discount_and_trophies(session_factory, no_sales):
    sf = session_factory
    uid = await player(sf, 8101)
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        await admin.give_plus(s, 999, "8101", 30, now)
        assert await plus.is_plus(s, uid, now)
        before = (await s.get(User, uid)).coins
        await packs.buy_pack_with_coins(s, uid, "k", "single")
        after = (await s.get(User, uid)).coins
    assert before - after == round(economy.SINGLE_PACK_PRICE * (1 - economy.PLUS_SHOP_DISCOUNT))
    got = []
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        for i in range(economy.PLUS_TROPHIES_PER_DAY + 1):
            s.add(RewardGrant(user_id=uid, source_key=f"match:{7000 + i}", payload={"won": True}))
            await s.flush()
            got.append(await daily_trophy(s, user, now, random.Random(i), is_plus=True))
    assert sum(1 for t in got if t) == economy.PLUS_TROPHIES_PER_DAY


def test_pass_plus_track_is_worth_it():
    free = [economy.pass_reward("free", lvl) for lvl in range(1, 31)]
    paid = [economy.pass_reward("plus", lvl) for lvl in range(1, 31)]
    assert free.count(("card", "season")) == 1
    assert paid.count(("pack", "pick75")) == 10 and paid.count(("card", "totw")) == 4
    assert paid[0] == ("card", "totw")  # right after buying FACEOFF+
    assert [r for r in paid if r[0] == "template"] == [
        ("template", (economy.PASS_PLUS_CARDS[lvl], 0)) for lvl in (10, 20, 30)
    ]
    assert nhlpass.season_at(IN_SEASON).code == "s1"
    assert nhlpass.season_at(datetime(2027, 1, 2, tzinfo=UTC)) is None


def test_pass_plus_track_has_no_coins():
    """Pass+ is sold for rubles alone now: its track gives cards and card XP, never coins."""
    paid = [economy.pass_reward("plus", lvl) for lvl in range(1, economy.PASS_MAX_LEVEL + 1)]
    assert all(kind != "coins" for kind, _ in paid)
    assert paid.count(("lineup_xp", 300)) == economy.PASS_MAX_LEVEL - 17


async def test_pass_plus_bought_alone_opens_the_paid_track(session_factory):
    from hockey_bot.db.models import Notice

    sf = session_factory
    uid = await player(sf, 8201)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        await nhlpass.add_xp(s, user, economy.PASS_LEVEL_XP * 5, IN_SEASON)
        assert len(await nhlpass.pending(s, uid, IN_SEASON)) == 5  # free track only
        assert not (await nhlpass.view(s, uid, IN_SEASON)).is_plus
        got_user, new = await admin.give_pass(s, 999, "8201", IN_SEASON)
        assert got_user.id == uid and new
        _, again = await admin.give_pass(s, 999, "8201", IN_SEASON)
        assert not again  # a repeated command gives nothing
        assert not await plus.is_plus(s, uid, IN_SEASON)  # no FACEOFF+ with it
        assert len(await nhlpass.pending(s, uid, IN_SEASON)) == 10  # both tracks now
        coins = user.coins
        got = await nhlpass.claim(s, user, IN_SEASON)
        assert len(got) == 10
        view = await nhlpass.view(s, uid, IN_SEASON)
        assert view.is_plus and view.plus_until is None
        notices = (await s.scalars(select(Notice.kind).where(Notice.user_id == uid))).all()
        assert notices == ["pass_given"]
    async with sf() as s:
        # the five free levels pay 120 each (level 5 a pack); Pass+ levels added no coins
        assert (await s.get(User, uid)).coins - coins == 4 * 120


async def test_give_pass_outside_a_season(session_factory):
    from hockey_bot.game.errors import GameError

    sf = session_factory
    await player(sf, 8202)
    async with sf() as s, s.begin():
        try:
            await admin.give_pass(s, 999, "8202", datetime(2027, 1, 2, tzinfo=UTC))
        except GameError as exc:
            assert "нет сезона" in exc.message
        else:
            raise AssertionError("no season, nothing to give")


def test_pass_plus_and_bundles_sold_by_the_seller():
    from urllib.parse import unquote

    from hockey_bot.bot import keyboards, texts
    from hockey_bot.game import shop

    codes = [o.code for o in shop.offers(datetime(2026, 10, 18, 12, tzinfo=UTC))]
    assert "pass_plus" in codes and "bs_bundle" in codes
    assert economy.PASS_PLUS_PRICE_RUB == 500 and economy.BS_BUNDLE_PRICE_RUB == 300
    assert economy.HW_BUNDLE_PRICE_RUB == 480
    buy = keyboards.offer("pass_plus").inline_keyboard[0][0]
    assert buy.text == "Купить за 500 ₽" and "FACEOFF Pass+" in unquote(buy.url)
    if not economy.PAYMENTS_ON:
        assert "hw_bundle" in codes
        hw = keyboards.offer("hw_bundle").inline_keyboard[0][0]
        assert hw.text == "Купить за 480 ₽" and "Хэллоуин" in unquote(hw.url)
    assert "500 ₽" in texts.offer_text("pass_plus")
    assert "ничего случайного" in texts.offer_text("pass_plus")
