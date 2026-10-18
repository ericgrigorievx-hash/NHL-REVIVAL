"""All★Star «Переезд из ICE Cards» in Telegram: texts, buttons, personal notices, the moderators'
digest and the announcements. The rules live in game/allstar.py."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from html import escape

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import InlineKeyboardMarkup

from hockey_bot.bot.callbacks import AsCb, MenuCb
from hockey_bot.bot.keyboards import _btn
from hockey_bot.bot.texts import icon
from hockey_bot.db.models import AllstarClaim, CardTemplate, User, UserCard
from hockey_bot.game import allstar, economy

log = logging.getLogger(__name__)
MSK = timedelta(hours=3)


def _msk(moment: datetime, fmt: str = "%d.%m") -> str:
    return (moment + MSK).strftime(fmt)


def rarity_title(rarity: str) -> str:
    return economy.ALLSTAR_RATES[rarity][0]


def card_name(tpl: CardTemplate) -> str:
    return f"{tpl.last_name.title()} {tpl.base_ovr}"


def owned(tpl: CardTemplate):
    from hockey_bot.game.cards import _owned

    return _owned(UserCard(id=0, template_id=tpl.id, level=0, source=""), tpl)


# --- player texts --------------------------------------------------------------------------------


def rules_text() -> str:
    acc = escape(economy.ALLSTAR_ICE_ACCOUNT)
    return (
        icon("trophy", "⭐")
        + "<b>All★Star: переезд из ICE Cards</b>\n\n"
        + "Переезжайте со своей коллекцией — получите звезду All★Star.\n\n"
        + "<b>Как это работает</b>\n"
        + f"1. Передайте свою карту в ICE Cards на аккаунт <b>{acc}</b>.\n"
        + "2. Подайте заявку здесь: редкость карты, имя игрока и OVR.\n"
        + "3. Модератор проверит, что карта пришла, — и вы выберете карту All★Star.\n\n"
        + "<b>Курс</b>\n"
        + "• Легендарная карта ICE → карта U23 Stars на выбор\n"
        + "• Хроматическая карта ICE → карта Ural Stars на выбор\n"
        + "• Карта ICE 98–99 → карта RUS Stars или World Stars на выбор\n"
        + "Выбор — только из карт, которых у вас ещё нет. Есть все — карта уровнем ниже, "
        + f"есть и они — {economy.ALLSTAR_FALLBACK_COINS} монет.\n\n"
        + "<b>Лимиты</b>\n"
        + f"• До {economy.ALLSTAR_MAX_ACCEPTED} принятых заявок за акцию, "
        + f"из них {economy.ALLSTAR_MAX_TOP} — карта 98–99.\n"
        + f"• Открытых заявок одновременно — до {economy.ALLSTAR_MAX_OPEN}.\n"
        + f"• Без решения заявка истекает через {economy.ALLSTAR_EXPIRE_HOURS} ч.\n"
        + f"• Карта выдаётся после {economy.ALLSTAR_MIN_MATCHES} рейтинговых матчей в FACEOFF.\n\n"
        + f"<b>Сроки:</b> {_msk(allstar.START)} – {_msk(allstar.END)} (МСК).\n"
        + "Карты All★Star нельзя обменять — они только за переезд."
    )


ASK_RARITY = icon("trophy", "⭐") + "<b>Новая заявка</b>\n\nКакую карту ICE Cards вы передаёте?"


def ask_card(rarity: str) -> str:
    extra = " (OVR 98 или 99)" if rarity == "top" else ""
    return (
        icon("trophy", "⭐")
        + f"<b>{rarity_title(rarity)}</b>{extra}\n\n"
        + "Напишите имя игрока и OVR карты одним сообщением, например: <code>Овечкин 98</code>"
    )


def created_text(claim: AllstarClaim, matches: int) -> str:
    num = allstar.number(claim.id)
    acc = escape(economy.ALLSTAR_ICE_ACCOUNT)
    text = (
        icon("check", "✅")
        + f"<b>Заявка {num} создана</b>\n\n"
        + f"Передайте карту «{escape(claim.ice_card)} {claim.ice_ovr}» на аккаунт <b>{acc}</b> "
        + f"в ICE Cards. Если там есть поле для комментария — укажите номер заявки {num}.\n\n"
        + "Модератор проверит и ответит здесь. Без решения заявка истекает через "
        + f"{economy.ALLSTAR_EXPIRE_HOURS} ч."
    )
    if matches < economy.ALLSTAR_MIN_MATCHES:
        text += (
            f"\n\nКарта All★Star выдаётся после {economy.ALLSTAR_MIN_MATCHES} рейтинговых матчей "
            + f"— у вас {matches}. Можно играть, пока заявка проверяется."
        )
    return text


def status_line(claim: AllstarClaim, granted: str | None = None) -> str:
    head = f"{allstar.number(claim.id)} · {escape(claim.ice_card)} {claim.ice_ovr}"
    if claim.status == "pending":
        state = "ожидает проверки"
    elif claim.status == "rejected":
        state = f"отклонена: {escape(claim.reason or 'без причины')}"
    elif claim.status == "expired":
        state = "истекла"
    elif claim.reward == "waiting":
        state = f"принята, карта — после {economy.ALLSTAR_MIN_MATCHES} матчей"
    elif claim.reward == "offered":
        state = "принята — выберите карту"
    elif claim.granted_coins:
        state = f"принята, начислено {claim.granted_coins} монет"
    else:
        state = f"принята, карта: {escape(granted or '—')}"
    return f"{head} — {state}"


def my_claims_text(lines: list[str]) -> str:
    body = "\n".join(f"• {ln}" for ln in lines) if lines else "Заявок пока нет."
    return icon("trophy", "⭐") + "<b>Мои заявки All★Star</b>\n\n" + body


# --- player buttons ------------------------------------------------------------------------------


def rules_kb(active: bool) -> InlineKeyboardMarkup:
    rows = []
    if active:
        rows.append([_btn("Подать заявку", AsCb(action="new"), "trophy", "success")])
    rows += [
        [_btn("Мои заявки", AsCb(action="mine"), "history")],
        [_btn("Меню", MenuCb(action="main"))],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def rarity_kb() -> InlineKeyboardMarkup:
    rows = [[_btn(title, AsCb(action="rarity", val=code))] for code, (title, _) in _rates()]
    rows.append([_btn("Назад", MenuCb(action="allstar"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _rates():
    return economy.ALLSTAR_RATES.items()


def back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("Мои заявки", AsCb(action="mine"), "history")],
            [_btn("Меню", MenuCb(action="main"))],
        ]
    )


def offer_kb(claim_id: int, cards: list[CardTemplate]) -> InlineKeyboardMarkup:
    rows = [
        [
            _btn(
                card_name(c),
                AsCb(action="pick", ref=claim_id, val=c.id.split(":", 1)[1]),
                "cards",
                "success",
            )
        ]
        for c in cards
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def play_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_btn("Найти соперника", MenuCb(action="play"), "play", "success")]]
    )


# --- notices (game/notices outbox, sent by the notifier) ----------------------------------------


async def send_notice(bot, session, user: User, kind: str, p: dict) -> None:
    from hockey_bot.bot.presentation import send_screen

    claim = await session.get(AllstarClaim, p["claim_id"])
    if claim is None:
        return
    num = allstar.number(claim.id)
    if kind == "as_wait":
        played = await allstar.ranked_matches(session, user.id)
        text = (
            icon("check", "✅")
            + f"<b>Заявка {num} принята!</b>\n\n"
            + f"Карта All★Star придёт сама после {economy.ALLSTAR_MIN_MATCHES} рейтинговых "
            + f"матчей — сыграно {played} из {economy.ALLSTAR_MIN_MATCHES}."
        )
        await send_screen(bot, user.tg_id, text, play_kb(), visual="list")
    elif kind == "as_offer":
        cards = await allstar.options(session, claim)
        if claim.reward != "offered" or not cards:
            return
        text = (
            icon("trophy", "⭐")
            + f"<b>Заявка {num} принята — выберите карту All★Star</b>\n\n"
            + "Карту нельзя обменять, она навсегда в вашей коллекции."
        )
        await send_screen(
            bot,
            user.tg_id,
            text,
            offer_kb(claim.id, cards),
            visual="allstar",
            cards=[owned(c) for c in cards],
        )
    elif kind == "as_coins":
        text = (
            icon("coin", "🪙")
            + f"<b>Заявка {num} принята!</b>\n\n"
            + "Все карты All★Star, которые можно получить по этой заявке, у вас уже есть — "
            + f"начислено {p.get('coins', economy.ALLSTAR_FALLBACK_COINS)} монет."
        )
        await send_screen(bot, user.tg_id, text, None, visual="list")
    elif kind == "as_rejected":
        text = (
            icon("help", "❌")
            + f"<b>Заявка {num} отклонена</b>\n\n"
            + f"Причина: {escape(claim.reason or 'не указана')}.\n"
            + "Если это ошибка — напишите в поддержку, указав номер заявки."
        )
        await send_screen(bot, user.tg_id, text, back_kb(), visual="list")
    elif kind == "as_expired":
        text = (
            icon("history", "⌛")
            + f"<b>Заявка {num} истекла</b>\n\n"
            + f"Модератор не подтвердил её за {economy.ALLSTAR_EXPIRE_HOURS} ч. Если карта уже "
            + "передана — напишите в поддержку с номером заявки или подайте новую."
        )
        await send_screen(bot, user.tg_id, text, back_kb(), visual="list")


# --- moderators ----------------------------------------------------------------------------------


def moderators(settings) -> frozenset[int]:
    return frozenset(settings.admin_ids) | frozenset(settings.migration_mod_ids)


def queue_line(row: allstar.QueueRow) -> str:
    c = row.claim
    return (
        f"<b>{allstar.number(c.id)}</b> · {escape(row.name)} · <code>{row.tg_id}</code>\n"
        + f"{rarity_title(c.rarity)}: {escape(c.ice_card)} {c.ice_ovr}\n"
        + f"Создана {_msk(c.created_at, '%d.%m %H:%M')} МСК · матчей: {row.matches}"
    )


def decide_kb(claim_id: int) -> InlineKeyboardMarkup:
    reasons = economy.ALLSTAR_REJECT_REASONS
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("Принять", AsCb(action="ok", ref=claim_id), "check", "success")],
            [
                _btn(f"Нет: {reasons['nocard']}", AsCb(action="no", ref=claim_id, val="nocard")),
                _btn(f"Нет: {reasons['rarity']}", AsCb(action="no", ref=claim_id, val="rarity")),
            ],
            [
                _btn("Нет: лимит", AsCb(action="no", ref=claim_id, val="limit")),
                _btn("Своя причина", AsCb(action="no", ref=claim_id, val="own")),
            ],
        ]
    )


def decided_text(claim: AllstarClaim, who: str) -> str:
    verdict = (
        "принята" if claim.status == "accepted" else f"отклонена: {escape(claim.reason or '')}"
    )
    return f"{allstar.number(claim.id)} — {verdict} ({escape(who)})"


def stats_text(s: allstar.Stats) -> str:
    tiers = " · ".join(f"{allstar.TIER_TITLES[t]} {n}" for t, n in s.by_tier.items())
    return (
        icon("top", "📊")
        + "<b>All★Star: статистика</b>\n\n"
        + f"Заявок: {s.claims} · ждут: {s.pending}\n"
        + f"Принято: {s.accepted} · отклонено: {s.rejected} · истекло: {s.expired}\n"
        + f"Выдано карт: {tiers}\n"
        + f"Монетами вместо карты: {s.coins}\n"
        + f"Уникальных игроков: {s.players}, из них сыграли ≥{economy.ALLSTAR_MIN_MATCHES} "
        + f"матчей: {s.players_ready}\n"
        + f"Перешедших, сыгравших ещё ≥{economy.ALLSTAR_RETAINED_MATCHES} матчей: {s.retained}"
    )


async def send(bot, chat_id, text: str, markup=None) -> bool:
    """One message; waits once on flood control; False when the chat is closed (403)."""
    for _ in range(2):
        try:
            await bot.send_message(chat_id, text, reply_markup=markup)
            return True
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
        except TelegramForbiddenError:
            return False
        except Exception:
            log.warning("allstar message failed", exc_info=True)
            return False
    return False


# --- background ----------------------------------------------------------------------------------


class AllstarSync:
    """Every minute: expire old claims, give waiting cards, tell moderators about new claims
    (one message at most every ALLSTAR_NOTIFY_MINUTES)."""

    PERIOD_SECONDS = 60

    def __init__(self, sf, bot, settings) -> None:
        self.sf, self.bot, self.settings = sf, bot, settings
        self.clock = lambda: datetime.now(UTC)
        self._task: asyncio.Task | None = None
        self._last_digest: datetime | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self.run(), name="allstar")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def run(self) -> None:
        await asyncio.sleep(15)
        while True:
            try:
                await self.step()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("allstar sync failed")
            await asyncio.sleep(self.PERIOD_SECONDS)

    async def step(self) -> None:
        now = self.clock()
        async with self.sf() as session, session.begin():
            await allstar.expire(session, now)
            await allstar.release_waiting(session)
        every = timedelta(minutes=economy.ALLSTAR_NOTIFY_MINUTES)
        if self._last_digest is not None and now - self._last_digest < every:
            return
        async with self.sf() as session, session.begin():
            new = await allstar.take_new(session, now)
            _, total = await allstar.queue(session, 0)
        if not new:
            return
        self._last_digest = now
        text = (
            icon("trophy", "⭐")
            + f"<b>All★Star: новых заявок — {new}</b>\n\nВ очереди всего: {total}. "
            + "Открыть очередь: /allstar_queue"
        )
        for tg_id in moderators(self.settings):
            await send(self.bot, tg_id, text)
            await asyncio.sleep(0.05)
