"""All★Star «Переезд из ICE Cards».

A player gives one of his ICE Cards cards to our account in ICE (nothing is automated on the ICE
side) and files a claim here: the rarity, the player's name and OVR. A moderator checks the card
came and accepts or rejects the claim. An accepted claim gives one All★Star card of the player's
choice, only among the cards of its tier he does not own yet; when he owns the whole tier, the
next tier down; when he owns that too, ALLSTAR_FALLBACK_COINS coins. The card is given only after
ALLSTAR_MIN_MATCHES rewarded ranked matches: until then the claim waits and the choice comes by
itself after the last of them (RaceSync-like loop in bot/allstar_sync.py).

Every change of a claim's status is one UPDATE ... WHERE status = 'pending', so two moderators
pressing at once decide it once; the reward is granted under grant_once("allstar:<claim id>").
Personal messages go through the notices outbox (written in the same transaction).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import (
    AllstarClaim,
    AllstarLog,
    CardTemplate,
    Match,
    RewardGrant,
    User,
    UserCard,
)
from hockey_bot.game import economy, notices
from hockey_bot.game.cards import add_card
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.ledger import change_coins, grant_once
from hockey_bot.paths import project_root

COLLECTION = "allstar"
TIER_TITLES = {"rus": "RUS Stars", "world": "World Stars", "ural": "Ural Stars", "u23": "U23 Stars"}


def _t(value: str) -> datetime:
    return datetime.fromisoformat(value)


START = _t(economy.ALLSTAR_START)
END = _t(economy.ALLSTAR_END)


def is_active(now: datetime) -> bool:
    return START <= now <= END


def number(claim_id: int) -> str:
    return f"AS-{claim_id:04d}"


def tier_of(template_id: str) -> str:
    """allstar:RUS_RADULOV -> rus"""
    return template_id.split(":", 1)[1].split("_", 1)[0].lower()


# --- the series: data/allstar_cards.json, imported on every start ------------------------------


def load_seed() -> list[dict]:
    path = project_root() / "data" / economy.ALLSTAR_CARDS_FILE
    return json.loads(path.read_text(encoding="utf-8"))["cards"]


async def sync_cards(session: AsyncSession, cards: list[dict] | None = None) -> int:
    """Upsert the 12 cards (idempotent). Never in packs; untradable through TRADE_LOCKED."""
    cards = cards if cards is not None else load_seed()
    rows = [
        {
            "id": c["id"],
            "collection": COLLECTION,
            "league": c["league"],
            "club": c["club"],
            "club_ru": c["club_ru"],
            "first_name": c["first_name"],
            "last_name": c["last_name"],
            "number": c.get("number"),
            "position": c["position"],
            "base_ovr": c["base_ovr"],
            "stats": c["stats"],
            "has_photo": bool(c.get("image")),
            "images": {"archive": "season_cards", "files": []},
            "in_packs": False,
            "enabled": True,
        }
        for c in cards
    ]
    if not rows:
        return 0
    stmt = insert(CardTemplate).values(rows)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[CardTemplate.id],
            set_={k: stmt.excluded[k] for k in rows[0] if k != "id"} | {"updated_at": func.now()},
        )
    )
    return len(rows)


async def series(session: AsyncSession) -> list[CardTemplate]:
    order = {t: i for i, t in enumerate(TIER_TITLES)}
    rows = (
        await session.scalars(select(CardTemplate).where(CardTemplate.collection == COLLECTION))
    ).all()
    return sorted(rows, key=lambda t: (order.get(tier_of(t.id), 9), -t.base_ovr, t.id))


# --- matches -----------------------------------------------------------------------------------


async def ranked_matches(session: AsyncSession, user_id: int, since: datetime | None = None) -> int:
    """Rewarded ranked matches of a player (the ones that paid a match reward)."""
    query = (
        select(func.count())
        .select_from(RewardGrant)
        .join(Match, RewardGrant.source_key == func.concat("match:", Match.id))
        .where(RewardGrant.user_id == user_id, Match.mode == "ranked")
    )
    if since is not None:
        query = query.where(RewardGrant.created_at >= since)
    return int(await session.scalar(query) or 0)


# --- claims of a player ------------------------------------------------------------------------


_OVR = re.compile(r"(\d{1,3})\s*$")


def parse_card(text: str) -> tuple[str, int]:
    """«Овечкин 98» -> ("Овечкин", 98). The OVR is the number at the end."""
    text = " ".join((text or "").split())
    found = _OVR.search(text)
    if not found:
        raise GameError("Напишите имя игрока и OVR одним сообщением, например: Овечкин 98")
    ovr = int(found.group(1))
    name = text[: found.start()].strip(" ,—-:")
    if not 1 <= ovr <= 99:
        raise GameError("OVR — число от 1 до 99.")
    if not 2 <= len(name) <= 64:
        raise GameError("Напишите имя игрока и OVR одним сообщением, например: Овечкин 98")
    return name, ovr


@dataclass(frozen=True, slots=True)
class Limits:
    open: int
    accepted: int
    accepted_top: int


async def limits(session: AsyncSession, user_id: int) -> Limits:
    rows = (
        await session.execute(
            select(AllstarClaim.status, AllstarClaim.rarity, func.count())
            .where(
                AllstarClaim.user_id == user_id,
                AllstarClaim.status.in_(("pending", "accepted")),
            )
            .group_by(AllstarClaim.status, AllstarClaim.rarity)
        )
    ).all()
    return Limits(
        open=sum(n for s, _, n in rows if s == "pending"),
        accepted=sum(n for s, _, n in rows if s == "accepted"),
        accepted_top=sum(n for s, r, n in rows if s == "accepted" and r == "top"),
    )


def check_new(lim: Limits, rarity: str, pending_top: int = 0) -> None:
    if lim.accepted >= economy.ALLSTAR_MAX_ACCEPTED:
        raise Forbidden(
            f"У вас уже {economy.ALLSTAR_MAX_ACCEPTED} принятые заявки — это максимум за акцию."
        )
    if lim.open >= economy.ALLSTAR_MAX_OPEN:
        raise Forbidden(
            f"Открытых заявок уже {economy.ALLSTAR_MAX_OPEN}. Дождитесь решения по ним."
        )
    if lim.open + lim.accepted >= economy.ALLSTAR_MAX_ACCEPTED:
        raise Forbidden(
            f"Принять можно не больше {economy.ALLSTAR_MAX_ACCEPTED} заявок за акцию, "
            "а у вас уже столько открытых и принятых. Дождитесь решения по открытым."
        )
    if rarity == "top" and lim.accepted_top + pending_top >= economy.ALLSTAR_MAX_TOP:
        raise Forbidden("Карту 98–99 можно перегнать только одну за акцию.")


async def _log(session: AsyncSession, claim_id: int, actor: int | None, action: str, note=None):
    session.add(AllstarLog(claim_id=claim_id, actor_tg=actor, action=action, note=note))


async def create(
    session: AsyncSession, user: User, rarity: str, text: str, now: datetime
) -> AllstarClaim:
    if not is_active(now):
        raise Forbidden("Акция All★Star сейчас не идёт.")
    if rarity not in economy.ALLSTAR_RATES:
        raise GameError("Выберите редкость карты кнопкой.")
    name, ovr = parse_card(text)
    if rarity == "top" and ovr not in economy.ALLSTAR_TOP_OVR:
        raise GameError("Для этой редкости нужна карта ICE с OVR 98 или 99.")
    # one claim at a time per player: the limits are counted under his row lock
    await session.get(User, user.id, with_for_update=True)
    pending_top = int(
        await session.scalar(
            select(func.count()).where(
                AllstarClaim.user_id == user.id,
                AllstarClaim.status == "pending",
                AllstarClaim.rarity == "top",
            )
        )
        or 0
    )
    check_new(await limits(session, user.id), rarity, pending_top)
    claim = AllstarClaim(user_id=user.id, rarity=rarity, ice_card=name[:64], ice_ovr=ovr)
    session.add(claim)
    await session.flush()
    await _log(session, claim.id, user.tg_id, "created", f"{rarity} {name} {ovr}")
    return claim


async def of_user(session: AsyncSession, user_id: int) -> list[AllstarClaim]:
    return list(
        (
            await session.scalars(
                select(AllstarClaim)
                .where(AllstarClaim.user_id == user_id)
                .order_by(AllstarClaim.id.desc())
                .limit(10)
            )
        ).all()
    )


# --- the reward --------------------------------------------------------------------------------


async def options(session: AsyncSession, claim: AllstarClaim) -> list[CardTemplate]:
    """Cards the player may choose: the claim's tier minus the cards he has, else one tier lower,
    and so on. Empty: he has every card he could get (he gets coins instead)."""
    owned = set(
        (
            await session.scalars(
                select(UserCard.template_id).where(
                    UserCard.user_id == claim.user_id, UserCard.template_id.like("allstar:%")
                )
            )
        ).all()
    )
    cards = await series(session)
    tiers = economy.ALLSTAR_RATES[claim.rarity][1]
    order = list(economy.ALLSTAR_TIER_ORDER)
    start = next(i for i, group in enumerate(order) if set(tiers) <= set(group))
    for group in order[start:]:
        free = [c for c in cards if tier_of(c.id) in group and c.id not in owned]
        if free:
            return free
    return []


async def _offer(session: AsyncSession, claim: AllstarClaim) -> None:
    """The player has his matches: send the choice, or coins if he owns everything."""
    if await options(session, claim):
        claim.reward = "offered"
        await notices.push(session, claim.user_id, "as_offer", claim_id=claim.id)
        return
    coins = economy.ALLSTAR_FALLBACK_COINS
    if await grant_once(session, claim.user_id, f"allstar:{claim.id}", {"coins": coins}):
        await change_coins(session, claim.user_id, coins, "allstar", f"allstar:{claim.id}:coins")
        claim.granted_coins = coins
    claim.reward = "granted"
    await notices.push(session, claim.user_id, "as_coins", claim_id=claim.id, coins=coins)
    await _log(session, claim.id, None, "granted", f"{coins} coins")


async def decide(
    session: AsyncSession,
    claim_id: int,
    moderator_tg: int,
    accept: bool,
    reason: str | None,
    now: datetime,
) -> AllstarClaim:
    """Accept or reject a pending claim, once. A second press (or a second moderator) gets
    AlreadyDone and changes nothing."""
    claim = await session.get(AllstarClaim, claim_id)
    if claim is None:
        raise NotFound("Заявка не найдена.")
    if accept:
        await session.get(User, claim.user_id, with_for_update=True)
        lim = await limits(session, claim.user_id)
        if lim.accepted >= economy.ALLSTAR_MAX_ACCEPTED or (
            claim.rarity == "top" and lim.accepted_top >= economy.ALLSTAR_MAX_TOP
        ):
            raise Forbidden("У игрока уже лимит принятых заявок — отклоните с причиной «лимит».")
    status = "accepted" if accept else "rejected"
    done = await session.execute(
        update(AllstarClaim)
        .where(AllstarClaim.id == claim_id, AllstarClaim.status == "pending")
        .values(status=status, reason=reason, decided_by=moderator_tg, decided_at=now)
        .returning(AllstarClaim.id)
    )
    if done.first() is None:
        await session.refresh(claim)
        raise AlreadyDone(f"Заявка {number(claim_id)} уже обработана: {claim.status}.")
    await session.refresh(claim)
    await _log(session, claim.id, moderator_tg, status, reason)
    if not accept:
        await notices.push(session, claim.user_id, "as_rejected", claim_id=claim.id)
        return claim
    if await ranked_matches(session, claim.user_id) >= economy.ALLSTAR_MIN_MATCHES:
        await _offer(session, claim)
    else:
        claim.reward = "waiting"
        await notices.push(session, claim.user_id, "as_wait", claim_id=claim.id)
    await session.flush()
    return claim


async def pick(
    session: AsyncSession, user: User, claim_id: int, template_id: str, now: datetime
) -> CardTemplate:
    claim = await session.get(AllstarClaim, claim_id, with_for_update=True)
    if claim is None or claim.user_id != user.id:
        raise NotFound("Заявка не найдена.")
    if claim.reward == "granted":
        raise AlreadyDone("Карта по этой заявке уже получена.")
    if claim.status != "accepted" or claim.reward != "offered":
        raise Forbidden("Эта заявка ещё не принята.")
    allowed = {c.id: c for c in await options(session, claim)}
    if template_id not in allowed:
        raise GameError("Эту карту выбрать нельзя — выберите другую.")
    if not await grant_once(session, user.id, f"allstar:{claim.id}", {"template": template_id}):
        raise AlreadyDone("Карта по этой заявке уже получена.")
    await add_card(session, user.id, template_id, source=f"allstar:{claim.id}")
    claim.reward = "granted"
    claim.granted_template_id = template_id
    await _log(session, claim.id, user.tg_id, "granted", template_id)
    await session.flush()
    return allowed[template_id]


# --- background: expiry, waiting rewards, moderators' digest ------------------------------------


async def expire(session: AsyncSession, now: datetime) -> int:
    cutoff = now - timedelta(hours=economy.ALLSTAR_EXPIRE_HOURS)
    ids = (
        await session.scalars(
            update(AllstarClaim)
            .where(AllstarClaim.status == "pending", AllstarClaim.created_at < cutoff)
            .values(status="expired", decided_at=now)
            .returning(AllstarClaim.id)
        )
    ).all()
    for claim_id in ids:
        claim = await session.get(AllstarClaim, claim_id)
        await _log(session, claim_id, None, "expired")
        await notices.push(session, claim.user_id, "as_expired", claim_id=claim_id)
    return len(ids)


async def release_waiting(session: AsyncSession) -> int:
    """Accepted claims waiting for matches: offer the card once the player has played enough."""
    claims = (
        await session.scalars(
            select(AllstarClaim)
            .where(AllstarClaim.status == "accepted", AllstarClaim.reward == "waiting")
            .with_for_update(skip_locked=True)
        )
    ).all()
    released = 0
    for claim in claims:
        if await ranked_matches(session, claim.user_id) >= economy.ALLSTAR_MIN_MATCHES:
            await _offer(session, claim)
            await _log(session, claim.id, None, "released")
            released += 1
    return released


async def take_new(session: AsyncSession, now: datetime) -> int:
    """New pending claims the moderators were not told about yet; marks them told."""
    ids = (
        await session.scalars(
            update(AllstarClaim)
            .where(AllstarClaim.status == "pending", AllstarClaim.notified_at.is_(None))
            .values(notified_at=now)
            .returning(AllstarClaim.id)
        )
    ).all()
    return len(ids)


# --- moderators ---------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class QueueRow:
    claim: AllstarClaim
    name: str
    tg_id: int
    matches: int


async def queue(session: AsyncSession, limit: int = 10) -> tuple[list[QueueRow], int]:
    """The oldest pending claims (what to check first) and how many are pending in all."""
    total = int(
        await session.scalar(select(func.count()).where(AllstarClaim.status == "pending")) or 0
    )
    rows = (
        await session.execute(
            select(AllstarClaim, User)
            .join(User, User.id == AllstarClaim.user_id)
            .where(AllstarClaim.status == "pending")
            .order_by(AllstarClaim.id)
            .limit(limit)
        )
    ).all()
    out = []
    for claim, user in rows:
        out.append(
            QueueRow(claim, user.display_name, user.tg_id, await ranked_matches(session, user.id))
        )
    return out, total


@dataclass(frozen=True, slots=True)
class Stats:
    claims: int
    accepted: int
    rejected: int
    expired: int
    pending: int
    by_tier: dict[str, int]
    coins: int
    players: int
    players_ready: int  # of them with ALLSTAR_MIN_MATCHES matches
    retained: int  # accepted players with ALLSTAR_RETAINED_MATCHES matches after their move


async def stats(session: AsyncSession) -> Stats:
    counts = dict(
        (
            await session.execute(
                select(AllstarClaim.status, func.count()).group_by(AllstarClaim.status)
            )
        ).all()
    )
    granted = (
        await session.scalars(
            select(AllstarClaim.granted_template_id).where(
                AllstarClaim.granted_template_id.is_not(None)
            )
        )
    ).all()
    by_tier = {t: 0 for t in TIER_TITLES}
    for template_id in granted:
        by_tier[tier_of(template_id)] = by_tier.get(tier_of(template_id), 0) + 1
    coins = int(
        await session.scalar(select(func.count()).where(AllstarClaim.granted_coins.is_not(None)))
        or 0
    )
    players = (await session.scalars(select(AllstarClaim.user_id).distinct())).all()
    ready = 0
    for uid in players:
        if await ranked_matches(session, uid) >= economy.ALLSTAR_MIN_MATCHES:
            ready += 1
    moved = (
        await session.execute(
            select(AllstarClaim.user_id, func.min(AllstarClaim.decided_at))
            .where(AllstarClaim.status == "accepted")
            .group_by(AllstarClaim.user_id)
        )
    ).all()
    retained = 0
    for uid, since in moved:
        if await ranked_matches(session, uid, since) >= economy.ALLSTAR_RETAINED_MATCHES:
            retained += 1
    return Stats(
        claims=sum(counts.values()),
        accepted=counts.get("accepted", 0),
        rejected=counts.get("rejected", 0),
        expired=counts.get("expired", 0),
        pending=counts.get("pending", 0),
        by_tier=by_tier,
        coins=coins,
        players=len(players),
        players_ready=ready,
        retained=retained,
    )


# --- text input: the player's card, a moderator's own reason ------------------------------------

INPUT_MINUTES = 10


async def wait_text(session: AsyncSession, key: str, value: dict, now: datetime) -> None:
    """The next text message of this person answers a question (`key`: allstar:card:<user id>
    or allstar:reason:<moderator tg id>)."""
    from hockey_bot.db.models import AppSetting

    value = value | {"at": now.isoformat()}
    stmt = insert(AppSetting).values(key=key, value=value)
    await session.execute(
        stmt.on_conflict_do_update(index_elements=["key"], set_={"value": stmt.excluded.value})
    )


async def waiting_text(session: AsyncSession, key: str, now: datetime) -> dict | None:
    from hockey_bot.db.models import AppSetting

    row = await session.get(AppSetting, key)
    if row is None:
        return None
    if now - datetime.fromisoformat(row.value["at"]) >= timedelta(minutes=INPUT_MINUTES):
        return None
    return row.value


async def stop_text(session: AsyncSession, key: str) -> None:
    from sqlalchemy import delete

    from hockey_bot.db.models import AppSetting

    await session.execute(delete(AppSetting).where(AppSetting.key == key))
