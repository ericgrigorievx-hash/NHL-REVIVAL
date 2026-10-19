"""«Охота за элитой»: the event screen and the claim of reached steps (game/hunt.py)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from html import escape

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from hockey_bot.bot import texts
from hockey_bot.bot.callbacks import CrCb, HuntCb, MenuCb
from hockey_bot.bot.keyboards import _btn
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import economy, hunt
from hockey_bot.game.errors import GameError

router = RouteTable("hunt")


def _end() -> str:
    return (hunt.END + timedelta(hours=3) - timedelta(minutes=1)).strftime("%d.%m")


def screen_text(tokens: int, steps: list[hunt.Step], top: list[hunt.Place], place: int | None):
    lines = [
        texts.icon("trophy", "🎯") + f"<b>{economy.HUNT_TITLE}</b> · до {_end()} включительно",
        "",
        f"Ваши жетоны: <b>{tokens}</b>" + (f" · {place} место" if place else ""),
        "",
        "<b>Как получить жетоны</b>",
        f"• победа в рейтинговом матче — {economy.HUNT_TOKENS_WIN}",
        f"• матч в «Вечернем кубке FACEOFF» (21:00 МСК) — {economy.HUNT_TOKENS_CUP}",
        f"• победа в кубке — {economy.HUNT_TOKENS_CUP_WIN}",
        "",
        "<b>Ступени</b>",
    ]
    for s in steps:
        mark = "получено" if s.claimed else ("можно забрать" if tokens >= s.tokens else "")
        lines.append(f"• {s.tokens} жетонов — {s.title}" + (f" · {mark}" if mark else ""))
    lines += [
        "",
        f"Топ-{economy.HUNT_TOP} по жетонам в конце получает карту Team of the Season на выбор.",
    ]
    if top:
        lines.append("")
        lines += [f"{p.place}. {escape(p.name)} — {p.tokens}" for p in top[:5]]
    return "\n".join(lines)


def screen_kb(tokens: int, steps: list[hunt.Step]) -> InlineKeyboardMarkup:
    rows = [
        [
            _btn(
                f"Забрать: {s.title}",
                HuntCb(action="claim", step=s.tokens),
                "gift",
                "success",
            )
        ]
        for s in steps
        if not s.claimed and tokens >= s.tokens
    ]
    rows += [
        [_btn("Найти соперника", MenuCb(action="play"), "play", "success")],
        [
            _btn("Турниры", CrCb(action="tlist"), "challenge"),
            _btn("Паки", MenuCb(action="cpacks"), "packs"),
        ],
        [_btn("Меню", MenuCb(action="main"))],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _screen(target, sf, user: User, note: str = "") -> None:
    async with sf() as session:
        tokens = await hunt.tokens_of(session, user.id)
        steps = await hunt.steps(session, user.id)
        top = await hunt.top(session)
        place = await hunt.place_of(session, user.id)
    text = (note + "\n\n" if note else "") + screen_text(tokens, steps, top, place)
    await show(target, text, screen_kb(tokens, steps), visual="list")


@router.callback_query(MenuCb.filter(F.action == "hunt"))
async def on_screen(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await _screen(query, sf, user)


@router.message(Command("hunt"))
async def cmd_screen(message: Message, sf, user: User) -> None:
    await _screen(message, sf, user)


@router.callback_query(HuntCb.filter(F.action == "claim"))
async def on_claim(query: CallbackQuery, callback_data: HuntCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            got = await hunt.claim(session, user.id, callback_data.step, datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Награда получена!")
    if isinstance(got, int):
        await _screen(query, sf, user, texts.icon("coin", "🪙") + f"<b>+{got} монет</b>")
        return
    from hockey_bot.bot.handlers.coinpacks import opened_kb, opened_text

    async with sf() as session:
        coins = (await session.get(User, user.id)).coins
    await show(query, opened_text(got, coins), opened_kb(got.kind), visual="pack", cards=got.cards)


def top_notice(place: int, tokens: int) -> str:
    return (
        texts.icon("trophy", "🏆")
        + f"<b>{economy.HUNT_TITLE}: {place} место!</b>\n\n"
        + f"{tokens} жетонов за неделю. Награда — карта Team of the Season на выбор: "
        + "она уже ждёт в «Магазине»."
    )
