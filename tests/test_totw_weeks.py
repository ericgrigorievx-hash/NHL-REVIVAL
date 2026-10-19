"""Team of the Week cards: every week adds six NHL and six KHL cards with images."""

from __future__ import annotations

import json
from collections import Counter

import pytest  # noqa: E402

from hockey_bot.bot.rendering import asset_name
from hockey_bot.paths import project_root

KHL_W03 = ["C", "C", "D", "G", "LW", "RW"]  # the league's rookie of the week is a centre


@pytest.mark.parametrize("suffix", ["_W02", "_W03"])
def test_week_is_in_the_collection_with_images_and_known_clubs(suffix):
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    from hockey_bot.game import economy

    week = [
        c
        for c in cards
        if c["collection"] == "totw"
        and c["id"].endswith(suffix)
        and c["id"] not in economy.RETIRED_TEMPLATES
    ]
    assert Counter(c["league"] for c in week) == {"NHL": 6, "KHL": 6}
    clubs = {c["club"] for c in cards if c["collection"] == "default"}
    for c in week:
        assert c["club"] in clubs  # same spelling as the default cards: chemistry works
        low = 76 if suffix == "_W03" else 75  # from Week 03 the ratings go up by one
        assert low <= c["base_ovr"] <= low + 2
        for level in range(6):
            assert (project_root() / "data/season_cards" / asset_name(c["id"], level)).exists()
    for league in ("NHL", "KHL"):
        positions = sorted(c["position"] for c in week if c["league"] == league)
        usual = ["C", "D", "D", "G", "LW", "RW"]
        expected = KHL_W03 if (suffix, league) == ("_W03", "KHL") else usual
        assert positions == expected


def test_no_player_twice_in_team_of_the_week():
    from collections import Counter

    from hockey_bot.game import economy

    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    names = Counter(
        (c["first_name"], c["last_name"])
        for c in cards
        if c["collection"] == "totw" and c["id"] not in economy.RETIRED_TEMPLATES
    )
    assert [n for n, k in names.items() if k > 1] == []
