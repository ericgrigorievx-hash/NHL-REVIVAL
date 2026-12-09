"""«Альбом»: a permanent book of the cards a player owns (economy.ALBUM_*).

Pages are the clubs of the usual cards (section nhl / khl) and the collections in
economy.ALBUM_COLLECTIONS (section col). A page is done while the player owns every enabled card
of it; the reward of a done page is given once under the source key album:<page code>, and a
whole league of clubs gives one more (album:league:<NHL|KHL>). A page that gets a new card later
is open again, but its reward is never paid twice. Nothing here is random.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, RewardGrant, User, UserCard
from hockey_bot.game import economy, loot
from hockey_bot.game.ledger import grant_once, lock_user
from hockey_bot.game.packs import COLLECTION_TITLES


def is_open(now: datetime) -> bool:
    """«Альбом» comes out with the New Year update (economy.ALBUM_OPEN_AT)."""
    return now >= datetime.fromisoformat(economy.ALBUM_OPEN_AT)


SECTIONS = {"nhl": "Клубы НХЛ", "khl": "Клубы КХЛ", "col": "Коллекции"}
LEAGUE_OF = {"nhl": "NHL", "khl": "KHL"}


@dataclass(slots=True)
class Page:
    code: str  # club:NHL:WASHINGTON | col:totw
    section: str
    title: str
    cards: list[tuple[CardTemplate, bool]] = field(default_factory=list)  # (card, owned)
    claimed: bool = False

    @property
    def owned(self) -> int:
        return sum(1 for _, have in self.cards if have)

    @property
    def total(self) -> int:
        return len(self.cards)

    @property
    def done(self) -> bool:
        return self.total > 0 and self.owned == self.total

    @property
    def ready(self) -> bool:
        return self.done and not self.claimed


def collection_reward(size: int) -> tuple[str, object]:
    low, high = economy.ALBUM_COLLECTION_COINS
    return ("coins", max(low, min(high, size * economy.ALBUM_COLLECTION_COINS_PER_CARD)))


def reward_of(page: Page) -> tuple[str, object]:
    return economy.ALBUM_CLUB_REWARD if page.section != "col" else collection_reward(page.total)


def reward_text(reward: tuple[str, object]) -> str:
    from hockey_bot.game.nhlpass import reward_label

    return reward_label(*reward)


async def _claimed(session: AsyncSession, user_id: int) -> set[str]:
    rows = await session.scalars(
        select(RewardGrant.source_key).where(
            RewardGrant.user_id == user_id, RewardGrant.source_key.like("album:%")
        )
    )
    return {key[len("album:") :] for key in rows.all()}


async def pages(session: AsyncSession, user_id: int) -> list[Page]:
    """Every page in a stable order: NHL clubs, KHL clubs (by Russian name), collections."""
    templates = (
        await session.scalars(
            select(CardTemplate).where(
                CardTemplate.enabled.is_(True),
                CardTemplate.collection.in_(("default", *economy.ALBUM_COLLECTIONS)),
                CardTemplate.id.not_in(list(economy.RETIRED_TEMPLATES)),
            )
        )
    ).all()
    owned = set(
        (
            await session.scalars(
                select(UserCard.template_id).where(UserCard.user_id == user_id).distinct()
            )
        ).all()
    )
    claimed = await _claimed(session, user_id)
    by_code: dict[str, Page] = {}
    for t in templates:
        if t.collection == "default":
            section = "nhl" if t.league == "NHL" else "khl"
            code = f"club:{t.league}:{t.club}"
            title = t.club_ru or t.club.title()
        else:
            section, code = "col", f"col:{t.collection}"
            title = COLLECTION_TITLES.get(t.collection, t.collection)
        page = by_code.setdefault(code, Page(code, section, title, claimed=code in claimed))
        page.cards.append((t, t.id in owned))
    order = {"nhl": 0, "khl": 1, "col": 2}
    col_order = {c: i for i, c in enumerate(economy.ALBUM_COLLECTIONS)}
    out = sorted(
        by_code.values(),
        key=lambda p: (
            order[p.section],
            col_order.get(p.code[4:], 0) if p.section == "col" else 0,
            p.title,
        ),
    )
    for p in out:
        p.cards.sort(key=lambda c: (not c[1], -c[0].base_ovr, c[0].last_name))
    return out


def league_done(all_pages: list[Page], section: str) -> bool:
    clubs = [p for p in all_pages if p.section == section]
    return bool(clubs) and all(p.done for p in clubs)


def milestone_done(all_pages: list[Page], condition: tuple[str, object]) -> bool:
    kind, value = condition
    if kind == "pages":
        return sum(1 for p in all_pages if p.done) >= int(value)
    if kind == "league":
        section = next(s for s, lg in LEAGUE_OF.items() if lg == value)
        return league_done(all_pages, section)
    # Paid pass collections remain visible as pages but cannot gate the final album card.
    required = [p for p in all_pages if p.code not in economy.ALBUM_OPTIONAL_PAGES]
    return bool(required) and all(p.done for p in required)


def milestones(all_pages: list[Page], claimed: set[str]) -> list[tuple[str, str, str, bool, bool]]:
    """(code, title, card id, done, claimed) of every exclusive card of the album."""
    return [
        (code, title, card, milestone_done(all_pages, cond), f"ms:{code}" in claimed)
        for code, cond, title, card in economy.ALBUM_MILESTONES
    ]


async def ready_count(session: AsyncSession, user_id: int) -> int:
    all_pages = await pages(session, user_id)
    claimed = await _claimed(session, user_id)
    leagues = sum(
        1
        for s, lg in LEAGUE_OF.items()
        if league_done(all_pages, s) and f"league:{lg}" not in claimed
    )
    cards = sum(1 for *_, done, got in milestones(all_pages, claimed) if done and not got)
    return sum(1 for p in all_pages if p.ready) + leagues + cards


async def claim(session: AsyncSession, user: User) -> list[str]:
    """Give the rewards of every done page (and done league) once. Returns what was given."""
    await lock_user(session, user.id)  # one claim of a player at a time
    all_pages = await pages(session, user.id)
    got: list[str] = []
    jobs = [(p.code, p.title, reward_of(p)) for p in all_pages if p.ready]
    for section, league in LEAGUE_OF.items():
        if league_done(all_pages, section):
            jobs.append((f"league:{league}", SECTIONS[section], economy.ALBUM_LEAGUE_REWARD))
    for code, title, card, done, _ in milestones(all_pages, set()):
        if done:
            jobs.append((f"ms:{code}", f"Эксклюзив за {title}", ("template", (card, 0))))
    for code, title, (kind, value) in jobs:  # grant_once makes every key pay once
        key = f"album:{code}"
        if not await grant_once(session, user.id, key, {"page": code}):
            continue
        given = await loot.grant(session, user, kind, value, key)
        got.append(f"{title}: {given.text if given else reward_text((kind, value))}")
    return got


async def summary(session: AsyncSession, user_id: int) -> tuple[int, int]:
    """(pages done, pages in the album) for the profile."""
    all_pages = await pages(session, user_id)
    return sum(1 for p in all_pages if p.done), len(all_pages)
