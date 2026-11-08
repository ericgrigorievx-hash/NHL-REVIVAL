"""Leaderboard, rank and match history."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Match, User
from hockey_bot.game import economy
from hockey_bot.game.errors import GameError


async def leaderboard(session: AsyncSession, limit: int = 10) -> list[tuple[User, int]]:
    """Top players by total trophies (sum over all their cards)."""
    from hockey_bot.game import trophies

    return await trophies.leaderboard(session, limit)


async def rank_of(session: AsyncSession, user: User) -> int | None:
    from hockey_bot.game import trophies

    return await trophies.rank_of(session, user)


@dataclass(frozen=True, slots=True)
class HistoryRow:
    match_id: int
    opponent_name: str
    my_score: int
    opp_score: int
    won: bool
    decided_in: str | None
    rating_delta: int
    mode: str
    status: str
    finished_at: datetime | None


async def history(session: AsyncSession, user_id: int, limit: int = 10) -> list[HistoryRow]:
    matches = (
        await session.scalars(
            select(Match)
            .where(
                or_(Match.home_user_id == user_id, Match.away_user_id == user_id),
                Match.status.in_(["finished", "cancelled"]),
            )
            .order_by(Match.id.desc())
            .limit(limit)
        )
    ).all()
    rows = []
    for m in matches:
        home = m.home_user_id == user_id
        opponent = await session.get(User, m.away_user_id if home else m.home_user_id)
        rows.append(
            HistoryRow(
                match_id=m.id,
                opponent_name=opponent.display_name if opponent else "?",
                my_score=m.home_score if home else m.away_score,
                opp_score=m.away_score if home else m.home_score,
                won=m.winner_user_id == user_id,
                decided_in=m.decided_in,
                rating_delta=int(
                    (
                        (m.rewards or {}).get("home" if home else "away", {}).get("trophies") or {}
                    ).get("delta", 0)
                ),
                mode=m.mode,
                status=m.status,
                finished_at=m.finished_at,
            )
        )
    return rows


# --- admin day report (/stats) -----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DayReport:
    since: datetime
    players: int  # every real account
    new: int  # accounts made since `since`
    active: int  # opened the bot since `since`
    played: int  # finished at least one match with a real player
    matches: dict[str, int]  # finished matches by mode
    cancelled: int
    vs_bots: int  # finished matches against a bot opponent
    coins_in: int  # coins given to players
    coins_out: int  # coins spent by players (positive number)
    coin_reasons: list[tuple[str, int]]  # biggest sources, by total
    creators: int
    applications: int  # waiting for a decision
    tournaments: dict[str, int]  # by status, created or finished in the window
    giveaways: dict[str, int]


async def day_report(session: AsyncSession, since: datetime) -> DayReport:
    """Numbers of the bot since a moment (midnight MSK for «today»). Read-only."""
    from sqlalchemy import func, union_all

    from hockey_bot.db.models import (
        CoinLedger,
        Creator,
        CreatorApplication,
        Giveaway,
        Tournament,
    )

    real = User.is_bot.is_(False)

    async def count(query) -> int:
        return int(await session.scalar(query) or 0)

    players = await count(select(func.count()).select_from(User).where(real))
    new = await count(select(func.count()).select_from(User).where(real, User.created_at >= since))
    active = await count(
        select(func.count()).select_from(User).where(real, User.last_seen_at >= since)
    )
    finished = (Match.status == "finished") & (Match.finished_at >= since)
    sides = union_all(
        select(Match.home_user_id.label("uid")).where(finished),
        select(Match.away_user_id.label("uid")).where(finished),
    ).subquery()
    played = await count(
        select(func.count(func.distinct(sides.c.uid)))
        .join(User, User.id == sides.c.uid)
        .where(real)
    )
    matches = {
        mode: int(n)
        for mode, n in (
            await session.execute(
                select(Match.mode, func.count()).where(finished).group_by(Match.mode)
            )
        ).all()
    }
    cancelled = await count(
        select(func.count())
        .select_from(Match)
        .where(Match.status == "cancelled", Match.finished_at >= since)
    )
    bot_ids = select(User.id).where(User.is_bot.is_(True))
    vs_bots = await count(
        select(func.count())
        .select_from(Match)
        .where(finished, Match.home_user_id.in_(bot_ids) | Match.away_user_id.in_(bot_ids))
    )
    coins = select(CoinLedger).where(CoinLedger.created_at >= since).subquery()
    coins_in = await count(
        select(func.coalesce(func.sum(coins.c.delta), 0)).where(coins.c.delta > 0)
    )
    coins_out = -await count(
        select(func.coalesce(func.sum(coins.c.delta), 0)).where(coins.c.delta < 0)
    )
    reasons = [
        (reason, int(total))
        for reason, total in (
            await session.execute(
                select(coins.c.reason, func.sum(coins.c.delta))
                .where(coins.c.delta > 0)
                .group_by(coins.c.reason)
                .order_by(func.sum(coins.c.delta).desc())
                .limit(4)
            )
        ).all()
    ]
    creators_n = await count(
        select(func.count()).select_from(Creator).where(Creator.status == "active")
    )
    applications = await count(
        select(func.count())
        .select_from(CreatorApplication)
        .where(CreatorApplication.status == "pending")
    )
    tournaments = {
        status: int(n)
        for status, n in (
            await session.execute(
                select(Tournament.status, func.count())
                .where(
                    (Tournament.created_at >= since)
                    | (Tournament.finished_at >= since)
                    | Tournament.status.in_(("registration", "checkin", "running"))
                )
                .group_by(Tournament.status)
            )
        ).all()
    }
    giveaways = {
        status: int(n)
        for status, n in (
            await session.execute(
                select(Giveaway.status, func.count())
                .where(
                    (Giveaway.created_at >= since)
                    | (Giveaway.drawn_at >= since)
                    | (Giveaway.status == "open")
                )
                .group_by(Giveaway.status)
            )
        ).all()
    }
    return DayReport(
        since=since,
        players=players,
        new=new,
        active=active,
        played=played,
        matches=matches,
        cancelled=cancelled,
        vs_bots=vs_bots,
        coins_in=coins_in,
        coins_out=coins_out,
        coin_reasons=reasons,
        creators=creators_n,
        applications=applications,
        tournaments=tournaments,
        giveaways=giveaways,
    )


# --- admin ad report (/ad) ---------------------------------------------------------------------

# What the seller sells by hand, as the admin action that gives it, and its price now (₽). Money
# is counted at today's price: an earlier sale at a higher price is not known here.
SALES_RUB: dict[str, int] = {
    "give_starter": economy.STARTER_PRICE_RUB,
    "give_bs_bundle": economy.BS_BUNDLE_PRICE_RUB,
    "give_hw_bundle": economy.HW_BUNDLE_PRICE_RUB,
    "give_sp_bundle": economy.SP_BUNDLE_PRICE_RUB,
    "give_pass": economy.PASS_PLUS_PRICE_RUB,
    "give_pass_boost": economy.PASS_BOOST_PRICE_RUB,
}


def parse_since(raw: str, now: datetime) -> datetime:
    """A moment in Moscow time for /ad: «12», «12:30», «08.11», «08.11 12:00». Returns UTC.

    A time without a date is today's (yesterday's if it has not come yet); a date without a year
    is the latest one not in the future.
    """
    shift = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
    local_now = now.astimezone(UTC) + shift
    date_part, time_part = None, None
    for token in raw.split():
        if "." in token:
            date_part = token
        else:
            time_part = token
    try:
        hour, minute = 0, 0
        if time_part is not None:
            hh, _, mm = time_part.partition(":")
            hour, minute = int(hh), int(mm or 0)
        if date_part is not None:
            day, month = (int(x) for x in date_part.split(".")[:2])
            local = local_now.replace(
                month=month, day=day, hour=hour, minute=minute, second=0, microsecond=0
            )
            if local > local_now:
                local = local.replace(year=local.year - 1)
        elif time_part is not None:
            local = local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if local > local_now:
                local -= timedelta(days=1)
        else:
            raise ValueError
    except ValueError:
        raise GameError(
            "Укажите время по МСК: /ad 12:00, /ad 08.11 12:00 или /ad 08.11. "
            "Расход на рекламу можно дописать в конце: /ad 12:00 1500"
        ) from None
    return local - shift


@dataclass(frozen=True, slots=True)
class AdReport:
    since: datetime
    cost: int | None  # what the ad cost, ₽, if the admin said
    new: int  # real accounts made since `since`
    chose_side: int  # of them: finished the start (picked a league)
    played: int  # of them: at least one finished match
    played3: int  # of them: three matches or more
    came_back: int  # of them: seen again 20 hours or more after the start
    by_referral: int  # of them: came by a friend's link
    by_promo: int  # of them: used a blogger's promo code
    sales: list[tuple[str, int, int]]  # (admin action, buyers, ₽) since `since`, everyone
    new_buyers: int  # new accounts that bought anything by hand
    new_rub: int  # ₽ from them
    stars: int  # Telegram Stars paid since `since`, everyone
    new_stars: int  # of them by the new accounts


async def ad_report(session: AsyncSession, since: datetime, cost: int | None = None) -> AdReport:
    """What the players who came since a moment did, and what they paid. Read-only."""
    from sqlalchemy import func

    from hockey_bot.db.models import AdminAction, Purchase, RewardGrant

    cohort = User.is_bot.is_(False) & (User.created_at >= since)
    new_ids = select(User.id).where(cohort)

    async def count(*where) -> int:
        return int(await session.scalar(select(func.count()).select_from(User).where(*where)) or 0)

    new = await count(cohort)
    chose_side = await count(cohort, User.side.is_not(None))
    played = await count(cohort, User.matches_played >= 1)
    played3 = await count(cohort, User.matches_played >= 3)
    came_back = await count(cohort, User.last_seen_at >= User.created_at + timedelta(hours=20))
    by_referral = await count(cohort, User.referrer_id.is_not(None))
    by_promo = int(
        await session.scalar(
            select(func.count(func.distinct(RewardGrant.user_id))).where(
                RewardGrant.user_id.in_(new_ids),
                RewardGrant.source_key.like("promo:%"),
            )
        )
        or 0
    )
    # the audit row is written before the repeat check, so a buyer counts once per sale kind
    sold = (
        await session.execute(
            select(AdminAction.action, AdminAction.target_user_id)
            .where(AdminAction.action.in_(SALES_RUB), AdminAction.created_at >= since)
            .distinct()
        )
    ).all()
    new_set = set((await session.scalars(new_ids)).all())
    per_action: dict[str, int] = {}
    new_buyers: set[int] = set()
    new_rub = 0
    for action, target in sold:
        per_action[action] = per_action.get(action, 0) + 1
        if target in new_set:
            new_buyers.add(target)
            new_rub += SALES_RUB[action]
    sales = sorted(((a, n, n * SALES_RUB[a]) for a, n in per_action.items()), key=lambda r: -r[2])
    paid_stars = (
        (Purchase.provider == "stars")
        & (Purchase.status == "paid")
        & (Purchase.created_at >= since)
    )
    stars = int(
        await session.scalar(select(func.coalesce(func.sum(Purchase.amount), 0)).where(paid_stars))
        or 0
    )
    new_stars = int(
        await session.scalar(
            select(func.coalesce(func.sum(Purchase.amount), 0)).where(
                paid_stars, Purchase.user_id.in_(new_ids)
            )
        )
        or 0
    )
    return AdReport(
        since=since,
        cost=cost,
        new=new,
        chose_side=chose_side,
        played=played,
        played3=played3,
        came_back=came_back,
        by_referral=by_referral,
        by_promo=by_promo,
        sales=sales,
        new_buyers=len(new_buyers),
        new_rub=new_rub,
        stars=stars,
        new_stars=new_stars,
    )


# --- read-only SQL for the statistics API -------------------------------------------------------

SQL_MAX_ROWS = 1000
SQL_TIMEOUT_MS = 15000


@dataclass(frozen=True, slots=True)
class SqlResult:
    columns: list[str]
    rows: list[list]
    truncated: bool


async def readonly_sql(session: AsyncSession, query: str) -> SqlResult:
    """One SELECT-like statement in a READ ONLY transaction with a timeout; never commits.

    PostgreSQL itself refuses any write in a read-only transaction (also inside a CTE or a
    function), and asyncpg runs one statement per call, so «...; DELETE» is refused too.
    """
    from sqlalchemy import text

    query = query.strip().rstrip(";").strip()
    if not query:
        raise GameError("Пустой запрос.")
    try:  # the session begins a transaction by itself; it is always rolled back
        await session.execute(text("SET TRANSACTION READ ONLY"))
        await session.execute(text(f"SET LOCAL statement_timeout = {SQL_TIMEOUT_MS}"))
        # a query takes the snapshot: after it «SET TRANSACTION READ WRITE» is refused
        await session.execute(text("SELECT 1"))
        result = await session.execute(text(query))
        columns = list(result.keys()) if result.returns_rows else []
        rows = [list(r) for r in result.fetchmany(SQL_MAX_ROWS + 1)] if result.returns_rows else []
    finally:
        await session.rollback()
    return SqlResult(columns, rows[:SQL_MAX_ROWS], len(rows) > SQL_MAX_ROWS)
