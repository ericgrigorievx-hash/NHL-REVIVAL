"""Cards to choose: granting, buying with coins (idempotent) and picking.

There is no chance anywhere (the payment provider allows none). A «pack» row is the right to take
cards yourself: N picks from a collection, optionally up to a base OVR. The player sees every
card before taking it. Pack rows keep their old shape: `contents` lists the cards taken so far,
the row becomes «opened» when all its picks are used.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, Pack, Product, Purchase, User, UserCard
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, add_card
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.ledger import change_coins

COLLECTION_TITLES = {
    "clan_silver": "Кубок кланов · Серебро",
    "clan_patch": "Кубок кланов · Нашивка",
    "clan_rink": "Кубок кланов · Лёд",
    "newyear": "Полночь 2027",
    "make_darkside": "Тёмная сторона льда · @allnw9",
    "make_iceos": "IceOS 98 · naice",
    "make_snowglobe": "Снежный шар · legare29",
    "first_line": "First Line",
    "totw": "Team of the Week",
    "totm": "Team of the Month",
    "prediction_pass": "Prediction Pass",
    "first_ice": "Первый лёд",
    "nhl_make": "FACEOFF Make",
    "newsmaker": "Newsmaker",
    "cap_hit": "Cap Hit",
    "haunted_ice": "Haunted Ice",
    "haunted_ice_legend": "Haunted Ice · Легенда",
    "career": "Зал славы",
    "achievements": "Stardust · Ачивки",
    "steampunk": "Steampunk",
    "steampunk_craft": "Steampunk · Крафт",
    "haunted_ice_exclusive": "Haunted Ice · Эксклюзив",
    "steampunk_exclusive": "Steampunk · Эксклюзив",
    "bashkortostan_exclusive": "Земля Салавата · Эксклюзив",
    "bashkortostan": "Земля Салавата",
    "transfers": "Transfers",
    "promo": "Promo",
    "creator": "Creators",
    "pass_plus": "FACEOFF Pass+",
    "tots": "TOTS Rebirth",
    "tots_exclusive": "TOTS Rebirth · Эксклюзив",
    "hyper": "HYPER",
    "collab": "Collab",
    "live": "LIVE",
    "staff": "Staff",
    "global_series": "Global Series",
    "halloween_king": "Король Хэллоуина",
    "valhalla": "Вальхалла",
    "valhalla_pass": "Вальхалла · Pass+",
    "valhalla_legend": "Вальхалла · Легенда",
    "chat_boost": "Буст чата",
    "elite": "Элита FACEOFF",
    "elite_pick": "Элита FACEOFF",
    "elite_gold": "Элита FACEOFF · 40",
    "elite_crown": "Элита FACEOFF · Корона",
    "neon_crown": "Neon Coast · Корона",
    "neon_wanted": "Neon Coast · Wanted",
    "neon_map": "Neon Coast · Mission Map",
    "neon_loading": "Neon Coast · Loading Screen",
    "neon_drive": "Neon Coast · Night Drive",
    "neon_sunset": "Neon Coast · Sunset",
    "album": "Альбом · Эксклюзив",
}
PACK_PRODUCTS = {
    "standard": "pack_standard_coins",
    "single": "pack_single_coins",
    "pick72": "pack_pick72_coins",
    "pick74": "pack_pick74_coins",
    "pick75": "pack_pick75_coins",
    "totw2": "pack_totw2_coins",
    "totw3": "pack_totw3_coins",
    "totw4": "pack_totw4_coins",
    "totw5": "pack_totw5_coins",
    "totw6": "pack_totw6_coins",
    "totm10": "pack_totm10_coins",
}
SLOTS = ("LW", "C", "RW", "LD", "RD", "G")
FALLBACK = ("Карта на выбор · до 70", 1, "default", 70)  # a fully collected collection


def spec(pack_type: str) -> tuple[str, int, str, int | None]:
    """(title, picks, collection, max base OVR) of a pack type."""
    if pack_type == "cap_hit":  # rows granted before cards became a choice
        pack_type = "pick:cap_hit"
    if pack_type in economy.PICKS:
        return economy.PICKS[pack_type]
    if pack_type.startswith("pick:"):
        col = pack_type[5:]
        return (f"Карта {COLLECTION_TITLES.get(col, col)} на выбор", 1, col, None)
    return FALLBACK


def pack_name(pack_type: str) -> str:
    return spec(pack_type)[0]


async def grant_pack(
    session: AsyncSession, user_id: int, pack_type: str, source_key: str
) -> int | None:
    """Give an unused choice once per (user, source_key). Returns the pack id or None."""
    stmt = (
        insert(Pack)
        .values(user_id=user_id, pack_type=pack_type, source_key=source_key, status="unopened")
        .on_conflict_do_nothing(constraint="uq_pack_source")
        .returning(Pack.id)
    )
    return await session.scalar(stmt)


async def list_unopened(session: AsyncSession, user_id: int) -> list[Pack]:
    return list(
        (
            await session.scalars(
                select(Pack)
                .where(Pack.user_id == user_id, Pack.status == "unopened")
                .order_by(Pack.id)
            )
        ).all()
    )


# Nothing is random: every choice shows the whole list. Bought choices keep their OVR cap; a free
# reward of usual cards grows with the player (up to the weakest card of his line + 1, never above
# economy.FREE_PICK_SOFT_CAP), so free cards stay useful after the first days.
PAID_SOURCES = ("purchase:", "hw:bundle", "sp:bundle", "sp:card", "plusweek:", "admin:")


def full_list(pack: Pack) -> bool:
    return True


def is_free(pack: Pack) -> bool:
    return not (pack.source_key.startswith(PAID_SOURCES) or ":plus:" in pack.source_key)


async def free_cap(session: AsyncSession, user_id: int, max_ovr: int) -> int:
    """OVR cap of a free choice of usual cards: the nominal cap or the line's weakest card + 1."""
    from hockey_bot.db.models import LineupSlot

    weakest = await session.scalar(
        select(func.min(CardTemplate.base_ovr))
        .select_from(LineupSlot)
        .join(UserCard, UserCard.id == LineupSlot.user_card_id)
        .join(CardTemplate, CardTemplate.id == UserCard.template_id)
        .where(LineupSlot.user_id == user_id)
    )
    if weakest is None:
        return max_ovr
    return max(max_ovr, min(int(weakest) + 1, economy.FREE_PICK_SOFT_CAP))


def left(pack: Pack) -> int:
    return spec(pack.pack_type)[1] - len(pack.contents or [])


def cap_hit_sale_state(now: datetime) -> str:
    """soon | on | over for the paid Cap Hit card."""
    start, end = (datetime.fromisoformat(x) for x in economy.CAP_HIT_PACK_SALE)
    if now < start:
        return "soon"
    return "on" if now < end else "over"


def _fits(slot: str, position: str) -> bool:
    return position == slot or (position == "D" and slot in ("LD", "RD"))


async def get_pack(session: AsyncSession, user_id: int, pack_id: int, lock: bool = False) -> Pack:
    stmt = select(Pack).where(Pack.id == pack_id)
    if lock:
        stmt = stmt.with_for_update()
    pack = await session.scalar(stmt)
    if pack is None:
        raise NotFound("Выбор не найден.")
    if pack.user_id != user_id:
        raise Forbidden("Это не ваш выбор.")
    if pack.status != "unopened":
        raise AlreadyDone("Все карты из этого выбора уже взяты.")
    return pack


async def eligible(
    session: AsyncSession, user_id: int, pack: Pack, slot: str | None = None
) -> list[CardTemplate]:
    """Every card this choice allows, best first. The same list for the same state."""
    _, _, col, max_ovr = spec(pack.pack_type)
    for attempt in (0, 1):
        q = select(CardTemplate).where(
            CardTemplate.collection == col,
            CardTemplate.enabled.is_(True),
            CardTemplate.id.not_in([*economy.RETIRED_TEMPLATES, economy.LIVE_FREE]),
        )
        if max_ovr is not None:
            if col == "default" and is_free(pack) and not attempt:
                max_ovr = await free_cap(session, user_id, max_ovr)
            q = q.where(CardTemplate.base_ovr <= max_ovr)
        if col == "first_line":
            user = await session.get(User, user_id)
            if user is not None and user.side:
                q = q.where(CardTemplate.league == user.side)
        suffix = economy.PICK_ID_SUFFIX.get(pack.pack_type)
        if suffix:  # one week of the collection, e.g. TOTW Week 02
            q = q.where(CardTemplate.id.endswith(suffix))
        if col in economy.NO_DUPLICATE_COLLECTIONS:  # only cards the player does not have yet
            owned = select(UserCard.template_id).where(UserCard.user_id == user_id)
            q = q.where(CardTemplate.id.not_in(owned))
        pool = list((await session.scalars(q)).all())
        if pool or attempt:
            break
        _, _, col, max_ovr = FALLBACK  # nothing left to choose: a usual card up to 70
    pool = sorted(pool, key=lambda t: (-t.base_ovr, t.last_name, t.id))
    if slot:
        pool = [t for t in pool if _fits(slot, t.position)]
    return pool


async def pick(
    session: AsyncSession, user_id: int, pack_id: int, template_id: str
) -> tuple[OwnedCard, int]:
    """Take one card of a choice. Returns (the card, picks left)."""
    pack = await get_pack(session, user_id, pack_id, lock=True)
    allowed = {t.id for t in await eligible(session, user_id, pack)}
    if template_id not in allowed:
        raise GameError("Эту карту нельзя взять по этому выбору.")
    card = await add_card(session, user_id, template_id, source=f"pack:{pack.id}")
    pack.contents = [*(pack.contents or []), template_id]
    if left(pack) <= 0:
        pack.status = "opened"
        pack.opened_at = datetime.now(UTC)
    await session.flush()
    return card, left(pack)


@dataclass(frozen=True, slots=True)
class OpenedPack:
    pack_id: int
    pack_type: str
    cards: list[OwnedCard]
    guaranteed_id: int | None = None
    extras: tuple[str, ...] = ()


def promo_for(pack_type: str) -> dict | None:
    """The coin promo (TOTW week or TOTM month) that sells this choice, if any."""
    return next((p for p in economy.promos() if p["kind"] == pack_type), None)


def promo_on(now: datetime, promo: dict | None = None) -> bool:
    promo = promo or economy.TOTW_PROMO
    start, end = (datetime.fromisoformat(x) for x in promo["sale"])
    return start <= now < end


async def promo_bought(session: AsyncSession, user_id: int, promo: dict | None = None) -> int:
    code = PACK_PRODUCTS[(promo or economy.TOTW_PROMO)["kind"]]
    return int(
        await session.scalar(
            select(func.count())
            .select_from(Purchase)
            .where(
                Purchase.user_id == user_id,
                Purchase.product_code == code,
                Purchase.status == "paid",
            )
        )
        or 0
    )


async def _check_promo(session: AsyncSession, user_id: int, promo: dict, now: datetime) -> None:
    """A coin promo: only during its dates and at most `limit` per player."""
    if not promo_on(now, promo):
        raise GameError("Акция не идёт.")
    # the player's row lock makes two quick presses with different keys wait for each other
    await session.execute(select(User.id).where(User.id == user_id).with_for_update())
    if await promo_bought(session, user_id, promo) >= promo["limit"]:
        limit = promo["limit"]
        raise GameError(
            "По акции можно купить только одну карту."
            if limit == 1
            else f"По акции можно купить не больше {limit} карт."
        )


async def buy_pack_with_coins(
    session: AsyncSession, user_id: int, idempotency_key: str, pack_type: str = "standard"
) -> int:
    """Buy a choice for coins. A repeated press with the same key never charges twice."""
    promo = promo_for(pack_type)
    if pack_type in economy.PICK_ID_SUFFIX and promo is None:
        raise GameError("Эта акция уже закончилась.")  # a button of a past TOTW week
    code = PACK_PRODUCTS.get(pack_type)
    product = await session.get(Product, code) if code else None
    if product is None or not product.enabled or product.price_coins is None:
        raise GameError("Магазин сейчас недоступен.")
    if promo is not None:
        await _check_promo(session, user_id, promo, datetime.now(UTC))
    from hockey_bot.game import plus, sales

    amount = plus.price(
        sales.price(product.price_coins, "shop"),
        await plus.is_plus(session, user_id, datetime.now(UTC)),
    )
    key = f"coins:{user_id}:{idempotency_key}"
    stmt = (
        insert(Purchase)
        .values(
            user_id=user_id,
            product_code=product.code,
            provider="coins",
            amount=amount,
            status="pending",
            idempotency_key=key,
        )
        .on_conflict_do_nothing(constraint="uq_purchase_idempotency")
        .returning(Purchase.id)
    )
    purchase_id = await session.scalar(stmt)
    if purchase_id is None:
        raise AlreadyDone("Покупка уже обработана.")
    await change_coins(session, user_id, -amount, "purchase", f"purchase:{purchase_id}")
    pack_id = await grant_pack(session, user_id, pack_type, f"purchase:{purchase_id}")
    purchase = await session.get(Purchase, purchase_id)
    assert purchase is not None and pack_id is not None
    purchase.status = "paid"
    await session.flush()
    return pack_id
