"""Clans: create, join, leave, the owner's buttons, points from matches, season results."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from hockey_bot.bot.handlers import clans as screens
from hockey_bot.db.models import (
    Clan,
    ClanMember,
    ClanPoints,
    CoinLedger,
    Notice,
    Pack,
    User,
    UserCard,
)
from hockey_bot.game import clans, economy
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotEnoughCoins
from hockey_bot.game.matches import create_match
from hockey_bot.game.rewards import finalize_match
from hockey_bot.sim.types import MatchState

from .test_game_services import SETTINGS, TIMING, new_player, play_match_to_end

pytestmark = pytest.mark.db

SEASON = clans.SEASONS[0]
IN_SEASON = SEASON.start + timedelta(days=3)


async def rich(sf, tg_id: int, coins: int = 10_000) -> int:
    uid = await new_player(sf, tg_id)
    async with sf() as s, s.begin():
        (await s.get(User, uid)).coins = coins
    return uid


async def make_clan(sf, uid: int, name: str, key: str = "k") -> int:
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        return (await clans.create(s, user, name, f"{uid}:{key}", IN_SEASON)).id


async def join(sf, uid: int, clan_id: int, at=IN_SEASON, invite=None):
    async with sf() as s, s.begin():
        return await clans.join(s, await s.get(User, uid), clan_id, at, invite)


def test_names():
    assert clans.clean_name("  Ледяные   волки ") == "Ледяные волки"
    for bad in ("ab", "x" * 21, "<b>tag</b>", "-волки", "волки!"):
        with pytest.raises(GameError):
            clans.clean_name(bad)
    assert clans.parse("cl_ab12") == "ab12"
    assert clans.parse("cl_<x>") is None and clans.parse("c_12") is None


async def test_create_costs_coins_once_and_names_are_unique(session_factory):
    sf = session_factory
    a = await rich(sf, 9101, 5000)
    b = await rich(sf, 9102, 5000)
    poor = await new_player(sf, 9103)
    clan_id = await make_clan(sf, a, "Северные Волки")
    async with sf() as s, s.begin():
        assert (await s.get(User, a)).coins == 5000 - economy.CLAN_CREATE_PRICE
        member = await s.get(ClanMember, a)
        assert member.clan_id == clan_id and member.role == "owner"
        with pytest.raises(AlreadyDone):  # already in a clan
            await clans.create(s, await s.get(User, a), "Другой", "a:2", IN_SEASON)
    with pytest.raises(GameError, match="занято"):
        await make_clan(sf, b, "северные волки")
    with pytest.raises(NotEnoughCoins):
        await make_clan(sf, poor, "Бедные")
    async with sf() as s:
        assert (await s.get(User, b)).coins == 5000  # nothing taken on a refusal


async def test_join_open_closed_full_pause_and_freeze(session_factory, monkeypatch):
    sf = session_factory
    owner = await rich(sf, 9111)
    clan_id = await make_clan(sf, owner, "Открытые")
    p1 = await new_player(sf, 9112)
    p2 = await new_player(sf, 9113)
    await join(sf, p1, clan_id)
    with pytest.raises(AlreadyDone):
        await join(sf, p1, clan_id)  # a repeated press
    async with sf() as s, s.begin():
        clan = await clans.set_open(s, await s.get(User, owner), False)
        code = clan.invite
    with pytest.raises(Forbidden):
        await join(sf, p2, clan_id)
    with pytest.raises(Forbidden):
        await join(sf, p2, clan_id, invite="wrong")
    await join(sf, p2, clan_id, invite=code)
    async with sf() as s:
        assert await clans.member_count(s, clan_id) == 3

    # leaving: a pause before the next clan
    async with sf() as s, s.begin():
        name, dissolved = await clans.leave(s, await s.get(User, p2), IN_SEASON)
        assert name == "Открытые" and not dissolved
    with pytest.raises(GameError, match="подождать"):
        await join(sf, p2, clan_id, at=IN_SEASON + timedelta(hours=1), invite=code)
    await join(sf, p2, clan_id, at=IN_SEASON + timedelta(hours=25), invite=code)

    # the last day of a season nobody joins
    p3 = await new_player(sf, 9114)
    with pytest.raises(GameError, match="Последние сутки"):
        await join(sf, p3, clan_id, at=SEASON.end - timedelta(hours=2), invite=code)

    # a full clan
    monkeypatch.setattr(economy, "CLAN_MAX_MEMBERS", 3)
    with pytest.raises(GameError, match="мест нет"):
        await join(sf, p3, clan_id, invite=code)


async def test_owner_buttons_kick_transfer_and_dissolve(session_factory):
    sf = session_factory
    owner = await rich(sf, 9121)
    clan_id = await make_clan(sf, owner, "Капитаны")
    m = await new_player(sf, 9122)
    x = await new_player(sf, 9123)
    await join(sf, m, clan_id)
    await join(sf, x, clan_id)
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):  # not the owner
            await clans.kick(s, await s.get(User, m), x)
        with pytest.raises(Forbidden):  # the owner of a clan with members cannot leave
            await clans.leave(s, await s.get(User, owner), IN_SEASON)
    async with sf() as s, s.begin():
        await clans.kick(s, await s.get(User, owner), x)
    async with sf() as s, s.begin():
        with pytest.raises(GameError):  # a repeated press
            await clans.kick(s, await s.get(User, owner), x)
    async with sf() as s, s.begin():
        await clans.transfer(s, await s.get(User, owner), m)
    async with sf() as s, s.begin():
        assert (await s.get(ClanMember, m)).role == "owner"
        assert (await s.get(Clan, clan_id)).owner_id == m
        kinds = (await s.scalars(select(Notice.kind).where(Notice.user_id.in_([x, m])))).all()
        assert set(kinds) == {"clan_kicked", "clan_owner"}
        await clans.leave(s, await s.get(User, owner), IN_SEASON)  # a member now: just leaves
    async with sf() as s, s.begin():
        name, dissolved = await clans.leave(s, await s.get(User, m), IN_SEASON)
        assert dissolved
    async with sf() as s:
        assert await s.get(Clan, clan_id) is None


async def _ranked(sf, a: int, b: int, seed: int, mode: str = "ranked"):
    t0 = datetime.now(UTC)
    async with sf() as s, s.begin():
        mid = (await create_match(s, a, b, mode, TIMING, t0, seed=seed)).id
    return await play_match_to_end(sf, mid, t0)


async def _points(sf, uid: int) -> int:
    async with sf() as s:
        return (
            await s.scalar(
                select(func.coalesce(func.sum(ClanPoints.points), 0)).where(
                    ClanPoints.user_id == uid
                )
            )
        ) or 0


async def test_matches_bring_points_once_and_not_inside_a_clan(session_factory, monkeypatch):
    sf = session_factory
    t = datetime.now(UTC)  # matches run on the real clock: a season around it
    monkeypatch.setattr(
        clans,
        "SEASONS",
        (clans.Season("test", "Тест", t - timedelta(days=1), t + timedelta(days=9)),),
    )
    a = await rich(sf, 9131)
    b = await rich(sf, 9132)
    clan_a = await make_clan(sf, a, "Альфа")
    m = await _ranked(sf, a, b, seed=7)
    a_won = m.rewards["home"]["won"]
    assert await _points(sf, a) == (3 if a_won else 1)
    assert await _points(sf, b) == 0  # not in a clan
    assert m.rewards["home"]["clan"] == (3 if a_won else 1)
    async with sf() as s, s.begin():  # finalize again: nothing more
        match = await s.get(type(m), m.id, with_for_update=True)
        await finalize_match(s, match, MatchState.from_dict(match.state), t, SETTINGS)
    assert await _points(sf, a) == (3 if a_won else 1)

    friendly = await _ranked(sf, a, b, seed=8, mode="friendly")
    assert "clan" not in friendly.rewards["home"]
    await join(sf, b, clan_a)
    before = await _points(sf, a)
    await _ranked(sf, a, b, seed=9)  # the same clan: no points
    assert await _points(sf, a) == before and await _points(sf, b) == 0


async def test_season_results_paid_once_to_counted_members(session_factory, monkeypatch):
    sf = session_factory
    monkeypatch.setattr(economy, "CLAN_MIN_POINTS", 5)
    owners = [await rich(sf, 9140 + i) for i in range(3)]
    ids = [await make_clan(sf, uid, f"Клан {i}") for i, uid in enumerate(owners)]
    helper = await new_player(sf, 9150)  # brought too little to be paid
    await join(sf, helper, ids[0])
    async with sf() as s, s.begin():
        for uid, clan_id, pts in ((owners[0], ids[0], 30), (owners[1], ids[1], 20)):
            s.add(ClanPoints(season=SEASON.code, clan_id=clan_id, user_id=uid, points=pts))
        s.add(ClanPoints(season=SEASON.code, clan_id=ids[0], user_id=helper, points=2))
        s.add(ClanPoints(season=SEASON.code, clan_id=ids[2], user_id=owners[2], points=1))
    async with sf() as s:
        rows = await clans.table(s, SEASON.code)
        assert [(r.place, r.clan_id, r.score) for r in rows[:3]] == [
            (1, ids[0], 32),
            (2, ids[1], 20),
            (3, ids[2], 1),
        ]
    async with sf() as s, s.begin():
        assert await clans.finish(s, SEASON.end - timedelta(minutes=1)) == 0  # not yet
    coins = {}
    async with sf() as s:
        for uid in (*owners, helper):
            coins[uid] = (await s.get(User, uid)).coins
    async with sf() as s, s.begin():
        assert await clans.finish(s, SEASON.end) == 2  # owners 0 and 1; 2 has 1 point < 5
    async with sf() as s, s.begin():
        assert await clans.finish(s, SEASON.end + timedelta(hours=1)) == 0  # once
    async with sf() as s:
        got = {uid: (await s.get(User, uid)).coins - coins[uid] for uid in coins}
        assert got[owners[0]] > 5000  # 5000 + the coins of FACEOFF+ for 7 days
        assert got[owners[1]] == 3000
        ledger = await s.scalar(
            select(CoinLedger.delta).where(
                CoinLedger.user_id == owners[0], CoinLedger.source_key == f"clan:{SEASON.code}:0"
            )
        )
        assert ledger == 5000
        assert got[owners[2]] == 0 and got[helper] == 0
        packs = (await s.scalars(select(Pack.pack_type).where(Pack.user_id == owners[0]))).all()
        assert "pick:totw" in packs
        prize_cards = (
            await s.scalars(select(UserCard.template_id).where(UserCard.user_id == owners[0]))
        ).all()
        assert "elite:NHL_TAMPA_BAY_77_HEDMAN_CLAN_2027" in prize_cards
        note = await s.scalar(
            select(Notice).where(Notice.user_id == owners[0], Notice.kind == "clan_result")
        )
        assert note.payload["place"] == 1
    text = screens.result_notice(note.payload)
    assert "1 место" in text and "Клан 0" in text


def test_screen_texts():
    home = screens.home_text(IN_SEASON, SEASON, None, None, None, 0, 0, 0)
    assert "Создать свой клан" in home and "1 место" in home
    before = screens.season_line(SEASON, SEASON.start - timedelta(days=1))
    assert "начнётся 01.01" in before
    assert "итоги 01.02" in screens.season_line(SEASON, IN_SEASON)
    clan = Clan(id=1, name="Волки", owner_id=1, invite="abc", is_open=True)
    text = screens.home_text(IN_SEASON, SEASON, clan, "owner", 2, 40, 3, 4)
    assert "глава" in text and "для награды нужно" in text and "<b>2</b>" in text
    kb = screens.home_kb(clan, "owner")
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert "Закрыть клан" in labels and "Выйти из клана" in labels


async def test_bot_create_invite_and_join(session_factory, monkeypatch):
    monkeypatch.setattr(economy, "CLANS_OPEN_AT", "2026-01-01T00:00:00+00:00")  # released
    from .test_creators_bot import wait_for
    from .test_e2e_bot import make_world, onboard

    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        anna = await onboard(tg, dp, bot, 9161, "Анна", "Играть за НХЛ")
        boris = await onboard(tg, dp, bot, 9162, "Борис", "Играть за КХЛ")
        async with session_factory() as s, s.begin():
            anna_user = await s.scalar(select(User).where(User.tg_id == 9161))
            anna_user.coins = 5000
        await anna.send("/clan")
        await anna.press_button("m:cln_new")
        ask = await wait_for(tg, 9161, "Как назовём клан")
        await anna.send("Ледяные Волки", reply_to=ask)
        await wait_for(tg, 9161, "Клан «Ледяные Волки» создан")
        async with session_factory() as s:
            clan = await s.scalar(select(Clan).where(Clan.name == "Ледяные Волки"))
            assert clan is not None and clan.owner_id == anna_user.id
        await anna.send("/clan")
        await anna.press_button("m:cln_inv")
        await wait_for(tg, 9161, f"cl_{clan.invite}")

        await boris.send(f"/start cl_{clan.invite}")
        screen = await wait_for(tg, 9162, "Клан «Ледяные Волки»")
        await boris.press_button("m:cln_j_", screen)
        async with session_factory() as s:
            boris_user = await s.scalar(select(User).where(User.tg_id == 9162))
            assert (await s.get(ClanMember, boris_user.id)).clan_id == clan.id
        # a second press of the old «Вступить» changes nothing
        answer = await boris.press(screen, screen.find_button("m:cln_j_"))
        assert answer and ("уже в клане" in answer or "устарела" in answer)
    finally:
        await runner.stop()
        await bot.session.close()


async def test_closed_until_the_new_year(session_factory):
    """Before the release: no menu button, every command and button says when clans open."""
    from hockey_bot.bot import keyboards

    from .test_creators_bot import wait_for
    from .test_e2e_bot import make_world, onboard

    before = datetime.fromisoformat(economy.CLANS_OPEN_AT) - timedelta(days=1)
    assert not clans.is_open(before) and clans.is_open(SEASON.start)
    assert SEASON.start >= datetime.fromisoformat(economy.CLANS_OPEN_AT)  # no points before it
    if not clans.is_open(datetime.now(UTC)):
        assert "m:clan" not in str(keyboards.play_more())
        tg, bot, dp, runner, settings = await make_world(session_factory)
        try:
            anna = await onboard(tg, dp, bot, 9171, "Анна", "Играть за НХЛ")
            await anna.send("/clan")
            await wait_for(tg, 9171, "Кланы откроются 01.01")
            await anna.send("/start cl_abc123")
            await wait_for(tg, 9171, "Кланы откроются 01.01")
            async with session_factory() as s:
                assert await s.scalar(select(func.count()).select_from(Clan)) == 0
        finally:
            await runner.stop()
            await bot.session.close()
