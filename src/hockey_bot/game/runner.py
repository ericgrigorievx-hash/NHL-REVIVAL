"""Background loop that drives all matches by their deadlines stored in the database.

Because every timer lives in PostgreSQL (phase_deadline), a restart loses nothing: the loop
simply picks up overdue matches and continues them.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hockey_bot.config import Settings
from hockey_bot.game.errlog import record_error
from hockey_bot.game.matches import Timing, advance, due_match_ids, lock_match
from hockey_bot.game.matchmaking import sweep_queue

log = logging.getLogger(__name__)
CREATORS_EVERY = timedelta(seconds=1)


class Notifier(Protocol):
    async def match_started(self, match_id: int) -> None: ...

    async def match_updated(self, match_id: int) -> None: ...

    async def queue_timeout(self, chat_id: int) -> None: ...

    async def send_notices(self) -> None: ...


class MatchRunner:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        notifier: Notifier,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.timing = Timing.from_settings(settings)
        self.notifier = notifier
        self.clock = clock or (lambda: datetime.now(UTC))
        self._wake = asyncio.Event()
        self._stop = asyncio.Event()
        self._task: asyncio.Task | None = None
        self._creators_at: datetime | None = None
        self._settled: str | None = None

    def wake(self) -> None:
        self._wake.set()

    def start(self) -> None:
        self._task = asyncio.create_task(self.run(), name="match-runner")

    async def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._task:
            await self._task

    async def run(self) -> None:
        log.info("match runner started")
        while not self._stop.is_set():
            try:
                await self.step()
            except Exception as exc:  # the loop must survive any single failure
                log.exception("runner step failed")
                await record_error(self.session_factory, "runner", exc)
            self._wake.clear()
            try:
                await asyncio.wait_for(self._wake.wait(), timeout=self.settings.runner_poll_seconds)
            except TimeoutError:
                pass
        log.info("match runner stopped")

    async def step(self) -> None:
        now = self.clock()
        async with self.session_factory() as session:
            ids = await due_match_ids(session, now)
        for match_id in ids:
            await self.process_match(match_id)
        await self.process_queue()
        await self.process_creators()

    async def process_match(self, match_id: int) -> str:
        now = self.clock()
        async with self.session_factory() as session, session.begin():
            match = await lock_match(session, match_id, skip_locked=True)
            if match is None:
                return "locked"
            result = await advance(session, match, self.timing, now, self.settings)
        if result.kind != "none":
            log.info("match advanced", extra={"match_id": match_id, "kind": result.kind})
            try:
                await self.notifier.match_updated(match_id)
            except Exception as exc:
                log.exception("notify failed")
                await record_error(self.session_factory, "notify", exc, {"match_id": match_id})
        return result.kind

    async def process_queue(self) -> None:
        now = self.clock()
        async with self.session_factory() as session, session.begin():
            sweep = await sweep_queue(
                session,
                self.timing,
                now,
                self.settings.matchmaking_timeout_seconds,
                self.settings.bot_after_seconds,
            )
        for match_id in sweep.started:
            await self.notifier.match_started(match_id)
        for chat_id in sweep.timed_out:
            await self.notifier.queue_timeout(chat_id)

    async def process_creators(self) -> None:
        """Tournaments (check-in, start, next games), giveaway draws, month results, notices.
        Runs at most once per CREATORS_EVERY; every step is idempotent and restart-safe."""
        from hockey_bot.game import creators, giveaways, tournaments

        now = self.clock()
        if self._creators_at is not None and now - self._creators_at < CREATORS_EVERY:
            return
        self._creators_at = now
        async with self.session_factory() as session, session.begin():
            result = await tournaments.tick(session, self.timing, now)
            await giveaways.tick(session, now)
            from hockey_bot.game import hunt

            await hunt.finish(session, now)
            month = creators.month_of(now)
            if self._settled != month:
                await creators.settle_month(session, now)
                self._settled = month
        for match_id in result.started_matches:
            await self.notifier.match_started(match_id)
        await self.notifier.send_notices()
