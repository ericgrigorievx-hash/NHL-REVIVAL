"""Creators section: the hub (menu → «Креаторы»), creator pages and support, applications with
admin approval, the creator panel (/creator), tournaments and giveaways.

Handlers only parse input, call game/creators, game/tournaments, game/giveaways and render the
result; every button re-checks the owner and the state on the server.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from html import escape

from aiogram import Bot, F
from aiogram.filters import Command, CommandObject, Filter
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import creator_keyboards as kb
from hockey_bot.bot import creator_texts as ct
from hockey_bot.bot import texts
from hockey_bot.bot.callbacks import CrCb, MenuCb
from hockey_bot.bot.presentation import send_screen, show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import Creator, CreatorApplication, User
from hockey_bot.game import creators, giveaways, tournaments
from hockey_bot.game.errors import GameError

log = logging.getLogger(__name__)
router = RouteTable("creators")


def _now() -> datetime:
    return datetime.now(UTC)


async def _fail(target, exc: GameError) -> None:
    if isinstance(target, CallbackQuery):
        await target.answer(exc.message, show_alert=True)
    else:
        await show(
            target,
            texts.icon("help", "❓") + escape(exc.message),
            kb.back_to_panel(),
            visual="cr_notice",
        )


async def _creators_by_id(session, ids) -> dict[int, Creator]:
    from sqlalchemy import select

    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {
        c.id: c for c in (await session.scalars(select(Creator).where(Creator.id.in_(ids)))).all()
    }


# --- hub, list, pages, support -----------------------------------------------------------------


async def show_hub(target, sf, user: User) -> None:
    now = _now()
    async with sf() as session:
        fresh = await session.get(User, user.id) or user
        live = [t for t in await tournaments.listing(session, now) if t.status in tournaments.LIVE]
        open_gw = await giveaways.open_list(session)
        table = await creators.standings(session, creators.month_of(now))
        by_id = await _creators_by_id(
            session, [t.creator_id for t in live] + [g.creator_id for g in open_gw]
        )
        supported = (
            await session.get(Creator, fresh.support_creator_id)
            if fresh.support_creator_id
            else None
        )
        mine = await creators.active_by_user(session, user.id)
        applied = await creators.pending_application(session, user.id) is not None
    text = ct.hub(live, open_gw, table, by_id, supported, mine is not None)
    await show(target, text, kb.hub(mine is not None, applied), visual="creators")


@router.message(Command("creators"))
async def cmd_creators(message: Message, sf, user: User) -> None:
    await show_hub(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "creators"))
async def on_hub(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await show_hub(query, sf, user)


@router.callback_query(CrCb.filter(F.action == "list"))
async def on_list(query: CallbackQuery, sf) -> None:
    await query.answer()
    async with sf() as session:
        table = await creators.standings(session, creators.month_of(_now()))
    await show(
        query, ct.creator_list(table), kb.creator_list([s.creator for s in table]), visual="list"
    )


async def show_page(target, sf, user: User, creator_id: int) -> None:
    now = _now()
    async with sf() as session:
        try:
            creator = await creators.get(session, creator_id)
        except GameError as exc:
            await _fail(target, exc)
            return
        fresh = await session.get(User, user.id) or user
        table = await creators.standings(session, creators.month_of(now))
        place = next(
            (i + 1 for i, s in enumerate(table) if s.creator.id == creator.id and s.points), None
        )
        points = next((s.points for s in table if s.creator.id == creator.id), 0)
        live = [
            t
            for t in await tournaments.of_creator(session, creator.id)
            if t.status in tournaments.LIVE
        ]
        open_gw = [g for g in await giveaways.of_creator(session, creator.id) if g.status == "open"]
        supporters = await creators.supporters_count(session, creator.id)
    mine = fresh.support_creator_id == creator.id
    text = ct.creator_page(creator, supporters, points, place, live, open_gw, mine)
    await show(
        target,
        text,
        kb.creator_page(creator, mine or creator.user_id == user.id, live, open_gw),
        visual="creator",
    )


@router.callback_query(CrCb.filter(F.action == "page"))
async def on_page(query: CallbackQuery, callback_data: CrCb, sf, user: User) -> None:
    await query.answer()
    await show_page(query, sf, user, callback_data.ref)


@router.callback_query(CrCb.filter(F.action == "page_me"))
async def on_page_me(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        creator = await creators.active_by_user(session, user.id)
    if creator is None:
        await query.answer("Вы не креатор.", show_alert=True)
        return
    await query.answer()
    await show_page(query, sf, user, creator.id)


@router.callback_query(CrCb.filter(F.action == "support"))
async def on_support(query: CallbackQuery, callback_data: CrCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            creator = await creators.support(session, fresh, callback_data.ref, _now())
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer(f"Вы поддерживаете {creator.handle}!")
    await show_page(query, sf, user, creator.id)


async def open_creator_link(message: Message, sf, user: User, creator_id: int) -> None:
    """t.me/<bot>?start=c_<id> for a player who already has a side."""
    async with sf() as session, session.begin():
        fresh = await session.get(User, user.id, with_for_update=True)
        await creators.attach_via_link(session, fresh, creator_id)
    await show_page(message, sf, user, creator_id)


# --- applications ------------------------------------------------------------------------------


@router.callback_query(CrCb.filter(F.action == "apply"))
async def on_apply(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    note = ""
    async with sf() as session:
        fresh = await session.get(User, user.id) or user
        try:
            await creators.check_can_apply(session, fresh, _now())
        except GameError as exc:
            note = "\n\n" + texts.icon("help", "❓") + escape(exc.message)
    await show(query, ct.APPLY_INTRO + note, kb.apply_intro(not note), visual="cr_notice")


@router.callback_query(CrCb.filter(F.action == "apply_go"))
async def on_apply_go(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            await creators.check_can_apply(session, fresh, _now())
            await creators.ask(session, user.id, "apply_channel", _now())
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer()
    await show(query, ct.APPLY_CHANNEL, kb.cancel_input(), visual="cr_notice")


@router.callback_query(CrCb.filter(F.action == "ask_stop"))
async def on_ask_stop(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session, session.begin():
        await creators.stop_asking(session, user.id)
    await query.answer("Отменено")
    await show_hub(query, sf, user)


class CreatorText(Filter):
    """The next text message after a creators screen asked for one (creators.INPUT_MINUTES)."""

    async def __call__(self, message: Message, sf=None, user: User | None = None) -> bool | dict:
        if user is None or sf is None or not message.text or message.text.startswith("/"):
            return False
        async with sf() as session:
            what = await creators.asking(session, user.id, _now())
        return {"what": what} if what else False


@router.message(F.text, CreatorText())
async def on_text(message: Message, sf, user: User, what: str, settings, bot: Bot) -> None:
    raw = message.text or ""
    if what == "apply_channel":
        try:
            url, _ = creators.parse_channel(raw)
        except GameError as exc:
            await show(
                message,
                texts.icon("help", "❓") + escape(exc.message),
                kb.cancel_input(),
                visual="cr_notice",
            )
            return
        async with sf() as session, session.begin():
            await creators.ask(session, user.id, f"apply_subs|{url}", _now())
        await show(message, ct.apply_subscribers_ask(url), kb.cancel_input(), visual="cr_notice")
        return
    if what.startswith("apply_subs|"):
        url = what.split("|", 1)[1]
        try:
            subscribers = creators.parse_subscribers(raw)
        except GameError as exc:
            await show(
                message,
                texts.icon("help", "❓") + escape(exc.message),
                kb.cancel_input(),
                visual="cr_notice",
            )
            return
        async with sf() as session, session.begin():
            await creators.ask(session, user.id, f"apply_text|{subscribers}|{url}", _now())
        await show(
            message, ct.apply_text_ask(url, subscribers), kb.cancel_input(), visual="cr_notice"
        )
        return
    if what.startswith("apply_text|"):
        _, subs_raw, channel = what.split("|", 2)
        subscribers = int(subs_raw)
        try:
            async with sf() as session, session.begin():
                fresh = await session.get(User, user.id)
                application = await creators.submit_application(
                    session, fresh, channel, subscribers, raw, _now()
                )
                await creators.stop_asking(session, user.id)
                app_id, matches, tg_id, name = (
                    application.id,
                    fresh.matches_played,
                    fresh.tg_id,
                    fresh.display_name,
                )
        except GameError as exc:
            await show(
                message,
                texts.icon("help", "❓") + escape(exc.message),
                kb.cancel_input(),
                visual="cr_notice",
            )
            return
        await show(message, ct.APPLY_SENT, kb.apply_intro(False), visual="cr_notice")
        card = ct.application_admin(app_id, name, tg_id, matches, channel, subscribers, raw)
        for admin_id in settings.admin_ids:
            await send_screen(bot, admin_id, card, kb.application_admin(app_id), visual="list")
        log.info("creator application", extra={"application_id": app_id})
        return
    if what.startswith("tname:"):
        try:
            async with sf() as session, session.begin():
                creator = await creators.require_creator(session, user.id)
                t = await tournaments.rename(session, creator, int(what[6:]), raw)
                await creators.stop_asking(session, user.id)
                t_id = t.id
        except GameError as exc:
            await show(
                message,
                texts.icon("help", "❓") + escape(exc.message),
                kb.cancel_input(),
                visual="cr_notice",
            )
            return
        await show_tournament(message, sf, user, t_id)


@router.callback_query(CrCb.filter(F.action.in_({"app_ok", "app_no"})))
async def on_decide(query: CallbackQuery, callback_data: CrCb, sf, settings) -> None:
    if query.from_user.id not in settings.admin_ids:
        await query.answer("Только для администраторов.", show_alert=True)
        return
    approve = callback_data.action == "app_ok"
    try:
        async with sf() as session, session.begin():
            application, _ = await creators.decide(
                session, callback_data.ref, approve, query.from_user.id, _now()
            )
            user = await session.get(User, application.user_id)
            base = ct.application_admin(
                application.id,
                user.display_name,
                user.tg_id,
                user.matches_played,
                application.channel,
                application.subscribers,
                application.text,
            )
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Одобрено" if approve else "Отклонено")
    by = query.from_user.full_name or str(query.from_user.id)
    await show(query, ct.application_decided(base, approve, by), None, visual="list")


# --- the panel ---------------------------------------------------------------------------------


async def show_panel(target, sf, user: User, bot_username: str) -> None:
    async with sf() as session:
        creator = await creators.active_by_user(session, user.id)
        if creator is None:
            await show(target, ct.APPLY_INTRO, kb.apply_intro(True), visual="cr_notice")
            return
        stats = await creators.panel_stats(session, creator, _now())
    await show(
        target,
        ct.panel(creator, stats, creators.link(bot_username, creator.id)),
        kb.panel(),
        visual="creator_panel",
    )


@router.message(Command("creator"))
async def cmd_panel(message: Message, sf, user: User, bot_username: str) -> None:
    await show_panel(message, sf, user, bot_username)


@router.callback_query(CrCb.filter(F.action == "panel"))
async def on_panel(query: CallbackQuery, sf, user: User, bot_username: str) -> None:
    await query.answer()
    await show_panel(query, sf, user, bot_username)


@router.callback_query(CrCb.filter(F.action == "invite"))
async def on_invite(query: CallbackQuery, sf, user: User, bot_username: str) -> None:
    async with sf() as session:
        creator = await creators.active_by_user(session, user.id)
    if creator is None:
        await query.answer("Это раздел официальных креаторов.", show_alert=True)
        return
    await query.answer("Пост ниже — перешлите его в канал")
    text = ct.invite_post(creator, creators.link(bot_username, creator.id))
    await show(query.message, text, None, visual="post_invite")


# --- tournaments -------------------------------------------------------------------------------


async def show_tournament(
    target, sf, user: User, tournament_id: int, bot_username: str = ""
) -> None:
    async with sf() as session:
        try:
            t = await tournaments.get(session, tournament_id)
        except GameError as exc:
            await _fail(target, exc)
            return
        creator = await session.get(Creator, t.creator_id) if t.creator_id else None
        entry = await tournaments.entry_of(session, t.id, user.id)
        line = None
        if entry is not None and t.status == "running" and not entry.place:
            game = await tournaments.next_game(session, t.id, user.id)
            if game is not None:
                rival_id = game.away_user_id if game.home_user_id == user.id else game.home_user_id
                rival = await session.get(User, rival_id)
                total = tournaments.rounds_of(tournaments.bracket_size(t.players))
                state = (
                    "идёт сейчас — табло в чате"
                    if game.status == "playing"
                    else "начнётся, как только оба свободны"
                )
                line = f"Ваш матч · {tournaments.round_name(game.round, total)} против {escape(rival.display_name if rival else 'соперника')}: {state}."
    is_owner = creator is not None and creator.user_id == user.id
    link = tournaments.link(bot_username or "nhlplay_bot", t.id)
    await show(
        target,
        ct.tournament(t, creator, entry, link, is_owner, line),
        kb.tournament(t, entry, is_owner),
        visual="tournament",
    )


@router.callback_query(CrCb.filter(F.action == "t"))
async def on_tournament(
    query: CallbackQuery, callback_data: CrCb, sf, user: User, bot_username: str
) -> None:
    await query.answer()
    await show_tournament(query, sf, user, callback_data.ref, bot_username)


@router.callback_query(CrCb.filter(F.action == "tlist"))
async def on_tlist(query: CallbackQuery, sf) -> None:
    await query.answer()
    async with sf() as session:
        rows = await tournaments.listing(session, _now())
        by_id = await _creators_by_id(session, [t.creator_id for t in rows])
    await show(
        query,
        ct.tournament_list(rows, by_id, "Турниры"),
        kb.tournament_list(rows),
        visual="list",
    )


@router.callback_query(CrCb.filter(F.action == "tmine"))
async def on_tmine(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        creator = await creators.active_by_user(session, user.id)
        if creator is None:
            await query.answer("Это раздел официальных креаторов.", show_alert=True)
            return
        rows = await tournaments.of_creator(session, creator.id)
    await query.answer()
    await show(
        query,
        ct.tournament_list(rows, {creator.id: creator}, "Мои турниры"),
        kb.tournament_list(rows, True),
        visual="list",
    )


@router.callback_query(CrCb.filter(F.action.in_({"tjoin", "tleave", "tok"})))
async def on_tournament_action(
    query: CallbackQuery, callback_data: CrCb, sf, user: User, bot_username: str
) -> None:
    now = _now()
    done = {
        "tjoin": "Вы в турнире!",
        "tleave": "Вы вышли из турнира",
        "tok": "Участие подтверждено",
    }
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            if callback_data.action == "tjoin":
                await tournaments.join(session, fresh, callback_data.ref, now)
            elif callback_data.action == "tleave":
                await tournaments.leave(session, fresh, callback_data.ref)
            elif not await tournaments.confirm(session, fresh, callback_data.ref, now):
                done["tok"] = "Состав для турнира обновлён"
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer(done[callback_data.action])
    await show_tournament(query, sf, user, callback_data.ref, bot_username)


@router.callback_query(CrCb.filter(F.action == "tbr"))
async def on_bracket(query: CallbackQuery, callback_data: CrCb, sf) -> None:
    async with sf() as session:
        try:
            t = await tournaments.get(session, callback_data.ref)
        except GameError as exc:
            await query.answer(exc.message, show_alert=True)
            return
        data = await tournaments.bracket(session, t)
    await query.answer()
    await show(query, ct.bracket(data), kb.bracket(t), visual="bracket")


async def _own_tournament(session, user_id: int, tournament_id: int):
    creator = await creators.require_creator(session, user_id)
    t = await tournaments.get(session, tournament_id)
    if t.creator_id != creator.id:
        raise GameError("Это не ваш турнир.")
    return creator, t


@router.callback_query(CrCb.filter(F.action.in_({"tpost", "tres"})))
async def on_tournament_post(
    query: CallbackQuery, callback_data: CrCb, sf, user: User, bot_username: str
) -> None:
    try:
        async with sf() as session:
            creator, t = await _own_tournament(session, user.id, callback_data.ref)
            top = []
            if callback_data.action == "tres":
                for entry in await tournaments.entries(session, t.id):
                    if entry.place and entry.place <= 3:
                        member = await session.get(User, entry.user_id)
                        top.append((entry.place, member.display_name if member else "Игрок"))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Пост ниже — перешлите его в канал")
    if callback_data.action == "tpost":
        await show(
            query.message,
            ct.tournament_post(t, creator, tournaments.link(bot_username, t.id)),
            None,
            visual="post_tournament",
        )
    else:
        await show(
            query.message,
            ct.tournament_result_post(t, creator, sorted(top)),
            None,
            visual="post_t_result",
        )


@router.callback_query(CrCb.filter(F.action == "tname"))
async def on_tname(query: CallbackQuery, callback_data: CrCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            await _own_tournament(session, user.id, callback_data.ref)
            await creators.ask(session, user.id, f"tname:{callback_data.ref}", _now())
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer()
    await show(query, ct.TNAME_ASK, kb.cancel_input(), visual="cr_notice")


@router.callback_query(CrCb.filter(F.action == "tcancel"))
async def on_tcancel(
    query: CallbackQuery, callback_data: CrCb, sf, user: User, bot_username: str
) -> None:
    try:
        async with sf() as session, session.begin():
            creator = await creators.require_creator(session, user.id)
            await tournaments.cancel(session, creator, callback_data.ref, _now())
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Турнир отменён, участники получат сообщение")
    await show_tournament(query, sf, user, callback_data.ref, bot_username)


# tournament wizard: size → rule → start → confirm → create


@router.callback_query(CrCb.filter(F.action.in_({"tc", "tc_rule", "tc_time", "tc_ok"})))
async def on_tournament_wizard(query: CallbackQuery, callback_data: CrCb, sf, user: User) -> None:
    async with sf() as session:
        creator = await creators.active_by_user(session, user.id)
    if creator is None:
        await query.answer("Это раздел официальных креаторов.", show_alert=True)
        return
    await query.answer()
    action, val = callback_data.action, callback_data.val
    if action == "tc":
        await show(query, ct.create_size(), kb.create_size(), visual="cr_notice")
        return
    if action == "tc_rule":
        size = int(val)
        await show(query, ct.create_rule(size), kb.create_rule(size), visual="cr_notice")
        return
    size_s, rule = val.split("|")
    size = int(size_s)
    if action == "tc_time":
        choices = tournaments.start_choices(_now())
        await show(
            query,
            ct.create_time(size, rule),
            kb.create_time(size, rule, choices),
            visual="cr_notice",
        )
        return
    starts_at = datetime.fromtimestamp(callback_data.ref * 60, UTC)
    await show(
        query,
        ct.create_confirm(size, rule, starts_at, creator),
        kb.create_confirm(size, rule, callback_data.ref),
        visual="cr_notice",
    )


@router.callback_query(CrCb.filter(F.action == "tc_go"))
async def on_tournament_create(
    query: CallbackQuery, callback_data: CrCb, sf, user: User, bot_username: str
) -> None:
    size_s, rule = callback_data.val.split("|")
    starts_at = datetime.fromtimestamp(callback_data.ref * 60, UTC)
    try:
        async with sf() as session, session.begin():
            creator = await creators.require_creator(session, user.id)
            t = await tournaments.create(session, creator, int(size_s), rule, starts_at, _now())
            t_id = t.id
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Турнир создан!")
    await show_tournament(query, sf, user, t_id, bot_username)


# --- giveaways ---------------------------------------------------------------------------------


async def show_giveaway(target, sf, user: User, giveaway_id: int, bot_username: str = "") -> None:
    async with sf() as session:
        try:
            g = await giveaways.get(session, giveaway_id)
        except GameError as exc:
            await _fail(target, exc)
            return
        creator = await session.get(Creator, g.creator_id)
        joined = await giveaways.entry_of(session, g.id, user.id) is not None
    is_owner = creator is not None and creator.user_id == user.id
    link = giveaways.link(bot_username or "nhlplay_bot", g.id)
    await show(
        target,
        ct.giveaway(g, creator, joined, link, is_owner),
        kb.giveaway(g, joined, is_owner),
        visual="giveaway",
    )


@router.callback_query(CrCb.filter(F.action == "g"))
async def on_giveaway(
    query: CallbackQuery, callback_data: CrCb, sf, user: User, bot_username: str
) -> None:
    await query.answer()
    await show_giveaway(query, sf, user, callback_data.ref, bot_username)


@router.callback_query(CrCb.filter(F.action == "glist"))
async def on_glist(query: CallbackQuery, sf) -> None:
    await query.answer()
    async with sf() as session:
        rows = await giveaways.open_list(session)
        by_id = await _creators_by_id(session, [g.creator_id for g in rows])
    lines = [texts.icon("gift", "🎁") + "<b>Розыгрыши креаторов</b>", ""]
    lines += [
        f"• {g.prize_label} × {g.winners} · {ct.handle(by_id.get(g.creator_id))} · итоги {ct.when(g.ends_at)}"
        for g in rows
    ] or ["Сейчас розыгрышей нет. Следите за каналами креаторов."]
    await show(query, "\n".join(lines), kb.giveaway_list(rows), visual="list")


@router.callback_query(CrCb.filter(F.action == "gmine"))
async def on_gmine(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        creator = await creators.active_by_user(session, user.id)
        if creator is None:
            await query.answer("Это раздел официальных креаторов.", show_alert=True)
            return
        rows = await giveaways.of_creator(session, creator.id)
    await query.answer()
    status = {"open": "идёт", "drawn": "итоги подведены", "cancelled": "отменён"}
    lines = [texts.icon("gift", "🎁") + "<b>Мои розыгрыши</b>", ""]
    lines += [
        f"• {g.prize_label} × {g.winners} · {g.entries} участников · {status[g.status]}"
        for g in rows
    ] or ["Пока ни одного — создайте первый в панели."]
    await show(query, "\n".join(lines), kb.giveaway_list(rows, True), visual="list")


@router.callback_query(CrCb.filter(F.action == "gjoin"))
async def on_gjoin(
    query: CallbackQuery, callback_data: CrCb, sf, user: User, bot_username: str
) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            await giveaways.join(session, fresh, callback_data.ref, _now())
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Вы участвуете!")
    await show_giveaway(query, sf, user, callback_data.ref, bot_username)


@router.callback_query(CrCb.filter(F.action.in_({"gpost", "gres", "gcancel"})))
async def on_giveaway_owner(
    query: CallbackQuery, callback_data: CrCb, sf, user: User, bot_username: str
) -> None:
    try:
        async with sf() as session, session.begin():
            creator = await creators.require_creator(session, user.id)
            g = await giveaways.get(session, callback_data.ref)
            if g.creator_id != creator.id:
                raise GameError("Это не ваш розыгрыш.")
            if callback_data.action == "gcancel":
                await giveaways.cancel(session, creator, g.id)
            names = [u.display_name for u, _ in await giveaways.winners(session, g.id)]
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    if callback_data.action == "gcancel":
        await query.answer("Розыгрыш отменён")
        await show_giveaway(query, sf, user, g.id, bot_username)
        return
    await query.answer("Пост ниже — перешлите его в канал")
    if callback_data.action == "gpost":
        await show(
            query.message,
            ct.giveaway_post(g, creator, giveaways.link(bot_username, g.id)),
            None,
            visual="post_giveaway",
        )
    else:
        await show(
            query.message, ct.giveaway_result_post(g, creator, names), None, visual="post_g_result"
        )


@router.callback_query(CrCb.filter(F.action.in_({"gc", "gc_coins", "gc_n", "gc_h"})))
async def on_giveaway_wizard(query: CallbackQuery, callback_data: CrCb, sf, user: User) -> None:
    async with sf() as session:
        creator = await creators.active_by_user(session, user.id)
    if creator is None:
        await query.answer("Это раздел официальных креаторов.", show_alert=True)
        return
    await query.answer()
    if callback_data.action == "gc":
        await show(query, ct.create_prize(), kb.create_prize(), visual="cr_notice")
    elif callback_data.action == "gc_coins":
        await show(query, ct.create_own_coins(), kb.create_own_coins(), visual="cr_notice")
    elif callback_data.action == "gc_n":
        await show(
            query,
            ct.create_winners(callback_data.val),
            kb.create_winners(callback_data.val),
            visual="cr_notice",
        )
    else:
        prize, count = callback_data.val.split("|")
        await show(
            query,
            ct.create_duration(prize, int(count)),
            kb.create_duration(prize, int(count)),
            visual="cr_notice",
        )


CARDS_PAGE = 8


async def show_card_pick(target, sf, user: User, page: int) -> None:
    """The creator's giveable cards, chosen with toggles; the choice lives on the server."""
    async with sf() as session:
        fresh = await session.get(User, user.id)
        cards = await giveaways.giveable_cards(session, fresh)
        ids = await giveaways.picked(session, user.id)
    pages = max(1, (len(cards) + CARDS_PAGE - 1) // CARDS_PAGE)
    page = min(max(page, 0), pages - 1)
    by_id = {c.id: c for c in cards}
    selected = [by_id[i] for i in ids if i in by_id]
    text = ct.create_own_cards(selected, page, pages)
    if not cards:
        text += "\n\nПодходящих карт нет: карту можно отдать, когда она не в составе и с её "
        text += "получения прошло достаточно матчей (как для обмена)."
    markup = kb.create_own_cards(
        cards[page * CARDS_PAGE : (page + 1) * CARDS_PAGE], {c.id for c in selected}, page, pages
    )
    if selected:
        await show(target, text, markup, visual="pack", cards=selected)
    else:
        await show(target, text, markup, visual="cr_notice")


@router.callback_query(CrCb.filter(F.action == "gc_cards"))
async def on_card_pick(query: CallbackQuery, callback_data: CrCb, sf, user: User) -> None:
    async with sf() as session:
        creator = await creators.active_by_user(session, user.id)
    if creator is None:
        await query.answer("Это раздел официальных креаторов.", show_alert=True)
        return
    await query.answer()
    await show_card_pick(query, sf, user, callback_data.ref)


@router.callback_query(CrCb.filter(F.action == "gc_card"))
async def on_card_toggle(query: CallbackQuery, callback_data: CrCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            await creators.require_creator(session, user.id)
            fresh = await session.get(User, user.id)
            await giveaways.toggle_pick(session, fresh, callback_data.ref)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer()
    await show_card_pick(query, sf, user, int(callback_data.val or 0))


@router.callback_query(CrCb.filter(F.action == "gc_go"))
async def on_giveaway_create(
    query: CallbackQuery, callback_data: CrCb, sf, user: User, bot_username: str
) -> None:
    prize, count = callback_data.val.split("|")
    hours = callback_data.ref
    try:
        async with sf() as session, session.begin():
            creator = await creators.require_creator(session, user.id)
            if prize == "own_cards":
                ids = await giveaways.picked(session, user.id)
                g = await giveaways.create_own_cards(session, creator, ids, hours, _now())
                await giveaways.clear_pick(session, user.id)
            elif prize.startswith("own_coins="):
                each = int(prize.split("=")[1])
                g = await giveaways.create_own_coins(
                    session, creator, each, int(count), hours, _now()
                )
            else:
                g = await giveaways.create(session, creator, prize, int(count), hours, _now())
            g_id = g.id
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Розыгрыш запущен!")
    await show_giveaway(query, sf, user, g_id, bot_username)


async def open_giveaway_link(
    message: Message, sf, user: User, giveaway_id: int, bot_username: str
) -> None:
    await show_giveaway(message, sf, user, giveaway_id, bot_username)


async def open_tournament_link(
    message: Message, sf, user: User, tournament_id: int, bot_username: str
) -> None:
    await show_tournament(message, sf, user, tournament_id, bot_username)


# --- admin commands ----------------------------------------------------------------------------


class IsAdmin(Filter):
    async def __call__(self, message: Message, settings=None) -> bool:
        return bool(settings and message.from_user and message.from_user.id in settings.admin_ids)


@router.message(Command("creators_admin"), IsAdmin())
async def cmd_creators_admin(message: Message, sf) -> None:
    from sqlalchemy import select

    async with sf() as session:
        rows = (await session.scalars(select(Creator).order_by(Creator.id))).all()
        pending = (
            await session.scalars(
                select(CreatorApplication)
                .where(CreatorApplication.status == "pending")
                .order_by(CreatorApplication.id)
            )
        ).all()
    lines = ["<b>Креаторы</b>"]
    lines += [
        f"#{c.id} {escape(c.handle)} · {c.status} · карта: {escape(c.card_template_id or '—')}"
        for c in rows
    ] or ["— нет"]
    lines += ["", f"<b>Заявки на рассмотрении</b>: {len(pending)}"]
    lines += [f"#{a.id} · {escape(a.channel)}" for a in pending]
    lines += [
        "",
        "/creator_add &lt;tg_id|#id&gt; &lt;@канал|ссылка&gt; — сделать креатором без заявки",
        "/creator_card &lt;id креатора&gt; &lt;id карточки&gt; — привязать карту креатора",
        "/creator_off &lt;id креатора&gt; — снять статус",
    ]
    await message.answer("\n".join(lines))


@router.message(Command("creator_add"), IsAdmin())
async def cmd_creator_add(message: Message, command: CommandObject, sf) -> None:
    from hockey_bot.game import admin

    parts = (command.args or "").split()
    if len(parts) != 2:
        await message.answer("Формат: /creator_add &lt;tg_id|#id&gt; &lt;@канал|ссылка&gt;")
        return
    try:
        async with sf() as session, session.begin():
            target = await admin.find_user(session, parts[0])
            creator = await creators.make_creator(session, target.id, parts[1])
            text = f"Готово: #{creator.id} {escape(creator.handle)} — креатор."
    except GameError as exc:
        await message.answer(escape(exc.message))
        return
    await message.answer(text)


@router.message(Command("creator_card"), IsAdmin())
async def cmd_creator_card(message: Message, command: CommandObject, sf) -> None:
    parts = (command.args or "").split()
    if len(parts) != 2 or not parts[0].isdigit():
        await message.answer("Формат: /creator_card &lt;id креатора&gt; &lt;id карточки&gt;")
        return
    try:
        async with sf() as session, session.begin():
            creator = await creators.set_card(session, int(parts[0]), parts[1])
            text = f"Карта {escape(creator.card_template_id)} привязана к {escape(creator.handle)}."
    except GameError as exc:
        await message.answer(escape(exc.message))
        return
    await message.answer(text)


@router.message(Command("creator_off"), IsAdmin())
async def cmd_creator_off(message: Message, command: CommandObject, sf) -> None:
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await message.answer("Формат: /creator_off &lt;id креатора&gt;")
        return
    async with sf() as session, session.begin():
        creator = await session.get(Creator, int(arg))
        if creator is not None:
            creator.status = "off"
    await message.answer("Статус снят." if creator else "Креатор не найден.")
