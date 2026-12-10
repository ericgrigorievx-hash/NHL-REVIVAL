"""Clans (game/clans.py): the clan screen, creating, finding and joining, members, the top."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from html import escape
from urllib.parse import quote

from aiogram import F
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    ForceReply,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from hockey_bot.bot import texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.keyboards import _btn
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.bot.soon import gate, soon_text
from hockey_bot.db.models import Clan, User
from hockey_bot.game import clans, economy
from hockey_bot.game.errors import GameError

router = RouteTable("clans")
gate(
    router,
    clans.is_open,
    "Кланы откроются",
    economy.CLANS_OPEN_AT,
    lambda a: a == "clan" or a.startswith("cln_"),
    ("clan",),
)
MSK = timedelta(hours=3)
# The question of the name; the reply to this exact text creates the clan (no stored state).
ASK = (
    f"Как назовём клан? Ответьте на это сообщение названием: от {economy.CLAN_NAME_MIN} до "
    f"{economy.CLAN_NAME_MAX} символов, буквы, цифры, пробел, точка, дефис. "
    f"Создание стоит {economy.CLAN_CREATE_PRICE} монет."
)


def _now() -> datetime:
    return datetime.now(UTC)


def _back(*extra: list) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            *extra,
            [_btn("Клан", MenuCb(action="clan"), "challenge"), _btn("Меню", MenuCb(action="main"))],
        ]
    )


# --- texts -----------------------------------------------------------------------------------
def reward_label(kind: str, value: object) -> str:
    if kind == "coins":
        return f"{value} монет"
    if kind == "plus":
        return f"FACEOFF+ на {value} дней"
    if kind == "card" and value == "totw":
        return "карта TOTW на выбор"
    if kind == "template" and isinstance(value, tuple):
        return "эксклюзивная карта «Элита FACEOFF»"
    if kind == "pack":
        from hockey_bot.game.packs import pack_name

        return pack_name(str(value)).lower()
    return "награда"


def prizes_text() -> list[str]:
    def label(rewards) -> str:
        return " + ".join(reward_label(k, v) for k, v in rewards)

    lines = []
    for first, last, rewards in economy.CLAN_PRIZES:
        place = f"{first} место" if first == last else f"{first}–{last} места"
        lines.append(f"{place} — {label(rewards)}")
    lines.append(
        f"остальные кланы от {economy.CLAN_SEASON_MIN_SCORE} очков — "
        + label(economy.CLAN_TAKING_PART)
    )
    return lines


def season_line(season: clans.Season | None, now: datetime) -> str:
    if season is None:
        return "Сезонов кланов пока нет."
    if now < season.start:
        return f"<b>{escape(season.title)}</b> начнётся {season.start + MSK:%d.%m} в 00:00 МСК."
    if now < season.end:
        return f"<b>{escape(season.title)}</b>: итоги {season.end + MSK:%d.%m} в 00:00 МСК."
    return f"<b>{escape(season.title)}</b> завершён — награды выданы."


RULES = (
    "Очки клану приносят ваши рейтинговые и турнирные матчи с наградой: победа над игроком +3, "
    "поражение +1, победа над ботом +1. Матч против своего же клана не в счёт. "
    f"Награду сезона получают участники, которые принесли клану от {economy.CLAN_MIN_POINTS} "
    "очков и остались в нём до итогов."
)


def home_text(
    now: datetime,
    season: clans.Season | None,
    clan: Clan | None,
    role: str | None,
    place: int | None,
    score: int,
    mine: int,
    count: int,
) -> str:
    head = texts.icon("challenge", "⚔️")
    lines = []
    if clan is None:
        lines += [
            head + "<b>Кланы</b>",
            "",
            "Объединяйтесь с друзьями: каждый ваш матч приносит очки клану, лучшие кланы сезона "
            "получают награды.",
            "",
            season_line(season, now),
            "",
            texts.icon("gift", "🎁") + "<b>Награды каждому участнику</b>",
            *prizes_text(),
            "",
            RULES,
            "",
            f"Создать свой клан — {economy.CLAN_CREATE_PRICE} монет, до "
            f"{economy.CLAN_MAX_MEMBERS} игроков. Или вступите в открытый клан.",
        ]
        return "\n".join(lines)
    kind = "открытый" if clan.is_open else "закрытый, вход по ссылке"
    lines += [
        head + f"<b>Клан «{escape(clan.name)}»</b>",
        f"Участников: {count} из {economy.CLAN_MAX_MEMBERS} · {kind}",
        "Вы — глава клана." if role == "owner" else None,
        "",
        season_line(season, now),
    ]
    if season is not None and season.start <= now:
        where = f"<b>{place}</b>" if place else "ещё нет"
        lines += [
            texts.icon("top", "🏆") + f"Место клана: {where} · очки клана: <b>{score}</b>",
            texts.icon("check", "✅")
            + f"Ваши очки: <b>{mine}</b>"
            + (
                ""
                if mine >= economy.CLAN_MIN_POINTS
                else f" (для награды нужно {economy.CLAN_MIN_POINTS})"
            ),
        ]
    lines += ["", texts.icon("gift", "🎁") + "<b>Награды каждому участнику</b>", *prizes_text()]
    lines += ["", RULES]
    return "\n".join(line for line in lines if line is not None)


def home_kb(clan: Clan | None, role: str | None) -> InlineKeyboardMarkup:
    if clan is None:
        rows = [
            [_btn("Найти клан", MenuCb(action="cln_find"), "challenge", "success")],
            [
                _btn(
                    f"Создать клан · {economy.CLAN_CREATE_PRICE}",
                    MenuCb(action="cln_new"),
                    "coin",
                    "primary",
                )
            ],
            [_btn("Топ кланов", MenuCb(action="cln_top"), "top")],
        ]
    else:
        rows = [
            [_btn("Участники", MenuCb(action="cln_m"), "profile")],
            [_btn("Позвать в клан", MenuCb(action="cln_inv"), "challenge", "success")],
            [_btn("Топ кланов", MenuCb(action="cln_top"), "top")],
        ]
        if role == "owner":
            rows.append(
                [
                    _btn(
                        "Закрыть клан" if clan.is_open else "Открыть клан",
                        MenuCb(action="cln_close" if clan.is_open else "cln_open"),
                    )
                ]
            )
        rows.append([_btn("Выйти из клана", MenuCb(action="cln_lv"), None, "danger")])
    rows.append([_btn("Меню", MenuCb(action="main"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def top_text(season: clans.Season | None, rows: list[clans.Row], mine: int | None) -> str:
    lines = [texts.icon("top", "🏆") + "<b>Топ кланов</b>"]
    if season is not None:
        lines.append(escape(season.title))
    lines.append("")
    if not rows:
        lines.append("Пока ни у одного клана нет очков. Сыграйте первым!")
    for r in rows:
        mark = " ← ваш клан" if r.clan_id == mine else ""
        lines.append(f"{r.place}. {escape(r.name)} — {r.score} · {r.members} игр.{mark}")
    return "\n".join(lines)


def clan_text(clan: Clan, count: int, place: int | None, score: int) -> str:
    kind = "открытый" if clan.is_open else "закрытый, вход только по ссылке"
    lines = [
        texts.icon("challenge", "⚔️") + f"<b>Клан «{escape(clan.name)}»</b>",
        f"Участников: {count} из {economy.CLAN_MAX_MEMBERS} · {kind}",
    ]
    if place:
        lines.append(f"Место в сезоне: {place} · очки: {score}")
    return "\n".join(lines)


def members_text(clan: Clan, people: list[clans.Member]) -> str:
    lines = [texts.icon("profile", "👤") + f"<b>Клан «{escape(clan.name)}» · участники</b>", ""]
    for i, m in enumerate(people, 1):
        boss = " · глава" if m.role == "owner" else ""
        lines.append(f"{i}. {escape(m.name)} — {m.points}{boss}")
    lines += ["", "Число — очки игрока в текущем сезоне."]
    return "\n".join(lines)


# --- screens ---------------------------------------------------------------------------------
async def open_home(target, sf, user: User) -> None:
    now = _now()
    season = clans.shown_season(now)
    async with sf() as session:
        found = await clans.membership(session, user.id)
        clan, role, place, score, mine, count = None, None, None, 0, 0, 0
        if found:
            clan, member = found
            role = member.role
            count = await clans.member_count(session, clan.id)
            if season is not None:
                place, score = await clans.place_of(session, season.code, clan.id)
                people = await clans.members(session, clan.id, season.code)
                mine = next((m.points for m in people if m.user_id == user.id), 0)
    if isinstance(target, CallbackQuery):
        await target.answer()
    text = home_text(now, season, clan, role, place, score, mine, count)
    await show(target, text, home_kb(clan, role), visual="list")


async def _fail(target, exc: GameError) -> None:
    if isinstance(target, CallbackQuery):
        await target.answer(exc.message, show_alert=True)
    else:
        await target.answer(exc.message)


@router.message(Command("clan"))
async def cmd_clan(message: Message, sf, user: User) -> None:
    await open_home(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "clan"))
async def on_clan(query: CallbackQuery, sf, user: User) -> None:
    await open_home(query, sf, user)


# creating
@router.callback_query(MenuCb.filter(F.action == "cln_new"))
async def on_new(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        if await clans.membership(session, user.id):
            await query.answer("Вы уже в клане.", show_alert=True)
            return
        fresh = await session.get(User, user.id)
    if fresh.coins < economy.CLAN_CREATE_PRICE:
        await query.answer(
            f"Нужно {economy.CLAN_CREATE_PRICE} монет, у вас {fresh.coins}.", show_alert=True
        )
        return
    await query.answer()
    await query.message.answer(
        ASK, parse_mode=None, reply_markup=ForceReply(input_field_placeholder="Название клана")
    )


@router.message(F.reply_to_message.text == ASK, F.text)
async def on_name(message: Message, sf, user: User) -> None:
    if not clans.is_open(_now()):
        await message.answer(soon_text("Кланы откроются", economy.CLANS_OPEN_AT))
        return
    key = f"{user.id}:{message.message_id}"
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            clan = await clans.create(session, fresh, message.text, key, _now())
            name = clan.name
    except GameError as exc:
        await message.answer(exc.message)
        return
    await message.answer(
        texts.icon("check", "✅")
        + f"Клан <b>«{escape(name)}»</b> создан! Позовите друзей — кнопка «Позвать в клан»."
    )
    await open_home(message, sf, user)


# finding and joining
@router.callback_query(MenuCb.filter(F.action == "cln_find"))
async def on_find(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        rows = await clans.open_clans(session, _now())
    lines = [texts.icon("challenge", "⚔️") + "<b>Открытые кланы</b>", ""]
    if not rows:
        lines.append("Открытых кланов со свободными местами пока нет — создайте свой!")
    buttons = []
    for r in rows:
        lines.append(f"{escape(r.name)} — {r.members}/{economy.CLAN_MAX_MEMBERS}, очки {r.score}")
        buttons.append([_btn(f"{r.name} · {r.members}", MenuCb(action=f"cln_v_{r.clan_id}"))])
    await query.answer()
    await show(query, "\n".join(lines), _back(*buttons), visual="list")


async def show_clan(target, sf, user: User, clan_id: int, invite: str | None = None) -> None:
    season = clans.shown_season(_now())
    async with sf() as session:
        clan = await session.get(Clan, clan_id)
        if clan is None:
            await _fail(target, GameError("Клан не найден — возможно, его распустили."))
            return
        count = await clans.member_count(session, clan.id)
        place, score = await clans.place_of(session, season.code, clan.id) if season else (None, 0)
        mine = await clans.membership(session, user.id)
    buttons = []
    if mine is None and (clan.is_open or invite == clan.invite):
        action = f"cln_j_{clan.id}" + (f"_{invite}" if invite else "")
        buttons.append([_btn("Вступить", MenuCb(action=action), "check", "success")])
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(target, clan_text(clan, count, place, score), _back(*buttons), visual="list")


@router.callback_query(MenuCb.filter(F.action.startswith("cln_v_")))
async def on_view(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    raw = callback_data.action[6:]
    if not raw.isdigit():
        await query.answer()
        return
    await show_clan(query, sf, user, int(raw))


async def open_by_link(message: Message, sf, user: User, code: str) -> None:
    if not clans.is_open(_now()):
        await message.answer(soon_text("Кланы откроются", economy.CLANS_OPEN_AT))
        return
    async with sf() as session:
        clan = await clans.by_invite(session, code)
    if clan is None:
        await message.answer("Ссылка устарела: глава клана её сменил или клан распущен.")
        return
    await show_clan(message, sf, user, clan.id, code)


@router.callback_query(MenuCb.filter(F.action.startswith("cln_j_")))
async def on_join(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    raw, _, invite = callback_data.action[6:].partition("_")
    if not raw.isdigit():
        await query.answer()
        return
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            clan = await clans.join(session, fresh, int(raw), _now(), invite or None)
            name = clan.name
    except GameError as exc:
        await _fail(query, exc)
        return
    await query.answer(f"Вы в клане «{name}»!", show_alert=True)
    await open_home(query, sf, user)


# the top
@router.callback_query(MenuCb.filter(F.action == "cln_top"))
async def on_top(query: CallbackQuery, sf, user: User) -> None:
    season = clans.shown_season(_now())
    async with sf() as session:
        rows = await clans.table(session, season.code, 15) if season else []
        mine = await clans.membership(session, user.id)
    await query.answer()
    text = top_text(season, rows, mine[0].id if mine else None)
    await show(query, text, _back(), visual="list")


# members and the owner's buttons
@router.callback_query(MenuCb.filter(F.action == "cln_m"))
async def on_members(query: CallbackQuery, sf, user: User) -> None:
    season = clans.shown_season(_now())
    async with sf() as session:
        found = await clans.membership(session, user.id)
        if found is None:
            await query.answer("Вы не в клане.", show_alert=True)
            return
        clan, member = found
        people = await clans.members(session, clan.id, season.code if season else None)
    buttons = []
    if member.role == "owner":
        buttons = [
            [_btn(m.name[:30], MenuCb(action=f"cln_u_{m.user_id}"))]
            for m in people
            if m.user_id != user.id
        ]
    await query.answer()
    await show(query, members_text(clan, people), _back(*buttons), visual="list")


@router.callback_query(MenuCb.filter(F.action.startswith("cln_u_")))
async def on_member(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    raw = callback_data.action[6:]
    if not raw.isdigit():
        await query.answer()
        return
    async with sf() as session:
        target = await session.get(User, int(raw))
    name = escape(target.display_name) if target else "Игрок"
    kb = _back(
        [_btn("Сделать главой", MenuCb(action=f"cln_o_{raw}"), "trophy")],
        [_btn("Исключить", MenuCb(action=f"cln_k_{raw}"), None, "danger")],
    )
    await query.answer()
    await show(query, f"<b>{name}</b>\n\nЧто сделать с игроком?", kb, visual=None)


def _confirm(text: str, yes: str, action: str) -> tuple[str, InlineKeyboardMarkup]:
    return text, _back([_btn(yes, MenuCb(action=action), None, "danger")])


@router.callback_query(MenuCb.filter(F.action.regexp(r"^cln_[ko]_\d+$")))
async def on_member_ask(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    kind, raw = callback_data.action[4], callback_data.action[6:]
    async with sf() as session:
        target = await session.get(User, int(raw))
    name = escape(target.display_name) if target else "игрока"
    if kind == "k":
        text, kb = _confirm(f"Исключить <b>{name}</b> из клана?", "Да, исключить", f"cln_kk_{raw}")
    else:
        text, kb = _confirm(
            f"Передать роль главы игроку <b>{name}</b>? Вы станете обычным участником.",
            "Да, передать",
            f"cln_oo_{raw}",
        )
    await query.answer()
    await show(query, text, kb, visual=None)


@router.callback_query(MenuCb.filter(F.action.regexp(r"^cln_(kk|oo)_\d+$")))
async def on_member_do(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    kind, raw = callback_data.action[4:6], int(callback_data.action[7:])
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            if kind == "kk":
                name = await clans.kick(session, fresh, raw)
                done = f"{name} исключён из клана."
            else:
                name = await clans.transfer(session, fresh, raw)
                done = f"Теперь глава клана — {name}."
    except GameError as exc:
        await _fail(query, exc)
        return
    await query.answer(done, show_alert=True)
    await open_home(query, sf, user)


@router.callback_query(MenuCb.filter(F.action.in_({"cln_open", "cln_close"})))
async def on_open(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    want = callback_data.action == "cln_open"
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            await clans.set_open(session, fresh, want)
    except GameError as exc:
        await _fail(query, exc)
        return
    await open_home(query, sf, user)


# the invite
def invite_kb(url: str, owner: bool) -> InlineKeyboardMarkup:
    share = (
        "https://t.me/share/url?url="
        + quote(url)
        + "&text="
        + quote("Вступай в мой клан в FACEOFF — играем вместе за награды сезона!")
    )
    rows = [[InlineKeyboardButton(text="Отправить приглашение", url=share)]]
    if owner:
        rows.append([_btn("Новая ссылка", MenuCb(action="cln_ninv"))])
    return _back(*rows)


async def _invite(query: CallbackQuery, sf, user: User, bot_username: str, renew: bool) -> None:
    try:
        async with sf() as session, session.begin():
            if renew:
                fresh = await session.get(User, user.id)
                clan = await clans.new_invite(session, fresh)
                owner = True
            else:
                found = await clans.membership(session, user.id)
                if found is None:
                    raise GameError("Вы не в клане.")
                clan, member = found
                owner = member.role == "owner"
            url = clans.link(bot_username, clan)
            name = clan.name
    except GameError as exc:
        await _fail(query, exc)
        return
    text = (
        texts.icon("challenge", "⚔️")
        + f"<b>Позвать в клан «{escape(name)}»</b>\n\n"
        + "Отправьте другу ссылку — по ней можно вступить, даже если клан закрыт.\n\n"
        + escape(url)
    )
    if owner:
        text += "\n\n«Новая ссылка» отключит старую."
    await query.answer("Ссылка обновлена" if renew else None)
    await show(query, text, invite_kb(url, owner), visual=None)


@router.callback_query(MenuCb.filter(F.action == "cln_inv"))
async def on_invite(query: CallbackQuery, sf, user: User, bot_username: str = "") -> None:
    await _invite(query, sf, user, bot_username, renew=False)


@router.callback_query(MenuCb.filter(F.action == "cln_ninv"))
async def on_new_invite(query: CallbackQuery, sf, user: User, bot_username: str = "") -> None:
    await _invite(query, sf, user, bot_username, renew=True)


# leaving
@router.callback_query(MenuCb.filter(F.action == "cln_lv"))
async def on_leave_ask(query: CallbackQuery, sf, user: User) -> None:
    text, kb = _confirm(
        "Выйти из клана? Ваши очки останутся клану, вступить в другой можно через "
        f"{economy.CLAN_REJOIN_HOURS} ч. Если вы глава и в клане больше никого — клан распустится.",
        "Да, выйти",
        "cln_lvv",
    )
    await query.answer()
    await show(query, text, kb, visual=None)


@router.callback_query(MenuCb.filter(F.action == "cln_lvv"))
async def on_leave(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            name, dissolved = await clans.leave(session, fresh, _now())
    except GameError as exc:
        await _fail(query, exc)
        return
    await query.answer(
        f"Клан «{name}» распущен." if dissolved else f"Вы вышли из клана «{name}».",
        show_alert=True,
    )
    await open_home(query, sf, user)


# notices from the runner
def result_notice(p: dict) -> str:
    prize = "\n".join(f"• {escape(x)}" for x in p.get("prize") or [])
    return (
        texts.icon("trophy", "🏆")
        + f"<b>{escape(p['season'])}: итоги</b>\n\n"
        + f"Ваш клан «{escape(p['clan'])}» — <b>{p['place']} место</b>, {p['score']} очков.\n\n"
        + "Ваша награда:\n"
        + prize
    )


def kicked_notice(p: dict) -> str:
    return texts.icon("dot", "▫️") + f"Глава исключил вас из клана «{escape(p['clan'])}»."


def owner_notice(p: dict) -> str:
    return texts.icon("trophy", "🏆") + f"Теперь вы — глава клана «{escape(p['clan'])}»."
