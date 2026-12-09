"""Annual recap boundaries and aggregation without a production database."""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from hockey_bot.game.wrapped import personal, year_bounds


def test_moscow_year_starts_at_previous_utc_evening():
    start, end = year_bounds(2026)
    assert start == datetime(2025, 12, 31, 21, tzinfo=UTC)
    assert end == datetime(2026, 12, 31, 21, tzinfo=UTC)


@pytest.mark.asyncio
async def test_personal_uses_finished_match_rows_and_handles_no_wins():
    def match(mid, home, away, hs, aws, winner):
        return SimpleNamespace(
            id=mid,
            home_user_id=home,
            away_user_id=away,
            home_score=hs,
            away_score=aws,
            winner_user_id=winner,
            finished_at=datetime(2026, 10, mid, tzinfo=UTC),
        )

    class Rows:
        def all(self):
            return [
                match(1, 1, 2, 2, 1, 1),
                match(2, 3, 1, 0, 3, 1),
                match(3, 1, 2, 0, 4, 2),
                match(4, 1, 2, 1, 2, 2),
            ]

    class Session:
        async def scalars(self, statement):
            return Rows()

        async def get(self, model, key):
            return SimpleNamespace(display_name={2: "Соперник", 3: "Друг"}[key])

    data = await personal(Session(), 1, 2026)
    assert (data["matches"], data["wins"], data["goals"], data["conceded"]) == (4, 2, 6, 7)
    assert data["best_streak"] == 2
    assert data["best_win"] == {"score": "3:0", "match_id": 2}
    assert data["rival"] == {"name": "Соперник", "games": 3}
    assert data["top_rivals"] == [{"name": "Соперник", "games": 3}, {"name": "Друг", "games": 1}]
    assert data["first_match"] == {"score": "2:1", "won": True}
    assert data["peak_month"] == {"month": 10, "games": 4}
    assert data["monthly_matches"][9] == 4
    assert sum(data["monthly_matches"]) == data["matches"]
