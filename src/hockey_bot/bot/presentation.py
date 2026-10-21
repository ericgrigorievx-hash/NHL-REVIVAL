"""Telegram screens: native buttons, disposable in-memory image uploads."""

from __future__ import annotations

import hashlib
import logging
import time
from collections import OrderedDict

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BufferedInputFile, CallbackQuery, InputMediaPhoto, Message

from hockey_bot.bot.rendering import render, rich_caption, theme

log = logging.getLogger(__name__)


_FILE_IDS: OrderedDict[str, str] = OrderedDict()
_FILE_IDS_MAX = 4000


def screen_key(text: str, visual: str, cards) -> str:
    """Same caption + screen + cards -> same picture, so Telegram's file_id can be reused."""
    parts = [visual, text, theme() or ""]
    for item in cards or ():
        card = item[1] if isinstance(item, tuple) else item
        slot = item[0] if isinstance(item, tuple) else ""
        fields = (getattr(card, f, "-") for f in ("template_id", "level", "xp"))
        parts.append(slot + ":" + ":".join(map(str, fields)))
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def _remember(key: str | None, sent) -> None:
    photo = getattr(sent, "photo", None)
    if key and photo:
        _FILE_IDS[key] = photo[-1].file_id
        _FILE_IDS.move_to_end(key)
        while len(_FILE_IDS) > _FILE_IDS_MAX:
            _FILE_IDS.popitem(last=False)


async def show(target, text, markup=None, *, visual="screen", cards=None):
    message = target.message if isinstance(target, CallbackQuery) else target
    if not isinstance(message, Message):
        return
    started = time.perf_counter()
    edit = isinstance(target, CallbackQuery)
    # Historical match boards stay intact, including boards sent before this update.
    previous = message.text or message.caption or ""
    if previous.startswith(("Матч #", "🏒 Матч #")):
        edit = False
    if visual and rich_caption(text)[1] is None:
        visual = None  # a photo caption would cut the screen; a text message keeps all of it
    key = screen_key(text, visual, cards) if visual else None
    media = _FILE_IDS.get(key) if key else None
    if media is None and visual:
        data = await render(text, visual, cards)
        media = BufferedInputFile(data, filename="nhl-revival.jpg") if data else None
    rendered = time.perf_counter()
    cap, mode = rich_caption(text)
    try:
        if media:
            if edit:
                try:
                    sent = await message.edit_media(
                        InputMediaPhoto(media=media, caption=cap, parse_mode=mode),
                        reply_markup=markup,
                    )
                    _remember(key, sent)
                    return sent if isinstance(sent, Message) else message
                except TelegramBadRequest as exc:
                    if "not modified" in str(exc):
                        return message
            try:
                sent = await message.answer_photo(
                    media, caption=cap, parse_mode=mode, reply_markup=markup
                )
                _remember(key, sent)
                return sent
            except TelegramBadRequest:
                _FILE_IDS.pop(key or "", None)
                log.warning("photo rejected; using text screen")
        if edit:
            try:
                if message.photo:
                    # Telegram cannot turn a photo back into a text message. Remove old
                    # controls, send the next text screen, then delete the obsolete photo.
                    await message.edit_reply_markup(reply_markup=None)
                else:
                    await message.edit_text(text, reply_markup=markup)
                    return message
            except TelegramBadRequest as exc:
                if "not modified" in str(exc):
                    return message
        sent = await message.answer(text, reply_markup=markup)
        if edit and message.photo:
            try:
                await message.delete()
            except TelegramBadRequest:
                pass  # an old/removed message does not prevent navigation
        return sent
    finally:
        # Only Telegram file ids are cached (strings); image bytes are released right away.
        if isinstance(media, BufferedInputFile):
            media.data = b""
        done = time.perf_counter()
        log.info(
            "screen shown",
            extra={
                "screen": visual,
                "cached": isinstance(media, str),
                "render_ms": round((rendered - started) * 1000),
                "send_ms": round((done - rendered) * 1000),
            },
        )


async def edit_screen(bot, chat_id: int, message_id: int, text, markup=None, *, visual, cards=None):
    """Redraw a screen the player has open in another chat message (e.g. a trade room the
    partner just changed). Returns False when that message cannot be edited any more."""
    key = screen_key(text, visual, cards)
    media = _FILE_IDS.get(key)
    if media is None:
        data = await render(text, visual, cards)
        if not data:
            return False
        media = BufferedInputFile(data, filename="nhl-revival.jpg")
    cap, mode = rich_caption(text)
    try:
        sent = await bot.edit_message_media(
            InputMediaPhoto(media=media, caption=cap, parse_mode=mode),
            chat_id=chat_id,
            message_id=message_id,
            reply_markup=markup,
        )
        _remember(key, sent)
        return True
    except TelegramBadRequest as exc:
        return "not modified" in str(exc)
    finally:
        if isinstance(media, BufferedInputFile):
            media.data = b""


async def send_screen(bot, chat_id: int, text, markup=None, *, visual, cards=None):
    """Send a new rendered screen to a chat (notices, admin cards). Falls back to plain text when
    the render or the photo fails. Returns the sent message, or None if the chat is closed."""
    from aiogram.exceptions import TelegramForbiddenError

    data = await render(text, visual, cards) if visual else None
    cap, mode = rich_caption(text)
    try:
        if data:
            try:
                return await bot.send_photo(
                    chat_id,
                    BufferedInputFile(data, filename="nhl-revival.jpg"),
                    caption=cap,
                    parse_mode=mode,
                    reply_markup=markup,
                )
            except TelegramBadRequest:
                log.warning("photo rejected; using text screen")
        return await bot.send_message(chat_id, text, reply_markup=markup)
    except TelegramForbiddenError:
        return None  # the player blocked the bot
    finally:
        data = b""
