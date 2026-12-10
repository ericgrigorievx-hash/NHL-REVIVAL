"""FACEOFF team cards (collection «staff»): a personal card of every team member.

economy.STAFF_CARDS binds each card to a role and a Telegram id. The OVR is not set by hand: it is
the regular card ceiling (excluding later Clan Cup prizes) minus the role's «below» (`rating`),
with the role's stat shape (`stats`). The build_staff_cards.py script writes both into the catalog
and renders the pictures. `grant_due` (runner) gives each card once to its Telegram account, at
the role's level (the Owner card fully upgraded), with a notice, and the team's interface theme.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, User
from hockey_bot.game import economy, loot, notices
from hockey_bot.game.ledger import grant_once
from hockey_bot.sim.types import STAT_KEYS

COLLECTION = "staff"
STAFF_THEME = "staff"  # the interface theme «Команда FACEOFF», only for the team


def top_ovr(cards: Iterable[dict]) -> int:
    """The regular card ceiling; exclusive Clan Cup prizes do not raise old staff cards."""
    return max(
        int(c["base_ovr"])
        for c in cards
        if c["collection"] != COLLECTION and not c["id"].endswith("_CLAN_2027")
    )


def rating(role: str, top: int) -> int:
    return min(99, top - int(economy.STAFF_ROLES[role]["below"]))


def stats(role: str, ovr: int) -> dict[str, int]:
    shape = economy.STAFF_ROLES[role]["shape"]
    return {k: max(40, min(99, ovr + d)) for k, d in zip(STAT_KEYS, shape, strict=True)}


async def grant_due(session: AsyncSession) -> int:
    """Give every bound staff card to its member once. Returns how many were given now."""
    bound = {tg: (tpl, role) for tpl, (role, tg) in economy.STAFF_CARDS.items() if tg}
    if not bound:
        return 0
    given = 0
    from hockey_bot.game import themes

    for user in await session.scalars(select(User).where(User.tg_id.in_(bound))):
        template_id, role = bound[user.tg_id]
        # the interface theme of the team, once (switched on when it is given)
        await themes.grant(session, user.id, STAFF_THEME, "staff")
        key = f"staff:{template_id}"
        if await session.get(CardTemplate, template_id) is None:
            continue
        if not await grant_once(session, user.id, key):
            continue
        level = int(economy.STAFF_ROLES[role]["level"])
        got = await loot.grant(session, user, "template", (template_id, level), key)
        await notices.push(
            session,
            user.id,
            "staff_card",
            card=got.text if got else template_id,
            role=role,
            template=template_id,
            level=level,
        )
        given += 1
    return given
