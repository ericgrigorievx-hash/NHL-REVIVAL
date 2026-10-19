"""Our chat: answer «топ» there (the top of the day by matches, bot/dayrace.py) and after each
Moscow day pay the top-3 and post the results. Counting chat messages for the top
(economy.CHAT_MESSAGE_TOP) and message events (CHAT_MESSAGE_EVENTS) are switched off."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime, timedelta
from html import escape
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject
from sqlalchemy import select

from hockey_bot.bot.texts import icon
from hockey_bot.db.models import User
from hockey_bot.game import chattop, community, economy, social

log = logging.getLogger(__name__)
PERIOD_SECONDS = 300


def chat_username() -> str:
    return economy.SOCIAL_CARDS.get("chat", ("", "", ""))[1].lstrip("@").lower()


def top_text(day, top, final: bool) -> str:
    head = (
        icon("trophy", "🏆")
        + "<b>Топ чата за "
        + day.strftime("%d.%m")
        + ("</b>" if final else "</b> (пока)")
    )
    if not top:
        return (
            head
            + f"\n\nНикто не набрал {economy.CHAT_TOP_MIN_MESSAGES} сообщений. "
            + "Награды: 1-е место — 3 карты на выбор + 300 монет, 2-е — карточка + 200, 3-е — карточка + 100."
        )
    medals = {1: icon("top", "🥇"), 2: icon("cards", "🥈"), 3: icon("packs", "🥉")}
    lines = [head, ""]
    for p in top:
        lines.append(
            f"{medals[p.place]}<b>{p.place}.</b> {escape(p.name)} — {p.messages} сообщ. · "
            f"{chattop.reward_text(p.place)}"
        )
    lines += [
        "",
        "Награды получают только игроки @nhlplay_bot"
        + (" — уже в коллекции." if final else ". Итоги в 00:00 МСК."),
    ]
    return "\n".join(lines)


def _msgs(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return "сообщение"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return "сообщения"
    return "сообщений"


def awards_text(day, top) -> str:
    """Post in our chat when the day's prizes are paid: who, for what, what they got."""
    medals = {1: icon("top", "🥇"), 2: icon("cards", "🥈"), 3: icon("packs", "🥉")}
    titles = {1: "Голос чата", 2: "Душа компании", 3: "Всегда на связи"}
    lines = [
        icon("trophy", "🏆") + f"<b>Награды за {day:%d.%m} выданы!</b>",
        "",
        "Самые активные в чате за вчера — и их призы уже в коллекции:",
        "",
    ]
    for p in top:
        mention = f'<a href="tg://user?id={p.user.tg_id}">{escape(p.name)}</a>'
        lines.append(
            f"{medals[p.place]}<b>{p.place}. {mention}</b> — «{titles[p.place]}»\n"
            f"    {p.messages} {_msgs(p.messages)} · {chattop.reward_text(p.place)}"
        )
    lines += [
        "",
        "Сегодня гонка началась заново — пишите, общайтесь, ищите обмены. "
        "Текущий топ: напишите «топ». Итоги в 00:00 МСК.",
    ]
    return "\n".join(lines)


def board_text(day, rows, prize) -> str:
    """Top-20 of today's chat; prize places are marked."""
    places = {p.user.tg_id: p.place for p in prize}
    lines = [icon("top", "🏆") + f"<b>Топ-20 чата за {day:%d.%m}</b>", ""]
    if not rows:
        lines.append("Сегодня ещё никто не писал — будьте первым!")
    for i, (name, n, tg_id) in enumerate(rows, 1):
        mark = (" · " + icon("packs", "🎁") + f"{places[tg_id]}-е место") if tg_id in places else ""
        lines.append(f"{i}. {escape(name)} — {n}{mark}")
    lines += [
        "",
        f"Призы в 00:00 МСК трём самым активным игрокам @nhlplay_bot "
        f"(от {economy.CHAT_TOP_MIN_MESSAGES} сообщений): 3 карты на выбор + 300, карточка + 200, "
        "карточка + 100. Засчитывается не чаще одного сообщения в 15 с.",
    ]
    return "\n".join(lines)


class _CommunityMixin:
    """Relaxed counting for the community event (2+ characters, 3 s apart, no repeats)."""

    async def _community(self, event: Message, u) -> None:
        now = datetime.now(UTC)
        if not community.is_active(now):
            return
        has_media = bool(
            event.photo or event.video or event.sticker or event.animation or event.voice
        )
        text = (event.text or event.caption or "").strip()
        if not community.counts(text, has_media):
            return
        t = time.monotonic()
        prev_t, prev_text = self.c_last.get(u.id, (-1e9, None))
        if t - prev_t < economy.COMMUNITY_GAP_SECONDS or (text and text == prev_text):
            return
        self.c_last[u.id] = (t, text)
        try:
            async with self.sf() as session, session.begin():
                await community.record(
                    session, u.id, u.full_name or u.username or str(u.id), chattop.day_of(now)
                )
        except Exception:
            log.warning("community count failed", exc_info=True)


class ChatCounter(_CommunityMixin, BaseMiddleware):
    """Counts messages in our chat and stops them (the game itself works only in private)."""

    def __init__(self, sf, admin_ids) -> None:
        self.sf, self.admins = sf, set(admin_ids)
        self.last: dict[int, float] = {}
        self.last_board = -1e9
        self.c_last: dict[int, tuple[float, str | None]] = {}

    async def __call__(self, handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        if not isinstance(event, Message) or event.chat.type == "private":
            return await handler(event, data)
        if (event.chat.username or "").lower() != chat_username() or not event.from_user:
            return None
        u = event.from_user
        cmd = (event.text or "").split("@")[0].strip().lower()
        if cmd in ("прогресс", "/progress") and community.is_active(datetime.now(UTC)):
            now_m = time.monotonic()
            if now_m - self.last_board < 20:
                return None
            self.last_board = now_m
            async with self.sf() as session:
                total = await community.total(session)
            from hockey_bot.bot.community_sync import pin_text

            await event.reply(pin_text(total, community.reached(total), True))
            return None
        if cmd in ("/chattop", "топ", "/top"):
            now_m = time.monotonic()
            if now_m - self.last_board < 20:  # one board per 20 s, no spam
                return None
            self.last_board = now_m
            if economy.CHAT_MESSAGE_TOP:  # the old top by chat messages
                day = chattop.day_of(datetime.now(UTC))
                async with self.sf() as session:
                    rows = await chattop.board(session, day, 20)
                    prize = await chattop.standings(session, day, self.admins)
                await event.reply(board_text(day, rows, prize))
                return None
            from hockey_bot.bot import dayrace as race_bot
            from hockey_bot.game import dayrace

            day = dayrace.day_of(datetime.now(UTC))
            async with self.sf() as session:
                rows = await dayrace.standings(session, day)
                player = await session.scalar(select(User).where(User.tg_id == u.id))
                me = await dayrace.place_of(session, day, player.id) if player else None
            await event.reply(race_bot.board_text(day, rows, me))
            return None
        if u.is_bot:
            return None
        await self._community(event, u)
        if not economy.CHAT_MESSAGE_TOP:  # messages no longer count for the daily top
            return None
        has_media = bool(
            event.photo or event.video or event.sticker or event.animation or event.voice
        )
        now = time.monotonic()
        if not chattop.counts(event.text or event.caption, has_media):
            return None
        if now - self.last.get(u.id, -1e9) < economy.CHAT_TOP_GAP_SECONDS:
            return None
        self.last[u.id] = now
        name = u.full_name or u.username or str(u.id)
        try:
            async with self.sf() as session, session.begin():
                await chattop.record(session, u.id, name, chattop.day_of(datetime.now(UTC)))
        except Exception:
            log.warning("chat count failed", exc_info=True)
        return None


class ChatTopSync:
    def __init__(self, sf, bot, admin_ids) -> None:
        self.sf, self.bot, self.admins = sf, bot, set(admin_ids)
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self.run(), name="chattop")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def step(self) -> None:
        if not social.active().get("chat"):
            return
        if not economy.CHAT_MESSAGE_TOP:
            await self.step_matches()
            return
        yesterday = chattop.day_of(datetime.now(UTC)) - timedelta(days=1)
        async with self.sf() as session, session.begin():
            top = await chattop.finish(session, yesterday, self.admins)
        if top is None:
            return
        chat = economy.SOCIAL_CARDS["chat"][1]
        try:
            if top:  # an empty day is not announced
                await self.bot.send_message(chat, awards_text(yesterday, top))
        except Exception:
            log.warning("chat top post failed", exc_info=True)
        for p in top:
            try:
                await self.bot.send_message(
                    p.user.tg_id,
                    icon("trophy", "🏆")
                    + f"{p.place}-е место в чате FACEOFF за {yesterday:%d.%m}! "
                    f"Награда: {chattop.reward_text(p.place)} — уже у вас.",
                )
            except Exception:
                pass
        log.info(f"chat top {yesterday}: {[(p.place, p.user.id, p.messages) for p in top]}")

    async def step_matches(self) -> None:
        """00:00 MSK: pay yesterday's top-3 by matches once, post the results, tell the winners."""
        from hockey_bot.bot import dayrace as race_bot
        from hockey_bot.game import dayrace

        yesterday = dayrace.day_of(datetime.now(UTC)) - timedelta(days=1)
        async with self.sf() as session, session.begin():
            top = await dayrace.finish(session, yesterday, self.admins)
        if top is None:
            return
        if top:  # an empty day is not announced
            await race_bot.send(
                self.bot, economy.SOCIAL_CARDS["chat"][1], race_bot.awards_text(yesterday, top)
            )
        for p in top:
            await race_bot.send(self.bot, p.tg_id, race_bot.award_dm(yesterday, p))
            await asyncio.sleep(0.05)
        log.info(f"day top {yesterday}: {[(p.place, p.user_id, p.matches) for p in top]}")

    async def run(self) -> None:
        await asyncio.sleep(20)
        while True:
            try:
                await self.step()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("chat top failed")
            await asyncio.sleep(PERIOD_SECONDS)
