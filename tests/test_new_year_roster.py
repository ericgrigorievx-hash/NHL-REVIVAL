"""The New Year release gives every featured player one card."""

import json
from pathlib import Path

from hockey_bot.game import economy

CATALOG = Path(__file__).resolve().parents[1] / "data/catalog.json"
RELEASE_COLLECTIONS = {"newyear", "make_darkside", "make_iceos", "make_snowglobe"}


def test_release_player_roster_has_no_duplicates():
    cards = json.loads(CATALOG.read_text(encoding="utf-8"))["cards"]
    release = [
        card
        for card in cards
        if card["collection"] in RELEASE_COLLECTIONS or card["id"].endswith("_CLAN_2027")
    ]
    players = [(card["first_name"], card["last_name"]) for card in release]
    assert len(players) == len(set(players))


def test_clan_prizes_exist_and_exceed_previous_ceiling():
    cards = json.loads(CATALOG.read_text(encoding="utf-8"))["cards"]
    by_id = {card["id"]: card for card in cards}
    prior_max = max(card["base_ovr"] for card in cards if not card["id"].endswith("_CLAN_2027"))
    prizes = [
        by_id[value[0]]
        for _, _, rewards in economy.CLAN_PRIZES
        for kind, value in rewards
        if kind == "template"
    ]
    assert len(prizes) == 3
    assert all(card["collection"] == "elite" for card in prizes)
    assert [card["base_ovr"] for card in prizes] == [87, 86, 85]
    assert all(card["base_ovr"] >= prior_max + 2 for card in prizes)
