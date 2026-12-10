"""One-time announcement of the 2026 personal year review."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from hockey_bot.db.models import AppSetting, CampaignDelivery, User

log = logging.getLogger(__name__)

CAMPAIGN_KEY = "broadcast:year-review:2026"
TEXT = (
    "🏒 <b>Твой год на льду — уже открыт!</b>\n\n"
    "Посмотри свои итоги 2026 года: матчи, победы, голы, лучшие серии и соперников. "
    "История личная и будет обновляться до конца года.\n\n"
    "Нажми кнопку и листай свой сезон 👇"
)


def button(public_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🏒 Посмотреть мой год",
                    web_app=WebAppInfo(url=public_url.rstrip("/") + "/year/2026"),
                )
            ]
        ]
    )


async def enqueue_once(session_factory, public_url: str) -> int:
    """Queue every eligible player atomically; later starts cannot enqueue a second copy."""
    if not public_url.startswith("https://"):
        raise ValueError("The year review broadcast needs a public HTTPS URL")
    async with session_factory() as session, session.begin():
        claim = (
            insert(AppSetting)
            .values(key=CAMPAIGN_KEY, value={"queued_at": datetime.now(UTC).isoformat()})
            .on_conflict_do_nothing(index_elements=[AppSetting.key])
            .returning(AppSetting.key)
        )
        if (await session.execute(claim)).scalar_one_or_none() is None:
            return 0
        user_ids = (
            await session.scalars(
                select(User.id).where(User.is_banned.is_(False), User.is_bot.is_(False))
            )
        ).all()
        session.add_all(
            CampaignDelivery(campaign_key=CAMPAIGN_KEY, user_id=user_id) for user_id in user_ids
        )
        count = len(user_ids)
    log.info("year review broadcast queued", extra={"count": count})
    return count


async def send_pending(bot, session_factory, public_url: str) -> None:
    """Resume pending deliveries after a restart; the old bot version cannot consume these rows."""
    sent = failed = 0
    while True:
        async with session_factory() as session, session.begin():
            row = (
                await session.execute(
                    select(CampaignDelivery, User.tg_id)
                    .join(User, User.id == CampaignDelivery.user_id)
                    .where(
                        CampaignDelivery.campaign_key == CAMPAIGN_KEY,
                        CampaignDelivery.status == "pending",
                    )
                    .order_by(CampaignDelivery.user_id)
                    .limit(1)
                    .with_for_update(of=CampaignDelivery, skip_locked=True)
                )
            ).first()
            if row is None:
                break
            delivery, tg_id = row
            for attempt in range(3):
                try:
                    await bot.send_message(
                        tg_id, TEXT, reply_markup=button(public_url), parse_mode="HTML"
                    )
                    delivery.status = "sent"
                    sent += 1
                    break
                except TelegramRetryAfter as exc:
                    await asyncio.sleep(exc.retry_after + 0.5)
                    if attempt == 2:
                        log.warning("year review delivery rate limited after retries")
                except TelegramNetworkError:
                    await asyncio.sleep(3)
                    if attempt == 2:
                        log.warning("year review delivery network retry pending")
                except (TelegramForbiddenError, TelegramBadRequest) as exc:
                    delivery.status = "failed"
                    delivery.error = type(exc).__name__
                    failed += 1
                    break
                except Exception as exc:
                    delivery.status = "failed"
                    delivery.error = type(exc).__name__
                    log.warning("year review delivery failed", exc_info=True)
                    failed += 1
                    break
            delivery.attempted_at = datetime.now(UTC)
        await asyncio.sleep(0.06)
    log.info("year review broadcast finished", extra={"sent": sent, "failed": failed})
