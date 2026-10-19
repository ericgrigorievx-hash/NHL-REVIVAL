"""Creator tournaments: single elimination, free entry, prizes paid by the game.

Life of a tournament (status):
  registration → checkin (TOURNAMENT_CHECKIN_MINUTES before the start) → running → finished,
  or cancelled (by its creator before the start, or fewer than TOURNAMENT_MIN_PLAYERS confirmed).

Players join until the start while there are free places. At the check-in each player presses
«Подтвердить участие»: his line is checked against the tournament rule and frozen — every game
of the tournament is played with that line. At the start the confirmed players are seeded by
hidden rating; the bracket has the next power of two places and the top seeds get byes.

A game of the bracket becomes «ready» as soon as both players are known and starts on the next
runner tick as a normal match of mode «tournament» (the same match as the ladder: rating, card
points, coins, quests). A player still busy in another match after TOURNAMENT_WALKOVER_MINUTES
loses the game by walkover; a match cancelled twice (stuck) goes to the higher seed. Advancing
happens in the transaction that finishes the match (rewards.finalize_match → on_match_finished).

The daily FACEOFF cup (kind «daily», no creator) is created by tick() for the next
DAILY_TOURNAMENT_HOUR_MSK: one per start time (a partial unique index), free, the same bracket;
DAILY_TOURNAMENT_REMIND_MINUTES before the start every entrant who has not confirmed yet gets a
reminder. Its prizes are economy.DAILY_TOURNAMENT_PRIZES, by the number of players who started.

Prizes depend on how many players really started (economy.TOURNAMENT_PRIZES); every reward
goes through grant_once / change_coins / grant_pack with a key «tour:<id>:…», so a repeated
finish pays nothing twice. Personal messages go through the notices outbox.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import (
    Creator,
    Match,
    Tournament,
    TournamentEntry,
    TournamentGame,
    User,
)
from hockey_bot.game import cards, creators, economy, notices
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.matches import Timing, create_match
from hockey_bot.sim.types import Lineup

PREFIX = "t_"
MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
OPEN = ("registration", "checkin")
LIVE = ("registration", "checkin", "running")
ROUND_NAMES = {1: "Финал", 2: "Полуфинал", 4: "1/4 финала", 8: "1/8 финала", 16: "1/16 финала"}


def link(bot_username: str, tournament_id: int) -> str:
    return f"https://t.me/{bot_username}?start={PREFIX}{tournament_id}"


def parse(start_payload: str) -> int | None:
    raw = start_payload[len(PREFIX) :] if start_payload.startswith(PREFIX) else ""
    return int(raw) if raw.isdigit() else None


def rounds_of(bracket: int) -> int:
    return int(math.log2(bracket))


def bracket_size(players: int) -> int:
    return max(4, 1 << (players - 1).bit_length())


def round_name(round_no: int, total_rounds: int) -> str:
    games = 1 << (total_rounds - round_no)
    return ROUND_NAMES.get(games, f"Раунд {round_no}")


def loser_place(round_no: int, total_rounds: int) -> int:
    """Final loser 2, semi-final losers 3, quarter-final losers 5, then 9, 17."""
    return (1 << (total_rounds - round_no)) + 1


def seed_order(bracket: int) -> list[int]:
    """Standard seeding: 1 meets the weakest, 1 and 2 can meet only in the final."""
    order = [1, 2]
    while len(order) < bracket:
        size = len(order) * 2
        order = [x for s in order for x in (s, size + 1 - s)]
    return order


def prize_table(players: int, kind: str = "creator") -> dict[int, tuple[tuple[str, object], ...]]:
    table: dict[int, tuple[tuple[str, object], ...]] = {}
    tables = economy.DAILY_TOURNAMENT_PRIZES if kind == "daily" else economy.TOURNAMENT_PRIZES
    for minimum, places in tables:
        if players >= minimum:
            table = places
    return table


def prizes_for(players: int, place: int, kind: str = "creator") -> tuple[tuple[str, object], ...]:
    return prize_table(players, kind).get(place, ())


def planned_prizes(size: int, kind: str = "creator") -> dict[int, tuple[tuple[str, object], ...]]:
    """Prizes shown before the start: the table of a full bracket."""
    return prize_table(size, kind)


# --- the daily FACEOFF cup ---------------------------------------------------------------------


def next_daily_start(now: datetime) -> datetime:
    """The next DAILY_TOURNAMENT_HOUR_MSK that is still open for joining (UTC)."""
    local = now + MSK
    slot = local.replace(hour=economy.DAILY_TOURNAMENT_HOUR_MSK, minute=0, second=0, microsecond=0)
    if slot - local <= timedelta(minutes=economy.TOURNAMENT_CHECKIN_MINUTES):
        slot += timedelta(days=1)
    return slot - MSK


async def ensure_daily(session: AsyncSession, now: datetime) -> None:
    """Create the next evening cup if it does not exist yet (idempotent, safe for two bots)."""
    starts_at = next_daily_start(now)
    await session.execute(
        insert(Tournament)
        .values(
            kind="daily",
            creator_id=None,
            title=economy.DAILY_TOURNAMENT_TITLE,
            size=economy.DAILY_TOURNAMENT_SIZE,
            rule=economy.DAILY_TOURNAMENT_RULE,
            starts_at=starts_at,
            status="registration",
        )
        .on_conflict_do_nothing(index_elements=["starts_at"], index_where=text("kind = 'daily'"))
    )


async def daily(session: AsyncSession, now: datetime) -> Tournament | None:
    """The evening cup players can join now (or the one running)."""
    return await session.scalar(
        select(Tournament)
        .where(Tournament.kind == "daily", Tournament.status.in_(LIVE))
        .order_by(Tournament.starts_at)
        .limit(1)
    )


# --- reading -----------------------------------------------------------------------------------


async def get(session: AsyncSession, tournament_id: int, lock: bool = False) -> Tournament:
    query = select(Tournament).where(Tournament.id == tournament_id)
    if lock:
        query = query.with_for_update()
    tournament = await session.scalar(query)
    if tournament is None:
        raise NotFound("Турнир не найден.")
    return tournament


async def entries(session: AsyncSession, tournament_id: int) -> list[TournamentEntry]:
    return list(
        (
            await session.scalars(
                select(TournamentEntry)
                .where(TournamentEntry.tournament_id == tournament_id)
                .order_by(TournamentEntry.seed.nulls_last(), TournamentEntry.created_at)
            )
        ).all()
    )


async def entry_of(
    session: AsyncSession, tournament_id: int, user_id: int
) -> TournamentEntry | None:
    return await session.get(TournamentEntry, (tournament_id, user_id))


async def games(session: AsyncSession, tournament_id: int) -> list[TournamentGame]:
    return list(
        (
            await session.scalars(
                select(TournamentGame)
                .where(TournamentGame.tournament_id == tournament_id)
                .order_by(TournamentGame.round, TournamentGame.slot)
            )
        ).all()
    )


async def listing(session: AsyncSession, now: datetime, limit: int = 12) -> list[Tournament]:
    """Tournaments to show: open and running first (by start), then finished in the last day."""
    live = (
        await session.scalars(
            select(Tournament)
            .where(Tournament.status.in_(LIVE))
            .order_by(Tournament.starts_at)
            .limit(limit)
        )
    ).all()
    done = (
        await session.scalars(
            select(Tournament)
            .where(
                Tournament.status == "finished", Tournament.finished_at >= now - timedelta(days=1)
            )
            .order_by(Tournament.finished_at.desc())
            .limit(max(0, limit - len(live)))
        )
    ).all()
    return [*live, *done]


async def of_creator(session: AsyncSession, creator_id: int, limit: int = 10) -> list[Tournament]:
    return list(
        (
            await session.scalars(
                select(Tournament)
                .where(Tournament.creator_id == creator_id)
                .order_by(Tournament.id.desc())
                .limit(limit)
            )
        ).all()
    )


async def mine(session: AsyncSession, user_id: int) -> list[Tournament]:
    """Tournaments the player is in that are not over yet."""
    return list(
        (
            await session.scalars(
                select(Tournament)
                .join(TournamentEntry, TournamentEntry.tournament_id == Tournament.id)
                .where(TournamentEntry.user_id == user_id, Tournament.status.in_(LIVE))
                .order_by(Tournament.starts_at)
            )
        ).all()
    )


async def game_of_match(session: AsyncSession, match_id: int) -> TournamentGame | None:
    return await session.scalar(select(TournamentGame).where(TournamentGame.match_id == match_id))


# --- creating ----------------------------------------------------------------------------------


def start_choices(now: datetime) -> list[datetime]:
    """Start times a creator can pick: in 30 min … 3 h, and the evening slots (MSK)."""
    base = now.replace(second=0, microsecond=0)
    choices = [base + timedelta(minutes=m) for m in economy.TOURNAMENT_START_CHOICES]
    local = now + MSK
    for hour in economy.TOURNAMENT_EVENING_SLOTS_MSK:
        slot = local.replace(hour=hour, minute=0, second=0, microsecond=0)
        if slot - local < timedelta(minutes=30):
            slot += timedelta(days=1)
        choices.append(slot - MSK)
    return sorted(set(choices))


async def create(
    session: AsyncSession,
    creator: Creator,
    size: int,
    rule: str,
    starts_at: datetime,
    now: datetime,
    title: str | None = None,
) -> Tournament:
    if size not in economy.TOURNAMENT_SIZES:
        raise GameError("Размер турнира: 8, 16 или 32 игрока.")
    if rule not in economy.TOURNAMENT_RULES:
        raise GameError("Неизвестный формат турнира.")
    if starts_at - now < timedelta(minutes=economy.TOURNAMENT_CHECKIN_MINUTES + 5):
        raise GameError("Старт слишком близко — выберите время позже.")
    if starts_at - now > timedelta(days=3):
        raise GameError("Турнир можно назначить не дальше чем на 3 дня вперёд.")
    await session.execute(select(Creator.id).where(Creator.id == creator.id).with_for_update())
    open_now = await session.scalar(
        select(func.count())
        .select_from(Tournament)
        .where(Tournament.creator_id == creator.id, Tournament.status.in_(LIVE))
    )
    if (open_now or 0) >= economy.TOURNAMENT_OPEN_AT_ONCE:
        raise GameError(
            f"У вас уже {open_now} активных турнира — дождитесь, пока один из них закончится."
        )
    week = await session.scalar(
        select(func.count())
        .select_from(Tournament)
        .where(
            Tournament.creator_id == creator.id,
            Tournament.status != "cancelled",
            Tournament.created_at >= now - timedelta(days=7),
        )
    )
    if (week or 0) >= economy.TOURNAMENT_PER_WEEK:
        raise GameError(
            f"Не больше {economy.TOURNAMENT_PER_WEEK} турниров за 7 дней. "
            "Так у каждого турнира будет полный состав."
        )
    number = (
        await session.scalar(
            select(func.count()).select_from(Tournament).where(Tournament.creator_id == creator.id)
        )
        or 0
    ) + 1
    tournament = Tournament(
        creator_id=creator.id,
        title=(title or f"Кубок {creator.handle} #{number}")[:64],
        size=size,
        rule=rule,
        starts_at=starts_at,
        status="registration",
    )
    session.add(tournament)
    await session.flush()
    return tournament


def clean_title(raw: str) -> str:
    title = " ".join(raw.split())
    if not 3 <= len(title) <= 40:
        raise GameError("Название — от 3 до 40 символов.")
    return title


async def rename(
    session: AsyncSession, creator: Creator, tournament_id: int, raw: str
) -> Tournament:
    tournament = await get(session, tournament_id, lock=True)
    if tournament.creator_id != creator.id:
        raise Forbidden("Это не ваш турнир.")
    if tournament.status not in OPEN:
        raise GameError("Название можно менять только до старта.")
    tournament.title = clean_title(raw)
    await session.flush()
    return tournament


async def cancel(
    session: AsyncSession, creator: Creator, tournament_id: int, now: datetime
) -> Tournament:
    tournament = await get(session, tournament_id, lock=True)
    if tournament.creator_id != creator.id:
        raise Forbidden("Это не ваш турнир.")
    if tournament.status not in OPEN:
        raise AlreadyDone("Турнир уже начался или закончился — отменить нельзя.")
    await _cancel(session, tournament, "Турнир отменил организатор.", now)
    return tournament


async def _cancel(
    session: AsyncSession, tournament: Tournament, reason: str, now: datetime
) -> None:
    tournament.status = "cancelled"
    tournament.cancel_reason = reason[:200]
    tournament.finished_at = now
    for entry in await entries(session, tournament.id):
        await notices.push(
            session, entry.user_id, "t_cancelled", tournament_id=tournament.id, reason=reason
        )
    await session.flush()


# --- joining -----------------------------------------------------------------------------------


def _rule_problem(rule: str, lineup: dict[str, cards.OwnedCard]) -> str | None:
    if rule == "ovr75":
        over = [c for c in lineup.values() if c.ovr > economy.TOURNAMENT_RULE_MAX_OVR]
        if over:
            names = ", ".join(f"{c.last_name.title()} ({c.ovr})" for c in over)
            return f"В звене карты сильнее {economy.TOURNAMENT_RULE_MAX_OVR}: {names}."
    if rule in ("nhl", "khl"):
        league = rule.upper()
        other = [c for c in lineup.values() if c.league != league]
        if other:
            names = ", ".join(c.last_name.title() for c in other)
            return f"В звене есть карты не из {'НХЛ' if league == 'NHL' else 'КХЛ'}: {names}."
    return None


async def _check_player(session: AsyncSession, user: User, now: datetime) -> None:
    if user.is_banned:
        raise GameError("Доступ к матчам ограничен администратором.")
    if user.side is None:
        raise GameError("Сначала выберите сторону: НХЛ или КХЛ.")
    if user.matches_played < economy.TOURNAMENT_ENTRY_MIN_MATCHES:
        raise GameError(
            f"Турниры открываются после {economy.TOURNAMENT_ENTRY_MIN_MATCHES} сыгранных матчей. "
            f"Сыграно: {user.matches_played}."
        )
    if now - user.created_at < timedelta(days=economy.TOURNAMENT_ENTRY_MIN_AGE_DAYS):
        raise GameError(
            f"Турниры открываются через {economy.TOURNAMENT_ENTRY_MIN_AGE_DAYS} дня после "
            "регистрации в боте."
        )
    from hockey_bot.game import antibot  # local import: antibot imports errors only

    until = antibot.blocked_until(user, now)
    if until is not None:
        raise antibot.MatchBlocked(antibot.block_text(until))


async def _freeze(session: AsyncSession, tournament: Tournament, user_id: int) -> list:
    lineup = await cards.get_lineup(session, user_id)
    sim = cards.to_sim_lineup(lineup)  # raises for an incomplete line
    problem = _rule_problem(tournament.rule, lineup)
    if problem:
        raise GameError(problem + " Поменяйте состав под формат турнира и нажмите ещё раз.")
    return sim.to_list()


async def join(
    session: AsyncSession, user: User, tournament_id: int, now: datetime
) -> TournamentEntry:
    tournament = await get(session, tournament_id, lock=True)
    if tournament.status not in OPEN:
        raise GameError("Регистрация на этот турнир закрыта.")
    if await entry_of(session, tournament.id, user.id) is not None:
        raise AlreadyDone("Вы уже участвуете в этом турнире.")
    await _check_player(session, user, now)
    if tournament.players >= tournament.size:
        raise GameError("Мест больше нет — все места заняты.")
    entry = TournamentEntry(tournament_id=tournament.id, user_id=user.id)
    if tournament.status == "checkin":  # joining during the check-in confirms at once
        entry.lineup = await _freeze(session, tournament, user.id)
        entry.confirmed_at = now
    else:
        await _freeze(session, tournament, user.id)  # the line must fit the rule already
    session.add(entry)
    tournament.players += 1
    await session.flush()
    return entry


async def leave(session: AsyncSession, user: User, tournament_id: int) -> None:
    tournament = await get(session, tournament_id, lock=True)
    if tournament.status not in OPEN:
        raise GameError("Турнир уже начался — выйти нельзя, но можно не играть: матч сыграет сам.")
    entry = await entry_of(session, tournament.id, user.id)
    if entry is None:
        raise AlreadyDone("Вы не участвуете в этом турнире.")
    await session.delete(entry)
    tournament.players = max(0, tournament.players - 1)
    await session.flush()


async def confirm(session: AsyncSession, user: User, tournament_id: int, now: datetime) -> bool:
    """Confirm and freeze the line; True on the first confirmation, False on a refresh."""
    tournament = await get(session, tournament_id, lock=True)
    if tournament.status == "registration":
        raise GameError(
            "Подтверждение откроется за "
            f"{economy.TOURNAMENT_CHECKIN_MINUTES} минут до старта — бот пришлёт напоминание."
        )
    if tournament.status != "checkin":
        raise GameError("Подтверждение уже закрыто.")
    entry = await entry_of(session, tournament.id, user.id)
    if entry is None:
        raise NotFound("Вы не участвуете в этом турнире.")
    await _check_player(session, user, now)
    entry.lineup = await _freeze(session, tournament, user.id)  # a repeated press refreshes it
    first = entry.confirmed_at is None
    entry.confirmed_at = now
    await session.flush()
    return first


# --- the runner's tick -------------------------------------------------------------------------


@dataclass
class TickResult:
    started_matches: list[int]


async def tick(session: AsyncSession, timing: Timing, now: datetime) -> TickResult:
    started: list[int] = []
    await ensure_daily(session, now)
    remind_at = now + timedelta(minutes=economy.DAILY_TOURNAMENT_REMIND_MINUTES)
    for tournament in (
        await session.scalars(
            select(Tournament)
            .where(
                Tournament.kind == "daily",
                Tournament.status.in_(OPEN),
                Tournament.reminded_at.is_(None),
                Tournament.starts_at <= remind_at,
            )
            .with_for_update(skip_locked=True)
        )
    ).all():
        tournament.reminded_at = now
        for entry in await entries(session, tournament.id):
            if entry.confirmed_at is None:
                await notices.push(session, entry.user_id, "t_remind", tournament_id=tournament.id)
    checkin_at = now + timedelta(minutes=economy.TOURNAMENT_CHECKIN_MINUTES)
    for tournament in (
        await session.scalars(
            select(Tournament)
            .where(Tournament.status == "registration", Tournament.starts_at <= checkin_at)
            .with_for_update(skip_locked=True)
        )
    ).all():
        tournament.status = "checkin"
        for entry in await entries(session, tournament.id):
            await notices.push(session, entry.user_id, "t_checkin", tournament_id=tournament.id)
    for tournament in (
        await session.scalars(
            select(Tournament)
            .where(Tournament.status == "checkin", Tournament.starts_at <= now)
            .with_for_update(skip_locked=True)
        )
    ).all():
        await _start(session, tournament, now)
    for tournament in (
        await session.scalars(
            select(Tournament)
            .where(Tournament.status == "running")
            .with_for_update(skip_locked=True)
        )
    ).all():
        started += await _start_ready_games(session, tournament, timing, now)
    await session.flush()
    return TickResult(started)


async def _start(session: AsyncSession, tournament: Tournament, now: datetime) -> None:
    rows = await entries(session, tournament.id)
    confirmed = [e for e in rows if e.confirmed_at is not None and e.lineup]
    for entry in rows:
        if entry not in confirmed:
            await notices.push(session, entry.user_id, "t_missed", tournament_id=tournament.id)
            await session.delete(entry)
    if len(confirmed) < economy.TOURNAMENT_MIN_PLAYERS:
        tournament.players = len(confirmed)
        await _cancel(
            session,
            tournament,
            f"Подтвердили участие {len(confirmed)} — нужно минимум "
            f"{economy.TOURNAMENT_MIN_PLAYERS}.",
            now,
        )
        return
    ratings = {
        u.id: u.rating
        for u in (
            await session.scalars(select(User).where(User.id.in_([e.user_id for e in confirmed])))
        ).all()
    }
    confirmed.sort(key=lambda e: (-ratings.get(e.user_id, 0), e.created_at))
    for number, entry in enumerate(confirmed, start=1):
        entry.seed = number
    tournament.players = len(confirmed)
    tournament.status = "running"
    if tournament.kind == "daily":  # «Охота за элитой»: tokens for playing the evening cup
        from hockey_bot.game import hunt

        for entry in confirmed:
            await hunt.add(
                session,
                entry.user_id,
                economy.HUNT_TOKENS_CUP,
                f"hunt:cup:{tournament.id}",
                now,
            )
    bracket = bracket_size(len(confirmed))
    total = rounds_of(bracket)
    by_seed = {e.seed: e.user_id for e in confirmed}
    order = seed_order(bracket)
    for round_no in range(1, total + 1):
        for slot in range(bracket >> round_no):
            session.add(TournamentGame(tournament_id=tournament.id, round=round_no, slot=slot))
    await session.flush()
    table = {(g.round, g.slot): g for g in await games(session, tournament.id)}
    for slot in range(bracket // 2):
        game = table[(1, slot)]
        game.home_user_id = by_seed.get(order[2 * slot])
        game.away_user_id = by_seed.get(order[2 * slot + 1])
        if game.home_user_id and game.away_user_id:
            game.status, game.ready_at = "ready", now
        else:  # a bye: the seeded player goes straight to the next round
            await _finish_game(
                session,
                tournament,
                table,
                game,
                game.home_user_id or game.away_user_id,
                "проход",
                now,
            )
    for entry in confirmed:
        await notices.push(
            session,
            entry.user_id,
            "t_started",
            tournament_id=tournament.id,
            seed=entry.seed,
            players=len(confirmed),
        )


async def _busy(session: AsyncSession, user_id: int) -> bool:
    user = await session.get(User, user_id)
    if user is None or user.active_match_id is None:
        return False
    match = await session.get(Match, user.active_match_id)
    return match is not None and match.status == "active"


async def _start_ready_games(
    session: AsyncSession, tournament: Tournament, timing: Timing, now: datetime
) -> list[int]:
    from hockey_bot.game.matchmaking import leave_queue  # local import: matchmaking imports us

    started = []
    table = {(g.round, g.slot): g for g in await games(session, tournament.id)}
    seeds = {e.user_id: e for e in await entries(session, tournament.id)}
    for game in [g for g in table.values() if g.status == "ready"]:
        home, away = game.home_user_id, game.away_user_id
        busy = {uid for uid in (home, away) if await _busy(session, uid)}
        if busy:
            if now - (game.ready_at or now) < timedelta(
                minutes=economy.TOURNAMENT_WALKOVER_MINUTES
            ):
                continue
            if len(busy) == 2:  # both elsewhere: the higher seed goes through
                winner = min((home, away), key=lambda uid: seeds[uid].seed or 99)
            else:
                winner = away if home in busy else home
            await _finish_game(session, tournament, table, game, winner, "тех.", now)
            continue
        for uid in (home, away):
            await leave_queue(session, uid)
        match = await create_match(
            session,
            home,
            away,
            "tournament",
            timing,
            now,
            lineups={
                home: Lineup.from_list(seeds[home].lineup),
                away: Lineup.from_list(seeds[away].lineup),
            },
        )
        game.status, game.match_id = "playing", match.id
        total = rounds_of(bracket_size(tournament.players))
        for me, rival in ((home, away), (away, home)):
            await notices.push(
                session,
                me,
                "t_match",
                tournament_id=tournament.id,
                match_id=match.id,
                round=round_name(game.round, total),
                rival_id=rival,
            )
        started.append(match.id)
    return started


# --- results -----------------------------------------------------------------------------------


async def on_match_finished(session: AsyncSession, match: Match, now: datetime) -> None:
    """Called by rewards.finalize_match in the same transaction."""
    game = await game_of_match(session, match.id)
    if game is None or game.status == "done":
        return
    tournament = await get(session, game.tournament_id, lock=True)
    table = {(g.round, g.slot): g for g in await games(session, tournament.id)}
    game = table[(game.round, game.slot)]
    # the score is written from the winner's side: «3:2» always means the winner scored 3
    won_home = match.winner_user_id == match.home_user_id
    a, b = (
        (match.home_score, match.away_score) if won_home else (match.away_score, match.home_score)
    )
    suffix = {"OT": " ОТ", "SO": " Б"}.get(match.decided_in or "", "")
    await _finish_game(
        session, tournament, table, game, match.winner_user_id, f"{a}:{b}{suffix}", now
    )


async def on_match_cancelled(session: AsyncSession, match: Match, now: datetime) -> None:
    """A stuck or admin-cancelled tournament match is replayed once, then the higher seed wins."""
    game = await game_of_match(session, match.id)
    if game is None or game.status != "playing":
        return
    tournament = await get(session, game.tournament_id, lock=True)
    table = {(g.round, g.slot): g for g in await games(session, tournament.id)}
    game = table[(game.round, game.slot)]
    game.attempts += 1
    game.match_id = None
    if game.attempts < 2:
        game.status, game.ready_at = "ready", now
        await session.flush()
        return
    seeds = {e.user_id: e.seed or 99 for e in await entries(session, tournament.id)}
    winner = min((game.home_user_id, game.away_user_id), key=lambda uid: seeds.get(uid, 99))
    await _finish_game(session, tournament, table, game, winner, "тех.", now)


async def _finish_game(
    session: AsyncSession,
    tournament: Tournament,
    table: dict[tuple[int, int], TournamentGame],
    game: TournamentGame,
    winner: int | None,
    score: str,
    now: datetime,
) -> None:
    total = rounds_of(bracket_size(tournament.players))
    game.status, game.winner_user_id, game.score = "done", winner, score
    loser = game.away_user_id if winner == game.home_user_id else game.home_user_id
    if loser is not None:
        entry = await entry_of(session, tournament.id, loser)
        if entry is not None:
            entry.place = loser_place(game.round, total)
            if game.round < total:
                await notices.push(
                    session,
                    loser,
                    "t_out",
                    tournament_id=tournament.id,
                    round=round_name(game.round, total),
                    place=entry.place,
                    score=score,
                )
    if game.round == total:
        champion = await entry_of(session, tournament.id, winner) if winner else None
        if champion is not None:
            champion.place = 1
        await _finish(session, tournament, now)
        return
    nxt = table[(game.round + 1, game.slot // 2)]
    if game.slot % 2 == 0:
        nxt.home_user_id = winner
    else:
        nxt.away_user_id = winner
    # Seeding puts byes only against the top seeds, so both sides of a game always arrive.
    if nxt.home_user_id and nxt.away_user_id and nxt.status == "waiting":
        nxt.status, nxt.ready_at = "ready", now
    await session.flush()


async def _finish(session: AsyncSession, tournament: Tournament, now: datetime) -> None:
    tournament.status = "finished"
    tournament.finished_at = now
    creator = await session.get(Creator, tournament.creator_id) if tournament.creator_id else None
    standings: list[dict] = []
    for entry in await entries(session, tournament.id):
        user = await session.get(User, entry.user_id)
        got: list[str] = []
        place = entry.place
        rewards = list(prizes_for(tournament.players, place, tournament.kind)) if place else []
        rewards.append(economy.TOURNAMENT_PARTICIPATION)
        for i, (kind, value) in enumerate(rewards):
            text = await creators.grant_reward(
                session, user, kind, value, f"tour:{tournament.id}:{i}"
            )
            if text:
                got.append(text)
        await notices.push(
            session,
            user.id,
            "t_result",
            tournament_id=tournament.id,
            place=place,
            rewards=got,
        )
        if place and place <= 3:
            standings.append({"place": place, "user_id": user.id})
        if place == 1 and tournament.kind == "daily":
            from hockey_bot.game import hunt

            await hunt.add(
                session, user.id, economy.HUNT_TOKENS_CUP_WIN, f"hunt:cupwin:{tournament.id}", now
            )
    if creator is None:  # the daily cup has no host
        await session.flush()
        return
    if tournament.players >= 8:
        owner = await session.get(User, creator.user_id)
        kind, value = economy.TOURNAMENT_HOST_REWARD
        await creators.grant_reward(session, owner, kind, value, f"tour:{tournament.id}:host")
    await notices.push(
        session, creator.user_id, "t_report", tournament_id=tournament.id, top=standings
    )
    await session.flush()


@dataclass(frozen=True, slots=True)
class Bracket:
    tournament: Tournament
    rounds: int
    games: list[TournamentGame]
    names: dict[int, str]
    seeds: dict[int, int]


async def bracket(session: AsyncSession, tournament: Tournament) -> Bracket:
    rows = await games(session, tournament.id)
    ids = {uid for g in rows for uid in (g.home_user_id, g.away_user_id) if uid}
    names = (
        {
            u.id: u.display_name
            for u in (await session.scalars(select(User).where(User.id.in_(ids)))).all()
        }
        if ids
        else {}
    )
    seeds = {e.user_id: e.seed for e in await entries(session, tournament.id) if e.seed}
    total = rounds_of(bracket_size(tournament.players)) if rows else 0
    return Bracket(tournament, total, rows, names, seeds)


async def next_game(
    session: AsyncSession, tournament_id: int, user_id: int
) -> TournamentGame | None:
    """The player's current game (ready or playing), if any."""
    return await session.scalar(
        select(TournamentGame).where(
            TournamentGame.tournament_id == tournament_id,
            TournamentGame.status.in_(("ready", "playing")),
            (TournamentGame.home_user_id == user_id) | (TournamentGame.away_user_id == user_id),
        )
    )
