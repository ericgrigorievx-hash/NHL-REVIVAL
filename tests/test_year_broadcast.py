"""The year-review notice is queued once, with a direct Mini App button."""

import pytest
from sqlalchemy import func, select

from hockey_bot.bot.year_broadcast import CAMPAIGN_KEY, TEXT, button, enqueue_once, send_pending
from hockey_bot.db.models import AppSetting, CampaignDelivery, User


def test_year_review_button():
    markup = button("https://example.com/")
    assert markup.inline_keyboard[0][0].web_app.url == "https://example.com/year/2026"
    assert "2026" in TEXT


@pytest.mark.db
@pytest.mark.asyncio
async def test_year_review_queues_once_for_eligible_players(session_factory):
    async with session_factory() as session, session.begin():
        prior = await session.get(AppSetting, CAMPAIGN_KEY)
        if prior is not None:
            await session.delete(prior)
        session.add_all(
            [
                User(tg_id=101, display_name="Active", side="NHL"),
                User(tg_id=102, display_name="Banned", side="NHL", is_banned=True),
                User(tg_id=103, display_name="Simulation", side="KHL", is_bot=True),
            ]
        )
    assert await enqueue_once(session_factory, "https://example.com") == 1
    assert await enqueue_once(session_factory, "https://example.com") == 0
    async with session_factory() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CampaignDelivery)
                .where(CampaignDelivery.campaign_key == CAMPAIGN_KEY)
            )
            == 1
        )
        delivery = await session.scalar(
            select(CampaignDelivery).where(CampaignDelivery.campaign_key == CAMPAIGN_KEY)
        )
        assert delivery.status == "pending"

    class FakeBot:
        calls = []

        async def send_message(self, chat_id, text, **kwargs):
            self.calls.append((chat_id, text, kwargs))

    bot = FakeBot()
    await send_pending(bot, session_factory, "https://example.com")
    await send_pending(bot, session_factory, "https://example.com")
    assert len(bot.calls) == 1
    assert bot.calls[0][0] == 101
    assert bot.calls[0][2]["reply_markup"].inline_keyboard[0][0].web_app.url.endswith("/year/2026")
    async with session_factory() as session:
        delivery = await session.scalar(
            select(CampaignDelivery).where(CampaignDelivery.campaign_key == CAMPAIGN_KEY)
        )
        assert delivery.status == "sent"
