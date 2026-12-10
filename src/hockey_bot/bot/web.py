"""Tiny public site with the documents (needed by the payment provider and Telegram)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path

from aiohttp import web
from sqlalchemy import select

from hockey_bot.bot import legal
from hockey_bot.game import economy

log = logging.getLogger(__name__)

ROUTES = {
    "/agreement": "terms",
    "/terms": "terms",
    "/privacy": "privacy",
    "/prices": "prices",
    "/plans": "prices",
    "/support": "support",
}


def _routes(app: web.Application, sf, settings, bot) -> None:
    year_ui = Path(__file__).parent / "year_ui"
    if (year_ui / "assets").is_dir():
        app.router.add_static("/year/assets", year_ui / "assets")

    async def wrapped_page(_: web.Request) -> web.Response:
        if not economy.new_year_released(datetime.now(UTC)):
            return web.Response(status=404)
        if not (year_ui / "index.html").is_file():
            return web.Response(status=503, text="История года пока недоступна.")
        return web.FileResponse(year_ui / "index.html", headers={"Cache-Control": "no-store"})

    async def wrapped_data(request: web.Request) -> web.Response:
        if not economy.new_year_released(datetime.now(UTC)):
            return web.Response(status=404)
        from hockey_bot.bot.check_page import telegram_user_id
        from hockey_bot.db.models import User
        from hockey_bot.game.wrapped import personal

        try:
            data = await request.json()
            init_data = str(data.get("initData", ""))
        except (ValueError, TypeError, AttributeError):
            return web.Response(status=400)
        tg_id = telegram_user_id(init_data, settings.bot_token, max_age=3600)
        if tg_id is None:
            return web.Response(status=403)
        async with sf() as session:
            user = await session.scalar(select(User).where(User.tg_id == tg_id))
            if (
                user is None
                or user.is_bot
                or (settings.allowed_tg_ids is not None and tg_id not in settings.allowed_tg_ids)
            ):
                return web.Response(status=403)
            result = await personal(session, user.id, 2026)
        return web.json_response(result, headers={"Cache-Control": "no-store"})

    async def check_page(request: web.Request) -> web.Response:
        from hockey_bot.bot import check_page as cp
        from hockey_bot.db.models import HumanCheck

        token = request.query.get("t", "")[:32]
        async with sf() as session:
            check = await session.get(HumanCheck, token) if token else None
        if check is None:
            return web.Response(text="Проверка не найдена", status=404)
        return web.Response(text=cp.render(check.params), content_type="text/html")

    async def check_api(request: web.Request) -> web.Response:
        from hockey_bot.bot import check_page as cp
        from hockey_bot.game import antibot

        try:
            data = await request.json()
            token, points = str(data["token"])[:32], data["points"]
        except (ValueError, KeyError, TypeError):
            return web.json_response({"ok": False, "message": "Ошибка данных"}, status=400)
        tg_id = cp.telegram_user_id(str(data.get("initData", "")), settings.bot_token)
        if tg_id is None:
            return web.json_response(
                {"ok": False, "message": "Открой проверку из бота в Telegram."}, status=403
            )
        async with sf() as session, session.begin():
            ok, message, user = await antibot.verify(
                session, token, tg_id, points if isinstance(points, list) else [], datetime.now(UTC)
            )
        if ok and bot is not None and user is not None:
            try:
                from hockey_bot.bot import keyboards

                await bot.send_message(
                    user.tg_id,
                    "✅ Проверка пройдена — можно играть!",
                    reply_markup=keyboards.after_match(),
                )
            except Exception:
                log.warning("check notify failed")
        return web.json_response({"ok": ok, "message": message})

    app.router.add_get("/check", check_page)
    app.router.add_post("/api/check", check_api)
    app.router.add_get("/year/2026", wrapped_page)
    app.router.add_post("/api/year/2026", wrapped_data)
    if settings is not None and settings.stats_api_token:
        _admin_api(app, sf, settings.stats_api_token)


def _admin_api(app: web.Application, sf, token: str) -> None:
    """Read-only statistics for the owner's tools: /api/admin/report and /api/admin/sql.

    Authorization: Bearer <STATS_API_TOKEN>. Nothing here writes; SQL runs in a READ ONLY
    transaction. Logs carry the path only, never the query or the data.
    """
    import dataclasses
    import hmac
    import json

    from sqlalchemy.exc import DBAPIError

    from hockey_bot.game import stats
    from hockey_bot.game.errors import GameError
    from hockey_bot.game.rewards import day_start

    expected = f"Bearer {token}".encode()

    def allowed(request: web.Request) -> bool:
        return hmac.compare_digest(request.headers.get("Authorization", "").encode(), expected)

    def dump(data, status: int = 200) -> web.Response:
        return web.json_response(
            data, status=status, dumps=lambda d: json.dumps(d, default=str, ensure_ascii=False)
        )

    async def report(request: web.Request) -> web.Response:
        if not allowed(request):
            return web.Response(status=404)
        now = datetime.now(UTC)
        raw_cost = request.query.get("cost", "")
        try:
            since = (
                stats.parse_since(request.query["since"], now)
                if "since" in request.query
                else day_start(now)
            )
        except GameError as exc:
            return dump({"error": exc.message}, 400)
        cost = int(raw_cost) if raw_cost.isdigit() else None
        async with sf() as session:
            day = await stats.day_report(session, since)
            ad = await stats.ad_report(session, since, cost)
        log.info("admin api report")
        return dump({"since": since, "day": dataclasses.asdict(day), "ad": dataclasses.asdict(ad)})

    async def sql(request: web.Request) -> web.Response:
        if not allowed(request):
            return web.Response(status=404)
        try:
            query = str((await request.json())["sql"])
        except (ValueError, KeyError, TypeError):
            return dump({"error": 'body must be JSON {"sql": "..."}'}, 400)
        try:
            async with sf() as session:
                result = await stats.readonly_sql(session, query)
        except GameError as exc:
            return dump({"error": exc.message}, 400)
        except DBAPIError as exc:
            return dump({"error": str(exc.orig).splitlines()[0][:500]}, 400)
        log.info("admin api sql")
        return dump(dataclasses.asdict(result))

    app.router.add_get("/api/admin/report", report)
    app.router.add_post("/api/admin/sql", sql)


def build_app(sf=None, settings=None, bot=None) -> web.Application:
    async def page(request: web.Request) -> web.Response:
        key = ROUTES[request.path.rstrip("/").removesuffix(".html")]
        return web.Response(text=legal.as_html(key), content_type="text/html")

    async def index(_: web.Request) -> web.Response:
        return web.Response(text=legal.index_html(), content_type="text/html")

    async def health(_: web.Request) -> web.Response:
        return web.Response(text="ok")

    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_get("/health", health)
    for path in ROUTES:
        app.router.add_get(path, page)
        app.router.add_get(path + ".html", page)
    if sf is not None:
        _routes(app, sf, settings, bot)
    return app


async def start(port: int, sf=None, settings=None, bot=None) -> web.AppRunner:
    runner = web.AppRunner(build_app(sf, settings, bot), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()
    log.info("web started", extra={"count": port})
    return runner
