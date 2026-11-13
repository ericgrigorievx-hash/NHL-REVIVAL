"""Promo codes of bloggers: one card per account, activation limit, link before the side choice."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from hockey_bot.bot.rendering import asset_name
from hockey_bot.db.models import User, UserCard
from hockey_bot.game import cards, economy, promo
from hockey_bot.game.errors import AlreadyDone, GameError, NotFound
from hockey_bot.paths import project_root

from .test_game_services import new_player

NOW = datetime(2026, 10, 15, tzinfo=UTC)
CARD = "promo:KHL_SALAVAT_YULAEV_ZHAROVSKY"


def test_codes_point_to_promo_cards_with_images():
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    by_id = {c["id"]: c for c in cards}
    assert economy.PROMO_CODES["ZHARRIKK"]["limit"] == 100
    for code, spec in economy.PROMO_CODES.items():
        assert code == promo.normalize(code)
        card = by_id[spec["card"]]
        if spec["card"] == economy.LIVE_PROMO:  # the stream code: the exclusive LIVE card
            assert card["collection"] == "live" and card["base_ovr"] == 76
        else:
            assert card["collection"] == "promo" and card["base_ovr"] == 74
        for level in range(6):
            assert (project_root() / "data/season_cards" / asset_name(spec["card"], level)).exists()
    assert "promo" in economy.TRADE_LOCKED_COLLECTIONS
    assert promo.parse("p_zharrikk") == "ZHARRIKK" and promo.parse("r_5") is None
    assert promo.link("nhlplay_bot", "ZHARRIKK") == "https://t.me/nhlplay_bot?start=p_ZHARRIKK"


async def _owned(s, uid):
    return (await s.scalars(select(UserCard.template_id).where(UserCard.user_id == uid))).all()


@pytest.mark.db
async def test_code_once_per_account_and_limit(session_factory, monkeypatch):
    monkeypatch.setitem(
        economy.PROMO_CODES, "TEST2", {"card": CARD, "blogger": "@t", "limit": 2, "until": None}
    )
    sf = session_factory
    ids = [await new_player(sf, 7101 + i) for i in range(3)]
    async with sf() as s, s.begin():
        first = await s.get(User, ids[0])
        await promo.redeem(s, first, " test2 ", NOW)
        assert CARD in await _owned(s, ids[0])
        with pytest.raises(AlreadyDone):
            await promo.redeem(s, first, "TEST2", NOW)
        await promo.redeem(s, await s.get(User, ids[1]), "TEST2", NOW)
        with pytest.raises(GameError, match="закончился"):
            await promo.redeem(s, await s.get(User, ids[2]), "TEST2", NOW)
        assert CARD not in await _owned(s, ids[2])
        with pytest.raises(NotFound):
            await promo.redeem(s, first, "NOPE", NOW)
        rows = {r.code: r for r in await promo.stats(s)}
        assert (rows["TEST2"].used, rows["TEST2"].limit) == (2, 2)


@pytest.mark.db
async def test_expired_code_and_link_before_the_side_choice(session_factory, monkeypatch):
    monkeypatch.setitem(
        economy.PROMO_CODES,
        "OLD",
        {"card": CARD, "blogger": "@t", "limit": 5, "until": "2026-10-01T00:00:00+00:00"},
    )
    sf = session_factory
    uid = await new_player(sf, 7111)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        with pytest.raises(GameError, match="Срок"):
            await promo.redeem(s, user, "OLD", NOW)
        side = user.side
        user.side = None
        with pytest.raises(GameError, match="сторону"):
            await promo.redeem(s, user, "ZHARRIKK", NOW)
        await promo.remember(s, uid, "zharrikk")
        user.side = side
        assert await promo.take_waiting(s, uid) == "ZHARRIKK"
        assert await promo.take_waiting(s, uid) is None  # used up
        got = await promo.redeem(s, user, "ZHARRIKK", NOW)
        assert CARD in await _owned(s, uid)
        assert got.template_id == CARD and got.slot == "RW"  # 74 beats the starter RW (<= 67)
        lineup = await cards.get_lineup(s, uid)
        assert lineup["RW"].template_id == CARD


def test_menu_button_and_post_code():
    from hockey_bot.bot import keyboards
    from hockey_bot.bot.handlers import promo as promo_handlers

    assert "m:promo" in str(
        keyboards.shop(
            SimpleNamespace(
                gift_ready=False,
                gift_week=None,
                transfer_gift=None,
                hyper=(),
                live_free=None,
                plus_ready=False,
                offers=[],
                promo_left=None,
                cards=[],
                prices=[],
                bought=set(),
            ),
            [],
        )
    )
    assert economy.PROMO_CODES["ZHAR97"]["card"] == CARD
    assert economy.PROMO_CODES["ZHAR97"]["limit"] == 100
    assert "<tg-emoji" in promo_handlers.ASK and "ZHAR97" in promo_handlers.ASK


@pytest.mark.db
async def test_promo_screen_takes_the_next_text_as_a_code(session_factory):
    from datetime import timedelta

    sf = session_factory
    uid = await new_player(sf, 7121)
    async with sf() as s, s.begin():
        assert not await promo.asking(s, uid, NOW)
        await promo.ask(s, uid, NOW)
        assert await promo.asking(s, uid, NOW + timedelta(minutes=5))
        assert not await promo.asking(s, uid, NOW + timedelta(minutes=promo.INPUT_MINUTES))
        await promo.stop_asking(s, uid)
        assert not await promo.asking(s, uid, NOW)


@pytest.mark.db
async def test_success_screen_renders_the_card(session_factory):
    from hockey_bot.bot import rendering
    from hockey_bot.bot.handlers import promo as promo_handlers

    await new_player(session_factory, 7131)
    tile = await promo_handlers._tile(session_factory, "zhar97")
    image = rendering.render_cards(promo_handlers.got_text("Жаровский"), [tile], "card")
    assert image and len(image) > 10_000


def test_success_text_and_buttons_lead_to_the_first_match():
    from hockey_bot.bot import keyboards
    from hockey_bot.bot.handlers import promo as promo_handlers

    text = promo_handlers.got_text("Жаровский", "RW", first_match=True)
    assert "RW" in text and "первую победу" in text and "500 монет" in text
    assert "Сыграть первый матч" in str(keyboards.promo_success(True))
    assert "Найти соперника" in str(keyboards.promo_success(False))


@pytest.mark.db
async def test_first_win_bonus_once(session_factory):
    from hockey_bot.db.models import Pack
    from hockey_bot.game.matches import create_match

    from .test_game_services import TIMING, play_match_to_end

    sf = session_factory
    a, b = await new_player(sf, 7141), await new_player(sf, 7142)
    t0 = datetime.now(UTC)
    for seed in range(1, 40):
        async with sf() as s, s.begin():
            mid = (await create_match(s, a, b, "ranked", TIMING, t0, seed=seed)).id
        m = await play_match_to_end(sf, mid, t0)
        winner = m.winner_user_id
        info = m.rewards["home" if winner == m.home_user_id else "away"]
        if info.get("first_win"):
            break
    assert info["first_win"] and "500" in info["first_win"][0]
    async with sf() as s:
        packs = (await s.scalars(select(Pack.pack_type).where(Pack.user_id == winner))).all()
        assert "pick72" in packs


def test_memeroster_code_gives_goldobin():
    import json

    from hockey_bot.paths import project_root

    spec = economy.PROMO_CODES["MEM87"]
    cards = {
        c["id"]: c
        for c in json.loads((project_root() / "data/catalog.json").read_text("utf-8"))["cards"]
    }
    card = cards[spec["card"]]
    assert card["collection"] == "promo" and card["last_name"] == "GOLDOBIN"
    assert card["base_ovr"] == 74 and card["club"] == "SKA"
    assert promo.parse("p_mem87") == "MEM87"


async def test_live86_gives_the_exclusive_live_kucherov_only(session_factory):
    import json
    from datetime import UTC, datetime

    from sqlalchemy import select

    from hockey_bot.db.models import User, UserCard
    from hockey_bot.game import live, packs
    from hockey_bot.paths import project_root

    from .test_game_services import new_player

    spec = economy.PROMO_CODES["LIVE86"]
    card_id = economy.LIVE_PROMO
    assert spec["card"] == card_id and card_id in economy.LIVE_CARDS
    assert card_id in economy.LIVE_EXCLUSIVE
    cards = {
        c["id"]: c
        for c in json.loads((project_root() / "data/catalog.json").read_text("utf-8"))["cards"]
    }
    assert cards[card_id]["collection"] == "live" and cards[card_id]["base_ovr"] == 76
    sf = session_factory
    uid = await new_player(sf, 9301)
    now = datetime(2026, 11, 14, 12, tzinfo=UTC)
    async with sf() as s, s.begin():
        got = await promo.redeem(s, await s.get(User, uid), "live86", now)
        assert got.template_id == card_id
        owned = await s.scalar(
            select(UserCard).where(UserCard.user_id == uid, UserCard.template_id == card_id)
        )
        assert owned is not None
    async with sf() as s:
        for day in range(40):  # «LIVE-карта дня» never shows him
            tpl = await live.daily(s, datetime(2026, 11, 1 + day % 28, 12, tzinfo=UTC))
            assert tpl is None or tpl.id not in economy.LIVE_EXCLUSIVE
    async with sf() as s, s.begin():
        pack_id = await packs.grant_pack(s, uid, "pick:live", "test:live86")
        pack = await packs.get_pack(s, uid, pack_id)
        pool = await packs.eligible(s, uid, pack)  # a LIVE card to choose: never him
        assert pool and all(t.id not in economy.LIVE_EXCLUSIVE for t in pool)
