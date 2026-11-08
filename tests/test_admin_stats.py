"""Admin /stats: the day report counts players, matches and coins of the window only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

from hockey_bot.bot import texts
from hockey_bot.bot.rendering import render_summary
from hockey_bot.db.models import AdminAction, User
from hockey_bot.game import economy, stats
from hockey_bot.game.errors import GameError
from hockey_bot.game.matches import create_match
from hockey_bot.game.rewards import day_start

from .fake_telegram import FakePlayer
from .test_e2e_bot import ADMIN_TG, make_world
from .test_game_services import TIMING, new_player, play_match_to_end

pytestmark = pytest.mark.db


async def test_day_report_counts_only_the_window(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 9101), await new_player(sf, 9102, "KHL")
    old = await new_player(sf, 9103)
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        await s.execute(
            update(User)
            .where(User.id == old)
            .values(created_at=now - timedelta(days=3), last_seen_at=now - timedelta(days=3))
        )
        match = await create_match(s, a, b, "ranked", TIMING, now)
    await play_match_to_end(sf, match.id, now)
    async with sf() as s:
        report = await stats.day_report(s, day_start(now))
    assert report.players == 3 and report.new == 2 and report.active == 2
    assert report.played == 2 and report.matches == {"ranked": 1}
    assert report.coins_in > 0  # starter coins and match coins
    text = texts.admin_stats_text(report, 1)
    assert "Статистика · сегодня" in text and "Матчей: 1 (рейтинг 1)" in text
    assert render_summary(text, "admin_stats")[:2] == b"\xff\xd8"


async def test_stats_command_is_for_admins_only(session_factory):
    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        admin = FakePlayer(tg, dp, bot, ADMIN_TG, "Админ")
        await admin.send("/stats 7")
        shown = tg.last(ADMIN_TG)
        assert shown.photo and "Статистика · за 7 дн." in shown.text
        player = FakePlayer(tg, dp, bot, 9201, "Игрок")
        await player.send("/stats")
        assert "Статистика" not in tg.last(9201).text
    finally:
        await runner.stop()


def test_parse_since_reads_moscow_time():
    now = datetime(2026, 11, 8, 15, 0, tzinfo=UTC)  # 18:00 MSK
    assert stats.parse_since("12:00", now) == datetime(2026, 11, 8, 9, 0, tzinfo=UTC)
    assert stats.parse_since("12", now) == datetime(2026, 11, 8, 9, 0, tzinfo=UTC)
    # a time still to come today means yesterday
    assert stats.parse_since("20:30", now) == datetime(2026, 11, 7, 17, 30, tzinfo=UTC)
    assert stats.parse_since("07.11", now) == datetime(2026, 11, 6, 21, 0, tzinfo=UTC)
    assert stats.parse_since("07.11 12:00", now) == datetime(2026, 11, 7, 9, 0, tzinfo=UTC)
    assert stats.parse_since("12.12", now).year == 2025  # no future dates
    for bad in ("", "завтра", "25:00", "31.02"):
        with pytest.raises(GameError):
            stats.parse_since(bad, now)


async def test_ad_report_counts_the_cohort_and_its_sales(session_factory):
    sf = session_factory
    now = datetime.now(UTC)
    old = await new_player(sf, 9301)
    a, b = await new_player(sf, 9302), await new_player(sf, 9303, "KHL")
    async with sf() as s, s.begin():
        await s.execute(
            update(User).where(User.id == old).values(created_at=now - timedelta(days=3))
        )
        match = await create_match(s, a, b, "ranked", TIMING, now)
        s.add_all(
            [
                # the seller gave the starter to a new player twice (counted once) and the
                # bundle to an old one
                AdminAction(admin_tg_id=1, action="give_starter", target_user_id=a, payload={}),
                AdminAction(admin_tg_id=1, action="give_starter", target_user_id=a, payload={}),
                AdminAction(admin_tg_id=1, action="give_bs_bundle", target_user_id=old, payload={}),
                AdminAction(admin_tg_id=1, action="give_coins", target_user_id=b, payload={}),
            ]
        )
    await play_match_to_end(sf, match.id, now)
    async with sf() as s:
        report = await stats.ad_report(s, now - timedelta(hours=1), cost=1000)
    assert (report.new, report.chose_side, report.played, report.played3) == (2, 2, 2, 0)
    assert (report.new_buyers, report.new_rub) == (1, economy.STARTER_PRICE_RUB)
    assert dict((a_, n) for a_, n, _ in report.sales) == {"give_starter": 1, "give_bs_bundle": 1}
    text = texts.admin_ad_text(report)
    assert "Новых игроков: <b>2</b>" in text and "Сыграли матч: 2 (100 %)" in text
    assert "Цена игрока: 500 ₽" in text and "Окупилось продажами новым: 20 %" in text


async def test_ad_command_takes_time_and_cost(session_factory):
    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        admin = FakePlayer(tg, dp, bot, ADMIN_TG, "Админ")
        await admin.send("/ad 00:00 1500")
        text = tg.last(ADMIN_TG).text
        assert "Реклама · приток" in text and "Расход: 1 500 ₽" in text
        await admin.send("/ad вчера")
        assert "Укажите время по МСК" in tg.last(ADMIN_TG).text
        player = FakePlayer(tg, dp, bot, 9401, "Игрок")
        await player.send("/ad 12:00")
        assert "Реклама" not in (tg.last(9401).text or "")
    finally:
        await runner.stop()
