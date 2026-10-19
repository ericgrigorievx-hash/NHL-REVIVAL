"""Official creators: applications, support points and month results, tournaments, giveaways,
the notices outbox, the covers of the section."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from hockey_bot.bot import creator_texts as ct
from hockey_bot.bot.rendering import render_summary
from hockey_bot.db.models import (
    CoinLedger,
    Creator,
    Giveaway,
    Match,
    Notice,
    Pack,
    Tournament,
    TournamentEntry,
    TournamentGame,
    User,
    UserCard,
)
from hockey_bot.game import cards, creators, economy, giveaways, tournaments
from hockey_bot.game.errors import AlreadyDone, GameError

from .test_game_services import TIMING, new_player, play_match_to_end

NOW = datetime(2026, 10, 16, 12, 0, tzinfo=UTC)
PROMO_CARD = "promo:KHL_SALAVAT_YULAEV_ZHAROVSKY"  # an exclusive (untradable) card


def live_now() -> datetime:
    """Matches take created_at from the database clock: tournament games are started an hour
    after this moment, which must be close to the real time."""
    return datetime.now(UTC) - timedelta(hours=1)


async def veteran(sf, tg_id: int, rating: int = 1000) -> int:
    """A player who may enter tournaments and giveaways: 10+ matches, an old account."""
    uid = await new_player(sf, tg_id)
    async with sf() as s, s.begin():
        await s.execute(
            update(User)
            .where(User.id == uid)
            .values(matches_played=12, rating=rating, created_at=NOW - timedelta(days=30))
        )
    return uid


async def make_creator(sf, tg_id: int = 5000) -> tuple[int, int]:
    uid = await veteran(sf, tg_id)
    async with sf() as s, s.begin():
        creator = await creators.make_creator(s, uid, "t.me/hockey_blog")
        return uid, creator.id


async def kinds(s, user_id: int) -> list[str]:
    return list(
        (
            await s.scalars(
                select(Notice.kind).where(Notice.user_id == user_id).order_by(Notice.id)
            )
        ).all()
    )


# --- pure helpers ------------------------------------------------------------------------------


def test_bracket_math():
    assert tournaments.seed_order(8) == [1, 8, 4, 5, 2, 7, 3, 6]
    assert tournaments.bracket_size(5) == 8 and tournaments.bracket_size(4) == 4
    assert tournaments.bracket_size(17) == 32
    assert [tournaments.loser_place(r, 3) for r in (3, 2, 1)] == [2, 3, 5]
    assert tournaments.round_name(1, 3) == "1/4 финала" and tournaments.round_name(3, 3) == "Финал"
    # a small cup never pays the creator card, a full one does
    # the creator card is never a prize: a Team of the Week choice tops a full tournament
    tables = [places for _, places in economy.TOURNAMENT_PRIZES]
    assert all(k != "creator_card" for t in tables for r in t.values() for k, _ in r)
    assert all(k != "creator_card" for p in economy.GIVEAWAY_PRIZES.values() for k in p["reward"])
    assert tournaments.prizes_for(8, 1)[0] == ("card", "totw")
    assert ("card", "totw") not in tournaments.prizes_for(5, 1)
    assert tournaments.prizes_for(32, 9) and not tournaments.prizes_for(31, 9)
    assert tournaments.parse("t_12") == 12 and giveaways.parse("g_3") == 3
    assert creators.parse("c_7") == 7 and creators.parse("p_X") is None


def test_channel_links():
    assert creators.parse_channel("@hockey_blog") == ("https://t.me/hockey_blog", "@hockey_blog")
    assert creators.parse_channel("https://t.me/hockey_blog/") == (
        "https://t.me/hockey_blog",
        "@hockey_blog",
    )
    url, handle = creators.parse_channel("https://www.youtube.com/@HockeyTube")
    assert url.startswith("https://www.youtube.com") and handle == "@HockeyTube"
    with pytest.raises(GameError):
        creators.parse_channel("мой канал")


def test_subscribers_in_any_usual_form():
    assert creators.parse_subscribers("12000") == 12000
    assert creators.parse_subscribers("12 000") == 12000
    assert creators.parse_subscribers("12к") == 12000
    assert creators.parse_subscribers("1,5k") == 1500
    assert creators.parse_subscribers("2 млн") == 2_000_000
    for bad in ("много", "0", "-5", ""):
        with pytest.raises(GameError):
            creators.parse_subscribers(bad)


def test_creator_collection_is_untradable_and_titled():
    from hockey_bot.game.packs import COLLECTION_TITLES

    assert "creator" in economy.TRADE_LOCKED_COLLECTIONS
    assert COLLECTION_TITLES["creator"] == "Creators"


# --- applications ------------------------------------------------------------------------------


@pytest.mark.db
async def test_application_approve_once_and_decline_cooldown(session_factory):
    sf = session_factory
    newbie = await new_player(sf, 5101)
    player = await veteran(sf, 5102)
    other = await veteran(sf, 5103)
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="10 сыгранных"):
            await creators.submit_application(
                s,
                await s.get(User, newbie),
                "@chan_one",
                5000,
                "Канал про хоккей, 5000 подписчиков",
                NOW,
            )
        app = await creators.submit_application(
            s,
            await s.get(User, player),
            "@chan_one",
            5000,
            "Канал про хоккей, 5000 подписчиков",
            NOW,
        )
        with pytest.raises(AlreadyDone):
            await creators.check_can_apply(s, await s.get(User, player), NOW)
    async with sf() as s, s.begin():
        _, creator = await creators.decide(s, app.id, True, 999, NOW)
        assert creator.handle == "@chan_one" and creator.channel_url == "https://t.me/chan_one"
    async with sf() as s, s.begin():
        with pytest.raises(AlreadyDone, match="одобрена"):
            await creators.decide(s, app.id, False, 998, NOW)
        assert await kinds(s, player) == ["creator_approved"]
        assert (await creators.active_by_user(s, player)) is not None
    # decline: a new application only after the cooldown
    async with sf() as s, s.begin():
        app2 = await creators.submit_application(
            s,
            await s.get(User, other),
            "t.me/chan_two",
            5000,
            "Стримы по хоккею три раза в неделю",
            NOW,
        )
        await creators.decide(s, app2.id, False, 999, NOW)
    async with sf() as s:
        with pytest.raises(GameError, match="Новую заявку"):
            await creators.check_can_apply(s, await s.get(User, other), NOW + timedelta(days=2))
        await creators.check_can_apply(s, await s.get(User, other), NOW + timedelta(days=8))


# --- support -----------------------------------------------------------------------------------


@pytest.mark.db
async def test_support_points_and_month_results_paid_once(session_factory):
    sf = session_factory
    owner, cid = await make_creator(sf)
    fan = await veteran(sf, 5201)
    async with sf() as s, s.begin():
        user = await s.get(User, fan)
        with pytest.raises(GameError, match="Себя"):
            await creators.support(s, await s.get(User, owner), cid, NOW)
        await creators.support(s, user, cid, NOW)
        with pytest.raises(AlreadyDone):
            await creators.support(s, user, cid, NOW)
        october = datetime(2026, 10, 10, tzinfo=UTC)
        for won in [True] * 10 + [False] * 3:
            await creators.on_match(s, user, won, october)
    async with sf() as s:
        table = await creators.standings(s, "2026-10")
        assert table[0].creator.id == cid and table[0].points == 23 and table[0].supporters == 1
    november = datetime(2026, 11, 1, 6, tzinfo=UTC)
    async with sf() as s, s.begin():
        assert await creators.settle_month(s, november)
    async with sf() as s, s.begin():
        assert not await creators.settle_month(s, november)  # once per month
        top = await s.scalar(
            select(func.sum(CoinLedger.delta)).where(
                CoinLedger.user_id == owner, CoinLedger.source_key.like("support:%")
            )
        )
        assert top == 5000
        fan_packs = await s.scalar(
            select(func.count())
            .select_from(Pack)
            .where(Pack.user_id == fan, Pack.source_key.like("support:%"))
        )
        assert fan_packs == 1
        assert "support_top" in await kinds(s, owner) and "support_fan" in await kinds(s, fan)


@pytest.mark.db
async def test_creator_link_makes_a_new_player_a_fan(session_factory):
    from hockey_bot.game import users

    sf = session_factory
    _, cid = await make_creator(sf)
    async with sf() as s, s.begin():
        user, _ = await users.get_or_create_user(s, 5301, "Новичок")
        assert await creators.attach_via_link(s, user, cid)
        assert user.came_via_creator_id == cid and user.support_creator_id == cid
        # the first choice from a link can be changed at once
        _, other = await make_creator_in(s, 5302)
        user.side = "NHL"
        await creators.support(s, user, other, NOW)
    async with sf() as s:
        stats = await creators.panel_stats(s, await s.get(Creator, cid), NOW)
        assert stats.joined == 1 and stats.joined_playing == 0


async def make_creator_in(s, tg_id: int) -> tuple[int, int]:
    from hockey_bot.game import users

    user, _ = await users.get_or_create_user(s, tg_id, f"Креатор {tg_id}")
    user.side = "KHL"
    creator = await creators.make_creator(s, user.id, f"@chan_{tg_id}")
    return user.id, creator.id


# --- tournaments -------------------------------------------------------------------------------


@pytest.mark.db
async def test_tournament_full_cycle(session_factory):
    NOW = live_now()
    sf = session_factory
    owner, cid = await make_creator(sf)
    players = [await veteran(sf, 5400 + i, rating=1500 - i * 10) for i in range(6)]
    start = NOW + timedelta(hours=1)
    async with sf() as s, s.begin():
        creator = await s.get(Creator, cid)
        with pytest.raises(GameError, match="Старт слишком близко"):
            await tournaments.create(s, creator, 8, "open", NOW + timedelta(minutes=10), NOW)
        t = await tournaments.create(s, creator, 8, "open", start, NOW)
        tid = t.id
        assert t.title.startswith("Кубок @hockey_blog")
        for uid in players:
            await tournaments.join(s, await s.get(User, uid), tid, NOW)
        with pytest.raises(AlreadyDone):
            await tournaments.join(s, await s.get(User, players[0]), tid, NOW)
        await tournaments.leave(s, await s.get(User, players[5]), tid)
        with pytest.raises(GameError, match="откроется"):
            await tournaments.confirm(s, await s.get(User, players[0]), tid, NOW)
    # the check-in opens 15 minutes before the start; 4 of 5 confirm
    checkin = start - timedelta(minutes=10)
    async with sf() as s, s.begin():
        await tournaments.tick(s, TIMING, checkin)
        assert (await s.get(Tournament, tid)).status == "checkin"
        for uid in players[:4]:
            assert await tournaments.confirm(s, await s.get(User, uid), tid, checkin)
        assert not await tournaments.confirm(s, await s.get(User, players[0]), tid, checkin)
        assert await kinds(s, players[4]) == ["t_checkin"]
    # the start: 4 confirmed → a bracket of 4, the unconfirmed player is out
    async with sf() as s, s.begin():
        result = await tournaments.tick(s, TIMING, start)
        t = await s.get(Tournament, tid)
        assert t.status == "running" and t.players == 4
        assert len(result.started_matches) == 2  # the first games start right away
        assert await kinds(s, players[4]) == ["t_checkin", "t_missed"]
        seeds = {e.user_id: e.seed for e in await tournaments.entries(s, tid)}
        assert seeds[players[0]] == 1 and seeds[players[3]] == 4
    async with sf() as s, s.begin():
        assert not (await tournaments.tick(s, TIMING, start)).started_matches
        modes = (
            await s.scalars(select(Match.mode).where(Match.id.in_(result.started_matches)))
        ).all()
        assert set(modes) == {"tournament"}
    clock = start
    for match_id in result.started_matches:
        await play_match_to_end(sf, match_id, clock)
    async with sf() as s, s.begin():
        final = await tournaments.tick(s, TIMING, start + timedelta(minutes=5))
        assert len(final.started_matches) == 1
    await play_match_to_end(sf, final.started_matches[0], start + timedelta(minutes=5))
    async with sf() as s:
        t = await s.get(Tournament, tid)
        assert t.status == "finished"
        places = sorted(e.place for e in await tournaments.entries(s, tid))
        assert places == [1, 2, 3, 3]
        champion = next(e.user_id for e in await tournaments.entries(s, tid) if e.place == 1)
        # 4 players: the small cup, a choice up to 75 and 1000 coins for the winner, no creator card
        paid = await s.scalar(
            select(func.sum(CoinLedger.delta)).where(
                CoinLedger.user_id == champion, CoinLedger.source_key.like(f"tour:{tid}:%")
            )
        )
        assert paid == 1000 + economy.TOURNAMENT_PARTICIPATION[1]
        assert "t_result" in await kinds(s, champion)
        assert "t_report" in await kinds(s, owner)
        games = await tournaments.games(s, tid)
        assert all(g.status == "done" and g.score for g in games)
        # nothing is paid twice if the final is reported again
        final_match = await s.get(Match, final.started_matches[0])
        rows_before = await s.scalar(
            select(func.count())
            .select_from(CoinLedger)
            .where(CoinLedger.source_key.like(f"tour:{tid}:%"))
        )
    async with sf() as s, s.begin():
        await tournaments.on_match_finished(s, final_match, start + timedelta(minutes=9))
    async with sf() as s:
        again = await s.scalar(
            select(func.count())
            .select_from(CoinLedger)
            .where(CoinLedger.source_key.like(f"tour:{tid}:%"))
        )
        assert again == rows_before == 8  # prize coins + participation for each of 4 places


@pytest.mark.db
async def test_tournament_byes_rules_walkover_and_cancel(session_factory):
    NOW = live_now()
    sf = session_factory
    _, cid = await make_creator(sf)
    players = [await veteran(sf, 5500 + i, rating=1400 - i) for i in range(5)]
    start = NOW + timedelta(hours=1)
    async with sf() as s, s.begin():
        creator = await s.get(Creator, cid)
        strict = await tournaments.create(s, creator, 8, "ovr75", start, NOW)
        lineup = await cards.get_lineup(s, players[0])
        if any(c.ovr > 75 for c in lineup.values()):
            with pytest.raises(GameError, match="сильнее 75"):
                await tournaments.join(s, await s.get(User, players[0]), strict.id, NOW)
        khl = await tournaments.create(s, creator, 8, "khl", start, NOW)
        with pytest.raises(GameError, match="не из КХЛ"):  # NHL starter lines
            await tournaments.join(s, await s.get(User, players[0]), khl.id, NOW)
        with pytest.raises(GameError, match="активных турнира"):
            await tournaments.create(s, creator, 8, "open", start, NOW)
        await tournaments.cancel(s, creator, khl.id, NOW)
        await tournaments.cancel(s, creator, strict.id, NOW)
        t = await tournaments.create(s, creator, 8, "open", start, NOW)
        for uid in players:
            await tournaments.join(s, await s.get(User, uid), t.id, NOW)
    # seed 4 is busy in another (friendly) match at the start and stays busy longer than the
    # walkover time → seed 5 goes through
    async with sf() as s, s.begin():
        busy = players[3]
        dummy = await s.get(User, players[0])
        other = Match(
            mode="friendly",
            status="active",
            home_user_id=busy,
            away_user_id=dummy.id,
            seed=1,
            engine_version="x",
            home_lineup=[],
            away_lineup=[],
            state={},
            phase="decide",
            phase_deadline=start + timedelta(hours=1),
            home_chat_id=1,
            away_chat_id=2,
        )
        s.add(other)
        await s.flush()
        (await s.get(User, busy)).active_match_id = other.id
    async with sf() as s, s.begin():
        await tournaments.tick(s, TIMING, start - timedelta(minutes=5))
        for uid in players:
            await tournaments.confirm(s, await s.get(User, uid), t.id, start - timedelta(minutes=5))
        await tournaments.tick(s, TIMING, start)
        games = {(g.round, g.slot): g for g in await tournaments.games(s, t.id)}
        # 5 players in a bracket of 8: three byes for seeds 1–3, they wait in the semi-finals
        byes = [g for g in games.values() if g.round == 1 and g.score == "проход"]
        assert len(byes) == 3
        assert {g.winner_user_id for g in byes} == set(players[:3])
        # seeds 2 and 3 both had byes: their semi-final starts at once; 4–5 waits for seed 4
        assert games[(2, 1)].status == "playing"
        assert games[(1, 1)].status == "ready"
    async with sf() as s, s.begin():
        assert not (await tournaments.tick(s, TIMING, start + timedelta(minutes=1))).started_matches
    async with sf() as s, s.begin():
        late = start + timedelta(minutes=economy.TOURNAMENT_WALKOVER_MINUTES + 1)
        await tournaments.tick(s, TIMING, late)
        game = next(
            g for g in await tournaments.games(s, t.id) if g.round == 1 and g.score == "тех."
        )
        assert game.winner_user_id == players[4]
        assert "t_out" in await kinds(s, busy)


@pytest.mark.db
async def test_tournament_cancelled_without_enough_players(session_factory):
    sf = session_factory
    _, cid = await make_creator(sf)
    players = [await veteran(sf, 5600 + i) for i in range(3)]
    start = NOW + timedelta(hours=1)
    async with sf() as s, s.begin():
        t = await tournaments.create(s, await s.get(Creator, cid), 8, "open", start, NOW)
        for uid in players:
            await tournaments.join(s, await s.get(User, uid), t.id, NOW)
    async with sf() as s, s.begin():
        await tournaments.tick(s, TIMING, start - timedelta(minutes=10))
        for uid in players:
            await tournaments.confirm(
                s, await s.get(User, uid), t.id, start - timedelta(minutes=10)
            )
        await tournaments.tick(s, TIMING, start)
        t = await s.get(Tournament, t.id)
        assert t.status == "cancelled" and "минимум 4" in t.cancel_reason
        assert await kinds(s, players[0]) == ["t_checkin", "t_cancelled"]


@pytest.mark.db
async def test_creator_card_only_for_the_creator_and_creator_theme(session_factory):
    from hockey_bot.game import themes

    sf = session_factory
    owner, cid = await make_creator(sf)
    async with sf() as s, s.begin():
        assert "creator" in await themes.owned(s, owner)
        assert (await s.get(User, owner)).theme == "creator"
        await creators.set_card(s, cid, PROMO_CARD)
        await creators.set_card(s, cid, PROMO_CARD)  # binding again gives nothing more
    async with sf() as s:
        copies = await s.scalar(
            select(func.count())
            .select_from(UserCard)
            .where(UserCard.user_id == owner, UserCard.template_id == PROMO_CARD)
        )
        assert copies == 1
        assert await kinds(s, owner) == ["creator_card"]
        card_id = await s.scalar(
            select(UserCard.id).where(UserCard.user_id == owner, UserCard.template_id == PROMO_CARD)
        )
    async with sf() as s, s.begin():  # an exclusive card cannot go into a giveaway
        with pytest.raises(GameError, match="эксклюзив"):
            await giveaways.toggle_pick(s, await s.get(User, owner), card_id)


# --- giveaways ---------------------------------------------------------------------------------


@pytest.mark.db
async def test_giveaway_join_rules_draw_once_and_notices(session_factory):
    sf = session_factory
    owner, cid = await make_creator(sf)
    fans = [await veteran(sf, 5800 + i) for i in range(4)]
    async with sf() as s, s.begin():
        creator = await s.get(Creator, cid)
        with pytest.raises(GameError, match="не больше 1"):
            await giveaways.create(s, creator, "totw", 3, 24, NOW)
        g = await giveaways.create(s, creator, "coins1000", 3, 1, NOW)
        await giveaways.create(s, creator, "pick74", 1, 1, NOW)
        with pytest.raises(GameError, match="активных розыгрыша"):
            await giveaways.create(s, creator, "pick75", 1, 1, NOW)
        for uid in fans:
            await giveaways.join(s, await s.get(User, uid), g.id, NOW)
        with pytest.raises(AlreadyDone):
            await giveaways.join(s, await s.get(User, fans[0]), g.id, NOW)
        with pytest.raises(GameError, match="своём"):
            await giveaways.join(s, await s.get(User, owner), g.id, NOW)
    fresh = await new_player(sf, 5899)
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == fresh).values(matches_played=20))
        with pytest.raises(GameError, match="созданные до начала"):
            await giveaways.join(s, await s.get(User, fresh), g.id, NOW)
    async with sf() as s, s.begin():
        assert await giveaways.tick(s, NOW + timedelta(minutes=30)) == 0
        assert await giveaways.tick(s, NOW + timedelta(hours=1)) == 2  # both open ones
    async with sf() as s, s.begin():
        assert await giveaways.tick(s, NOW + timedelta(hours=2)) == 0
        g = await s.get(Giveaway, g.id)
        assert g.status == "drawn"
        won = await giveaways.winners(s, g.id)
        assert len(won) == 3
        for user, prize in won:
            paid = await s.scalar(
                select(CoinLedger.delta).where(
                    CoinLedger.user_id == user.id, CoinLedger.source_key == f"gw:{g.id}"
                )
            )
            assert paid == 1000 and prize == "1000 монет"
            assert await kinds(s, user.id) == ["gw_won"]
        assert "gw_report" in await kinds(s, owner)


@pytest.mark.db
async def test_own_coins_held_paid_and_rest_returned(session_factory):
    sf = session_factory
    owner, cid = await make_creator(sf)
    fans = [await veteran(sf, 5900 + i) for i in range(2)]
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == owner).values(coins=2000))
        creator = await s.get(Creator, cid)
        with pytest.raises(GameError, match="Не хватает монет"):
            await giveaways.create_own_coins(s, creator, 1000, 3, 1, NOW)
    async with sf() as s, s.begin():
        creator = await s.get(Creator, cid)
        g = await giveaways.create_own_coins(s, creator, 500, 3, 1, NOW)
        assert g.prize_label == "500 монет от креатора"
        assert (await s.get(User, owner)).coins == 500  # 3 × 500 held at once
        for uid in fans:  # only 2 players for 3 prizes
            await giveaways.join(s, await s.get(User, uid), g.id, NOW)
        before = {uid: (await s.get(User, uid)).coins for uid in fans}
    async with sf() as s, s.begin():
        await giveaways.tick(s, NOW + timedelta(hours=1))
    async with sf() as s:
        for uid in fans:
            assert (await s.get(User, uid)).coins == before[uid] + 500
        assert (await s.get(User, owner)).coins == 1000  # the unused 500 came back
    # a cancelled own giveaway returns everything
    async with sf() as s, s.begin():
        creator = await s.get(Creator, cid)
        g2 = await giveaways.create_own_coins(s, creator, 100, 5, 1, NOW)
        assert (await s.get(User, owner)).coins == 500
        await giveaways.cancel(s, creator, g2.id)
        assert (await s.get(User, owner)).coins == 1000


@pytest.mark.db
async def test_own_cards_go_to_escrow_then_to_winners(session_factory):
    sf = session_factory
    owner, cid = await make_creator(sf)
    fan = await veteran(sf, 5951)
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == owner).values(matches_played=80))
        ids = []
        for tpl in (
            await s.scalars(select(UserCard.template_id).where(UserCard.user_id == fan).limit(2))
        ).all():
            card = await cards.add_card(s, owner, tpl, "test")
            ids.append(card.id)
        await s.execute(update(UserCard).where(UserCard.id.in_(ids)).values(acquired_matches=0))
    async with sf() as s, s.begin():
        user = await s.get(User, owner)
        assert await giveaways.toggle_pick(s, user, ids[0]) == [ids[0]]
        assert await giveaways.toggle_pick(s, user, ids[1]) == ids
        g = await giveaways.create_own_cards(
            s, await s.get(Creator, cid), await giveaways.picked(s, owner), 1, NOW
        )
        assert g.winners == 2 and g.prize_label.startswith("Карты креатора: ")
        escrow = await giveaways.escrow_user(s)
        held = (await s.scalars(select(UserCard.user_id).where(UserCard.id.in_(ids)))).all()
        assert set(held) == {escrow.id}
        with pytest.raises(GameError):  # a held card cannot be put into a second giveaway
            await giveaways.create_own_cards(s, await s.get(Creator, cid), [ids[0]], 1, NOW)
    async with sf() as s, s.begin():
        await giveaways.join(s, await s.get(User, fan), g.id, NOW)
        await giveaways.tick(s, NOW + timedelta(hours=1))
    async with sf() as s:
        owners = {
            uid: n
            for uid, n in (
                await s.execute(
                    select(UserCard.user_id, func.count())
                    .where(UserCard.id.in_(ids))
                    .group_by(UserCard.user_id)
                )
            ).all()
        }
        assert owners == {fan: 1, owner: 1}  # one card won, the other came back
        won = await giveaways.winners(s, g.id)
        assert won[0][0].id == fan and "OVR" in won[0][1]


@pytest.mark.db
async def test_tournament_limits_per_week(session_factory, monkeypatch):
    monkeypatch.setattr(economy, "TOURNAMENT_OPEN_AT_ONCE", 10)
    sf = session_factory
    _, cid = await make_creator(sf)
    async with sf() as s, s.begin():
        creator = await s.get(Creator, cid)
        for _ in range(economy.TOURNAMENT_PER_WEEK):
            await tournaments.create(s, creator, 8, "open", NOW + timedelta(hours=2), NOW)
        with pytest.raises(GameError, match="за 7 дней"):
            await tournaments.create(s, creator, 8, "open", NOW + timedelta(hours=2), NOW)
        assert await s.scalar(select(func.count()).select_from(TournamentGame)) == 0
        assert await s.scalar(select(func.count()).select_from(TournamentEntry)) == 0


# --- covers ------------------------------------------------------------------------------------


class _Creator:
    id, handle, title, channel_url, card_template_id = (
        1,
        "@hockey_blog",
        "Блог",
        "https://t.me/x",
        None,
    )


class _T:
    id, title, size, rule, status, players, creator_id = (
        7,
        "Кубок @hockey_blog #1",
        16,
        "open",
        "registration",
        5,
        1,
    )
    starts_at = NOW
    cancel_reason = None
    kind = "creator"


def _jpeg(data: bytes) -> bool:
    return data[:2] == b"\xff\xd8"


def test_covers_render_without_falling_back(caplog):
    creator = _Creator()
    t = _T()
    stats = creators.PanelStats(12, 340, 2, 5, 9, 4)
    screens = {
        "creators": ct.hub(
            [t], [], [creators.Standing(creator, 340, 12)], {1: creator}, None, False
        ),
        "creator": ct.creator_page(creator, 12, 340, 2, [t], [], False),
        "creator_panel": ct.panel(creator, stats, "https://t.me/bot?start=c_1"),
        "tournament": ct.tournament(t, creator, None, "https://t.me/bot?start=t_7", True),
        "post_tournament": ct.tournament_post(t, creator, "https://t.me/bot?start=t_7"),
        "post_t_result": ct.tournament_result_post(
            t, creator, [(1, "Анна"), (2, "Борис"), (3, "Вера")]
        ),
        "post_invite": ct.invite_post(creator, "https://t.me/bot?start=c_1"),
        "cr_notice": ct.APPLY_INTRO,
    }
    for kind, text in screens.items():
        caplog.clear()
        assert _jpeg(render_summary(text, kind)), kind
        assert "fell back" not in caplog.text, kind


def test_bracket_cover_draws_every_round(caplog):
    lines = [
        "<b>Сетка · Кубок</b>",
        "",
        "<b>1/4 финала</b>",
        "• Анна (1) проход",
        "• Борис (4) 3:2 ОТ Вера (5)",
        "• Глеб (2) проход",
        "• Дина (3) тех. Ева (6)",
        "",
        "<b>Полуфинал</b>",
        "• Анна (1) — Борис (4) · идёт матч",
        "• Глеб (2) — Дина (3)",
        "",
        "<b>Финал</b>",
        "• ожидается — ожидается",
    ]
    assert _jpeg(render_summary("\n".join(lines), "bracket"))
    assert "fell back" not in caplog.text


def test_launch_post_renders_and_fits_a_caption():
    from hockey_bot.bot import announce
    from hockey_bot.bot.rendering import plain

    post = next(p for p in announce.POSTS if p.code == "creators_launch")
    assert _jpeg(post.image())
    text = post.text()
    assert len(plain(text).encode("utf-16-le")) <= 2048  # Telegram's 1024-character caption
    assert "Стать креатором" in text
    assert post.dm_buttons("bot")[0].callback_data == "m:creators"
    assert post.public_buttons("bot")[0].url == "https://t.me/bot"
    # timed posts stay last: run() sends one by one and a timed post waits for its time
    assert announce.POSTS[-1].at is not None
