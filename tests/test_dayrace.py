"""«Топ дня по матчам»: counting, leader changes, ties, the Moscow day, races, prizes and the
leader notices (chat cooldown, personal cooldown, quiet hours, opt-out, a blocked bot)."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest
from aiogram.exceptions import TelegramForbiddenError
from aiogram.methods import SendMessage
from sqlalchemy import func, select, update

from hockey_bot.bot import dayrace as race_bot
from hockey_bot.db.models import CoinLedger, DailyMatches, RaceEvent, User
from hockey_bot.game import dayrace, economy
from hockey_bot.game.matches import create_match

from .conftest import fast_settings
from .test_game_services import TIMING, new_player, play_match_to_end

pytestmark = pytest.mark.db

# 18.10 12:00 MSK: daytime, the quiet hours (00–09 MSK) are over
NOON = datetime(2026, 10, 18, 9, 0, tzinfo=UTC)
DAY = date(2026, 10, 18)


def ranked(created: datetime, mode: str = "ranked"):
    return SimpleNamespace(mode=mode, created_at=created)


async def play(sf, user_id: int, at: datetime, n: int = 1) -> None:
    """n counted matches of a player at a moment (each one in its own transaction)."""
    for i in range(n):
        async with sf() as s, s.begin():
            user = await s.get(User, user_id)
            moment = at + timedelta(seconds=i)
            await dayrace.on_match(s, user, ranked(moment - timedelta(minutes=2)), moment)


async def events(sf) -> list[tuple[int, int | None, int]]:
    async with sf() as s:
        rows = (await s.scalars(select(RaceEvent).order_by(RaceEvent.id))).all()
        return [(e.leader_id, e.prev_leader_id, e.matches) for e in rows]


def test_what_counts():
    long_ago = NOON - timedelta(minutes=1)
    assert dayrace.counts(ranked(long_ago), NOON)
    assert dayrace.counts(ranked(long_ago, "tournament"), NOON)
    assert not dayrace.counts(ranked(long_ago, "friendly"), NOON)
    assert not dayrace.counts(ranked(NOON - timedelta(seconds=5)), NOON)  # a few seconds
    # the Moscow day: 20:59 UTC is still the day, 21:00 UTC is the next one
    assert dayrace.day_of(datetime(2026, 10, 18, 20, 59, tzinfo=UTC)) == DAY
    assert dayrace.day_of(datetime(2026, 10, 18, 21, 0, tzinfo=UTC)) == date(2026, 10, 19)


async def test_leader_changes_ties_and_the_next_day(session_factory):
    sf = session_factory
    a, b, c = [await new_player(sf, 9300 + i) for i in range(3)]
    await play(sf, a, NOON)  # the first match of the day makes a leader
    assert await events(sf) == [(a, None, 1)]
    await play(sf, b, NOON + timedelta(minutes=1))  # 1:1, A got there first
    await play(sf, a, NOON + timedelta(minutes=2))
    await play(sf, b, NOON + timedelta(minutes=3))  # 2:2, still A
    assert await events(sf) == [(a, None, 1)]
    await play(sf, b, NOON + timedelta(minutes=4))  # 3:2 → B leads
    assert await events(sf) == [(a, None, 1), (b, a, 3)]
    await play(sf, c, NOON + timedelta(minutes=5), 3)  # 3:3:2 → B keeps it
    async with sf() as s:
        top = await dayrace.standings(s, DAY)
        assert [(r.user_id, r.matches) for r in top] == [(b, 3), (c, 3), (a, 2)]
        assert (await dayrace.place_of(s, DAY, a)).place == 3
    # after 00:00 MSK a new race: C's first match makes him the leader of the new day
    tomorrow = NOON + timedelta(days=1)
    await play(sf, c, tomorrow)
    assert (await events(sf))[-1] == (c, None, 1)
    async with sf() as s:
        assert (await dayrace.place_of(s, DAY + timedelta(days=1), c)).matches == 1
        assert (await dayrace.place_of(s, DAY, c)).matches == 3


async def test_simultaneous_matches_make_one_leader(session_factory):
    sf = session_factory
    ids = [await new_player(sf, 9400 + i) for i in range(6)]
    await asyncio.gather(*(play(sf, uid, NOON) for uid in ids))
    found = await events(sf)
    assert len(found) == 1 and found[0][1] is None  # one first leader, not six
    async with sf() as s:
        assert await s.scalar(select(func.sum(DailyMatches.matches))) == 6


async def test_only_rewarded_non_friendly_matches_count(session_factory, monkeypatch):
    monkeypatch.setattr(economy, "RACE_MIN_MATCH_SECONDS", 0)
    sf = session_factory
    a, b = await new_player(sf, 9501), await new_player(sf, 9502)
    now = datetime.now(UTC)
    for mode in ("ranked", "friendly"):
        async with sf() as s, s.begin():
            match = await create_match(s, a, b, mode, TIMING, now)
        await play_match_to_end(sf, match.id, now)
    async with sf() as s:
        day = dayrace.day_of(now)
        assert (await dayrace.place_of(s, day, a)).matches == 1  # the friendly one did not count
        assert (await dayrace.place_of(s, day, b)).matches == 1


async def test_prizes_by_matches_once(session_factory):
    sf = session_factory
    ids = [await new_player(sf, 9600 + i) for i in range(5)]
    for i, uid in enumerate(ids):
        await play(sf, uid, NOON + timedelta(minutes=i), [6, 5, 4, 2, 9][i])
    admin_tg = 9604  # the last one plays most but is an admin
    async with sf() as s, s.begin():
        top = await dayrace.finish(s, DAY, {admin_tg})
        assert [(p.user_id, p.matches) for p in top] == [(ids[0], 6), (ids[1], 5), (ids[2], 4)]
    async with sf() as s, s.begin():
        assert await dayrace.finish(s, DAY, {admin_tg}) is None  # never twice
        paid = await s.scalar(
            select(func.sum(CoinLedger.delta)).where(
                CoinLedger.user_id == ids[0], CoinLedger.source_key.like("chattop:%")
            )
        )
        assert paid == dict(economy.CHAT_TOP_REWARDS[1])["coins"]
    text = race_bot.awards_text(DAY, top)
    assert "6 матчей" in text and "Железный человек" in text and "сообщ" not in text


# --- notices -----------------------------------------------------------------------------------


class FakeBot:
    def __init__(self, blocked: set[int] = frozenset()) -> None:
        self.sent: list[tuple[object, str]] = []
        self.blocked = set(blocked)

    async def send_message(self, chat_id, text, reply_markup=None, **_):
        if chat_id in self.blocked:
            raise TelegramForbiddenError(
                method=SendMessage(chat_id=chat_id, text=text), message="Forbidden: bot was blocked"
            )
        self.sent.append((chat_id, text))

    def to(self, chat_id) -> list[str]:
        return [t for c, t in self.sent if c == chat_id]


def sync(sf, bot, at: datetime, **overrides) -> race_bot.RaceSync:
    settings = fast_settings(race_dm_pause_seconds=0, **overrides)
    race = race_bot.RaceSync(sf, bot, settings, "nhlplay_bot")
    race.clock = lambda: at
    return race


async def tg_of(sf, uid: int) -> int:
    async with sf() as s:
        return (await s.get(User, uid)).tg_id


async def test_leader_notices_chat_and_personal(session_factory):
    sf = session_factory
    a, b, c, d = [await new_player(sf, 9700 + i) for i in range(4)]
    ta, tb, tc, td = [await tg_of(sf, u) for u in (a, b, c, d)]
    bot = FakeBot(blocked={tc})  # C blocked the bot: no crash, the others still get theirs
    await play(sf, a, NOON, 3)
    await play(sf, c, NOON + timedelta(minutes=1), 3)
    await play(sf, d, NOON + timedelta(minutes=1))  # 1 match: below the prize line, no notices
    race = sync(sf, bot, NOON + timedelta(minutes=2))
    await race.step()
    chat = bot.to("@nhl_card")
    assert len(chat) == 1 and "Новый лидер дня" in chat[0] and "опустился" not in chat[0]
    assert "Ты на 1 месте!" in bot.to(ta)[0]
    assert not bot.to(td)

    # B overtakes A three minutes later: the chat waits for its 30 minutes, personal notices
    # go at once to those who had none in 60 minutes
    await play(sf, b, NOON + timedelta(minutes=3), 4)
    race.clock = lambda: NOON + timedelta(minutes=5)
    await race.step()
    assert len(bot.to("@nhl_card")) == 1
    assert "Ты на 1 месте!" in bot.to(tb)[0]
    assert len(bot.to(ta)) == 1  # A was told 3 minutes ago: nothing more for 60 minutes
    assert not bot.to(td)

    # after the chat cooldown the current leader is posted, with A's new place
    race.clock = lambda: NOON + timedelta(minutes=33)
    await race.step()
    post = bot.to("@nhl_card")[-1]
    assert "4 матча" in post and "опустился на 2 место" in post

    # A takes the lead back after his personal cooldown: told how many he was behind
    await play(sf, a, NOON + timedelta(minutes=70), 2)  # A 5 > B 4 → A leads
    race.clock = lambda: NOON + timedelta(minutes=75)
    await race.step()
    assert "Тебя обогнал" in bot.to(tb)[-1] and "Сыграй ещё 2 матча" in bot.to(tb)[-1]


async def test_personal_notices_have_a_daily_cap(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 9750), await new_player(sf, 9751)
    ta = await tg_of(sf, a)
    bot = FakeBot()
    at = NOON
    turns = [(a, 3), (b, 4)] + [(a, 2), (b, 2)] * 3  # the lead changes 8 times, no cooldown
    for who, n in turns:
        await play(sf, who, at, n)
        at += timedelta(minutes=2)
        await sync(sf, bot, at, race_dm_cooldown_minutes=0, race_chat_posts=False).step()
    assert len(bot.to(ta)) == 3


async def test_an_admin_is_never_announced_as_the_leader(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 9760), await new_player(sf, 9761)
    ta, tb = await tg_of(sf, a), await tg_of(sf, b)
    await play(sf, b, NOON, 3)
    await play(sf, a, NOON + timedelta(minutes=1), 5)  # the admin plays more
    bot = FakeBot()
    await sync(sf, bot, NOON + timedelta(minutes=2), admin_ids=frozenset({ta})).step()
    post = bot.to("@nhl_card")
    assert len(post) == 1 and "3 матча" in post[0]
    assert not bot.to(ta) and not bot.to(tb)  # the event names the admin: dropped


async def test_quiet_hours_and_opt_out(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 9801), await new_player(sf, 9802)
    ta, tb = await tg_of(sf, a), await tg_of(sf, b)
    night = datetime(2026, 10, 18, 2, 0, tzinfo=UTC)  # 05:00 MSK
    await play(sf, a, night, 3)
    bot = FakeBot()
    await sync(sf, bot, night + timedelta(minutes=1)).step()
    assert bot.sent == []  # neither the chat nor personal notices at night
    async with sf() as s, s.begin():
        assert (
            await s.scalar(
                select(func.count()).select_from(RaceEvent).where(RaceEvent.dm_done_at.is_(None))
            )
        ) == 0  # skipped, not postponed to the morning
        await s.execute(update(User).where(User.id == b).values(race_notify=False))
    await play(sf, b, NOON, 4)
    await sync(sf, bot, NOON + timedelta(minutes=1)).step()
    assert not bot.to(tb)  # notices off
    assert "Тебя обогнал" in bot.to(ta)[-1]  # A led the day: he is the one overtaken
    # both switches off: no chat post, no personal notices
    quiet_bot = FakeBot()
    await play(sf, a, NOON + timedelta(minutes=2), 2)
    await sync(
        sf, quiet_bot, NOON + timedelta(hours=2), race_chat_posts=False, race_dms=False
    ).step()
    assert quiet_bot.sent == []


def test_texts():
    assert race_bot.n_matches(1) == "1 матч" and race_bot.n_matches(3) == "3 матча"
    assert race_bot.n_matches(11) == "11 матчей" and race_bot.n_matches(22) == "22 матча"
    post = race_bot.leader_post("Анна", 7, "Борис", 2)
    assert "Новый лидер дня: Анна — 7 матчей." in post and "Борис опустился на 2 место" in post
    assert "Сыграй ещё 3 матча" in race_bot.dm_overtaken("Анна", 7, 5)
    assert "Ты на 4 месте" in race_bot.dm_new_leader("Анна", 7, 4)


async def test_bot_screens_and_switch(session_factory):
    from .test_e2e_bot import make_world, onboard

    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        anna = await onboard(tg, dp, bot, 9901, "Анна", "Играть за НХЛ")
        await anna.send("/daytop")
        board = tg.last(9901)
        assert board.photo and "Топ дня по матчам" in board.text
        assert "0 матчей сегодня" in board.text
        await anna.send("/profile")
        profile = tg.last(9901)
        await anna.press_button("Уведомления о топе: вкл", profile)
        assert tg.last(9901).find_button("Уведомления о топе: выкл")
        async with session_factory() as s:
            user = await s.scalar(select(User).where(User.tg_id == 9901))
            assert user.race_notify is False
    finally:
        await runner.stop()
