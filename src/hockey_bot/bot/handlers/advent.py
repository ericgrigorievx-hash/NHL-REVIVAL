"""Daily New Year calendar screen and claim."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.keyboards import _btn
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import advent, newyear
from hockey_bot.game.errors import GameError
from hockey_bot.game.packs import pack_name

router = RouteTable("advent")


def _reward_label(day: int) -> str:
    kind, value = advent.REWARDS[day - 1]
    if kind == "card":
        return "Карта на выбор · " + ("IceOS 98" if value == "make_iceos" else "Снежный шар")
    if kind == "coins":
        return f"{value} монет"
    if kind == "plus":
        return f"FACEOFF+ на {value} дней"
    return pack_name(str(value))


async def _screen(target: Message | CallbackQuery, sf, user: User, note: str = "") -> None:
    now = datetime.now(UTC)
    day = advent.day_number(now)
    if day is None:
        body = "Новогодний календарь: 12 декабря – 1 января. Каждый день сыграйте два матча."
        rows = [[_btn("Меню", MenuCb(action="main"))]]
    else:
        async with sf() as session:
            played = await advent.completed_today(session, user.id, now)
            claimed = await advent.claimed_today(session, user.id, now)
        lines = [
            f"<b>Новогодний календарь · день {day}/21</b>",
            f"Матчи сегодня: {played}/2",
            "",
            "Награды:",
        ]
        for index in range(1, 22):
            mark = "◉" if index == day else "·"
            lines.append(f"{mark} {index:02d} — {_reward_label(index)}")
        body = "\n".join(lines)
        rows = []
        if not claimed and played >= advent.MATCHES_REQUIRED:
            rows.append([_btn("Открыть награду", MenuCb(action="advent_claim"), "packs")])
        rows.append([_btn("Меню", MenuCb(action="main"))])
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(
        target,
        (note + "\n\n" if note else "") + body,
        InlineKeyboardMarkup(inline_keyboard=rows),
        visual="screen",
    )


@router.message(Command("advent"))
async def command(message: Message, sf, user: User) -> None:
    await _screen(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "advent"))
async def open_calendar(query: CallbackQuery, sf, user: User) -> None:
    await _screen(query, sf, user)


@router.callback_query(MenuCb.filter(F.action == "advent_claim"))
async def claim_day(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            reward = await advent.claim(session, fresh, datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await _screen(query, sf, user, f"Получено: {reward}")


@router.message(Command("newyear"))
async def gift_command(message: Message, sf, user: User) -> None:
    await _gift_screen(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "newyear"))
async def gift_open(query: CallbackQuery, sf, user: User) -> None:
    await _gift_screen(query, sf, user)


async def _gift_screen(target: Message | CallbackQuery, sf, user: User, note: str = "") -> None:
    now = datetime.now(UTC)
    async with sf() as session:
        taken = await newyear.claimed(session, user.id)
    body = "<b>Новогодний подарок</b>\nМаккиннон · Полночь 2027 · эксклюзивная карта"
    if taken:
        body += "\nУже получено."
    rows = []
    if newyear.is_open(now) and not taken:
        rows.append([_btn("Забрать карту", MenuCb(action="newyear_claim"), "packs")])
    rows.append([_btn("Меню", MenuCb(action="main"))])
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(
        target,
        (note + "\n\n" if note else "") + body,
        InlineKeyboardMarkup(inline_keyboard=rows),
        visual="screen",
    )


@router.callback_query(MenuCb.filter(F.action == "newyear_claim"))
async def gift_claim(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            reward = await newyear.claim(session, fresh, datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await _gift_screen(query, sf, user, f"Получено: {reward}")
