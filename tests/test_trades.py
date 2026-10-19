"""Trade rooms: invite by Telegram ID, accept, both add cards, chat, both confirm or close."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from hockey_bot.db.models import CardTemplate, User, UserCard
from hockey_bot.game import cards, economy, loot, packs, trades
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound

from .test_game_services import new_player

pytestmark = pytest.mark.db


async def extra_card(sf, uid: int, collection: str = "default") -> int:
    async with sf() as s, s.begin():
        tpl = await s.scalar(
            select(CardTemplate.id).where(CardTemplate.collection == collection).limit(1)
        )
        return (await cards.add_card(s, uid, tpl, source="test")).id


async def played(sf, uid: int, n: int) -> None:
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == uid).values(matches_played=n))


async def can_pay_coins(sf, uid: int) -> None:
    """An older account with enough matches: may pay coins in a trade."""
    async with sf() as s, s.begin():
        await s.execute(
            update(User)
            .where(User.id == uid)
            .values(matches_played=100, created_at=datetime.now(UTC) - timedelta(days=30))
        )


async def test_room_flow_many_for_one(session_factory):
    sf = session_factory
    now = datetime.now(UTC)
    a = await new_player(sf, 9501)
    b = await new_player(sf, 9502, "KHL")
    a1, a2 = await extra_card(sf, a), await extra_card(sf, a)
    top = await extra_card(sf, b)
    make = await extra_card(sf, a, "nhl_make")
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):
            await trades.invite(s, a, 9501, now)
        with pytest.raises(NotFound):
            await trades.invite(s, a, 1234567, now)
    async with sf() as s, s.begin():
        trade, target, created = await trades.invite(s, a, 9502, now)
        tid = trade.id
        assert created and target.id == b
    async with sf() as s, s.begin():  # same pair -> same room
        assert (await trades.invite(s, b, 9501, now))[0].id == tid
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="принять"):
            await trades.toggle(s, a, tid, a1, now)
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):
            await trades.respond(s, a, tid, True, now)
    async with sf() as s, s.begin():
        await trades.respond(s, b, tid, True, now)
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="через 30"):
            await trades.toggle(s, a, tid, a1, now)
    for uid in (a, b):
        await played(sf, uid, 30)
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="эксклюзив"):
            await trades.toggle(s, a, tid, make, now)
    async with sf() as s, s.begin():
        await s.execute(update(UserCard).where(UserCard.id == a1).values(trophies=300))
        await trades.toggle(s, a, tid, a1, now)
        await trades.toggle(s, a, tid, a2, now)
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="каждой стороны"):
            await trades.set_ready(s, a, tid, True, now)
    async with sf() as s, s.begin():
        await trades.toggle(s, b, tid, top, now)
    # chat
    async with sf() as s, s.begin():
        await trades.enter_chat(s, b, tid, now)
        assert (await trades.chat_trade(s, b, now)).id == tid
        _, other = await trades.say(s, b, tid, "дай ещё одного?", now)
        assert other.id == a
    async with sf() as s, s.begin():
        await trades.set_ready(s, a, tid, True, now)
    async with sf() as s, s.begin():  # a change removes confirmations
        await trades.toggle(s, b, tid, top, now)
        await trades.toggle(s, b, tid, top, now)
    async with sf() as s:
        room = await trades.room(s, tid, a)
        assert not room.my_ready and room.chat[-1][1] == "дай ещё одного?"
    async with sf() as s, s.begin():
        await trades.set_ready(s, a, tid, True, now)
    async with sf() as s, s.begin():
        trade = await trades.set_ready(s, b, tid, True, now)
        assert trade.status == "done"
    async with sf() as s:
        assert (await s.get(UserCard, a1)).user_id == b
        assert (await s.get(UserCard, a2)).user_id == b
        assert (await s.get(UserCard, top)).user_id == a
        assert (await s.get(UserCard, a1)).trophies == 0
        assert (await s.get(User, b)).chat_trade_id is None
        assert await trades.my_trades(s, a, now) == []
    async with sf() as s, s.begin():
        with pytest.raises(AlreadyDone):
            await trades.toggle(s, a, tid, top, now)


async def test_decline_close_and_prompt(session_factory):
    sf = session_factory
    now = datetime.now(UTC)
    a = await new_player(sf, 9601)
    await new_player(sf, 9602, "KHL")
    async with sf() as s, s.begin():
        assert not await trades.waits_for_id(s, a, now)
        await trades.prompt(s, a, now)
    async with sf() as s:
        assert await trades.waits_for_id(s, a, now)
    async with sf() as s, s.begin():
        tid = (await trades.invite(s, a, 9602, now))[0].id
    async with sf() as s:
        rows = await trades.my_trades(s, a, now)
        assert rows[0].state == "waiting" and not await trades.waits_for_id(s, a, now)
    async with sf() as s, s.begin():
        trade = await trades.close(s, a, tid, now)
        assert trade.status == "declined"
    assert economy.TRADE_MAX_CARDS == 5


async def test_event_collection_trade_lock_and_no_duplicates(session_factory, monkeypatch):
    """Event cards: locked for trading until the event ends; card rewards never repeat."""
    end = "2026-11-01T21:00:00+00:00"
    monkeypatch.setattr(economy, "TRADE_LOCKED_UNTIL", {"totw": end})
    monkeypatch.setattr(economy, "NO_DUPLICATE_COLLECTIONS", ("totw",))
    sf = session_factory
    uid = await new_player(sf, 7701)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        from .picks import take_all

        size = await s.scalar(
            select(func.count())
            .select_from(CardTemplate)
            .where(
                CardTemplate.collection == "totw",
                CardTemplate.id.not_in(economy.RETIRED_TEMPLATES),  # out of choices
            )
        )
        for i in range(size):  # each choice offers only the TOTW cards not owned yet
            await loot.grant(s, user, "card", "totw", f"t:{i}")
            await take_all(s, uid)
        await loot.grant(s, user, "card", "totw", f"t:{size}")
        last = (await packs.list_unopened(s, uid))[0]
        fallback = await packs.eligible(s, uid, last)  # all owned: a usual card up to 70
        assert fallback and {t.collection for t in fallback} == {"default"}
        extra = await take_all(s, uid)
        rows = await s.execute(
            select(UserCard, CardTemplate)
            .join(CardTemplate, CardTemplate.id == UserCard.template_id)
            .where(UserCard.user_id == uid, CardTemplate.collection == "totw")
        )
        totw = [cards._owned(*row) for row in rows.all()]
    assert len({c.template_id for c in totw}) == len(totw) == size
    assert len(extra) == 1 and extra[0].collection == "default"
    before = datetime.fromisoformat(end) - timedelta(minutes=1)
    after = datetime.fromisoformat(end) + timedelta(minutes=1)
    assert "после ивента" in trades.lock_reason(totw[0], 10_000, before)
    assert trades.lock_reason(totw[0], 10_000, after) is None


async def _open_room(sf, a: int, b: int, b_tg: int, now: datetime) -> int:
    async with sf() as s, s.begin():
        trade, _, _ = await trades.invite(s, a, b_tg, now)
        tid = trade.id
    async with sf() as s, s.begin():
        await trades.respond(s, b, tid, True, now)
    return tid


async def test_card_for_coins_without_commission(session_factory):
    sf = session_factory
    now = datetime.now(UTC)
    a = await new_player(sf, 9601)
    b = await new_player(sf, 9602, "KHL")
    card = await extra_card(sf, a)
    await played(sf, a, 100)
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == b).values(coins=5000))
    tid = await _open_room(sf, a, b, 9602, now)
    async with sf() as s, s.begin():
        await trades.toggle(s, a, tid, card, now)
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="после 50 матчей"):  # a fresh account
            await trades.set_coins(s, b, tid, 1500, now)
    await can_pay_coins(sf, b)
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="Не хватает"):  # more than the balance
            await trades.set_coins(s, b, tid, 6000, now)
    async with sf() as s, s.begin():
        assert await trades.set_coins(s, b, tid, 1500, now) == 1500
    async with sf() as s:
        coins_a = (await s.get(User, a)).coins
    async with sf() as s, s.begin():
        await trades.set_ready(s, a, tid, True, now)
        trade = await trades.set_ready(s, b, tid, True, now)
        assert trade.status == "done"
    async with sf() as s:
        assert (await s.get(UserCard, card)).user_id == b
        assert (await s.get(User, a)).coins == coins_a + 1500  # no commission
        assert (await s.get(User, b)).coins == 5000 - 1500


async def test_coins_for_coins_and_spent_coins_are_refused(session_factory):
    sf = session_factory
    now = datetime.now(UTC)
    a = await new_player(sf, 9611)
    b = await new_player(sf, 9612, "KHL")
    card = await extra_card(sf, a)
    await can_pay_coins(sf, a)
    await can_pay_coins(sf, b)
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id.in_([a, b])).values(coins=1000))
    tid = await _open_room(sf, a, b, 9612, now)
    async with sf() as s, s.begin():
        await trades.set_coins(s, a, tid, 100, now)
        await trades.set_coins(s, b, tid, 200, now)
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="хотя бы одна карточка"):
            await trades.set_ready(s, a, tid, True, now)
    async with sf() as s, s.begin():
        await trades.set_coins(s, a, tid, 0, now)
        await trades.toggle(s, a, tid, card, now)
        await trades.set_coins(s, b, tid, 900, now)
    async with sf() as s, s.begin():
        await trades.set_ready(s, a, tid, True, now)
    # b spends the coins before confirming: the swap fails and nothing moves
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == b).values(coins=100))
    with pytest.raises(GameError):
        async with sf() as s, s.begin():
            await trades.set_ready(s, b, tid, True, now)
    async with sf() as s:
        assert (await s.get(UserCard, card)).user_id == a
        assert (await s.get(User, a)).coins == 1000
        assert (await s.get(User, b)).coins == 100
