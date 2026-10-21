"""PvP match lifecycle stored in PostgreSQL.

Phases of every segment:
  decide   -> both players pick a hidden tactic until `phase_deadline` (or until both picked)
  playback -> the server has resolved the segment; events are revealed gradually
              until the end of the ~15 s slot, then the next `decide` starts
  done     -> match finished or cancelled

All transitions happen in `advance()` under a row lock, so they are safe to call from the
runner loop, after a restart, and from several processes at once.
"""

from __future__ import annotations

import random
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.config import Settings
from hockey_bot.db.models import Match, MatchDecision, MatchSegment, User
from hockey_bot.game.cards import require_full_lineup
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound, StaleAction
from hockey_bot.sim.engine import ABILITY_CODES, ENGINE_VERSION, simulate_segment
from hockey_bot.sim.types import Lineup, MatchState, Side, SimEvent, Tactic

MAX_MATCH_AGE = timedelta(minutes=15)


@dataclass(frozen=True, slots=True)
class Timing:
    segment_seconds: float
    decision_seconds: float
    playback_tick_seconds: float
    min_playback_seconds: float

    @classmethod
    def from_settings(cls, settings: Settings) -> Timing:
        return cls(
            segment_seconds=settings.segment_seconds,
            decision_seconds=min(settings.decision_seconds, settings.segment_seconds),
            playback_tick_seconds=settings.playback_tick_seconds,
            min_playback_seconds=settings.min_playback_seconds,
        )


# Events that players see (one message each); penalty_end only changes the state.
SHOWN_EVENTS = frozenset(
    {
        "goal",
        "penalty",
        "save",
        "goalie_pulled",
        "shootout_goal",
        "shootout_miss",
        # broadcast lines (game/commentary.py)
        "c_faceoff",
        "c_shot",
        "c_hit",
        "c_chance",
    }
)


def _secs(value: float) -> timedelta:
    return timedelta(seconds=value)


def side_of(match: Match, user_id: int) -> Side:
    if match.home_user_id == user_id:
        return Side.HOME
    if match.away_user_id == user_id:
        return Side.AWAY
    raise Forbidden("Вы не участвуете в этом матче.")


def user_of(match: Match, side: Side) -> int:
    return match.home_user_id if side is Side.HOME else match.away_user_id


async def lock_match(
    session: AsyncSession, match_id: int, skip_locked: bool = False
) -> Match | None:
    query = select(Match).where(Match.id == match_id).with_for_update(skip_locked=skip_locked)
    return await session.scalar(query)


async def create_match(
    session: AsyncSession,
    home_user_id: int,
    away_user_id: int,
    mode: str,
    timing: Timing,
    now: datetime,
    seed: int | None = None,
    lineups: dict[int, Lineup] | None = None,
) -> Match:
    """`lineups` gives ready lines for bot players (they own no cards)."""
    lineups = lineups or {}
    if home_user_id == away_user_id:
        raise GameError("Нельзя играть против самого себя.")
    users: dict[int, User] = {}
    for uid in sorted((home_user_id, away_user_id)):  # fixed order prevents deadlocks
        user = await session.scalar(select(User).where(User.id == uid).with_for_update())
        if user is None:
            raise NotFound("Игрок не найден.")
        if user.active_match_id is not None and not user.is_bot:
            current = await session.get(Match, user.active_match_id)
            if current is not None and current.status == "active":
                raise GameError("Один из игроков уже в матче.")
            user.active_match_id = None  # stale pointer from a finished match
        users[uid] = user
    home_lineup = lineups.get(home_user_id) or await require_full_lineup(session, home_user_id)
    away_lineup = lineups.get(away_user_id) or await require_full_lineup(session, away_user_id)
    match = Match(
        mode=mode,
        status="active",
        home_user_id=home_user_id,
        away_user_id=away_user_id,
        seed=seed if seed is not None else secrets.randbits(62),
        engine_version=ENGINE_VERSION,
        home_lineup=home_lineup.to_list(),
        away_lineup=away_lineup.to_list(),
        state=MatchState().to_dict(),
        phase="decide",
        stage=1,
        segment_index=0,
        phase_deadline=now + _secs(timing.decision_seconds),
        slot_ends_at=now + _secs(timing.segment_seconds),
        playback={},
        recent_events=[],
        home_chat_id=users[home_user_id].tg_id,
        away_chat_id=users[away_user_id].tg_id,
        home_score=0,
        away_score=0,
        rewards={},
    )
    session.add(match)
    await session.flush()
    for user in users.values():
        if not user.is_bot:  # a bot can play several matches at once
            user.active_match_id = match.id
    await session.flush()
    return match


@dataclass(frozen=True, slots=True)
class DecisionOutcome:
    match_id: int
    both_ready: bool


async def submit_decision(
    session: AsyncSession,
    match_id: int,
    user_id: int,
    stage: int,
    tactic: Tactic,
    now: datetime,
    segment_seconds: float | None = None,
) -> DecisionOutcome:
    match = await lock_match(session, match_id)
    if match is None:
        raise NotFound("Матч не найден.")
    side = side_of(match, user_id)
    if match.status != "active":
        raise StaleAction("Матч уже завершён.")
    if match.phase != "decide" and match.stage == stage:
        raise StaleAction("Время на выбор вышло — тактика выбрана автоматически.")
    if match.phase != "decide" or match.stage != stage:
        raise StaleAction("Этот выбор уже неактуален: отрезок сменился.")
    inserted = await session.scalar(
        insert(MatchDecision)
        .values(
            match_id=match.id,
            segment_index=match.segment_index,
            side=side.value,
            tactic=tactic.value,
            source="player",
            reaction_ms=(
                int((now - (match.slot_ends_at - _secs(segment_seconds))).total_seconds() * 1000)
                if segment_seconds and match.slot_ends_at
                else None
            ),
        )
        .on_conflict_do_nothing()
        .returning(MatchDecision.side)
    )
    if inserted is None:
        raise AlreadyDone("Тактика на этот отрезок уже выбрана.")
    count = len(
        (
            await session.scalars(
                select(MatchDecision.side).where(
                    MatchDecision.match_id == match.id,
                    MatchDecision.segment_index == match.segment_index,
                )
            )
        ).all()
    )
    both = count >= 2
    if both:
        match.phase_deadline = now  # resolve immediately
    else:
        opponent = await session.get(User, user_of(match, side.other))
        if opponent is not None and opponent.is_bot:
            from hockey_bot.game.bots import think_seconds  # local import: avoids a cycle

            soon = now + _secs(think_seconds(random.SystemRandom()))
            match.phase_deadline = min(match.phase_deadline, soon)
    await session.flush()
    return DecisionOutcome(match.id, both)


def ability_of(match: Match, side: Side) -> str | None:
    """The HYPER ability code the side can still switch on in this match, or None."""
    if (match.abilities or {}).get(side.value) is not None:
        return None
    lineup = match.home_lineup if side is Side.HOME else match.away_lineup
    gear = Lineup.from_list(lineup).gear
    return next((code for code in ABILITY_CODES if gear.get(code)), None)


async def use_ability(
    session: AsyncSession, match_id: int, user_id: int, stage: int, now: datetime
) -> str:
    """Switch the side's HYPER ability on for the segment being chosen; once per match."""
    match = await lock_match(session, match_id)
    if match is None:
        raise NotFound("Матч не найден.")
    side = side_of(match, user_id)
    if match.status != "active":
        raise StaleAction("Матч уже завершён.")
    if match.phase != "decide" or match.stage != stage:
        raise StaleAction("Этот выбор уже неактуален: отрезок сменился.")
    if (match.abilities or {}).get(side.value) is not None:
        raise AlreadyDone("Способность уже использована в этом матче.")
    code = ability_of(match, side)
    if code is None:
        raise Forbidden("В звене нет карты со способностью.")
    match.abilities = {**(match.abilities or {}), side.value: match.segment_index}
    await session.flush()
    return code


async def decisions_for(
    session: AsyncSession, match_id: int, segment_index: int
) -> dict[Side, MatchDecision]:
    rows = (
        await session.scalars(
            select(MatchDecision).where(
                MatchDecision.match_id == match_id, MatchDecision.segment_index == segment_index
            )
        )
    ).all()
    return {Side(r.side): r for r in rows}


async def _previous_tactic(
    session: AsyncSession, match_id: int, segment_index: int, side: Side
) -> Tactic:
    if segment_index == 0:
        return Tactic.BALANCE
    prev = await session.scalar(
        select(MatchDecision.tactic).where(
            MatchDecision.match_id == match_id,
            MatchDecision.segment_index == segment_index - 1,
            MatchDecision.side == side.value,
        )
    )
    return Tactic(prev) if prev else Tactic.BALANCE


async def _bot_sides(session: AsyncSession, match: Match) -> set[Side]:
    out = set()
    for side in Side:
        user = await session.get(User, user_of(match, side))
        if user is not None and user.is_bot:
            out.add(side)
    return out


async def _bot_tactic(session: AsyncSession, match: Match, index: int, side: Side) -> Tactic:
    from hockey_bot.game.bots import pick_tactic  # local import: avoids a cycle

    rng = random.Random(match.seed * 31 + index * 7 + 1)
    if index == 0:
        return pick_tactic(rng, None, None)
    opp_last = await _previous_tactic(session, match.id, index, side.other)
    own_last = await _previous_tactic(session, match.id, index, side)
    return pick_tactic(rng, opp_last, own_last)


@dataclass(frozen=True, slots=True)
class AdvanceResult:
    kind: str  # none | resolved | tick | next_segment | finished | cancelled
    match_id: int


async def advance(
    session: AsyncSession, match: Match, timing: Timing, now: datetime, settings: Settings
) -> AdvanceResult:
    """Move a locked, due match one step forward."""
    if match.status != "active" or match.phase_deadline > now:
        return AdvanceResult("none", match.id)
    if now - match.created_at > MAX_MATCH_AGE:
        await cancel_locked(session, match, "Матч завис и был отменён автоматически.")
        return AdvanceResult("cancelled", match.id)
    if match.phase == "decide":
        await _resolve_segment(session, match, timing, now)
        return AdvanceResult("resolved", match.id)
    if match.phase == "playback":
        return await _playback_step(session, match, timing, now, settings)
    return AdvanceResult("none", match.id)


async def _resolve_segment(
    session: AsyncSession, match: Match, timing: Timing, now: datetime
) -> None:
    index = match.segment_index
    decisions = await decisions_for(session, match.id, index)
    tactics: dict[Side, Tactic] = {}
    sources: dict[str, str] = {}
    bot_sides = await _bot_sides(session, match)
    for side in Side:
        if side in decisions:
            tactics[side] = Tactic(decisions[side].tactic)
            sources[side.value] = decisions[side].source
        elif side in bot_sides:
            tactics[side] = await _bot_tactic(session, match, index, side)
            sources[side.value] = "player"
            await session.execute(
                insert(MatchDecision)
                .values(
                    match_id=match.id,
                    segment_index=index,
                    side=side.value,
                    tactic=tactics[side].value,
                    source="player",
                )
                .on_conflict_do_nothing()
            )
        else:
            tactics[side] = await _previous_tactic(session, match.id, index, side)
            sources[side.value] = "timeout"
            await session.execute(
                insert(MatchDecision)
                .values(
                    match_id=match.id,
                    segment_index=index,
                    side=side.value,
                    tactic=tactics[side].value,
                    source="timeout",
                )
                .on_conflict_do_nothing()
            )
    state = MatchState.from_dict(match.state)
    abilities = {Side(s) for s, i in (match.abilities or {}).items() if i == index}
    result = simulate_segment(
        state,
        Lineup.from_list(match.home_lineup),
        Lineup.from_list(match.away_lineup),
        tactics[Side.HOME],
        tactics[Side.AWAY],
        match.seed,
        abilities,
    )
    events = [e.to_dict() for e in result.events]
    session.add(
        MatchSegment(
            match_id=match.id,
            segment_index=index,
            home_tactic=tactics[Side.HOME].value,
            away_tactic=tactics[Side.AWAY].value,
            events=events,
            state_after=result.state.to_dict(),
        )
    )
    # Live broadcast: real events plus commentary lines (shots, saves, hits...), one every
    # playback tick, then a short beat; no waiting for the rest of the 30-second slot.
    from hockey_bot.game import commentary  # local import: keeps the engine import light

    lines = commentary.build(
        match.seed,
        index,
        {
            Side.HOME: Lineup.from_list(match.home_lineup),
            Side.AWAY: Lineup.from_list(match.away_lineup),
        },
        {
            Side.HOME: result.state.home.shots - state.home.shots,
            Side.AWAY: result.state.away.shots - state.away.shots,
        },
        events,
    )
    events = commentary.merge(events, lines)
    shown = sum(1 for e in events if e["kind"] in SHOWN_EVENTS)
    duration = timing.playback_tick_seconds * (shown + 1) if shown else timing.min_playback_seconds
    slot_end = now + _secs(duration)
    match.playback = {
        "segment_index": index,
        "events": events,
        "revealed": 0,
        "started_at": now.isoformat(),
        "ends_at": slot_end.isoformat(),
        "tactics": {"home": tactics[Side.HOME].value, "away": tactics[Side.AWAY].value},
        "abilities": sorted(s.value for s in abilities),
        "sources": sources,
        "before": {
            "home_score": state.home.score,
            "away_score": state.away.score,
            "home_shots": state.home.shots,
            "away_shots": state.away.shots,
        },
    }
    match.state = result.state.to_dict()
    match.phase = "playback"
    match.slot_ends_at = slot_end
    match.phase_deadline = min(slot_end, now + _secs(timing.playback_tick_seconds))
    await session.flush()


async def _playback_step(
    session: AsyncSession, match: Match, timing: Timing, now: datetime, settings: Settings
) -> AdvanceResult:
    pb = dict(match.playback)
    ends = datetime.fromisoformat(pb["ends_at"])
    total = len(pb["events"])
    if now >= ends:
        pb["revealed"] = total
    else:  # reveal up to and including the next shown event
        nxt = next(
            (i for i in range(pb["revealed"], total) if pb["events"][i]["kind"] in SHOWN_EVENTS),
            None,
        )
        pb["revealed"] = total if nxt is None else nxt + 1
    match.playback = pb
    if now < ends:
        match.phase_deadline = min(ends, now + _secs(timing.playback_tick_seconds))
        await session.flush()
        return AdvanceResult("tick", match.id)

    match.recent_events = list(match.recent_events or []) + pb["events"]
    state = MatchState.from_dict(match.state)
    match.home_score = state.home.score
    match.away_score = state.away.score
    if state.finished:
        from hockey_bot.game.rewards import finalize_match  # local import: avoids a cycle

        await finalize_match(session, match, state, now, settings)
        return AdvanceResult("finished", match.id)
    match.segment_index = state.segment_index
    match.stage += 1
    match.phase = "decide"
    match.phase_deadline = now + _secs(timing.decision_seconds)
    match.slot_ends_at = now + _secs(timing.segment_seconds)
    await session.flush()
    return AdvanceResult("next_segment", match.id)


async def cancel_locked(session: AsyncSession, match: Match, reason: str) -> None:
    match.status = "cancelled"
    match.phase = "done"
    match.cancel_reason = reason[:200]
    match.finished_at = datetime.now(UTC)
    if match.mode == "tournament":
        # before the player rows: the tournament row always comes first
        from hockey_bot.game import tournaments

        await tournaments.on_match_cancelled(session, match, match.finished_at)
    await session.execute(
        update(User)
        .where(
            User.id.in_([match.home_user_id, match.away_user_id]), User.active_match_id == match.id
        )
        .values(active_match_id=None)
    )
    await session.flush()


async def cancel_match(session: AsyncSession, match_id: int, reason: str) -> Match:
    match = await lock_match(session, match_id)
    if match is None:
        raise NotFound("Матч не найден.")
    if match.status != "active":
        raise AlreadyDone(f"Матч уже в статусе {match.status}.")
    await cancel_locked(session, match, reason)
    return match


async def due_match_ids(session: AsyncSession, now: datetime, limit: int = 50) -> list[int]:
    return list(
        (
            await session.scalars(
                select(Match.id)
                .where(Match.status == "active", Match.phase_deadline <= now)
                .order_by(Match.phase_deadline)
                .limit(limit)
            )
        ).all()
    )


def export_for_replay(match: Match, segments: list[MatchSegment]) -> dict[str, Any]:
    """JSON accepted by `python -m hockey_bot.sim replay`."""
    return {
        "match_id": match.id,
        "engine_version": match.engine_version,
        "seed": match.seed,
        "home_lineup": match.home_lineup,
        "away_lineup": match.away_lineup,
        "tactics": [
            [s.home_tactic, s.away_tactic]
            + (
                [[side for side, i in (match.abilities or {}).items() if i == s.segment_index]]
                if match.abilities
                else []
            )
            for s in sorted(segments, key=lambda s: s.segment_index)
        ],
        "final_score": [match.home_score, match.away_score] if match.status == "finished" else None,
    }


async def load_segments(session: AsyncSession, match_id: int) -> list[MatchSegment]:
    return list(
        (
            await session.scalars(
                select(MatchSegment)
                .where(MatchSegment.match_id == match_id)
                .order_by(MatchSegment.segment_index)
            )
        ).all()
    )


def visible_events(match: Match) -> list[SimEvent]:
    events = list(match.recent_events or [])
    if match.phase == "playback" and match.playback:
        events += match.playback["events"][: match.playback.get("revealed", 0)]
    return [SimEvent.from_dict(e) for e in events]
