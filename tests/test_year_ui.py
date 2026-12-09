"""Recap bundle routing and authentication without production services."""

from types import SimpleNamespace

import pytest
from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from hockey_bot.bot import web as site


@pytest.mark.asyncio
async def test_year_ui_missing_bundle_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(site, "__file__", str(tmp_path / "web.py"))
    app = site.build_app(sf=object())
    request = make_mocked_request("GET", "/year/2026", app=app)
    route = await app.router.resolve(request)
    response = await route.handler(request)
    assert response.status == 503


@pytest.mark.asyncio
async def test_year_bundle_and_assets_are_served(tmp_path, monkeypatch):
    monkeypatch.setattr(site, "__file__", str(tmp_path / "web.py"))
    ui = tmp_path / "year_ui"
    (ui / "assets").mkdir(parents=True)
    (ui / "index.html").write_text("<html>FACEOFF</html>")
    (ui / "assets" / "app.js").write_text("// bundle")
    app = site.build_app(sf=object())
    request = make_mocked_request("GET", "/year/2026", app=app)
    route = await app.router.resolve(request)
    response = await route.handler(request)
    assert isinstance(response, web.FileResponse)
    assert response.headers["Cache-Control"] == "no-store"
    asset = await app.router.resolve(make_mocked_request("GET", "/year/assets/app.js"))
    assert asset.http_exception is None


@pytest.mark.asyncio
async def test_year_api_rejects_unsigned_preview_data():
    app = site.build_app(
        sf=object(), settings=SimpleNamespace(bot_token="test", stats_api_token="")
    )
    route = await app.router.resolve(make_mocked_request("POST", "/api/year/2026"))

    class Request:
        async def json(self):
            return {"initData": "", "matches": 100}

    response = await route.handler(Request())
    assert response.status == 403
