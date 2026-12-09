"""FACEOFF Pass: a 30-level reward track per season; FACEOFF Pass+ is the paid second track.

Pass XP comes from matches, wins, daily trophies, quests and correct predictions. A reached level
only sends a notice; the player takes the rewards with «Забрать» on the pass screen (claim), paid
idempotently (one reward grant per season, track and level).

A season listed in economy.PASS_RULES (season 2 «Вальхалла» on) has its own rules: an XP curve
(fast first levels), bonus levels after 30 without a limit, +XP for the first win of a Moscow
day, a last week with more XP, and runes of the Forge (game/forge.py) with every level. Season 1
keeps its flat 800 XP a level and its rewards.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy import update as sql_update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import LineupSlot, PassProgress, RewardGrant, User, UserCard
from hockey_bot.game import economy, loot, notices, plus
from hockey_bot.game.errors import GameError
from hockey_bot.game.ledger import grant_once

MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)


@dataclass(frozen=True, slots=True)
class PassSeason:
    code: str
    title: str
    starts_at: datetime
    ends_at: datetime

    @property
    def number(self) -> int:
        return int(self.code[1:]) if self.code[1:].isdigit() else 1


def season_at(now: datetime) -> PassSeason | None:
    for code, title, start, end in economy.NHL_PASS_SEASONS:
        s, e = datetime.fromisoformat(start), datetime.fromisoformat(end)
        if s <= now < e:
            return PassSeason(code, title, s, e)
    return None


def rules(code: str) -> dict | None:
    return economy.PASS_RULES.get(code)


def costs(code: str = "s1") -> tuple[int, ...]:
    """XP of each level 1..30 of a season."""
    r = rules(code)
    return r["curve"] if r else (economy.PASS_LEVEL_XP,) * economy.PASS_MAX_LEVEL


def progress(xp: int, code: str = "s1") -> tuple[int, int, int]:
    """(level, XP inside the next level, XP that level needs). Bonus levels count past 30;
    a season without bonus levels stops at 30 with (30, 0, 0)."""
    level, left = 0, max(0, int(xp))
    for cost in costs(code):
        if left < cost:
            return level, left, cost
        left -= cost
        level += 1
    r = rules(code)
    if not r:
        return level, 0, 0
    bonus = r["bonus_xp"]
    return level + left // bonus, left % bonus, bonus


def level_of(xp: int, code: str = "s1") -> int:
    return progress(xp, code)[0]


async def _row(session: AsyncSession, user_id: int, season: PassSeason) -> tuple[int, int]:
    row = (
        await session.execute(  # SQL read: the row may have been updated by an upsert
            select(PassProgress.xp, PassProgress.runes).where(
                PassProgress.user_id == user_id, PassProgress.season == season.code
            )
        )
    ).first()
    return (int(row[0]), int(row[1])) if row else (0, 0)


async def get_xp(session: AsyncSession, user_id: int, season: PassSeason) -> int:
    return (await _row(session, user_id, season))[0]


async def get_runes(session: AsyncSession, user_id: int, season: PassSeason) -> int:
    return (await _row(session, user_id, season))[1]


def final_week(season: PassSeason, now: datetime) -> bool:
    r = rules(season.code)
    return bool(r) and now >= season.ends_at - timedelta(days=r["final_days"])


async def add_xp(
    session: AsyncSession, user: User, amount: int, now: datetime, is_plus: bool | None = None
) -> tuple[int, list[str]]:
    """Add pass XP (FACEOFF+ and the last week of a season give more). Returns (XP added,
    notices about newly reached levels)."""
    season = season_at(now)
    if season is None or amount <= 0:
        return 0, []
    before = level_of(await get_xp(session, user.id, season), season.code)
    if is_plus is None:
        is_plus = await plus.is_plus(session, user.id, now)
    if is_plus:
        amount = round(amount * economy.PLUS_PASS_XP_MULTIPLIER)
    if final_week(season, now):
        amount = round(amount * rules(season.code)["final_mult"])
    stmt = insert(PassProgress).values(user_id=user.id, season=season.code, xp=amount)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[PassProgress.user_id, PassProgress.season],
            set_={"xp": PassProgress.xp + amount, "updated_at": now},
        )
    )
    after = level_of(await get_xp(session, user.id, season), season.code)
    if after <= before:
        return amount, []
    what = "бонусный уровень" if after > economy.PASS_MAX_LEVEL else "уровень"
    return amount, [f"FACEOFF Pass · {what} {after}: награда ждёт, заберите её в «Пассе»"]


async def first_win_bonus(
    session: AsyncSession, user: User, now: datetime, is_plus: bool | None = None
) -> tuple[int, list[str]]:
    """The first rewarded win of a Moscow day: extra pass XP once a day (seasons with rules)."""
    season = season_at(now)
    r = rules(season.code) if season else None
    if not r or not r.get("first_win_xp"):
        return 0, []
    day = (now + MSK).date().isoformat()
    if not await grant_once(session, user.id, f"pass_first_win:{season.code}:{day}"):
        return 0, []
    return await add_xp(session, user, r["first_win_xp"], now, is_plus)


async def add_runes(session: AsyncSession, user_id: int, season: PassSeason, amount: int) -> None:
    stmt = insert(PassProgress).values(user_id=user_id, season=season.code, xp=0, runes=amount)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[PassProgress.user_id, PassProgress.season],
            set_={"runes": PassProgress.runes + amount},
        )
    )


def pass_key(season: PassSeason) -> str:
    return f"passplus:{season.code}"


async def has_pass(session: AsyncSession, user_id: int, season: PassSeason) -> bool:
    """FACEOFF Pass+ bought alone for this season (given by an admin)."""
    found = await session.scalar(
        select(RewardGrant.id).where(
            RewardGrant.user_id == user_id, RewardGrant.source_key == pass_key(season)
        )
    )
    return found is not None


async def grant_pass(session: AsyncSession, user_id: int, now: datetime, payload: dict) -> bool:
    """Open the Pass+ track of the current season for a player. False if he has it already."""
    season = season_at(now)
    if season is None:
        raise GameError("Сейчас нет сезона FACEOFF Pass.")
    if not await grant_once(session, user_id, pass_key(season), payload):
        return False
    await notices.push(session, user_id, "pass_given", season=season.code)
    return True


async def boost(session: AsyncSession, user_id: int, now: datetime, payload: dict) -> int:
    """«Рывок»: FACEOFF Pass+ of the season and economy.PASS_BOOST_LEVELS levels at once (XP of
    those levels by the curve, from where the player is; no multipliers). Once a season.
    Returns the levels added, 0 if the player had it already."""
    season = season_at(now)
    if season is None or rules(season.code) is None:
        raise GameError("«Рывок» продаётся только в сезоне «Вальхалла» и позже.")
    if not await grant_once(session, user_id, f"passboost:{season.code}", payload):
        return 0
    await grant_once(session, user_id, pass_key(season), payload)  # Pass+ itself, if not yet
    level = level_of(await get_xp(session, user_id, season), season.code)
    curve, bonus = costs(season.code), rules(season.code)["bonus_xp"]
    # the XP of the next levels: the progress inside the current level is kept
    add = sum(
        curve[lvl - 1] if lvl <= len(curve) else bonus
        for lvl in range(level + 1, level + 1 + economy.PASS_BOOST_LEVELS)
    )
    stmt = insert(PassProgress).values(user_id=user_id, season=season.code, xp=add)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[PassProgress.user_id, PassProgress.season],
            set_={"xp": PassProgress.xp + add, "updated_at": now},
        )
    )
    await notices.push(session, user_id, "pass_given", season=season.code)
    return economy.PASS_BOOST_LEVELS


async def paid_track(session: AsyncSession, user_id: int, now: datetime, is_plus: bool) -> bool:
    """The Pass+ track is open with FACEOFF+ or with Pass+ bought alone."""
    season = season_at(now)
    return is_plus or (season is not None and await has_pass(session, user_id, season))


async def pending(
    session: AsyncSession, user_id: int, now: datetime, is_plus: bool | None = None
) -> list[tuple[int, str]]:
    """Reached levels whose rewards were not taken yet: (level, track)."""
    season = season_at(now)
    if season is None:
        return []
    if is_plus is None:
        is_plus = await plus.is_plus(session, user_id, now)
    is_plus = await paid_track(session, user_id, now, is_plus)
    level = level_of(await get_xp(session, user_id, season), season.code)
    taken = set(
        (
            await session.scalars(
                select(RewardGrant.source_key).where(
                    RewardGrant.user_id == user_id,
                    RewardGrant.source_key.like(f"npass:{season.code}:%"),
                )
            )
        ).all()
    )
    tracks = ("free", "plus") if is_plus else ("free",)
    return [
        (lvl, track)
        for lvl in range(1, level + 1)
        for track in tracks
        if f"npass:{season.code}:{track}:{lvl}" not in taken
    ]


async def _give(
    session: AsyncSession, user: User, kind: str, value: object, key: str, season: PassSeason
):
    if kind == "card" and value == "season":
        value = economy.SEASON_COLLECTION.get(season.code, "first_ice")
    if kind == "lineup_xp":
        ids = (
            await session.scalars(
                select(LineupSlot.user_card_id).where(LineupSlot.user_id == user.id)
            )
        ).all()
        await session.execute(
            sql_update(UserCard)
            .where(UserCard.user_id == user.id, UserCard.id.in_(ids))
            .values(xp=UserCard.xp + int(value))
        )
        return f"+{value} опыта карточкам звена"
    if kind == "runes":
        await add_runes(session, user.id, season, int(value))
        return f"{value} рун Кузни"
    if kind == "theme":
        from hockey_bot.game import themes

        await themes.grant(session, user.id, str(value), f"pass:{season.code}")
        return f"оформление «{themes.THEMES[str(value)][0]}»"
    reward = await loot.grant(session, user, kind, value, key, random.SystemRandom())
    return reward.text if reward else None


async def claim(
    session: AsyncSession, user: User, now: datetime, is_plus: bool | None = None
) -> list[str]:
    season = season_at(now)
    if season is None:
        return []
    if is_plus is None:
        is_plus = await plus.is_plus(session, user.id, now)
    is_plus = await paid_track(session, user.id, now, is_plus)
    level = level_of(await get_xp(session, user.id, season), season.code)
    texts = []
    tracks = ("free", "plus") if is_plus else ("free",)
    for lvl in range(1, level + 1):
        for track in tracks:
            key = f"npass:{season.code}:{track}:{lvl}"
            if not await grant_once(session, user.id, key, {"level": lvl}):
                continue
            got = []
            for i, (kind, value) in enumerate(economy.pass_rewards(track, lvl, season.code)):
                text = await _give(
                    session, user, kind, value, key if i == 0 else f"{key}:{i}", season
                )
                if text:
                    got.append(text)
            if got:
                label = "FACEOFF Pass+" if track == "plus" else "FACEOFF Pass"
                what = "бонусный уровень" if lvl > economy.PASS_MAX_LEVEL else "уровень"
                texts.append(f"{label} · {what} {lvl}: {', '.join(got)}")
    return texts


TEMPLATE_NAMES = {
    "make_darkside:NHL_PHILADELPHIA_39_MICHKOV": "Мичков · Тёмная сторона льда",
    "make_darkside:NHL_MINNESOTA_97_KAPRIZOV": "Капризов · Тёмная сторона льда",
    "make_darkside:NHL_TAMPA_BAY_86_KUCHEROV": "Кучеров · Тёмная сторона льда",
    "pass_plus:NHL_VANCOUVER_6_BOESER": "Бёзер 77 · эксклюзив",
    "pass_plus:NHL_DALLAS_24_HINTZ": "Хинц 78 · эксклюзив",
    "pass_plus:NHL_TORONTO_91_TAVARES": "Таварес 80 · карта сезона",
    "valhalla_pass:NHL_VANCOUVER_40_PETTERSSON": "Петтерссон 77 · эксклюзив",
    "valhalla_pass:NHL_BUFFALO_26_DAHLIN": "Далин 78 · эксклюзив",
    "valhalla_pass:NHL_DALLAS_96_RANTANEN": "Рантанен 80 · карта сезона",
}


def reward_label(kind: str, value: object) -> str:
    if kind == "coins":
        return f"{value} монет"
    if kind == "pack":
        from hockey_bot.game.packs import pack_name

        return pack_name(str(value))
    if kind == "lineup_xp":
        return f"+{value} опыта звену"
    if kind == "runes":
        return f"{value} рун"
    if kind == "theme":
        return "оформление"
    if kind == "template":
        return TEMPLATE_NAMES.get(value[0], "эксклюзивная карта")
    if kind == "card" and value == "totw":
        return "Карта TOTW на выбор"
    if kind == "card" and value == "valhalla":
        return "Карта Вальхаллы на выбор"
    if kind == "card" and str(value).startswith("make_"):
        from hockey_bot.game.packs import COLLECTION_TITLES

        return "Карта на выбор · " + COLLECTION_TITLES.get(str(value), str(value))
    return "Карта «Первый лёд»"


def rewards_label(rewards: list[tuple[str, object]]) -> str:
    """The rewards of a level for the screen; runes are counted apart and left out."""
    shown = [reward_label(k, v) for k, v in rewards if k != "runes"]
    return " + ".join(shown) if shown else "—"


@dataclass(slots=True)
class PassView:
    season: PassSeason | None
    xp: int
    level: int
    in_level: int
    is_plus: bool
    plus_until: datetime | None
    upcoming: list[tuple[int, str, str]]  # level, free reward, plus reward
    pending: int = 0  # reached levels × tracks waiting for «Забрать»
    need: int = economy.PASS_LEVEL_XP  # XP of the level being earned (0 at the top of season 1)
    runes: int = 0
    final_week: bool = False
    has_rules: bool = field(default=False)


async def view(session: AsyncSession, user_id: int, now: datetime) -> PassView:
    season = season_at(now)
    until = await plus.active_until(session, user_id, now)
    if season is None:
        return PassView(None, 0, 0, 0, until is not None, until, [])
    xp, runes = await _row(session, user_id, season)
    level, in_level, need = progress(xp, season.code)
    has_rules = rules(season.code) is not None
    if has_rules:
        first = level + 1
    else:
        first = max(1, min(level + 1, economy.PASS_MAX_LEVEL - 4))
    upcoming = [
        (
            lvl,
            rewards_label(economy.pass_rewards("free", lvl, season.code)),
            rewards_label(economy.pass_rewards("plus", lvl, season.code)),
        )
        for lvl in range(first, first + 5)
    ]
    paid = await paid_track(session, user_id, now, until is not None)
    waiting = len(await pending(session, user_id, now, paid))
    return PassView(
        season,
        xp,
        level,
        in_level,
        paid,
        until,
        upcoming,
        waiting,
        need,
        runes,
        final_week(season, now),
        has_rules,
    )


async def claimed_plus_levels(session: AsyncSession, user_id: int, season: PassSeason) -> int:
    keys = (
        await session.scalars(
            select(RewardGrant.source_key).where(
                RewardGrant.user_id == user_id,
                RewardGrant.source_key.like(f"npass:{season.code}:plus:%"),
            )
        )
    ).all()
    return len(keys)
