"""Bundle «Земля Салавата»: two exclusive fire cards, the Bashkortostan theme and coins."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import select

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import User, UserCard
from hockey_bot.game import bashkortostan, economy, shop, themes
from hockey_bot.paths import project_root

from .test_game_services import new_player


@pytest.fixture
def event_now(monkeypatch):
    now = datetime.now(UTC)
    monkeypatch.setattr(economy, "BS_EVENT_START", (now - timedelta(days=1)).isoformat())
    monkeypatch.setattr(economy, "BS_EVENT_END", (now + timedelta(days=1)).isoformat())
    return now


def test_exclusives_are_in_the_catalog_with_images_and_untradable():
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    by_id = {c["id"]: c for c in cards}
    for template_id in economy.BS_BUNDLE_EXCLUSIVES:
        card = by_id[template_id]
        assert card["collection"] == "bashkortostan_exclusive"
        assert card["images"]["archive"] == "season_cards"
        images = project_root() / "data/season_cards"
        for level in range(6):
            assert (images / rendering.asset_name(template_id, level)).exists()
    assert "bashkortostan_exclusive" in economy.TRADE_LOCKED_COLLECTIONS
    # same club string as the default cards, so the exclusives keep their chemistry
    clubs = {c["club"] for c in cards if c["collection"] == "default"}
    assert all(by_id[t]["club"] in clubs for t in economy.BS_BUNDLE_EXCLUSIVES)


def test_sale_window_offer_and_screens(monkeypatch):
    a, b = (datetime.fromisoformat(x) for x in economy.BS_BUNDLE_SALE)
    assert bashkortostan.bundle_state(a - timedelta(seconds=1)) == "soon"
    assert bashkortostan.bundle_state(a) == "on"
    assert bashkortostan.bundle_state(b) == "over"
    monkeypatch.setattr(economy, "PAYMENTS_ON", False)
    assert "bs_bundle" in [o.code for o in shop.offers(a)]  # sold by hand before payments
    monkeypatch.setattr(economy, "PAYMENTS_ON", True)
    assert "bs_bundle" in [o.code for o in shop.offers(a)]
    assert "bs_bundle" not in [o.code for o in shop.offers(b)]
    text = texts.offer_text("bs_bundle")
    assert "Василевский" in text and "Жаровский" in text and "5000 монет" in text
    assert f"{economy.BS_BUNDLE_PRICE_RUB} ₽" in str(keyboards.offer("bs_bundle"))
    with Image.open(BytesIO(rendering.render_offer(text))) as art:
        assert art.width == rendering.WIDTH
    assert rendering.offer_banner("bs_bundle", 1000).size == (1000, 300)


@pytest.mark.db
async def test_bundle_gives_exclusives_coins_and_theme_once(session_factory):
    sf = session_factory
    uid = await new_player(sf, 6701)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        coins = user.coins
        got = await bashkortostan.grant_bundle(s, user, "pay:1")
        assert len(got) == 4  # two exclusives, the coins, the theme
        assert await bashkortostan.grant_bundle(s, user, "pay:1") == []
        await s.refresh(user)
        assert user.coins == coins + economy.BS_BUNDLE_COINS
        assert await themes.owned(s, uid) == ["bashkortostan"]
        assert user.theme == "bashkortostan"
        owned = (await s.scalars(select(UserCard.template_id).where(UserCard.user_id == uid))).all()
        assert sorted(t for t in owned if t in economy.BS_BUNDLE_EXCLUSIVES) == sorted(
            economy.BS_BUNDLE_EXCLUSIVES
        )


async def test_admin_command_twice_gives_the_bundle_once(session_factory):
    from hockey_bot.game import admin

    sf = session_factory
    uid = await new_player(sf, 6702)
    async with sf() as s, s.begin():
        coins = (await s.get(User, uid)).coins
        _, got = await admin.give_bs_bundle(s, 1, f"#{uid}")
        assert got
        _, again = await admin.give_bs_bundle(s, 1, f"#{uid}")
        assert again == []
    async with sf() as s:
        assert (await s.get(User, uid)).coins == coins + economy.BS_BUNDLE_COINS


async def test_admin_command_skips_a_bundle_sold_under_the_old_key(session_factory):
    from hockey_bot.game import admin

    sf = session_factory
    uid = await new_player(sf, 6703)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        assert await bashkortostan.grant_bundle(s, user, "admin:77")
        _, again = await admin.give_bs_bundle(s, 1, f"#{uid}")
        assert again == []


def test_sale_dates_are_utc_midnights_in_moscow():
    for value in economy.BS_BUNDLE_SALE:
        moment = datetime.fromisoformat(value).astimezone(UTC) + timedelta(hours=3)
        assert (moment.hour, moment.minute) == (0, 0)


def test_buy_opens_the_seller_chat_and_only_the_giver_may_give(monkeypatch):
    from hockey_bot.bot.handlers import admin as admin_handlers

    monkeypatch.setattr(economy, "PAYMENTS_ON", False)
    when = datetime.fromisoformat(economy.BS_BUNDLE_SALE[0])
    assert "bs_bundle" in [o.code for o in shop.offers(when)]  # sold by hand meanwhile
    markup = keyboards.offer("bs_bundle")
    buy = markup.inline_keyboard[0][0]
    assert buy.url == keyboards.seller_url()
    assert buy.url.startswith("https://t.me/IMAGOD3?text=")
    from urllib.parse import unquote

    assert unquote(buy.url.split("text=")[1]) == "Привет. Хочу купить башкирский бандл!"
    router = admin_handlers.build_giver_router()
    assert router.message.filter  # filtered by one Telegram id
    assert economy.BS_BUNDLE_GIVER_TG_ID == 719227130


def test_event_screen_and_menu_button():
    view = bashkortostan.View(True, 7, economy.BS_EVENT_WINS, False)
    text = texts.bashkortostan_event_text(view)
    assert "Победы: 7 из 25" in text
    assert "bs_claim" not in str(keyboards.bashkortostan(view))
    ready = bashkortostan.View(True, 25, 25, False)
    assert "bs_claim" in str(keyboards.bashkortostan(ready))
    with Image.open(BytesIO(rendering.render_summary(text, "bashkortostan"))) as image:
        assert image.width == rendering.WIDTH
    if bashkortostan.is_active():
        assert "m:bs" in str(keyboards.play_more())


@pytest.mark.db
async def test_khusnutdinov_for_25_rewarded_wins_once(session_factory, event_now):
    from hockey_bot.game.errors import GameError
    from hockey_bot.game.ledger import grant_once

    sf = session_factory
    uid = await new_player(sf, 6702)
    now = event_now
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        with pytest.raises(GameError):
            await bashkortostan.claim(s, user, now)
        for i in range(economy.BS_EVENT_WINS):
            await grant_once(s, uid, f"match:t{i}", {"won": True})
        await grant_once(s, uid, "match:lost", {"won": False})
        view = await bashkortostan.view(s, user, now)
        assert (view.wins, view.ready) == (economy.BS_EVENT_WINS, True)
        got = await bashkortostan.claim(s, user, now)
        assert "Хуснутдинов" in got or "KHUSNUTDINOV" in got.upper()
        with pytest.raises(GameError):
            await bashkortostan.claim(s, user, now)
        n = (
            await s.scalars(
                select(UserCard.id).where(
                    UserCard.user_id == uid, UserCard.template_id == economy.BS_EVENT_CARD
                )
            )
        ).all()
        assert len(n) == 1


@pytest.mark.db
async def test_admin_check_finds_by_nick_and_shows_wins_and_claim(session_factory, event_now):
    from sqlalchemy import update

    from hockey_bot.game.ledger import grant_once

    sf = session_factory
    uid = await new_player(sf, 6703)
    now = event_now
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == uid).values(display_name="Treezy"))
        for i in range(economy.BS_EVENT_WINS + 2):
            await grant_once(s, uid, f"match:c{i}", {"won": True})
    async with sf() as s:
        (row,) = await bashkortostan.admin_check(s, "treez")
    assert (row.wins, row.claimed_at, row.has_card) == (economy.BS_EVENT_WINS + 2, None, False)
    text = texts.admin_salavat_check_text([row])
    assert "Treezy" in text and "25/25 (всего 27)" in text and "может забрать" in text
    async with sf() as s, s.begin():
        await bashkortostan.claim(s, await s.get(User, uid), now)
    async with sf() as s:
        (row,) = await bashkortostan.admin_check(s, "6703")
    assert row.claimed_at is not None and row.has_card
    assert "забрал" in texts.admin_salavat_check_text([row])
