"""«Оформление»: interface themes the player owns, a preview of each, switching."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.rendering import CURRENT_THEME, PREVIEW_THEME
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import themes
from hockey_bot.game.errors import GameError

router = RouteTable("themes")


async def _screen(target, sf, user: User, note: str = "") -> None:
    async with sf() as session:
        fresh = await session.get(User, user.id)
        have = await themes.owned(session, user.id)
    CURRENT_THEME.set(fresh.theme)
    text = texts.themes_text(have, fresh.theme)
    if note:
        text = note + "\n\n" + text
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(target, text, keyboards.themes(have, fresh.theme), visual="themes")


@router.message(Command("themes", "theme"))
async def cmd_themes(message: Message, sf, user: User) -> None:
    await _screen(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "themes"))
async def on_themes(query: CallbackQuery, sf, user: User) -> None:
    await _screen(query, sf, user)


@router.callback_query(MenuCb.filter(F.action.startswith("theme_on_")))
async def on_switch(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    code = callback_data.action[9:] or None
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            await themes.choose(session, fresh, None if code == "none" else code)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    name = themes.THEMES[code][0] if code in themes.THEMES else "обычное"
    note = f"Выбрано: {name}."
    if themes.seasonal_theme(datetime.now(UTC)):
        note += " Новогоднее оформление остаётся до 8 января; затем включится ваш выбор."
    await _screen(query, sf, user, note)


@router.callback_query(MenuCb.filter(F.action.startswith("theme_see_")))
async def on_preview(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    """The player's own profile drawn in that theme: a preview before buying or switching."""
    from hockey_bot.bot.handlers.common import _profile_text

    code = callback_data.action[10:]
    if code not in themes.THEMES:
        await query.answer()
        return
    await query.answer()
    token = PREVIEW_THEME.set(code)
    name, about, source = themes.THEMES[code]
    try:
        profile = await _profile_text(sf, user)
        await show(
            query,
            profile + f"\n\nПревью оформления «{name}». {about}. Где получить: {source}.",
            keyboards.theme_preview(code),
            visual="profile",
        )
    finally:
        PREVIEW_THEME.reset(token)
