"""Entry point: `python -m hockey_bot` starts the Telegram bot (long polling)."""

from __future__ import annotations

import asyncio
import logging
import signal

from hockey_bot.bot.app import COMMANDS, build_dispatcher, create_bot
from hockey_bot.bot.realsync import RealSync
from hockey_bot.config import load_settings
from hockey_bot.db.session import create_engine, create_session_factory
from hockey_bot.game.catalog_sync import (
    catalog_size,
    load_catalog_file,
    seed_reference_data,
    sync_catalog,
)
from hockey_bot.logging_setup import setup_logging
from hockey_bot.tools.predeploy import upgrade_database

log = logging.getLogger("hockey_bot")


async def run() -> None:
    settings = load_settings()
    setup_logging(settings.log_level)
    if not settings.bot_token:
        raise SystemExit("BOT_TOKEN is not set")
    if not settings.database_url:
        raise SystemExit("DATABASE_URL is not set")

    # Migrations run on every start as well (idempotent), so the bot never starts on an
    # empty schema even if the platform skipped the pre-deploy step.
    await asyncio.to_thread(upgrade_database)
    setup_logging(settings.log_level)  # alembic's fileConfig replaces logging handlers

    engine = create_engine(settings.database_url)
    sf = create_session_factory(engine)
    async with sf() as session, session.begin():
        # Upsert on every start: new season collections arrive with a deploy.
        before = await catalog_size(session)
        count = await sync_catalog(session, load_catalog_file())
        log.info("card catalog synced", extra={"count": count, "before": before})
        await seed_reference_data(session)
        from hockey_bot.game import allstar

        await allstar.sync_cards(session)

    bot = create_bot(settings.bot_token)
    site = None
    runner = None
    social_sync = None
    chat_top = None
    allstar_sync = None
    race = None
    community_sync = None
    announce_task = None
    realsync = None
    try:
        me = await bot.get_me()
        dp, runner, _ = build_dispatcher(bot, settings, sf, me.username or "")
        await bot.set_my_commands(COMMANDS)
        await bot.delete_webhook(drop_pending_updates=False)

        runner.start()
        if settings.web_port:
            from hockey_bot.bot import web

            site = await web.start(settings.web_port, sf, settings, bot)
        realsync = RealSync(sf, settings, bot)
        realsync.start()
        from hockey_bot.bot.social_sync import SocialSync

        social_sync = SocialSync(sf, bot)
        social_sync.start()
        from hockey_bot.bot.chattop import ChatTopSync

        chat_top = ChatTopSync(sf, bot, settings.admin_ids)
        chat_top.start()
        from hockey_bot.bot.allstar import AllstarSync

        allstar_sync = AllstarSync(sf, bot, settings)
        allstar_sync.start()
        from hockey_bot.bot.dayrace import RaceSync

        race = RaceSync(sf, bot, settings, me.username or "nhlplay_bot")
        race.start()
        from hockey_bot.bot.community_sync import CommunitySync

        community_sync = CommunitySync(sf, bot, settings.public_url)
        community_sync.start()
        from hockey_bot.bot import announce

        announce_task = asyncio.create_task(announce.run(bot, sf), name="announce")
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            try:
                loop.add_signal_handler(sig, stop.set)
            except NotImplementedError:  # Windows
                pass

        polling = asyncio.create_task(
            dp.start_polling(
                bot, allowed_updates=dp.resolve_used_update_types(), handle_signals=False
            )
        )
        log.info("bot started", extra={"count": len(settings.admin_ids)})
        await asyncio.wait(
            [polling, asyncio.create_task(stop.wait())], return_when=asyncio.FIRST_COMPLETED
        )
        log.info("shutting down")
        if not polling.done():
            await dp.stop_polling()
    finally:
        if site is not None:
            await site.cleanup()
        if social_sync is not None:
            await social_sync.stop()
        if chat_top is not None:
            await chat_top.stop()
        if allstar_sync is not None:
            await allstar_sync.stop()
        if race is not None:
            await race.stop()
        if community_sync is not None:
            await community_sync.stop()
        if announce_task is not None:
            announce_task.cancel()
        if realsync is not None:
            await realsync.stop()
        if runner is not None:
            await runner.stop()
        await bot.session.close()
        await engine.dispose()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
