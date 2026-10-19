"""«Топ дня по матчам» in Telegram: the board, the 00:00 MSK results post and the leader notices.

RaceSync (a background loop, like ChatTopSync) reads race_events written by game/dayrace.py:
- a post «Новый лидер дня» to our chat, at most one per RACE_CHAT_COOLDOWN_MINUTES; when the
  leader changed several times meanwhile, the current one is posted;
- personal notices to the current top-RACE_DM_TOP with at least RACE_MIN_MATCHES (the former
  leader, the others, «Ты на 1 месте!» to the new one): at most one per player per
  RACE_DM_COOLDOWN_MINUTES and RACE_DM_DAILY a day, only to players with notices on, one by one
  with a pause; a blocked bot (403) is skipped.
Neither goes out in the quiet hours (MSK). Admins never count as the leader (they get no prize).
Every event is taken once (FOR UPDATE SKIP LOCKED + dm_done_at), so a restart repeats nothing.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from html import escape

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from hockey_bot.bot.texts import icon
from hockey_bot.db.models import AppSetting, RaceEvent, User
from hockey_bot.game import dayrace, economy

log = logging.getLogger(__name__)
PERIOD_SECONDS = 15
CHAT_KEY = "race:chat"  # {"leader_id", "day", "at"} of the last chat post


def _dm_key(day) -> str:
    return f"race:dms:{day.isoformat()}"  # {user_id: personal notices sent that day}


def matches_word(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return "матч"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return "матча"
    return "матчей"


def n_matches(n: int) -> str:
    return f"{n} {matches_word(n)}"


# --- texts ---------------------------------------------------------------------------------------


def leader_post(name: str, matches: int, prev_name: str | None, prev_place: int | None) -> str:
    text = (
        icon("challenge", "🔥") + f"<b>Новый лидер дня: {escape(name)} — {n_matches(matches)}.</b>"
    )
    if prev_name and prev_place:
        text += f" {escape(prev_name)} опустился на {prev_place} место."
    return text + "\n\nТоп дня: напишите «топ». Итоги и призы — в 00:00 МСК."


def dm_overtaken(new_name: str, n: int, m: int) -> str:
    return (
        icon("challenge", "🔥")
        + f"<b>Тебя обогнал {escape(new_name)}!</b>\n\n"
        + f"У него {n_matches(n)}, у тебя {n_matches(m)}. "
        + f"Сыграй ещё {n_matches(n - m + 1)}, чтобы вернуть 1 место."
    )


def dm_new_leader(new_name: str, n: int, place: int) -> str:
    return (
        icon("top", "📊")
        + f"Новый лидер дня — <b>{escape(new_name)}</b>, {n_matches(n)}. Ты на {place} месте."
    )


def dm_you_lead(n: int) -> str:
    return (
        icon("trophy", "🏆")
        + f"<b>Ты на 1 месте!</b> {n_matches(n)} за сегодня. "
        + "Удержи лидерство до 00:00 МСК — там призы."
    )


def board_text(day, rows: list[dayrace.Row], me: dayrace.Row | None) -> str:
    """Top-20 of today by matches and the asker's own place."""
    medals = {1: icon("top", "🥇"), 2: icon("cards", "🥈"), 3: icon("packs", "🥉")}
    lines = [icon("top", "🏆") + f"<b>Топ дня по матчам · {day:%d.%m}</b>", ""]
    if not rows:
        lines.append("Сегодня ещё никто не сыграл — стань первым!")
    for r in rows:
        mark = medals.get(r.place, f"{r.place}. ")
        lines.append(f"{mark}{escape(r.name)} — {r.matches}")
    if me is not None and all(r.user_id != me.user_id for r in rows):
        lines += ["", f"Ты на {me.place} месте · {n_matches(me.matches)}"]
    elif me is None:
        lines += ["", "У тебя пока 0 матчей сегодня."]
    lines += [
        "",
        f"Призы в 00:00 МСК (от {n_matches(economy.RACE_MIN_MATCHES)}): "
        + " · ".join(f"{p}-е — {dayrace.reward_text(p)}" for p in (1, 2, 3))
        + ". Считаются матчи с наградой, кроме товарищеских.",
    ]
    return "\n".join(lines)


def awards_text(day, top: list[dayrace.Row]) -> str:
    """Post in our chat when the day's prizes are paid: who, for what, what they got."""
    medals = {1: icon("top", "🥇"), 2: icon("cards", "🥈"), 3: icon("packs", "🥉")}
    lines = [
        icon("trophy", "🏆") + f"<b>Итоги дня {day:%d.%m}: призы выданы!</b>",
        "",
        "Больше всех сыграли вчера — их призы уже в коллекции:",
        "",
    ]
    for p in top:
        mention = f'<a href="tg://user?id={p.tg_id}">{escape(p.name)}</a>'
        lines.append(
            f"{medals[p.place]}<b>{p.place}. {mention}</b> — «{economy.RACE_TITLES[p.place]}»\n"
            f"    {n_matches(p.matches)} · {dayrace.reward_text(p.place)}"
        )
    lines += [
        "",
        "Новый день — новая гонка: играйте матчи в @nhlplay_bot. "
        "Текущий топ: напишите «топ». Итоги в 00:00 МСК.",
    ]
    return "\n".join(lines)


def award_dm(day, p: dayrace.Row) -> str:
    return (
        icon("trophy", "🏆")
        + f"<b>{p.place}-е место в топе дня за {day:%d.%m}</b> — {n_matches(p.matches)}! "
        + f"«{economy.RACE_TITLES[p.place]}». Награда: {dayrace.reward_text(p.place)} — уже у вас."
    )


def play_button(bot_username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Играть", url=f"https://t.me/{bot_username}")]]
    )


def dm_markup() -> InlineKeyboardMarkup:
    from hockey_bot.bot.callbacks import MenuCb
    from hockey_bot.bot.keyboards import _btn

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("Найти соперника", MenuCb(action="play"), "play", "success")],
            [
                _btn("Топ дня", MenuCb(action="top_day"), "top"),
                _btn("Не присылать", MenuCb(action="race_off")),
            ],
        ]
    )


# --- delivery ------------------------------------------------------------------------------------


def quiet(now: datetime, settings) -> bool:
    hour = (now + dayrace.MSK).hour
    a, b = settings.race_quiet_from_msk, settings.race_quiet_to_msk
    return a <= hour < b if a <= b else hour >= a or hour < b


async def send(bot, chat_id, text: str, markup=None) -> bool:
    """One message; waits once on flood control. False when the chat is closed (403)."""
    for _ in range(2):
        try:
            await bot.send_message(chat_id, text, reply_markup=markup)
            return True
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
        except TelegramForbiddenError:
            return False
        except Exception:
            log.warning("race message failed", exc_info=True)
            return False
    return False


class RaceSync:
    def __init__(self, sf, bot, settings, bot_username: str = "nhlplay_bot") -> None:
        self.sf, self.bot, self.settings = sf, bot, settings
        self.bot_username = bot_username
        self.clock = lambda: datetime.now(UTC)
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self.run(), name="dayrace")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def run(self) -> None:
        await asyncio.sleep(10)
        while True:
            try:
                await self.step()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("day race failed")
            await asyncio.sleep(PERIOD_SECONDS)

    async def step(self) -> None:
        await self.post_to_chat()
        await self.send_dms()

    async def post_to_chat(self) -> bool:
        """Post the current leader if he is not posted yet and the cooldown is over."""
        if not self.settings.race_chat_posts or not self.settings.race_chat:
            return False
        now = self.clock()
        if quiet(now, self.settings):
            return False
        day = dayrace.day_of(now)
        admins = set(self.settings.admin_ids)
        async with self.sf() as session, session.begin():
            row = await session.get(AppSetting, CHAT_KEY, with_for_update=True)
            last = row.value if row else {}
            top = await dayrace.leader(session, day, admins)
            if top is None:
                return False
            same_day = last.get("day") == day.isoformat()
            if same_day and last.get("leader_id") == top.user_id:
                return False
            at = last.get("at")
            cooldown = timedelta(minutes=self.settings.race_chat_cooldown_minutes)
            if at and now - datetime.fromisoformat(at) < cooldown:
                return False
            prev_name = prev_place = None
            if same_day and last.get("leader_id"):
                prev = await dayrace.place_of(session, day, last["leader_id"])
                if prev is not None:
                    prev_name, prev_place = prev.name, prev.place
            value = {"leader_id": top.user_id, "day": day.isoformat(), "at": now.isoformat()}
            await session.execute(
                insert(AppSetting)
                .values(key=CHAT_KEY, value=value)
                .on_conflict_do_update(index_elements=[AppSetting.key], set_={"value": value})
            )
        text = leader_post(top.name, top.matches, prev_name, prev_place)
        return await send(self.bot, self.settings.race_chat, text, play_button(self.bot_username))

    async def send_dms(self) -> int:
        """Personal notices for new events; returns how many were sent."""
        now = self.clock()
        async with self.sf() as session, session.begin():
            events = list(
                (
                    await session.scalars(
                        select(RaceEvent)
                        .where(RaceEvent.dm_done_at.is_(None))
                        .order_by(RaceEvent.id)
                        .with_for_update(skip_locked=True)
                    )
                ).all()
            )
            for event in events:
                event.dm_done_at = now
            latest = events[-1] if events else None
            if latest is None or not self.settings.race_dms or quiet(now, self.settings):
                return 0  # quiet hours: personal notices are skipped, not postponed
            day = latest.day
            top = await dayrace.standings(
                session,
                day,
                self.settings.race_dm_top,
                set(self.settings.admin_ids),
                economy.RACE_MIN_MATCHES,
            )
            if not top or top[0].user_id != latest.leader_id or day != dayrace.day_of(now):
                return 0  # the event is stale: someone else leads already (or an admin)
            leader = top[0]
            former = latest.prev_leader_id
            cooldown = now - timedelta(minutes=self.settings.race_dm_cooldown_minutes)
            counter = await session.get(AppSetting, _dm_key(day), with_for_update=True)
            sent_today = dict(counter.value) if counter else {}
            users = {
                u.id: u
                for u in (
                    await session.scalars(select(User).where(User.id.in_([r.user_id for r in top])))
                ).all()
            }
            plan: list[tuple[int, int, str]] = []
            for r in top:
                user = users.get(r.user_id)
                if user is None or not user.race_notify:
                    continue
                if user.race_notified_at is not None and user.race_notified_at > cooldown:
                    continue
                if sent_today.get(str(r.user_id), 0) >= self.settings.race_dm_daily:
                    continue
                sent_today[str(r.user_id)] = sent_today.get(str(r.user_id), 0) + 1
                if r.user_id == leader.user_id:
                    text = dm_you_lead(r.matches)
                elif r.user_id == former:
                    text = dm_overtaken(leader.name, leader.matches, r.matches)
                else:
                    text = dm_new_leader(leader.name, leader.matches, r.place)
                user.race_notified_at = now  # set before sending: never twice in the window
                plan.append((r.user_id, r.tg_id, text))
            if plan:
                await session.execute(
                    insert(AppSetting)
                    .values(key=_dm_key(day), value=sent_today)
                    .on_conflict_do_update(
                        index_elements=[AppSetting.key], set_={"value": sent_today}
                    )
                )
        sent = 0
        for _, tg_id, text in plan:
            if await send(self.bot, tg_id, text, dm_markup()):
                sent += 1
            await asyncio.sleep(self.settings.race_dm_pause_seconds)
        return sent
