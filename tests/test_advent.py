"""Calendar boundaries and repeatable award identity."""

from datetime import UTC, datetime

from hockey_bot.game import advent, album
from hockey_bot.game.album import Page


def test_advent_moscow_days():
    assert advent.day_number(datetime(2026, 12, 10, 20, 59, tzinfo=UTC)) is None
    first = datetime(2026, 12, 10, 21, tzinfo=UTC)
    assert advent.day_number(first) == 1
    assert advent.day_bounds(first) == (first, datetime(2026, 12, 11, 21, tzinfo=UTC))
    assert advent.day_number(datetime(2026, 12, 31, 20, 59, tzinfo=UTC)) == 21
    assert advent.day_number(datetime(2026, 12, 31, 21, tzinfo=UTC)) is None
    assert advent.source_key(1) == "advent:2026:01"
    assert advent.source_key(21) == "advent:2026:21"


def test_paid_pass_page_does_not_gate_final_album_card():
    required = Page(code="col:totw", section="col", title="TOTW", cards=[(object(), True)])
    paid = Page(code="col:pass_plus", section="col", title="Pass+", cards=[(object(), False)])
    assert album.milestone_done([required, paid], ("all", None))
