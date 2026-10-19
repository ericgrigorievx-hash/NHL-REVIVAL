"""Community event: chat total within the event days, steps for every player, paid once."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from hockey_bot.bot import texts
from hockey_bot.bot.community_sync import pin_text, start_text, step_text
from hockey_bot.db.models import User
from hockey_bot.game import community, economy

from .test_game_services import new_player

pytestmark = pytest.mark.db


@pytest.fixture(autouse=True)
def _message_mechanics_on(monkeypatch):
    """The message-based mechanics are off in production (economy.CHAT_MESSAGE_EVENTS); the code
    stays and these tests keep checking it."""
    monkeypatch.setattr(economy, "CHAT_MESSAGE_EVENTS", True)


async def test_total_steps_and_rewards(session_factory, monkeypatch):
    sf = session_factory
    ev = {
        **economy.COMMUNITY_EVENTS[-1],
        "steps": ((3, (("coins", 1000),)), (6, (("pack", "standard"),))),
    }
    monkeypatch.setattr(economy, "COMMUNITY_EVENTS", (ev,))
    a = await new_player(sf, 7701)
    b = await new_player(sf, 7702)
    first = (community.start() + community.MSK).date()
    async with sf() as s, s.begin():
        for _ in range(4):
            await community.record(s, 1, "x", first)
        await community.record(s, 1, "x", first - timedelta(days=1))  # before the event
        await community.record(s, 1, "x", date(2030, 1, 1))  # after
        assert await community.total(s) == 4
        assert community.reached(4) == [0]
        coins = (await s.get(User, a)).coins
        pending = await community.pending_users(s, 0)
        assert {u.id for u in pending} >= {a, b}
        user = await s.get(User, a)
        assert await community.grant(s, user, 0) is True
        assert await community.grant(s, user, 0) is False
        assert (await s.get(User, a)).coins == coins + 1000
        assert a not in {u.id for u in await community.pending_users(s, 0)}


def test_current_event_by_date():
    oct7 = datetime(2026, 10, 7, 12, tzinfo=UTC)
    assert community.current(oct7)["title"] == "Bye Bye Packs"
    assert community.is_active(oct7) and community.goal(oct7) == 10_000
    assert len(community.steps(oct7)) == 5  # 4 steps on the way and the Bye Bye Pack
    assert community.steps(oct7)[-1][1] == (("pack", "bye5"),)
    late = datetime(2026, 10, 8, 0, 30, tzinfo=UTC)  # 03:30 MSK: over, rewards still paid
    assert not community.is_active(late) and community.is_visible(late)
    nov = datetime(2026, 11, 5, tzinfo=UTC)
    assert community.current(nov)["key"] == "community" and community.goal(nov) == 100_000
    assert community.key("pin", oct7) != community.key("pin", nov)


def test_texts(monkeypatch):
    # the texts follow the event shown now; pin it to Bye Bye Packs (07.10) for a stable check
    bye = next(e for e in economy.COMMUNITY_EVENTS if e["start"].startswith("2026-10-0"))
    monkeypatch.setattr(economy, "COMMUNITY_EVENTS", (bye,))
    lines = texts.community_lines(1_234, [0])
    assert "1 234 / 10 000" in lines[0]
    assert "Bye Bye Packs" in pin_text(1_234, [0], True)
    assert "2 000" in step_text(0)
    assert "Bye Bye Pack: 5 карт" in start_text()
    assert community.counts("ок", False) and not community.counts("к", False)


def test_render_picture():
    from hockey_bot.bot.community_sync import picture, targets

    assert picture(0, None)[:2] == b"\xff\xd8"
    assert picture(6_000, 2)[:2] == b"\xff\xd8"
    assert set(targets()) == {"@nhl_card", "@nexcoreteam"}


async def test_progress_pinned_in_chat_and_channel(session_factory):
    from hockey_bot.bot.community_sync import CommunitySync

    calls = []

    class Bot:
        n = 100

        async def send_message(self, chat_id, text, **kw):
            calls.append(("send", chat_id))
            Bot.n += 1
            return type("M", (), {"message_id": Bot.n})()

        async def pin_chat_message(self, chat_id, message_id, **kw):
            calls.append(("pin", chat_id))

        async def edit_message_text(self, text, chat_id, message_id, **kw):
            calls.append(("edit", chat_id))

    sync = CommunitySync(session_factory, Bot(), "https://example.org")
    await sync._pin(10, [], True)
    await sync._pin(20, [], True)
    places = {c for _, c in calls}
    assert places == {"@nhl_card", "@nexcoreteam"}
    assert [k for k, _ in calls].count("send") == 2 and [k for k, _ in calls].count("edit") == 2
