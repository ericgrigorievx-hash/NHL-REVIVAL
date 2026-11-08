"""Read-only statistics API: token only, reports, and SQL that can never write."""

from __future__ import annotations

import dataclasses

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from hockey_bot.bot import web
from hockey_bot.config import Settings
from hockey_bot.db.models import User

from .test_game_services import new_player

pytestmark = pytest.mark.db

TOKEN = "t" * 40
AUTH = {"Authorization": f"Bearer {TOKEN}"}


async def test_api_is_off_without_a_token_and_hidden_from_strangers(session_factory):
    async with TestClient(TestServer(web.build_app(session_factory, Settings(), None))) as c:
        assert (await c.get("/api/admin/report", headers=AUTH)).status == 404
    on = Settings(stats_api_token=TOKEN)
    async with TestClient(TestServer(web.build_app(session_factory, on, None))) as c:
        assert (await c.get("/api/admin/report")).status == 404
        bad = {"Authorization": "Bearer " + "x" * 40}
        assert (await c.post("/api/admin/sql", json={"sql": "select 1"}, headers=bad)).status == 404


async def test_report_and_readonly_sql(session_factory):
    sf = session_factory
    uid = await new_player(sf, 9501)
    on = Settings(stats_api_token=TOKEN)
    async with TestClient(TestServer(web.build_app(sf, on, None))) as c:
        r = await c.get("/api/admin/report", params={"since": "00:00", "cost": "900"}, headers=AUTH)
        data = await r.json()
        assert r.status == 200 and data["ad"]["cost"] == 900 and data["day"]["players"] >= 1
        r = await c.post(
            "/api/admin/sql",
            json={"sql": "select id, display_name::text from users order by id;"},
            headers=AUTH,
        )
        data = await r.json()
        assert data["columns"] == ["id", "display_name"] and [uid, "Игрок 9501"] in data["rows"]
        for write in (
            "update users set coins = 999999",
            "with x as (delete from users returning id) select * from x",
            "select 1; update users set coins = 999999",
            "set transaction read write",
        ):
            r = await c.post("/api/admin/sql", json={"sql": write}, headers=AUTH)
            assert r.status == 400, write
        assert (await c.post("/api/admin/sql", json={}, headers=AUTH)).status == 400
    async with sf() as s:
        user = await s.scalar(select(User).where(User.id == uid))
    assert user is not None and user.coins != 999999


def test_token_is_not_in_the_settings_repr():
    assert TOKEN not in repr(Settings(stats_api_token=TOKEN))
    assert "stats_api_token" in {f.name for f in dataclasses.fields(Settings)}
