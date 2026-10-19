"""Packs for coins with chances (odds, a charge once per press, pity) and the daily FACEOFF cup
(one per evening, reminders, its own prizes, no host)."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from hockey_bot.db.models import CoinLedger, Notice, Tournament, User, UserCard
from hockey_bot.game import coinpacks, economy, tournaments
from hockey_bot.game.errors import AlreadyDone, GameError, NotEnoughCoins

from .test_creators import live_now, veteran
from .test_game_services import TIMING, new_player, play_match_to_end


def test_odds_add_up_and_are_shown():
    for kind, pack in economy.COIN_PACKS.items():
        assert abs(sum(pack["odds"].values()) - 100) < 1e-9, kind
        assert set(pack["odds"]) <= set(economy.PACK_TIERS)
    assert coinpacks.odds_text("common") == (
        "обычная 79,5 % · редкая 18 % · элитная 2 % · Team of the Week 0,5 %"
    )
    assert "Team of the Season 1 %" in coinpacks.odds_text("elite")
    assert "обычная" not in coinpacks.odds_text("elite")  # 0 % is not shown


def test_rolls_follow_the_odds():
    rng = random.Random(7)
    got = [coinpacks.roll_tier("rare", rng) for _ in range(20000)]
    share = {t: got.count(t) / len(got) for t in coinpacks.TIER_ORDER}
    for tier, percent in economy.COIN_PACKS["rare"]["odds"].items():
        assert abs(share[tier] * 100 - percent) < 1.5, (tier, share[tier])


async def _rich(sf, tg_id: int, coins: int = 100_000) -> int:
    uid = await new_player(sf, tg_id)
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == uid).values(coins=coins))
    return uid


@pytest.mark.db
async def test_open_pack_charges_once_and_gives_cards_of_the_tiers(session_factory):
    sf = session_factory
    uid = await _rich(sf, 8101, coins=1000)
    async with sf() as s:
        before = await s.scalar(select(func.count()).where(UserCard.user_id == uid))
    async with sf() as s, s.begin():
        opened = await coinpacks.open_pack(s, uid, "common", f"{uid}:k1", random.Random(1))
    assert len(opened.cards) == 3 and opened.price == economy.COIN_PACKS["common"]["price"]
    for card, tier in zip(opened.cards, opened.tiers, strict=True):
        _, _, low, high = economy.PACK_TIERS[tier]
        assert low <= card.base_ovr <= high
    with pytest.raises(AlreadyDone):  # the same button pressed again
        async with sf() as s, s.begin():
            await coinpacks.open_pack(s, uid, "common", f"{uid}:k1", random.Random(1))
    with pytest.raises(NotEnoughCoins):  # 1000 - 450 = 550 < 1200
        async with sf() as s, s.begin():
            await coinpacks.open_pack(s, uid, "rare", f"{uid}:k2", random.Random(1))
    async with sf() as s:
        user = await s.get(User, uid)
        assert user.coins == 1000 - economy.COIN_PACKS["common"]["price"]
        assert await s.scalar(select(func.count()).where(UserCard.user_id == uid)) == before + 3
        charges = await s.scalar(
            select(func.count()).where(
                CoinLedger.user_id == uid, CoinLedger.source_key.like("cpack:%")
            )
        )
        assert charges == 1


class AlwaysCommon(random.Random):
    def random(self) -> float:  # the lowest roll: the first tier with a chance
        return 0.0


@pytest.mark.db
async def test_pity_gives_an_elite_card_every_n_packs(session_factory):
    sf = session_factory
    uid = await _rich(sf, 8102)
    tiers = []
    for i in range(economy.PACK_PITY_EVERY * 2):
        async with sf() as s, s.begin():
            opened = await coinpacks.open_pack(s, uid, "common", f"{uid}:p{i}", AlwaysCommon())
        tiers.append(opened.tiers)
        if i < economy.PACK_PITY_EVERY - 1:
            assert opened.pity_left == economy.PACK_PITY_EVERY - 1 - i
    # packs 10 and 20 have exactly one elite card (the guarantee), the others none
    with_elite = [i + 1 for i, t in enumerate(tiers) if "elite" in t]
    assert with_elite == [economy.PACK_PITY_EVERY, economy.PACK_PITY_EVERY * 2]
    assert all(t.count("elite") == 1 for t in tiers if "elite" in t)
    async with sf() as s:
        assert (await s.get(User, uid)).pack_pity == 0


def test_next_daily_start():
    msk = timedelta(hours=3)
    noon = datetime(2026, 10, 20, 12, 0, tzinfo=UTC) - msk  # 12:00 MSK
    assert tournaments.next_daily_start(noon) + msk == datetime(2026, 10, 20, 21, tzinfo=UTC)
    late = datetime(2026, 10, 20, 20, 50, tzinfo=UTC) - msk  # 20:50 MSK: too late to join
    assert tournaments.next_daily_start(late) + msk == datetime(2026, 10, 21, 21, tzinfo=UTC)


@pytest.mark.db
async def test_daily_cup_once_reminder_prizes_no_host(session_factory, hunt_now):
    sf = session_factory
    now = live_now()
    start = tournaments.next_daily_start(now)
    async with sf() as s, s.begin():
        await tournaments.ensure_daily(s, now)
        await tournaments.ensure_daily(s, now)  # idempotent
    async with sf() as s:
        daily = (await s.scalars(select(Tournament).where(Tournament.kind == "daily"))).all()
        assert len(daily) == 1 and daily[0].creator_id is None
        assert daily[0].size == economy.DAILY_TOURNAMENT_SIZE and daily[0].starts_at == start
        tid = daily[0].id
    # matches take created_at from the database clock: play the cup an hour from now
    start = now + timedelta(hours=1)
    async with sf() as s, s.begin():
        await s.execute(update(Tournament).where(Tournament.id == tid).values(starts_at=start))
    players = [await veteran(sf, 8200 + i, rating=1500 - i * 10) for i in range(4)]
    async with sf() as s, s.begin():
        for uid in players:
            await tournaments.join(s, await s.get(User, uid), tid, now)
    # check-in at 15 minutes; two confirm; at 10 minutes the other two get one reminder
    async with sf() as s, s.begin():
        await tournaments.tick(s, TIMING, start - timedelta(minutes=14))
        for uid in players[:2]:
            await tournaments.confirm(s, await s.get(User, uid), tid, start - timedelta(minutes=14))
    for _ in range(2):
        async with sf() as s, s.begin():
            await tournaments.tick(s, TIMING, start - timedelta(minutes=9))
    async with sf() as s, s.begin():
        reminded = (await s.scalars(select(Notice.user_id).where(Notice.kind == "t_remind"))).all()
        assert sorted(reminded) == sorted(players[2:])
        for uid in players[2:]:
            await tournaments.confirm(s, await s.get(User, uid), tid, start - timedelta(minutes=9))
    # the cup is played like any tournament and pays DAILY_TOURNAMENT_PRIZES, no host report
    async with sf() as s, s.begin():
        result = await tournaments.tick(s, TIMING, start)
    for match_id in result.started_matches:
        await play_match_to_end(sf, match_id, start)
    async with sf() as s, s.begin():
        final = await tournaments.tick(s, TIMING, start + timedelta(minutes=5))
    await play_match_to_end(sf, final.started_matches[0], start + timedelta(minutes=5))
    async with sf() as s:
        t = await s.get(Tournament, tid)
        assert t.status == "finished"
        champion = next(e.user_id for e in await tournaments.entries(s, tid) if e.place == 1)
        paid = await s.scalar(
            select(func.sum(CoinLedger.delta)).where(
                CoinLedger.user_id == champion, CoinLedger.source_key.like(f"tour:{tid}:%")
            )
        )
        prize = dict(tournaments.prizes_for(4, 1, "daily"))["coins"]
        assert prize == 600  # a cup of 4 pays the small table
        assert paid == prize + economy.TOURNAMENT_PARTICIPATION[1]
        assert not (await s.scalars(select(Notice).where(Notice.kind == "t_report"))).all()
        # «Охота за элитой»: 3 tokens for playing the cup, 10 more for winning it, plus wins
        from hockey_bot.game import hunt

        assert await hunt.tokens_of(s, champion) >= (
            economy.HUNT_TOKENS_CUP + economy.HUNT_TOKENS_CUP_WIN
        )
        loser = next(e.user_id for e in await tournaments.entries(s, tid) if e.place == 3)
        assert await hunt.tokens_of(s, loser) >= economy.HUNT_TOKENS_CUP
        # the next evening's cup already exists
        assert (
            await s.scalar(
                select(func.count()).where(Tournament.kind == "daily", Tournament.id != tid)
            )
        ) == 1


class Top(random.Random):
    def random(self) -> float:  # the highest roll: the last tier with a chance
        return 0.999999


@pytest.mark.db
async def test_totw_and_tots_come_from_their_collections(session_factory):
    sf = session_factory
    uid = await _rich(sf, 8103)
    async with sf() as s, s.begin():
        opened = await coinpacks.open_pack(s, uid, "elite", f"{uid}:t1", Top())
        assert opened.tiers == ["tots"] * 3
        assert {c.collection for c in opened.cards} == {"tots"}
        assert (await s.get(User, uid)).pack_pity == 0  # better than elite resets the pity


# --- «Охота за элитой» --------------------------------------------------------------------------


@pytest.fixture
def hunt_now(monkeypatch):
    from hockey_bot.game import hunt

    now = datetime.now(UTC)
    monkeypatch.setattr(hunt, "START", now - timedelta(days=1))
    monkeypatch.setattr(hunt, "END", now + timedelta(days=6))
    return now


@pytest.mark.db
async def test_hunt_tokens_steps_and_top(session_factory, hunt_now, monkeypatch):
    from hockey_bot.game import hunt
    from hockey_bot.game.matches import create_match

    sf = session_factory
    a, b = await new_player(sf, 8301), await new_player(sf, 8302)
    # a ranked win gives a token; a friendly win does not
    for mode in ("ranked", "friendly"):
        async with sf() as s, s.begin():
            match = await create_match(s, a, b, mode, TIMING, hunt_now)
        await play_match_to_end(sf, match.id, hunt_now)
    async with sf() as s:
        total = await hunt.tokens_of(s, a) + await hunt.tokens_of(s, b)
        assert total == 1  # exactly one ranked winner
    # keyed: the same key never counts twice; outside the dates nothing counts
    async with sf() as s, s.begin():
        assert await hunt.add(s, a, 10, "hunt:test:1", hunt_now)
        assert not await hunt.add(s, a, 10, "hunt:test:1", hunt_now)
        assert not await hunt.add(s, a, 10, "hunt:test:2", hunt.END + timedelta(seconds=1))
    async with sf() as s, s.begin():
        tokens = await hunt.tokens_of(s, a)
        assert tokens >= 10
        got = await hunt.claim(s, a, 5, hunt_now)
        assert got == 300
    with pytest.raises(AlreadyDone):
        async with sf() as s, s.begin():
            await hunt.claim(s, a, 5, hunt_now)
    async with sf() as s, s.begin():
        await hunt.add(s, a, 10, "hunt:test:3", hunt_now)
        opened = await hunt.claim(s, a, 15, hunt_now)  # a free «Обычный пак»
        assert opened.price == 0 and len(opened.cards) == 3
        taken = {st.tokens: st.claimed for st in await hunt.steps(s, a)}
        assert taken[5] and taken[15] and not taken[30]  # pack steps show as taken too
    with pytest.raises(GameError):  # 30 not reached
        async with sf() as s, s.begin():
            await hunt.claim(s, a, 30, hunt_now)
    # after the end the top is rewarded once
    monkeypatch.setattr(hunt, "END", hunt_now - timedelta(seconds=1))
    async with sf() as s, s.begin():
        winners = await hunt.finish(s, hunt_now)
        assert winners and winners[0].user_id == a
        assert await hunt.finish(s, hunt_now) is None
    async with sf() as s:
        assert await s.scalar(select(func.count()).where(Notice.kind == "hunt_top")) == len(winners)
