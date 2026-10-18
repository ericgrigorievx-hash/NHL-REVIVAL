"""All★Star «Переезд из ICE»: the player's screens and the moderators' queue.

Players: menu → rules → «Подать заявку» → rarity → one text message «Имя OVR» → claim AS-0001.
Moderators (ADMIN_IDS + MIGRATION_MOD_IDS): /allstar_queue, /allstar_stats, decision buttons.
"""

from __future__ import annotations

from datetime import UTC, datetime
from html import escape

from aiogram import F
from aiogram.filters import Command, Filter
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import allstar as ui
from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import AsCb, MenuCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import AllstarClaim, CardTemplate, User
from hockey_bot.game import allstar, economy
from hockey_bot.game.errors import GameError

router = RouteTable("allstar")


def _now() -> datetime:
    return datetime.now(UTC)


def _card_key(user_id: int) -> str:
    return f"allstar:card:{user_id}"


def _reason_key(tg_id: int) -> str:
    return f"allstar:reason:{tg_id}"


def _is_mod(settings, tg_id: int | None) -> bool:
    return bool(settings) and tg_id in ui.moderators(settings)


async def _error(target, text: str) -> None:
    if isinstance(target, CallbackQuery):
        await target.answer(text, show_alert=True)
    else:
        await target.answer(escape(text))


# --- player ----------------------------------------------------------------------------------------


async def _rules(target, sf) -> None:
    async with sf() as session:
        cards = await allstar.series(session)
    # one card of each team: the best one
    preview, seen = [], set()
    for tpl in cards:
        if allstar.tier_of(tpl.id) not in seen:
            seen.add(allstar.tier_of(tpl.id))
            preview.append(ui.owned(tpl))
    await show(
        target,
        ui.rules_text(),
        ui.rules_kb(allstar.is_active(_now())),
        visual="allstar",
        cards=preview or None,
    )


@router.callback_query(MenuCb.filter(F.action == "allstar"))
async def on_rules(query: CallbackQuery, sf) -> None:
    await query.answer()
    await _rules(query, sf)


@router.message(Command("allstar"))
async def cmd_rules(message: Message, sf) -> None:
    await _rules(message, sf)


@router.callback_query(AsCb.filter(F.action == "new"))
async def on_new(query: CallbackQuery, sf, user: User) -> None:
    if not allstar.is_active(_now()):
        await _error(query, "Акция All★Star сейчас не идёт.")
        return
    async with sf() as session:
        try:
            allstar.check_new(await allstar.limits(session, user.id), "legendary")
        except GameError as exc:
            await _error(query, exc.message)
            return
    await query.answer()
    await show(query, ui.ASK_RARITY, ui.rarity_kb(), visual="list")


@router.callback_query(AsCb.filter(F.action == "rarity"))
async def on_rarity(query: CallbackQuery, callback_data: AsCb, sf, user: User) -> None:
    if callback_data.val not in economy.ALLSTAR_RATES or not allstar.is_active(_now()):
        await _error(query, "Акция All★Star сейчас не идёт.")
        return
    await query.answer()
    async with sf() as session, session.begin():
        await allstar.wait_text(session, _card_key(user.id), {"rarity": callback_data.val}, _now())
    await show(query, ui.ask_card(callback_data.val), ui.rarity_kb(), visual="list")


class CardText(Filter):
    """The first text message after the rarity was chosen (within allstar.INPUT_MINUTES)."""

    async def __call__(self, message: Message, sf=None, user: User | None = None):
        if user is None or sf is None or not message.text or message.text.startswith("/"):
            return False
        if message.chat.type != "private":
            return False
        async with sf() as session:
            state = await allstar.waiting_text(session, _card_key(user.id), _now())
        return {"rarity": state["rarity"]} if state else False


@router.message(F.text, CardText())
async def on_card_text(message: Message, sf, user: User, rarity: str) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            claim = await allstar.create(session, fresh, rarity, message.text or "", _now())
            await allstar.stop_text(session, _card_key(user.id))
            played = await allstar.ranked_matches(session, user.id)
    except GameError as exc:
        await message.answer(texts.icon("help", "❓") + escape(exc.message))
        return
    await show(message, ui.created_text(claim, played), ui.back_kb(), visual="list")


async def claim_lines(session, user_id: int) -> list[str]:
    lines = []
    for claim in await allstar.of_user(session, user_id):
        granted = None
        if claim.granted_template_id:
            tpl = await session.get(CardTemplate, claim.granted_template_id)
            granted = ui.card_name(tpl) if tpl else None
        lines.append(ui.status_line(claim, granted))
    return lines


@router.callback_query(AsCb.filter(F.action == "mine"))
async def on_mine(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    async with sf() as session:
        lines = await claim_lines(session, user.id)
        offered = [c for c in await allstar.of_user(session, user.id) if c.reward == "offered"]
        cards = await allstar.options(session, offered[0]) if offered else []
    markup = ui.offer_kb(offered[0].id, cards) if cards else ui.rules_kb(allstar.is_active(_now()))
    if cards:
        markup.inline_keyboard.append(keyboards.back_to_menu().inline_keyboard[0])
    await show(query, ui.my_claims_text(lines), markup, visual="list")


@router.callback_query(AsCb.filter(F.action == "pick"))
async def on_pick(query: CallbackQuery, callback_data: AsCb, sf, user: User) -> None:
    template_id = f"{allstar.COLLECTION}:{callback_data.val}"
    try:
        async with sf() as session, session.begin():
            tpl = await allstar.pick(session, user, callback_data.ref, template_id, _now())
    except GameError as exc:
        await _error(query, exc.message)
        return
    await query.answer("Карта получена!")
    text = (
        texts.icon("trophy", "⭐")
        + f"<b>{escape(ui.card_name(tpl))} — ваша карта All★Star!</b>\n\n"
        + f"Команда {allstar.TIER_TITLES[allstar.tier_of(tpl.id)]}. Карта уже в коллекции, "
        + "её нельзя обменять."
    )
    await show(query, text, keyboards.back_to_menu(), visual="card", cards=[ui.owned(tpl)])


# --- moderators -------------------------------------------------------------------------------------


@router.message(Command("allstar_queue"))
async def cmd_queue(message: Message, sf, settings) -> None:
    if not _is_mod(settings, message.from_user and message.from_user.id):
        return
    async with sf() as session:
        rows, total = await allstar.queue(session)
    await message.answer(
        texts.icon("trophy", "⭐")
        + f"<b>Очередь переезда</b>: {total}"
        + (f", показаны первые {len(rows)}" if total > len(rows) else "")
    )
    for row in rows:
        await message.answer(ui.queue_line(row), reply_markup=ui.decide_kb(row.claim.id))


@router.message(Command("allstar_stats"))
async def cmd_stats(message: Message, sf, settings) -> None:
    if not _is_mod(settings, message.from_user and message.from_user.id):
        return
    async with sf() as session:
        s = await allstar.stats(session)
    await message.answer(ui.stats_text(s))


async def _decide(target, sf, settings, claim_id: int, accept: bool, reason: str | None) -> None:
    who = target.from_user
    try:
        async with sf() as session, session.begin():
            claim = await allstar.decide(session, claim_id, who.id, accept, reason, _now())
    except GameError as exc:
        await _error(target, exc.message)
        return
    done = ui.decided_text(claim, who.username or str(who.id))
    if isinstance(target, CallbackQuery):
        await target.answer("Готово")
        if target.message is not None:
            try:
                await target.message.edit_text(done)
            except Exception:
                await target.message.answer(done)
    else:
        await target.answer(done)


@router.callback_query(AsCb.filter(F.action.in_({"ok", "no"})))
async def on_decide(query: CallbackQuery, callback_data: AsCb, sf, settings) -> None:
    if not _is_mod(settings, query.from_user.id):
        await query.answer("Только для модераторов.", show_alert=True)
        return
    if callback_data.action == "ok":
        await _decide(query, sf, settings, callback_data.ref, True, None)
        return
    if callback_data.val == "own":
        async with sf() as session, session.begin():
            claim = await session.get(AllstarClaim, callback_data.ref)
            if claim is None or claim.status != "pending":
                await _error(query, "Заявка уже обработана.")
                return
            await allstar.wait_text(
                session, _reason_key(query.from_user.id), {"claim_id": claim.id}, _now()
            )
        await query.answer()
        if query.message is not None:
            await query.message.answer(
                f"Напишите причину отказа для {allstar.number(callback_data.ref)} одним "
                "сообщением — её увидит игрок."
            )
        return
    reason = economy.ALLSTAR_REJECT_REASONS.get(callback_data.val)
    if reason is None:
        await query.answer()
        return
    await _decide(query, sf, settings, callback_data.ref, False, reason)


class ReasonText(Filter):
    """A moderator's own reason, the first text after «Своя причина»."""

    async def __call__(self, message: Message, sf=None, settings=None):
        if not message.text or message.text.startswith("/") or message.from_user is None:
            return False
        if not _is_mod(settings, message.from_user.id) or sf is None:
            return False
        async with sf() as session:
            state = await allstar.waiting_text(session, _reason_key(message.from_user.id), _now())
        return {"claim_id": state["claim_id"]} if state else False


@router.message(F.text, ReasonText())
async def on_reason(message: Message, sf, settings, claim_id: int) -> None:
    async with sf() as session, session.begin():
        await allstar.stop_text(session, _reason_key(message.from_user.id))
    await _decide(message, sf, settings, claim_id, False, (message.text or "")[:200])
