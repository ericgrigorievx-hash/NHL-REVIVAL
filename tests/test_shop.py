"""Shop: daily cards shown before buying, a free daily gift, FACEOFF+ bonuses, offers."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

import pytest

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import User
from hockey_bot.game import admin, economy, packs, shop
from hockey_bot.game.errors import AlreadyDone, GameError

from .test_game_services import new_player

pytestmark = pytest.mark.db
NOW = datetime(2026, 10, 15, 12, tzinfo=UTC)


async def test_daily_cards_same_for_everyone_and_change_at_midnight(session_factory):
    sf = session_factory
    async with sf() as s:
        a = await shop.daily_cards(s, NOW, False)
        b = await shop.daily_cards(s, NOW + timedelta(hours=8), False)  # 23:00 MSK, same day
        c = await shop.daily_cards(s, NOW + timedelta(hours=10), False)  # next MSK day
        p = await shop.daily_cards(s, NOW, True)
    assert [t.id for t in a] == [t.id for t in b]
    assert [t.id for t in a] != [t.id for t in c]
    assert len(a) == len(economy.SHOP_DAILY_SLOTS) and len(p) == len(a) + 1
    for t, (lo, hi) in zip(a, economy.SHOP_DAILY_SLOTS, strict=True):
        assert lo <= t.base_ovr <= hi


async def test_buy_daily_card_once(session_factory):
    sf = session_factory
    uid = await new_player(sf, 5501)
    async with sf() as s, s.begin():
        await admin.give_coins(s, 999, "5501", 20000)
        user = await s.get(User, uid)
        cards = await shop.daily_cards(s, NOW, False)
        before = user.coins
        card, price = await shop.buy_daily(s, user, 0, NOW)
        assert card.template_id == cards[0].id
        assert price == shop.card_price(cards[0].base_ovr)
        with pytest.raises(AlreadyDone):
            await shop.buy_daily(s, user, 0, NOW)
        with pytest.raises(GameError):
            await shop.buy_daily(s, user, 3, NOW)  # the 4th card is FACEOFF+ only
        assert (await s.get(User, uid)).coins == before - price
        assert await shop.bought_today(s, uid, NOW) == {0}


async def test_daily_gift_once_and_plus_bonus(session_factory):
    sf = session_factory
    uid = await new_player(sf, 5502)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        got = await shop.daily_gift(s, user, NOW, random.Random(1))
        assert got
        with pytest.raises(AlreadyDone):
            await shop.daily_gift(s, user, NOW)
        with pytest.raises(GameError):
            await shop.plus_bonus(s, user, NOW)
        await admin.give_plus(s, 999, "5502", 30, NOW - timedelta(days=1))
        got = await shop.plus_bonus(s, user, NOW)
        assert got[0] == f"{economy.PLUS_DAILY_COINS} монет" and len(got) == 2
        with pytest.raises(AlreadyDone):
            await shop.plus_bonus(s, user, NOW)
        weekly = [
            p for p in await packs.list_unopened(s, uid) if p.source_key.startswith("plusweek")
        ]
        assert weekly and packs.full_list(weekly[0])  # paid: the whole list


async def test_free_choice_shows_whole_list_and_grows_with_the_line(session_factory):
    sf = session_factory
    uid = await new_player(sf, 5503)
    async with sf() as s, s.begin():
        free = await packs.grant_pack(s, uid, "single", "trophy:x:3")
        await admin.give_coins(s, 999, "5503", 5000)
        bought = await packs.buy_pack_with_coins(s, uid, "k1", "single")
        p_free = await packs.get_pack(s, uid, free)
        p_bought = await packs.get_pack(s, uid, bought)
        pool = await packs.eligible(s, uid, p_free)
        assert len(pool) > 3 and pool == await packs.eligible(s, uid, p_free)  # no chance
        assert max(t.base_ovr for t in await packs.eligible(s, uid, p_bought)) <= 69
        cap = await packs.free_cap(s, uid, 69)
        assert 69 <= cap <= economy.FREE_PICK_SOFT_CAP
        assert max(t.base_ovr for t in pool) == cap


async def test_free_cap_follows_weakest_card_but_stops_at_soft_cap(session_factory):
    from sqlalchemy import select

    from hockey_bot.db.models import CardTemplate, LineupSlot, UserCard

    sf = session_factory
    uid = await new_player(sf, 5504)
    async with sf() as s, s.begin():
        slots = (await s.scalars(select(LineupSlot).where(LineupSlot.user_id == uid))).all()
        strong = await s.scalar(
            select(CardTemplate.id).where(
                CardTemplate.collection == "default", CardTemplate.base_ovr >= 74
            )
        )
        for slot in slots:  # every slot plays a 74+ card: the cap stops at the soft cap
            card = UserCard(user_id=uid, template_id=strong, level=0, source="test")
            s.add(card)
            await s.flush()
            slot.user_card_id = card.id
        await s.flush()
        assert await packs.free_cap(s, uid, 69) == economy.FREE_PICK_SOFT_CAP
        assert await packs.free_cap(s, uid, 75) == 75  # a higher nominal cap stays


async def test_daily_gift_is_a_calendar(session_factory):
    days = [NOW.date() + timedelta(days=i) for i in range(7)]
    assert {shop.gift_of(d) for d in days} == set(economy.DAILY_GIFT)
    assert shop.gift_of(days[0]) == shop.gift_of(days[0] + timedelta(days=7))
    assert all(shop.gift_title(d) for d in days)


def test_shop_screens_render(monkeypatch):
    when = datetime(2026, 10, 12, tzinfo=UTC)
    # only the hand-sold bundle is shown while the payment provider is off
    assert [o.code for o in shop.offers(when)] == ["bs_bundle"]
    assert "Ранний доступ" not in str(keyboards.halloween(False, False, "on"))
    monkeypatch.setattr(economy, "PAYMENTS_ON", True)
    offers = shop.offers(when)
    assert [o.code for o in offers] == ["bs_bundle", "hw_bundle", "plus"]
    for code in ("hw_bundle", "sp_bundle", "bs_bundle", "plus", "cap_hit"):
        assert rendering.render_summary(texts.offer_text(code), "offer")[:2] == b"\xff\xd8"
        assert "доступно позже" in str(keyboards.offer(code)) or code == "plus"
    assert "больше" in texts.plus_text(None)


async def test_totw_promo_two_cards_per_player(session_factory, monkeypatch, no_sales):
    sf = session_factory
    uid = await new_player(sf, 5520)
    now = datetime.now(UTC)
    promo = dict(economy.TOTW_PROMO)
    promo["sale"] = ((now - timedelta(days=1)).isoformat(), (now + timedelta(days=1)).isoformat())
    monkeypatch.setattr(economy, "TOTW_PROMO", promo)
    async with sf() as s, s.begin():
        await admin.give_coins(s, 999, "5520", 3 * promo["price"])
        kind = promo["kind"]
        suffix = economy.PICK_ID_SUFFIX[kind]
        first = await packs.buy_pack_with_coins(s, uid, "p1", kind)
        pool = await packs.eligible(s, uid, await packs.get_pack(s, uid, first))
        assert len(pool) == 12 and all(t.id.endswith(suffix) for t in pool)  # this week only
        await packs.buy_pack_with_coins(s, uid, "p2", kind)
        with pytest.raises(GameError):
            await packs.buy_pack_with_coins(s, uid, "p3", kind)  # the limit is 2
        with pytest.raises(GameError, match="закончилась"):
            await packs.buy_pack_with_coins(s, uid, "p4", "totw2")  # an old week's button
        user = await s.get(User, uid)
        assert (await shop.view(s, user, now)).promo_left == 0
    promo["sale"] = ((now + timedelta(days=1)).isoformat(), (now + timedelta(days=2)).isoformat())
    uid2 = await new_player(sf, 5521)
    async with sf() as s, s.begin():
        await admin.give_coins(s, 999, "5521", promo["price"])
        with pytest.raises(GameError):
            await packs.buy_pack_with_coins(s, uid2, "q1", promo["kind"])  # not on sale yet
        assert (await shop.view(s, await s.get(User, uid2), now)).promo_left is None
