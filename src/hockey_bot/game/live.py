"""LIVE cards: the level of the card is the form of the real player.

economy.LIVE_CARDS lists them with the player's id at the source. The form is the player's points
in his last LIVE_FORM_GAMES games (wins for a goalie), up to +LIVE_MAX_FORM:
- NHL: the game log of api-web.nhle.com (one row per game, newest first);
- KHL: the mobile API has season totals only, so the sync keeps snapshots «games -> points» in
  AppSetting «live:form» and takes the difference to the snapshot LIVE_FORM_GAMES games ago.
  Until that snapshot exists the form is the season average over LIVE_FORM_GAMES games.

bot/realsync.py fetches the sources (network stays out of game/), `update` stores the form and sets
user_cards.level of every LIVE card in one UPDATE per card. Coins and card XP never upgrade a LIVE
card (cards.upgrade_card refuses). Every player takes economy.LIVE_FREE once (grant_once
«live:take»), under the player's row lock.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, CardTemplate, RewardGrant, UserCard
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, add_card
from hockey_bot.game.errors import AlreadyDone, NotEnoughCoins, NotFound
from hockey_bot.game.ledger import change_coins, grant_once, lock_user

STATE_KEY = "live:form"
NHL_LOG_URL = "https://api-web.nhle.com/v1/player/{id}/game-log/now"
KHL_TEAM_URL = "https://khl.api.webcaster.pro/api/khl_mobile/players_v2.json?q[team_id_eq]={team}"
KEEP_SNAPSHOTS = 12


def is_open(now: datetime | None = None) -> bool:
    return (now or datetime.now(UTC)) >= datetime.fromisoformat(economy.LIVE_START)


def _clamp(value: int) -> int:
    return max(0, min(economy.LIVE_MAX_FORM, int(value)))


def nhl_form(log: dict[str, Any], goalie: bool) -> int:
    games = (log.get("gameLog") or [])[: economy.LIVE_FORM_GAMES]
    if goalie:
        return _clamp(sum(1 for g in games if g.get("decision") == "W"))
    return _clamp(sum(int(g.get("points") or 0) for g in games))


def khl_totals(player: dict[str, Any], goalie: bool) -> tuple[int, int]:
    """(games, points) of a KHL mobile API player row; wins instead of points for a goalie."""
    stats = {s.get("id"): s.get("val") for s in (player.get("stats") or [])}
    return int(stats.get("gp") or 0), int(stats.get("w" if goalie else "pts") or 0)


def khl_form(snapshots: dict[str, int], games: int, value: int) -> int:
    before = snapshots.get(str(games - economy.LIVE_FORM_GAMES))
    if before is not None:
        return _clamp(value - before)
    if games <= 0:
        return 0
    return _clamp(round(value / games * economy.LIVE_FORM_GAMES))


async def load_state(session: AsyncSession) -> dict[str, Any]:
    row = await session.get(AppSetting, STATE_KEY)
    value = dict(row.value) if row is not None else {}
    value.setdefault("form", {})
    value.setdefault("khl", {})
    return value


async def form_of(session: AsyncSession, template_id: str) -> int:
    return int((await load_state(session))["form"].get(template_id, 0))


async def goalies(session: AsyncSession) -> set[str]:
    return set(
        (
            await session.scalars(
                select(CardTemplate.id).where(
                    CardTemplate.id.in_(list(economy.LIVE_CARDS)), CardTemplate.position == "G"
                )
            )
        ).all()
    )


async def update_form(
    session: AsyncSession,
    nhl_logs: dict[str, dict[str, Any]],
    khl_players: dict[str, dict[str, Any]],
) -> dict[str, int]:
    """Store the new form from the fetched sources and level the cards. Missing sources keep
    their old form. Returns template -> form for the cards that were updated."""
    state = await load_state(session)
    keepers = await goalies(session)
    fresh: dict[str, int] = {}
    for tpl, log in nhl_logs.items():
        fresh[tpl] = nhl_form(log, tpl in keepers)
    for tpl, player in khl_players.items():
        games, value = khl_totals(player, tpl in keepers)
        snaps = {k: int(v) for k, v in state["khl"].get(tpl, {}).items()}
        snaps[str(games)] = value
        state["khl"][tpl] = dict(sorted(snaps.items(), key=lambda kv: int(kv[0]))[-KEEP_SNAPSHOTS:])
        fresh[tpl] = khl_form(snaps, games, value)
    state["form"].update(fresh)
    stmt = insert(AppSetting).values(key=STATE_KEY, value=state)
    stmt = stmt.on_conflict_do_update(
        index_elements=[AppSetting.key], set_={"value": stmt.excluded.value}
    )
    await session.execute(stmt)
    await level_cards(session, state["form"])
    return fresh


async def level_cards(session: AsyncSession, forms: dict[str, int]) -> None:
    for tpl, form in forms.items():
        await session.execute(
            update(UserCard)
            .where(UserCard.template_id == tpl, UserCard.level != form)
            .values(level=form)
            .execution_options(synchronize_session=False)
        )


async def free_ready(session: AsyncSession, user_id: int, now: datetime | None = None) -> bool:
    if not is_open(now):
        return False
    tpl = await session.get(CardTemplate, economy.LIVE_FREE)
    if tpl is None or not tpl.enabled:
        return False
    taken = await session.scalar(
        select(RewardGrant.id).where(
            RewardGrant.user_id == user_id, RewardGrant.source_key == "live:take"
        )
    )
    return taken is None


async def take_free(session: AsyncSession, user_id: int) -> OwnedCard:
    tpl = await session.get(CardTemplate, economy.LIVE_FREE)
    if tpl is None or not tpl.enabled or not is_open():
        raise NotFound("Такой карты нет.")
    await lock_user(session, user_id)
    if not await grant_once(session, user_id, "live:take"):
        raise AlreadyDone("Эта карта у вас уже есть.")
    return await add_card(session, user_id, economy.LIVE_FREE, source="live")


def _msk_day(now: datetime) -> date:
    return (now + timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)).date()


def shop_price(base_ovr: int) -> int:
    prices = economy.LIVE_SHOP_PRICE
    return prices.get(
        base_ovr, prices[max(prices)] if base_ovr > max(prices) else prices[min(prices)]
    )


async def daily(session: AsyncSession, now: datetime) -> CardTemplate | None:
    """«LIVE карта дня»: a fixed rotation over the LIVE cards, the same for everyone."""
    if not is_open(now):
        return None
    pool = list(
        (
            await session.scalars(
                select(CardTemplate)
                .where(
                    CardTemplate.collection == "live",
                    CardTemplate.enabled.is_(True),
                    CardTemplate.id.not_in(economy.LIVE_EXCLUSIVE),
                )
                .order_by(CardTemplate.id)
            )
        ).all()
    )
    if not pool:
        return None
    digest = hashlib.sha256(f"shop:live:{_msk_day(now).isoformat()}".encode()).digest()
    return pool[int.from_bytes(digest[:8], "big") % len(pool)]


def daily_key(now: datetime) -> str:
    return f"shop:{_msk_day(now).isoformat()}:live"


async def daily_bought(session: AsyncSession, user_id: int, now: datetime) -> bool:
    return (
        await session.scalar(
            select(RewardGrant.id).where(
                RewardGrant.user_id == user_id, RewardGrant.source_key == daily_key(now)
            )
        )
    ) is not None


async def buy_daily(session: AsyncSession, user_id: int, now: datetime) -> tuple[OwnedCard, int]:
    """Buy the LIVE card of the day (once a day). The card and the price were on the screen."""
    from hockey_bot.game import sales

    tpl = await daily(session, now)
    if tpl is None:
        raise NotFound("Сегодня LIVE-карты нет.")
    await lock_user(session, user_id)
    key = daily_key(now)
    if not await grant_once(session, user_id, key, {"template": tpl.id}):
        raise AlreadyDone("LIVE-карту дня вы уже купили. Новая в 00:00 МСК.")
    price = sales.price(shop_price(tpl.base_ovr), "shop", now)
    try:
        await change_coins(session, user_id, -price, "shop_card", key)
    except NotEnoughCoins:
        raise NotEnoughCoins(f"LIVE-карта дня стоит {price} монет.") from None
    return await add_card(session, user_id, tpl.id, source="shop:live"), price
