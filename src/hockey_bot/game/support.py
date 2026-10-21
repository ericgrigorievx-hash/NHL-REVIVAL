"""Support tickets: a player writes once after /support, admins answer by ticket number."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import SupportTicket, User
from hockey_bot.game.errors import GameError, NotFound

PROMPT_MINUTES = 15
MAX_TEXT = 3000
OPEN_LIMIT = 5  # unanswered tickets per player, against spam


async def start(session: AsyncSession, user_id: int, now: datetime) -> None:
    user = await session.get(User, user_id)
    if user is not None:
        user.support_prompt_at = now


async def cancel(session: AsyncSession, user_id: int) -> bool:
    user = await session.get(User, user_id)
    if user is None or user.support_prompt_at is None:
        return False
    user.support_prompt_at = None
    return True


def leaves_prompt(text: str | None, callback_data: str | None) -> bool:
    """Any other command or button ends the support prompt, so a later casual message
    does not become a ticket. /support, /cancel and the support buttons keep it."""
    if callback_data is not None:
        return callback_data not in ("m:support", "m:support_cancel")
    if not text or not text.startswith("/"):
        return False
    command = text.split()[0].split("@")[0]
    if command == "/start":
        return text.split()[1:2] not in (["support"], ["paysupport"])
    return command not in ("/support", "/paysupport", "/cancel")


async def waiting(session: AsyncSession, user_id: int, now: datetime) -> bool:
    at = await session.scalar(select(User.support_prompt_at).where(User.id == user_id))
    return at is not None and now - at < timedelta(minutes=PROMPT_MINUTES)


async def submit(session: AsyncSession, user_id: int, text: str) -> SupportTicket:
    text = text.strip()
    if not text:
        raise GameError("Опишите вопрос текстом.")
    user = await session.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise NotFound("Игрок не найден.")
    open_count = len(
        (
            await session.scalars(
                select(SupportTicket.id).where(
                    SupportTicket.user_id == user_id, SupportTicket.status == "open"
                )
            )
        ).all()
    )
    if open_count >= OPEN_LIMIT:
        raise GameError("У вас уже несколько открытых обращений — дождитесь ответа, пожалуйста.")
    user.support_prompt_at = None
    ticket = SupportTicket(user_id=user_id, text=text[:MAX_TEXT])
    session.add(ticket)
    await session.flush()
    return ticket


async def answer(
    session: AsyncSession, ticket_id: int, text: str, now: datetime
) -> tuple[SupportTicket, User]:
    text = text.strip()
    if not text:
        raise GameError("Напишите текст ответа: /reply <номер> <текст>")
    ticket = await session.scalar(
        select(SupportTicket).where(SupportTicket.id == ticket_id).with_for_update()
    )
    if ticket is None:
        raise NotFound(f"Обращение №{ticket_id} не найдено.")
    user = await session.get(User, ticket.user_id)
    ticket.status, ticket.answer, ticket.answered_at = "answered", text[:MAX_TEXT], now
    await session.flush()
    return ticket, user


async def open_tickets(session: AsyncSession, limit: int = 15) -> list[tuple[SupportTicket, User]]:
    rows = (
        await session.execute(
            select(SupportTicket, User)
            .join(User, User.id == SupportTicket.user_id)
            .where(SupportTicket.status == "open")
            .order_by(SupportTicket.id)
            .limit(limit)
        )
    ).all()
    return [(t, u) for t, u in rows]
