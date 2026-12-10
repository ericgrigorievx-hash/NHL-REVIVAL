"""Team of the Month: the cards, the shop promo, the monthly SBC, the month top and the packs."""

from __future__ import annotations

import json
import random
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.rendering import asset_name
from hockey_bot.db.models import Match, User
from hockey_bot.game import admin, economy, packs, sbc, shop, totw
from hockey_bot.game.errors import GameError
from hockey_bot.paths import project_root

from .test_game_services import new_player
from .test_predictions import player


def _month(suffix: str) -> list[dict]:
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    return [c for c in cards if c["collection"] == "totm" and c["id"].endswith(suffix)]


def test_october_has_twelve_cards_with_images():
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    month = _month("_OCT")
    assert Counter(c["league"] for c in month) == {"NHL": 6, "KHL": 6}
    clubs = {c["club"] for c in cards if c["collection"] == "default"}
    for c in month:
        assert c["club"] in clubs
        assert 81 <= c["base_ovr"] <= 83  # above every TOTW card
        for level in range(6):
            assert (project_root() / "data/season_cards" / asset_name(c["id"], level)).exists()
    for league in ("NHL", "KHL"):
        positions = sorted(c["position"] for c in month if c["league"] == league)
        assert positions == ["C", "D", "D", "G", "LW", "RW"]
    assert economy.PICK_ID_SUFFIX[economy.TOTM_PROMO["kind"]] == "_OCT"


def test_team_of_the_month_has_the_strongest_card_of_the_game():
    """The best TOTM card is above every card of any other collection (the FACEOFF team cards
    follow the regular top by design and are left out; the paid Global Series exclusives may
    equal it, never pass it). January Clan Cup prizes are deliberately above the old ceiling."""
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    best = max(c["base_ovr"] for c in cards if c["collection"] == "totm")
    skip = ("totm", "staff", "global_series")
    others = max(
        c["base_ovr"]
        for c in cards
        if c["collection"] not in skip and not c["id"].endswith("_CLAN_2027")
    )
    assert best > others
    assert max(c["base_ovr"] for c in cards if c["collection"] == "global_series") <= best


def test_monthly_sbc_resets_on_the_first():
    spec = sbc.BY_CODE["totm"]
    oct_30 = datetime(2026, 10, 30, 12, tzinfo=UTC)
    assert sbc.period_key(spec, oct_30) == sbc.period_key(spec, oct_30 + timedelta(hours=1))
    assert sbc.period_key(spec, oct_30) != sbc.period_key(spec, oct_30 + timedelta(days=2))
    assert sbc.resets_at(spec, oct_30) == datetime(2026, 10, 31, 21, tzinfo=UTC)  # 01.11 MSK
    dec = datetime(2026, 12, 15, tzinfo=UTC)
    assert sbc.resets_at(spec, dec) == datetime(2026, 12, 31, 21, tzinfo=UTC)
    assert "Team of the Month" in sbc.reward_text(spec)


def test_month_start_is_moscow_midnight_of_the_first():
    assert totw.month_start(datetime(2026, 11, 2, 9, tzinfo=UTC)) == datetime(
        2026, 10, 31, 21, tzinfo=UTC
    )
    # 31.10 22:30 UTC is already 01.11 in Moscow
    assert totw.month_start(datetime(2026, 10, 31, 22, 30, tzinfo=UTC)) == datetime(
        2026, 10, 31, 21, tzinfo=UTC
    )


def test_elite_pack_has_a_small_totm_chance():
    odds = economy.COIN_PACKS["elite"]["odds"]
    assert odds["totm"] == 0.5 and sum(odds.values()) == pytest.approx(100)
    assert economy.PACK_TIERS["totm"][1] == "totm"


@pytest.mark.db
async def test_totm_promo_one_card_per_player(session_factory, monkeypatch, no_sales):
    sf = session_factory
    uid = await new_player(sf, 5620)
    now = datetime.now(UTC)
    promo = dict(economy.TOTM_PROMO)
    promo["sale"] = ((now - timedelta(days=1)).isoformat(), (now + timedelta(days=1)).isoformat())
    monkeypatch.setattr(economy, "TOTM_PROMO", promo)
    async with sf() as s, s.begin():
        await admin.give_coins(s, 999, "5620", 2 * promo["price"])
        kind = promo["kind"]
        first = await packs.buy_pack_with_coins(s, uid, "m1", kind)
        pool = await packs.eligible(s, uid, await packs.get_pack(s, uid, first))
        assert len(pool) == 12 and all(t.id.endswith("_OCT") for t in pool)
        with pytest.raises(GameError, match="одну"):
            await packs.buy_pack_with_coins(s, uid, "m2", kind)  # one per player
        user = await s.get(User, uid)
        view = await shop.view(s, user, now)
        assert view.totm_left == 0
        assert "Team of the Month" in texts.shop_text(view, 0, now)
        assert "Team of the Month" not in str(keyboards.shop(view, []))  # bought: no button
    uid2 = await new_player(sf, 5621)
    async with sf() as s, s.begin():
        view = await shop.view(s, await s.get(User, uid2), now)
        assert view.totm_left == 1 and "Team of the Month" in str(keyboards.shop(view, []))


@pytest.mark.db
async def test_team_of_the_month_awards_the_top_once(session_factory):
    sf = session_factory
    a = await player(sf, 7601)
    b = await player(sf, 7602)
    now = datetime(2026, 11, 2, 9, tzinfo=UTC)
    finished = datetime(2026, 10, 20, 12, tzinfo=UTC)
    async with sf() as s, s.begin():
        for i in range(economy.TOTM_MIN_WINS):
            s.add(
                Match(
                    home_user_id=a,
                    away_user_id=b,
                    mode="ranked",
                    status="finished",
                    phase="done",
                    winner_user_id=a,
                    finished_at=finished,
                    seed=i,
                    engine_version="test",
                    phase_deadline=finished,
                    home_chat_id=1,
                    away_chat_id=2,
                    state={},
                    home_lineup=[],
                    away_lineup=[],
                )
            )
    async with sf() as s, s.begin():
        awarded = await totw.award_past_month(s, now, random.Random(1))
        again = await totw.award_past_month(s, now, random.Random(1))
    assert [x[0] for x in awarded] == [a] and again == []
    assert "Team of the Month" in awarded[0][2]
