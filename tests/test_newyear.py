"""New Year gift timing and generated card references."""

import json
from datetime import UTC, datetime
from pathlib import Path

from hockey_bot.game import advent, economy, newyear


def test_gift_dates_moscow():
    assert not newyear.is_open(datetime(2026, 12, 31, 20, 59, tzinfo=UTC))
    assert newyear.is_open(datetime(2026, 12, 31, 21, tzinfo=UTC))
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
