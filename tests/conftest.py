"""Shared fixtures. Database tests need TEST_DATABASE_URL (a disposable PostgreSQL database)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import text

from hockey_bot.config import Settings, normalize_database_url
from hockey_bot.db.session import create_engine, create_session_factory
from hockey_bot.game.catalog_sync import load_catalog_file, seed_reference_data, sync_catalog

ROOT = Path(__file__).resolve().parents[1]
TEST_DB = os.getenv("TEST_DATABASE_URL", "")

GAME_TABLES = [
    "trick_players",
    "race_events",
    "daily_matches",
    "hunt_tokens",
    "elite_members",
    "notices",
    "giveaway_entries",
    "giveaways",
    "tournament_games",
    "tournament_entries",
    "tournaments",
    "creator_points",
    "creator_applications",
    "creators",
    "predictions",
    "real_matches",
    "match_segments",
    "match_decisions",
    "matches",
    "challenges",
    "mm_queue",
    "packs",
    "purchases",
    "subscriptions",
    "lineup_slots",
    "user_cards",
    "coin_ledger",
    "reward_grants",
    "event_points",
    "event_damage",
    "chat_activity",
    "event_task_progress",
    "admin_actions",
    "error_log",
    "broadcasts",
    "users",
]


def pytest_collection_modifyitems(config, items):
    if TEST_DB:
        return
    skip = pytest.mark.skip(reason="TEST_DATABASE_URL is not set")
    for item in items:
        if "db" in item.keywords:
            item.add_marker(skip)


def fast_settings(**overrides) -> Settings:
    values = dict(
        app_env="test",
        bot_token="",
        database_url=normalize_database_url(TEST_DB),
        admin_ids=frozenset({999}),
        segment_seconds=1.6,
        decision_seconds=0.9,
        playback_tick_seconds=0.2,
        min_playback_seconds=0.3,
        runner_poll_seconds=0.05,
        callback_throttle_seconds=0.0,
        matchmaking_timeout_seconds=30,
    )
    values.update(overrides)
    return Settings(**values)


@pytest.fixture(scope="session")
def migrated_db():
    if not TEST_DB:
        pytest.skip("TEST_DATABASE_URL is not set")
    env = {**os.environ, "DATABASE_URL": TEST_DB}
    import asyncio

    async def reset():
        engine = create_engine(normalize_database_url(TEST_DB))
        async with engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA public CASCADE"))
            await conn.execute(text("CREATE SCHEMA public"))
        await engine.dispose()

    asyncio.run(reset())
    # Run the real migrations, the same way Railway does it.
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True
    )
    return TEST_DB


@pytest_asyncio.fixture(scope="session")
async def engine(migrated_db):
    eng = create_engine(normalize_database_url(migrated_db))
    session_factory = create_session_factory(eng)
    async with session_factory() as session, session.begin():
        await sync_catalog(session, load_catalog_file())
        await seed_reference_data(session)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def session_factory(engine):
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {', '.join(GAME_TABLES)} RESTART IDENTITY CASCADE"))
        await conn.execute(text("DELETE FROM app_settings WHERE key LIKE 'hw\\_%'"))
        await conn.execute(text("DELETE FROM app_settings WHERE key LIKE 'creator%'"))
        await conn.execute(text("DELETE FROM app_settings WHERE key LIKE 'hunt%'"))
        await conn.execute(text("DELETE FROM app_settings WHERE key LIKE 'elite%'"))
        await conn.execute(text("DELETE FROM app_settings WHERE key LIKE 'neon%'"))
        await conn.execute(text("DELETE FROM app_settings WHERE key LIKE 'cframe%'"))
        await conn.execute(text("UPDATE app_settings SET value = '{\"enabled\": true}'"))
    return create_session_factory(engine)


@pytest.fixture(autouse=True)
def _career_open(monkeypatch):
    """Tests run with «Путь в Зал славы» released; test_career checks the hidden state itself."""
    from hockey_bot.game import economy

    monkeypatch.setattr(economy, "CAREER_START", "2000-01-01T00:00:00+00:00")


# Seasonal dressing changes screen sizes; tests see the plain screens unless they ask.
from hockey_bot.bot import rendering as _rendering  # noqa: E402

_rendering.THEME_OVERRIDE = ""


@pytest.fixture
def no_sales(monkeypatch):
    """Full prices whatever the date: a weekend sale (economy.SALES) would change every price."""
    from hockey_bot.game import economy

    monkeypatch.setattr(economy, "SALES", ())
