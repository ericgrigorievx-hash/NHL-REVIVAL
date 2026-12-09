"""New Year gift timing and generated card references."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from hockey_bot.game import advent, album, clans, economy, newyear, nhlpass


def test_all_new_year_features_open_together():
    start = datetime.fromisoformat(economy.NEW_YEAR_RELEASE)
    before = start - timedelta(seconds=1)
    assert not economy.new_year_released(before)
    assert advent.day_number(before) is None
    assert not album.is_open(before) and not clans.is_open(before)
    assert not newyear.is_open(before)
    assert nhlpass.season_at(before) is None
    assert economy.new_year_released(start)
    assert advent.day_number(start) == 1
    assert album.is_open(start) and clans.is_open(start)
    assert newyear.is_open(start)
    assert nhlpass.season_at(start).code == "s3"


def test_gift_dates_moscow():
    assert not economy.new_year_released(datetime(2026, 12, 11, 20, 59, tzinfo=UTC))
    assert economy.new_year_released(datetime(2026, 12, 11, 21, tzinfo=UTC))
    assert not newyear.is_open(datetime(2026, 12, 11, 20, 59, tzinfo=UTC))
    assert newyear.is_open(datetime(2026, 12, 11, 21, tzinfo=UTC))
    assert newyear.is_open(datetime(2027, 1, 7, 20, 59, tzinfo=UTC))
    assert not newyear.is_open(datetime(2027, 1, 7, 21, tzinfo=UTC))


def test_all_season_and_advent_card_rewards_exist_in_catalog():
    root = Path(__file__).resolve().parents[1]
    catalog = json.loads((root / "data/catalog.json").read_text(encoding="utf-8"))
    cards = {card["id"]: card for card in catalog["cards"]}
    collections = {card["collection"] for card in cards.values()}
    rewards = [*advent.REWARDS]
    for level in range(1, 31):
        rewards.extend(economy.pass_rewards("free", level, "s3"))
        rewards.extend(economy.pass_rewards("plus", level, "s3"))
    for kind, value in rewards:
        if kind == "template":
            assert value[0] in cards
        if kind == "card":
            assert value in collections
    assert newyear.CARD_ID in cards
