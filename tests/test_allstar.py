"""All★Star «Переезд из ICE»: the rate and the choice of missing cards only, limits and statuses,
a double decision, the card after 5 matches, expiry, the series is untradable, the bot screens."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from hockey_bot.db.models import AllstarClaim, AllstarLog, CoinLedger, Notice, User, UserCard
from hockey_bot.game import allstar, economy, trades
from hockey_bot.game.cards import add_card, get_card
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError

from .test_game_services import new_player

pytestmark = pytest.mark.db

NOW = allstar.START + timedelta(days=1)  # inside the promotion
MOD = 555


def test_parse_card():
    assert allstar.parse_card("Овечкин 98") == ("Овечкин", 98)
    assert allstar.parse_card("  Александр  Овечкин — 99 ") == ("Александр Овечкин", 99)
    for bad in ("Овечкин", "98", "Овечкин 120", ""):
        with pytest.raises(GameError):
            allstar.parse_card(bad)


@pytest.fixture
async def sf(session_factory):
    async with session_factory() as s, s.begin():
        await allstar.sync_cards(s)
        await allstar.sync_cards(s)  # idempotent
    return session_factory


@pytest.fixture
def matches(monkeypatch):
    """Rewarded ranked matches per user id (the real count is tested separately)."""
    played: dict[int, int] = {}

    async def fake(session, user_id, since=None):
        return played.get(user_id, 0)

    monkeypatch.setattr(allstar, "ranked_matches", fake)
    return played


async def claim(sf, uid: int, rarity: str = "legendary", text: str = "Овечкин 90", at=NOW):
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        return (await allstar.create(s, user, rarity, text, at)).id


async def decide(sf, claim_id: int, accept: bool = True, reason: str | None = None, at=NOW):
    async with sf() as s, s.begin():
        return await allstar.decide(s, claim_id, MOD, accept, reason, at)


async def offered(sf, claim_id: int) -> list[str]:
    async with sf() as s:
        return [c.id for c in await allstar.options(s, await s.get(AllstarClaim, claim_id))]


async def pick(sf, uid: int, claim_id: int, template_id: str):
    async with sf() as s, s.begin():
        return await allstar.pick(s, await s.get(User, uid), claim_id, template_id, NOW)


async def test_series_is_seeded_untradable_and_not_in_packs(sf):
    async with sf() as s, s.begin():
        cards = await allstar.series(s)
        assert len(cards) == 12 and not any(c.in_packs for c in cards)
        assert {allstar.tier_of(c.id) for c in cards} == {"rus", "world", "ural", "u23"}
        uid = await new_player(sf, 7001)
        card = await add_card(s, uid, cards[0].id, source="test")
        owned = await get_card(s, uid, card.id)
        assert trades.lock_reason(owned, 1000) is not None


async def test_rate_and_only_missing_cards(sf, matches):
    uid = await new_player(sf, 7002)
    matches[uid] = 5
    u23 = sorted(c for c in await _ids(sf) if c.startswith("allstar:U23_"))
    # legendary -> a U23 card; the one he has is not offered
    async with sf() as s, s.begin():
        await add_card(s, uid, u23[0], source="test")
    first = await claim(sf, uid, "legendary")
    await decide(sf, first)
    assert sorted(await offered(sf, first)) == u23[1:]
    # a card outside the choice is refused, a choice is given once
    with pytest.raises(GameError):
        await pick(sf, uid, first, u23[0])
    await pick(sf, uid, first, u23[1])
    with pytest.raises(AlreadyDone):
        await pick(sf, uid, first, u23[2])
    # top (98–99) -> RUS or World
    top = await claim(sf, uid, "top", "Макдэвид 99")
    await decide(sf, top)
    assert {allstar.tier_of(c) for c in await offered(sf, top)} == {"rus", "world"}


async def test_lower_tier_then_coins(sf, matches):
    uid = await new_player(sf, 7003)
    matches[uid] = 9
    ids = await _ids(sf)
    async with sf() as s, s.begin():
        for tid in ids:
            if allstar.tier_of(tid) == "ural":
                await add_card(s, uid, tid, source="test")
    chromatic = await claim(sf, uid, "chromatic", "Капризов 95")
    await decide(sf, chromatic)
    assert {allstar.tier_of(c) for c in await offered(sf, chromatic)} == {"u23"}  # one tier down
    async with sf() as s, s.begin():
        for tid in ids:
            if allstar.tier_of(tid) == "u23":
                await add_card(s, uid, tid, source="test")
    second = await claim(sf, uid, "chromatic", "Панарин 94")
    await decide(sf, second)
    async with sf() as s:
        c = await s.get(AllstarClaim, second)
        assert c.reward == "granted" and c.granted_coins == economy.ALLSTAR_FALLBACK_COINS
        paid = await s.scalar(
            select(func.sum(CoinLedger.delta)).where(CoinLedger.source_key.like("allstar:%"))
        )
        assert paid == economy.ALLSTAR_FALLBACK_COINS


async def test_limits_and_statuses(sf, matches):
    uid = await new_player(sf, 7004)
    a = await claim(sf, uid, "top", "Кучеров 98")
    with pytest.raises(Forbidden):  # one 98–99 at a time
        await claim(sf, uid, "top", "Малкин 99")
    with pytest.raises(GameError):  # 98–99 needs OVR 98 or 99
        await claim(sf, uid, "top", "Малкин 97")
    b = await claim(sf, uid)
    c = await claim(sf, uid)
    with pytest.raises(Forbidden):  # 3 open at once
        await claim(sf, uid)
    await decide(sf, a)
    await decide(sf, b, False, "карта не пришла")
    await decide(sf, c)
    d = await claim(sf, uid)
    await decide(sf, d)
    with pytest.raises(Forbidden):  # 3 accepted for the whole promotion
        await claim(sf, uid)
    async with sf() as s:
        lines = {x.id: x.status for x in await allstar.of_user(s, uid)}
        assert lines == {a: "accepted", b: "rejected", c: "accepted", d: "accepted"}
        assert (await s.get(AllstarClaim, b)).reason == "карта не пришла"
        kinds = (await s.scalars(select(Notice.kind).where(Notice.user_id == uid))).all()
        assert "as_rejected" in kinds and kinds.count("as_wait") == 3
    # outside the dates nothing can be filed
    with pytest.raises(Forbidden):
        await claim(sf, await new_player(sf, 7005), at=allstar.END + timedelta(seconds=1))


async def test_double_decision_rewards_once(sf, matches):
    uid = await new_player(sf, 7006)
    matches[uid] = 5
    cid = await claim(sf, uid)
    results = await asyncio.gather(
        decide(sf, cid), decide(sf, cid), decide(sf, cid, False, "лимит"), return_exceptions=True
    )
    assert sum(not isinstance(r, Exception) for r in results) == 1
    assert all(isinstance(r, AlreadyDone) for r in results if isinstance(r, Exception))
    async with sf() as s:
        assert await s.scalar(select(func.count()).where(Notice.kind == "as_offer")) <= 1
        log = (await s.scalars(select(AllstarLog.action).where(AllstarLog.claim_id == cid))).all()
        assert log[0] == "created" and len(log) == 2
    choice = (await offered(sf, cid))[:1]
    if choice:  # accepted: the card is given once even if pressed twice
        results = await asyncio.gather(
            pick(sf, uid, cid, choice[0]), pick(sf, uid, cid, choice[0]), return_exceptions=True
        )
        assert sum(not isinstance(r, Exception) for r in results) == 1
        async with sf() as s:
            n = await s.scalar(
                select(func.count()).where(
                    UserCard.user_id == uid, UserCard.template_id.like("allstar:%")
                )
            )
            assert n == 1


async def test_card_after_five_matches(sf, matches):
    uid = await new_player(sf, 7007)
    matches[uid] = 2
    cid = await claim(sf, uid)
    await decide(sf, cid)
    async with sf() as s, s.begin():
        assert (await s.get(AllstarClaim, cid)).reward == "waiting"
        assert await allstar.release_waiting(s) == 0
    matches[uid] = 5
    async with sf() as s, s.begin():
        assert await allstar.release_waiting(s) == 1
    async with sf() as s:
        assert (await s.get(AllstarClaim, cid)).reward == "offered"
        assert await s.scalar(select(func.count()).where(Notice.kind == "as_offer")) == 1


async def test_expiry_after_48_hours(sf):
    uid = await new_player(sf, 7008)
    cid = await claim(sf, uid)
    async with sf() as s, s.begin():
        assert await allstar.expire(s, datetime.now(UTC) + timedelta(hours=47)) == 0
        assert await allstar.expire(s, datetime.now(UTC) + timedelta(hours=49)) == 1
    async with sf() as s:
        assert (await s.get(AllstarClaim, cid)).status == "expired"
    with pytest.raises(AlreadyDone):
        await decide(sf, cid)


async def test_ranked_matches_counts_rewarded_ranked_only(sf, monkeypatch):
    from hockey_bot.game.matches import create_match

    from .test_game_services import TIMING, play_match_to_end

    a, b = await new_player(sf, 7011), await new_player(sf, 7012)
    now = datetime.now(UTC)
    for mode in ("ranked", "friendly"):
        async with sf() as s, s.begin():
            match = await create_match(s, a, b, mode, TIMING, now)
        await play_match_to_end(sf, match.id, now)
    async with sf() as s:
        assert await allstar.ranked_matches(s, a) == 1


async def _ids(sf) -> list[str]:
    async with sf() as s:
        return [c.id for c in await allstar.series(s)]


async def test_bot_flow(sf, monkeypatch, matches):
    from .test_e2e_bot import make_world, onboard

    monkeypatch.setattr(allstar, "START", datetime.now(UTC) - timedelta(days=1))
    monkeypatch.setattr(allstar, "END", datetime.now(UTC) + timedelta(days=1))
    tg, bot, dp, runner, settings = await make_world(sf, migration_mod_ids=frozenset({MOD}))
    try:
        anna = await onboard(tg, dp, bot, 7021, "Анна", "Играть за НХЛ")
        await anna.send("/menu")
        await anna.press_button("All★Star", tg.last(7021))
        assert "переезд из ICE Cards" in tg.last(7021).text
        await anna.press_button("Подать заявку")
        await anna.press_button("Легендарная")
        await anna.send("Овечкин 90")
        created = tg.last(7021).text
        assert "Заявка AS-0001 создана" in created and "после 5 рейтинговых" in created

        from .fake_telegram import FakePlayer

        mod = FakePlayer(tg, dp, bot, MOD, "Мод")
        await mod.send("/allstar_queue")
        card = tg.last(MOD)
        assert "AS-0001" in card.text and "Овечкин 90" in card.text
        accept = card.find_button("Принять")
        await mod.press(card, accept)
        await mod.press(card, accept)  # a second (stale) press changes nothing
        async with sf() as s:
            c = await s.get(AllstarClaim, 1)
            assert c.status == "accepted" and c.reward == "waiting"
        await anna.send("/profile")
        assert "AS-0001" in tg.last(7021).text
    finally:
        await runner.stop()
