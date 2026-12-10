"""LIVE cards: the level is the real player's form, the weakest card is free once."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import User, UserCard
from hockey_bot.game import cards, economy, live, shop
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.paths import project_root

from .test_game_services import new_player

FREE = economy.LIVE_FREE


@pytest.fixture(autouse=True)
def live_started(monkeypatch):
    """The collection is open in these tests whatever the real date (see test_closed_before)."""
    monkeypatch.setattr(economy, "LIVE_START", "2026-01-01T00:00:00+00:00")


MICHKOV = "live:NHL_PHILADELPHIA_39_MICHKOV"
ASKAROV = "live:NHL_SAN_JOSE_30_ASKAROV"
GOLDOBIN = "live:KHL_SKA_87_GOLDOBIN"


def test_every_card_is_in_the_catalog_with_its_pictures():
    catalog = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))
    ids = {c["id"]: c for c in catalog["cards"] if c["collection"] == "live"}
    assert set(ids) == set(economy.LIVE_CARDS)
    assert {c["league"] for c in ids.values()} == {"NHL", "KHL"}
    assert ids[FREE]["base_ovr"] == min(c["base_ovr"] for c in ids.values())
    assert "live" in economy.TRADE_LOCKED_COLLECTIONS
    images = project_root() / "data/season_cards"
    for tpl in ids:
        for level in range(economy.LIVE_MAX_FORM + 1):
            assert (images / rendering.asset_name(tpl, level)).exists()


def test_nhl_form_is_points_of_the_last_five_games_capped():
    log = {"gameLog": [{"points": 2}, {"points": 1}, {"points": 0}, {"points": 1}, {"points": 0}]}
    assert live.nhl_form(log, goalie=False) == 4
    log["gameLog"] = [{"points": 3}] * 7
    assert live.nhl_form(log, goalie=False) == economy.LIVE_MAX_FORM
    goalie = {"gameLog": [{"decision": "W"}, {"decision": "L"}, {"decision": "W"}, {}]}
    assert live.nhl_form(goalie, goalie=True) == 2
    assert live.nhl_form({}, goalie=False) == 0


def test_khl_form_from_snapshots_or_the_season_average():
    assert live.khl_form({}, 20, 14) == 4  # 14 / 20 * 5 = 3.5 -> 4
    assert live.khl_form({"15": 10}, 20, 13) == 3
    assert live.khl_form({"15": 10}, 20, 20) == economy.LIVE_MAX_FORM
    assert live.khl_form({}, 0, 0) == 0
    row = {"stats": [{"id": "gp", "val": 12}, {"id": "pts", "val": None}, {"id": "w", "val": 7}]}
    assert live.khl_totals(row, goalie=True) == (12, 7)
    assert live.khl_totals({"stats": None}, goalie=False) == (0, 0)


async def test_free_card_once_then_the_form_moves_its_level(session_factory):
    sf = session_factory
    uid = await new_player(sf, 8951)
    now = datetime.now(UTC)
    async with sf() as s:
        view = await shop.view(s, await s.get(User, uid), now)
    assert view.live_free == "Smith"
    assert any(
        b.callback_data and "shop_live" in b.callback_data
        for row in keyboards.shop(view, []).inline_keyboard
        for b in row
    )
    smith_log = {"gameLog": [{"points": 1}] * 3}
    async with sf() as s, s.begin():
        await live.update_form(s, {FREE: smith_log}, {})
    async with sf() as s, s.begin():
        card = await live.take_free(s, uid)
    assert card.is_live and card.level == 3 and card.ovr == 75 and card.xp_needed is None
    with pytest.raises(AlreadyDone):
        async with sf() as s, s.begin():
            await live.take_free(s, uid)
    async with sf() as s:
        assert (await shop.view(s, await s.get(User, uid), now)).live_free is None
    with pytest.raises(GameError, match="форма реального игрока"):
        async with sf() as s, s.begin():
            await cards.upgrade_card(s, uid, card.id, card.level)
    assert "upg" not in str(keyboards.card_actions(card, False).inline_keyboard)
    assert "LIVE</b> · форма +3" in texts.card_details(card, False)

    # the form drops after quiet games, the card follows
    async with sf() as s, s.begin():
        await live.update_form(s, {FREE: {"gameLog": [{"points": 0}] * 5}}, {})
    async with sf() as s:
        level = await s.scalar(select(UserCard.level).where(UserCard.id == card.id))
    assert level == 0


async def test_khl_snapshots_are_kept_and_a_missing_source_keeps_the_form(session_factory):
    sf = session_factory

    def row(gp, pts):
        return {"id": 29837, "stats": [{"id": "gp", "val": gp}, {"id": "pts", "val": pts}]}

    async with sf() as s, s.begin():
        await live.update_form(s, {}, {GOLDOBIN: row(15, 10)})
        await live.update_form(s, {}, {GOLDOBIN: row(20, 12)})
    async with sf() as s:
        state = await live.load_state(s)
    assert state["khl"][GOLDOBIN] == {"15": 10, "20": 12}
    assert state["form"][GOLDOBIN] == 2
    async with sf() as s, s.begin():
        await live.update_form(s, {}, {})  # the KHL API is down
        assert await live.form_of(s, GOLDOBIN) == 2


def test_the_post_uses_premium_emoji_and_takes_the_free_card():
    from hockey_bot.bot import announce

    codes = [p.code for p in announce.POSTS]
    post = announce.POSTS[codes.index("live")]
    assert post.at == "2026-10-26T09:00:00+00:00"  # 12:00 MSK
    assert codes.index("live") < codes.index("trick_soon")  # timed posts in time order
    assert "shop_live" in post.dm_buttons("nhlplay_bot")[0].callback_data
    text = announce.live_text()
    assert text.count("<tg-emoji") == 5 and "Уилл Смит" in text and "LIVE-форма" in text
    assert (project_root() / "data" / post.image).exists()


async def test_card_of_the_day_once_and_any_new_live_card_gets_the_form(session_factory):
    from sqlalchemy import update as sql_update

    sf = session_factory
    uid = await new_player(sf, 8961)
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        tpl = await live.daily(s, now)
        assert tpl is not None and tpl.id != FREE and tpl.collection == "live"
        games = [{"decision": "W"}] * 4 if tpl.position == "G" else [{"points": 2}] * 2
        await live.update_form(s, {tpl.id: {"gameLog": games}}, {})
        await s.execute(sql_update(User).where(User.id == uid).values(coins=10_000))
    async with sf() as s:
        view = await shop.view(s, await s.get(User, uid), now)
    assert view.live_daily[0].id == tpl.id and not view.live_daily[2]
    assert "sday_live" in str(keyboards.shop(view, []).inline_keyboard)
    async with sf() as s, s.begin():
        card, price = await live.buy_daily(s, uid, now)
    assert card.template_id == tpl.id and card.level == 4 and price == live.shop_price(tpl.base_ovr)
    with pytest.raises(AlreadyDone):
        async with sf() as s, s.begin():
            await live.buy_daily(s, uid, now)
    async with sf() as s:
        assert (await s.get(User, uid)).coins == 10_000 - price
        assert (await shop.view(s, await s.get(User, uid), now)).live_daily[2]
    async with sf() as s, s.begin():  # a pack or an SBC adds it through add_card: the same form
        again = await cards.add_card(s, uid, tpl.id, source="test")
    assert again.level == 4


def test_live_drops_from_every_pack_and_has_a_weekly_sbc():
    from hockey_bot.game import coinpacks, sbc

    for pack in economy.COIN_PACKS.values():
        assert pack["odds"]["live"] > 0
    assert "LIVE" in coinpacks.odds_text("elite")
    spec = sbc.BY_CODE["live"]
    assert spec.repeat == "weekly" and spec.rewards == (("card", "live"),)
    assert "LIVE" in sbc.reward_text(spec)


async def test_closed_before_the_start(session_factory, monkeypatch):
    from hockey_bot.game import sbc

    monkeypatch.setattr(economy, "LIVE_START", "2099-01-01T00:00:00+00:00")
    sf = session_factory
    uid = await new_player(sf, 8971)
    now = datetime.now(UTC)
    async with sf() as s:
        view = await shop.view(s, await s.get(User, uid), now)
        assert view.live_free is None and view.live_daily is None
        assert "live" not in [r.spec.code for r in await sbc.overview(s, uid, now)]
    assert "LIVE" not in coinpacks_text()
    with pytest.raises(GameError):
        async with sf() as s, s.begin():
            await live.take_free(s, uid)


def coinpacks_text() -> str:
    from hockey_bot.game import coinpacks

    return coinpacks.odds_text("elite")
