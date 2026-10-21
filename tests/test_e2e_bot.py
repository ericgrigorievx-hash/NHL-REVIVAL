"""Full scenario through real aiogram handlers, real PostgreSQL and the real match runner:
new user -> side -> starter line -> random opponent -> live match -> rewards.
Also: friend challenge, stale buttons, free pack after 3 matches, admin commands.
"""

from __future__ import annotations

import asyncio
import random
import time

import pytest
from sqlalchemy import select

from hockey_bot.bot.app import build_dispatcher, create_bot
from hockey_bot.db.models import Match, MatchDecision, Pack, User

from .conftest import fast_settings
from .fake_telegram import FakePlayer, FakeSession, FakeTelegram

pytestmark = pytest.mark.db

ADMIN_TG = 999


async def make_world(session_factory, **overrides):
    settings = fast_settings(**overrides)
    tg = FakeTelegram()
    bot = create_bot("42:TEST", session=FakeSession(tg))
    dp, runner, notifier = build_dispatcher(bot, settings, session_factory, "hockey_test_bot")
    runner.start()
    return tg, bot, dp, runner, settings


async def play_until_finished(
    tg: FakeTelegram,
    players: list[FakePlayer],
    timeout: float,
    skip_prob: float = 0.0,
    seed: int = 0,
) -> dict[int, str]:
    """Each simulated human presses a random tactic whenever the board offers buttons."""
    rng = random.Random(seed)
    pressed: set[tuple[int, str]] = set()
    started = time.monotonic()
    while time.monotonic() - started < timeout:
        finished = {}
        for p in players:
            board = tg.board(p.user_id)
            if board is None:
                continue
            if (
                "Победа" in board.text
                or "Поражение" in board.text
                or "Награды не начисляются" in board.text
            ):
                finished[p.user_id] = board.text
                continue
            data = board.find_button("t:")
            if data:
                stage_key = data.rsplit(":", 1)[0]
                if (p.user_id, stage_key) not in pressed:
                    pressed.add((p.user_id, stage_key))
                    if rng.random() >= skip_prob:
                        code = rng.choice("pbd")
                        await p.press(board, f"{stage_key}:{code}")
        if len(finished) == len(players):
            return finished
        await asyncio.sleep(0.03)
    raise AssertionError("match did not finish in time")


async def onboard(tg, dp, bot, tg_id: int, name: str, side_button: str) -> FakePlayer:
    p = FakePlayer(tg, dp, bot, tg_id, name)
    await p.send("/start")
    welcome = tg.last(tg_id)
    assert welcome.photo
    assert "Сначала выберите сторону" in welcome.text
    await p.press_button(side_button, welcome)
    assert "Стартовое звено" in tg.last(tg_id).text
    assert tg.last(tg_id).photo
    for command in (
        "/menu",
        "/cards",
        "/packs",
        "/profile",
        "/top",
        "/history",
        "/event",
        "/themes",
    ):
        await p.send(command)
        assert tg.last(tg_id).photo, command
    # the rules do not fit a photo caption: a text message with all of them
    await p.send("/help")
    assert not tg.last(tg_id).photo
    assert "Звено — 6 карточек" in tg.last(tg_id).text
    return p


async def test_full_scenario_new_user_to_rewards(session_factory):
    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        anna = await onboard(tg, dp, bot, 111, "Анна", "Играть за НХЛ")
        boris = await onboard(tg, dp, bot, 222, "Борис", "Играть за КХЛ")

        # lineup screen and a swap of wings through buttons
        await anna.send("/lineup")
        screen = tg.last(111)
        assert "Ваше звено" in screen.text and "Сила звена" in screen.text
        await anna.press_button("slot:LW", screen)
        candidates = tg.last(111)
        pick = [d for _, d in candidates.buttons() if d.startswith("pick:LW")][-1]
        answer = await anna.press(candidates, pick)
        assert answer in ("Состав обновлён", "Эта карточка уже стоит на этой позиции.")

        # matchmaking: Anna waits, Boris joins -> both get a board with tactic buttons
        await anna.send("/play")
        assert "Ищем соперника" in tg.last(111).text
        await boris.send("/play")
        # simultaneous joins are paired by the runner sweep a moment later
        for _ in range(100):
            if tg.board(111) and tg.board(222):
                break
            await asyncio.sleep(0.05)
        assert tg.board(111) and tg.board(222)
        assert tg.board(111).photo and tg.board(222).photo
        assert tg.board(111).find_button("t:") and tg.board(222).find_button("t:")
        first_board = tg.board(111)
        first_stage_button = first_board.find_button("t:")

        t0 = time.monotonic()
        finals = await play_until_finished(tg, [anna, boris], timeout=60, skip_prob=0.2, seed=3)
        elapsed = time.monotonic() - t0
        assert elapsed >= settings.playback_tick_seconds * 4  # live events take their time

        # stale button from segment 1 is rejected
        answer = await anna.press(first_board, first_stage_button)
        assert answer and (
            "неактуален" in answer or "завершён" in answer or "уже выбрана" in answer
        )

        async with session_factory() as s:
            match = (await s.scalars(select(Match))).one()
            assert match.status == "finished"
            ua = await s.scalar(select(User).where(User.tg_id == 111))
            ub = await s.scalar(select(User).where(User.tg_id == 222))
            assert ua.matches_played == ub.matches_played == 1
            assert ua.rating != 1000 and ua.rating + ub.rating == 2000
            decisions = (
                await s.scalars(select(MatchDecision).where(MatchDecision.match_id == match.id))
            ).all()
            assert {d.source for d in decisions} <= {"player", "timeout"}
        for text in finals.values():
            assert "Награда:" in text and "монет" in text
        # every event is its own live message, and the final board comes after them
        chat = tg.chat(111)
        live = [
            m
            for m in chat
            if not m.text.startswith("Матч #")
            and ("Гол" in m.text or "Удаление" in m.text or "Буллит" in m.text or "Сейв" in m.text)
        ]
        assert live
        boards = [i for i, m in enumerate(chat) if m.text.startswith("Матч #")]
        assert boards[-1] > chat.index(live[-1])

        # profile, leaderboard, history, event
        for cmd, marker in [
            ("/profile", "Очки карт"),
            ("/top", "Таблица лидеров"),
            ("/history", "Последние матчи"),
            ("/event", "First Line: NHL vs KHL"),
        ]:
            await anna.send(cmd)
            assert marker in tg.last(111).text, cmd
    finally:
        await runner.stop()


async def test_challenge_free_pack_and_admin(session_factory, monkeypatch):
    from hockey_bot.game import loot

    # keep trophies to coins in this scenario: the only card choice is the free one
    monkeypatch.setattr(loot, "trophy", lambda n: ("rare", "Редкий", "coins", 70))
    tg, bot, dp, runner, settings = await make_world(
        session_factory, admin_ids=frozenset({ADMIN_TG})
    )
    try:
        anna = await onboard(tg, dp, bot, 311, "Анна", "Играть за НХЛ")
        boris = await onboard(tg, dp, bot, 322, "Борис", "Играть за КХЛ")

        for i in range(3):
            await anna.send("/challenge")
            text = tg.last(311).text
            assert tg.last(311).photo
            assert "Вызов другу" in text
            token = text.split("start=ch_")[1].split()[0]
            await boris.send(f"/start ch_{token}")
            invite = tg.last(322)
            assert "вызывает вас" in invite.text
            await boris.press_button("ch:", invite)
            await play_until_finished(tg, [anna, boris], timeout=60, seed=i)
            # a used link cannot start a second match
            await boris.send(f"/start ch_{token}")
            assert "недействителен" in tg.last(322).text

        final = tg.board(311).text
        assert "товарищеский" in final
        async with session_factory() as s:
            ua = await s.scalar(select(User).where(User.tg_id == 311))
            packs = (await s.scalars(select(Pack).where(Pack.user_id == ua.id))).all()
            free = next(p for p in packs if p.source_key == "free_pack_first3")
            assert {p.source_key for p in packs} <= {
                "free_pack_first3",
                "event:first_line_launch:final",
            }
            assert ua.rating == 1000  # friendly matches do not change rating

        await anna.send("/packs")
        screen = tg.last(311)
        assert "Карт к выбору" in screen.text
        await anna.press(screen, screen.find_button(f"cp:list:{free.id}:"))
        for _ in range(3):  # three cards to choose: look at the first one, take it
            listing = tg.last(311)
            assert "Осталось взять" in listing.text and listing.photo
            await anna.press(listing, listing.find_button("cp:view"))
            card = tg.last(311)
            assert "Взять эту карту?" in card.text
            take = card.find_button("cp:take")
            await anna.press(card, take)
        assert "В коллекции" in tg.last(311).text
        answer = await anna.press(card, take)  # double press on the old button
        assert answer == "Все карты из этого выбора уже взяты."

        # admin commands
        admin = FakePlayer(tg, dp, bot, ADMIN_TG, "Admin")
        await admin.send("/user 311")
        assert "#" in tg.last(ADMIN_TG).text and "монеты" in tg.last(ADMIN_TG).text
        await admin.send("/give_coins 311 500")
        assert "Баланс игрока #" in tg.last(ADMIN_TG).text
        async with session_factory() as s, s.begin():
            from datetime import UTC, datetime, timedelta

            ua = await s.scalar(select(User).where(User.tg_id == 311))
            ua.match_block_until = datetime.now(UTC) + timedelta(days=7)
            ua.check_fails = 20
        await admin.send("/unblock 311")
        assert "разблокирован" in tg.last(ADMIN_TG).text
        async with session_factory() as s:
            ua = await s.scalar(select(User).where(User.tg_id == 311))
            assert ua.match_block_until is None and ua.check_fails == 0
        await admin.send("/mm_stop")
        await anna.send("/play")
        assert "остановлен" in tg.last(311).text
        await admin.send("/mm_start")
        await admin.send(f"/replay {1}")
        assert tg.documents and "совпадает" in tg.documents[-1].caption
        # non-admin cannot use admin commands
        await anna.send("/give_coins 311 100000")
        assert "Не понял команду" in tg.last(311).text
    finally:
        await runner.stop()


async def test_restart_mid_match_continues(session_factory):
    """Stop the runner (bot crash) in the middle of a match and start a new one."""
    tg, bot, dp, runner, settings = await make_world(session_factory)
    anna = await onboard(tg, dp, bot, 411, "Анна", "Играть за НХЛ")
    boris = await onboard(tg, dp, bot, 422, "Борис", "Играть за КХЛ")
    await anna.send("/play")
    await boris.send("/play")
    await asyncio.sleep(settings.segment_seconds * 1.5)
    await runner.stop()  # crash
    await asyncio.sleep(settings.segment_seconds)
    tg2, bot2, dp2, runner2, _ = await make_world(session_factory)
    tg2.messages = tg.messages  # same Telegram chats survive the restart
    try:
        players = [
            FakePlayer(tg2, dp2, bot2, 411, "Анна"),
            FakePlayer(tg2, dp2, bot2, 422, "Борис"),
        ]
        await play_until_finished(tg2, players, timeout=60)
        async with session_factory() as s:
            match = (await s.scalars(select(Match))).one()
            assert match.status == "finished"
    finally:
        await runner2.stop()


async def test_trade_through_bot(session_factory):
    from sqlalchemy import update

    from hockey_bot.bot.callbacks import CardCb
    from hockey_bot.db.models import CardTemplate, UserCard
    from hockey_bot.game import cards

    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        anna = await onboard(tg, dp, bot, 611, "Анна", "Играть за НХЛ")
        boris = await onboard(tg, dp, bot, 622, "Борис", "Играть за КХЛ")
        async with session_factory() as s, s.begin():
            tpl = await s.scalar(
                select(CardTemplate.id).where(CardTemplate.collection == "default").limit(1)
            )
            ids = {}
            for tg_id in (611, 622):
                uid = await s.scalar(select(User.id).where(User.tg_id == tg_id))
                ids[tg_id] = (await cards.add_card(s, uid, tpl, source="test")).id
                await s.execute(update(User).where(User.id == uid).values(matches_played=30))
        await anna.send("/cards")
        await anna.press(tg.last(611), CardCb(card_id=ids[611], action="view").pack())
        assert "Обмен: доступен" in tg.last(611).text
        # trades tab: new trade -> Telegram ID -> partner accepts -> cards, chat, confirm
        await anna.send("/trades")
        assert "Обмены" in tg.last(611).text
        await anna.press_button("tr:new")
        await anna.send("622")
        invite = tg.last(622)
        assert "приглашает вас" in invite.text
        await boris.press_button("tr:accept", invite)
        assert "Обмен с" in tg.last(622).text
        await boris.press_button("tr:give")
        await boris.press_button("tr:chat")
        await boris.send("меняю на твоего")
        relay = tg.last(611)
        assert "меняю на твоего" in relay.text
        await anna.press_button("tr:open", relay)
        await anna.press_button("tr:give")
        await anna.press_button("tr:ready")
        await boris.press_button("tr:open")
        await boris.press_button("tr:ready")
        assert "Обмен состоялся" in tg.last(611).text
        assert "Обмен состоялся" in tg.last(622).text
        await boris.send("/trades")
        assert "Активных обменов нет" in tg.last(622).text
        await anna.send("/profile")
        assert "Telegram ID: 611" in tg.last(611).text
        async with session_factory() as s:
            assert (await s.get(UserCard, ids[611])).user_id != (
                await s.get(UserCard, ids[622])
            ).user_id
            owner = await s.scalar(
                select(User.tg_id)
                .join(UserCard, UserCard.user_id == User.id)
                .where(UserCard.id == ids[611])
            )
            assert owner == 622
    finally:
        await runner.stop()


async def test_trade_by_link(session_factory):
    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        anna = await onboard(tg, dp, bot, 631, "Анна", "Играть за НХЛ")
        boris = await onboard(tg, dp, bot, 642, "Борис", "Играть за КХЛ")
        await anna.send("/trades")
        assert "Как обменяться" in tg.last(631).text
        await anna.press_button("tr:link")
        link = tg.last(631).text
        assert "start=tr_631" in link
        await boris.send("/start tr_631")
        assert "Обмен с" in tg.last(642).text  # the room is open at once, no acceptance step
        assert "открыл вашу ссылку" in tg.last(631).text
        await boris.send("/start tr_642")
        assert "самим собой" in tg.last(642).text
    finally:
        await runner.stop()


async def test_launch_countdown_and_announcement(session_factory):
    from datetime import UTC, datetime, timedelta

    from hockey_bot.bot.realsync import RealSync

    launch = datetime.now(UTC) + timedelta(hours=2, minutes=5)
    tg, bot, dp, runner, settings = await make_world(
        session_factory, launch_at=launch, admin_ids=frozenset({ADMIN_TG})
    )
    try:
        anna = FakePlayer(tg, dp, bot, 711, "Анна")
        await anna.send("/start")
        screen = tg.last(711)
        assert screen.photo and "До старта: 2 ч" in screen.text and "start=r_" in screen.text
        await anna.press_button("m:", screen)
        assert "До старта" in tg.last(711).text
        boris = FakePlayer(tg, dp, bot, 722, "Борис")
        link = screen.text.split("start=")[1].split()[0]
        await boris.send(f"/start {link}")  # referral attached before the launch
        async with session_factory() as s:
            b = await s.scalar(select(User).where(User.tg_id == 722))
            a = await s.scalar(select(User).where(User.tg_id == 711))
            assert b.referrer_id == a.id
        admin = FakePlayer(tg, dp, bot, ADMIN_TG, "Admin")
        await admin.send("/start")
        assert "Сначала выберите сторону" in tg.last(ADMIN_TG).text

        sync = RealSync(session_factory, settings, bot)
        assert await sync.announce_launch(launch - timedelta(seconds=1)) == 0
        assert await sync.announce_launch(launch + timedelta(seconds=1)) >= 3
        assert "стартовал" in tg.last(711).text
        assert await sync.announce_launch(launch + timedelta(minutes=5)) == 0
    finally:
        await runner.stop()


async def test_trade_partner_screen_follows_changes(session_factory):
    """Both sides see the same cards; «confirm» on an outdated screen is refused."""
    from sqlalchemy import update

    from hockey_bot.db.models import CardTemplate
    from hockey_bot.game import cards

    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        anna = await onboard(tg, dp, bot, 711, "Анна", "Играть за НХЛ")
        boris = await onboard(tg, dp, bot, 722, "Борис", "Играть за КХЛ")
        async with session_factory() as s, s.begin():
            tpls = (
                await s.scalars(
                    select(CardTemplate).where(CardTemplate.collection == "default").limit(2)
                )
            ).all()
            for tg_id, tpl in ((711, tpls[0]), (722, tpls[1])):
                uid = await s.scalar(select(User.id).where(User.tg_id == tg_id))
                await cards.add_card(s, uid, tpl.id, source="test")
                await s.execute(update(User).where(User.id == uid).values(matches_played=30))
        await anna.send("/trades")
        await anna.press_button("tr:new")
        await anna.send("722")
        await boris.press_button("tr:accept", tg.last(722))
        boris_room = tg.last(722)
        await anna.press_button("tr:open", tg.last(711))
        anna_room = tg.last(711)
        await anna.press_button("tr:give", anna_room)  # Anna adds a card
        # Boris's open screen was redrawn with Anna's card, without him touching it
        assert "Анна отдаёт (1/5)" in tg.messages[(722, boris_room.message_id)].text
        stale = tg.messages[(722, boris_room.message_id)]
        await boris.press_button("tr:give", stale)  # Boris adds his card
        assert "Борис отдаёт (1/5)" in tg.messages[(711, anna_room.message_id)].text
        # Anna confirms on her redrawn screen; Boris removes his card meanwhile
        old_anna = tg.messages[(711, anna_room.message_id)]
        ready_data = old_anna.find_button("tr:ready")
        await boris.press_button("tr:give", tg.messages[(722, boris_room.message_id)])
        answer = await anna.press(old_anna, ready_data)
        assert answer and "изменились" in answer
    finally:
        await runner.stop()


async def test_hand_made_start_links_still_offer_the_side(session_factory):
    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        for tg_id, payload in (
            (7101, "ch_" + "A" * 60),
            (7102, "ch_1:2:3"),
            (7103, "ref_" + "9" * 70),
        ):
            p = FakePlayer(tg, dp, bot, tg_id, "Гость")
            await p.send(f"/start {payload}")
            assert tg.last(tg_id).find_button("Играть за НХЛ"), payload
    finally:
        await runner.stop()
