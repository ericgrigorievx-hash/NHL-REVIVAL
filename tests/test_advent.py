"""Calendar boundaries and repeatable award identity."""

from datetime import UTC, datetime

from hockey_bot.game import advent, album, economy, nhlpass
from hockey_bot.game.album import Page


def test_advent_moscow_days():
    assert len(advent.REWARDS) == 21
    assert advent.day_number(datetime(2026, 12, 9, 20, 59, tzinfo=UTC)) is None
    first = datetime(2026, 12, 9, 21, tzinfo=UTC)
    assert advent.day_number(first) == 1
    assert advent.day_bounds(first) == (first, datetime(2026, 12, 10, 21, tzinfo=UTC))
    assert advent.day_number(datetime(2026, 12, 30, 20, 59, tzinfo=UTC)) == 21
    assert advent.day_number(datetime(2026, 12, 30, 21, tzinfo=UTC)) is None
    assert advent.source_key(1) == "advent:2026:01"
    assert advent.source_key(21) == "advent:2026:21"


def test_advent_reward_keys_and_unique_make_choices():
    assert len({advent.source_key(day) for day in range(1, 22)}) == 21
    assert advent.REWARDS[-1] == ("plus", 7)
    assert advent.REWARDS.count(("card", "make_iceos")) == 3
    assert advent.REWARDS.count(("card", "make_snowglobe")) == 3
    assert {"make_iceos", "make_snowglobe"} <= set(economy.NO_DUPLICATE_COLLECTIONS)


def test_polar_pass_has_both_tracks_and_exclusives():
    assert nhlpass.season_at(datetime(2026, 12, 9, 21, tzinfo=UTC)).code == "s3"
    assert economy.pass_rewards("free", 1, "s3") == [("lineup_xp", 500)]
    assert not any(
        kind == "card" and str(value).startswith("make_")
        for track in ("free", "plus")
        for level in range(1, 31)
        for kind, value in economy.pass_rewards(track, level, "s3")
    )
    assert economy.pass_rewards("plus", 30, "s3") == [
        ("template", ("make_darkside:NHL_WASHINGTON_8_OVECHKIN", 0))
    ]
    assert economy.pass_rewards("plus", 31, "s3") == []


def test_paid_pass_page_does_not_gate_final_album_card():
    required = Page(code="col:totw", section="col", title="TOTW", cards=[(object(), True)])
    paid = Page(code="col:pass_plus", section="col", title="Pass+", cards=[(object(), False)])
    assert album.milestone_done([required, paid], ("all", None))
    make_paid = Page(
        code="col:make_darkside", section="col", title="MAKE", cards=[(object(), False)]
    )
    assert album.milestone_done([required, paid, make_paid], ("all", None))
