"""One-time posts to every player (picture + text + buttons), resumable after a restart:
each delivery is recorded with grant_once("announce:<code>"). A post can also go once to our chat
and our channel, and wait a few minutes after an earlier post (the start time is stored)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import (
    BufferedInputFile,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from hockey_bot.db.models import AppSetting, RewardGrant, User
from hockey_bot.game import economy
from hockey_bot.game.ledger import grant_once
from hockey_bot.paths import project_root

log = logging.getLogger(__name__)


def chat_top_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Топ чата — призы каждый день</b>\n\n"
        + "Общайтесь в нашем чате @nhl_card: бот сам считает сообщения и в 00:00 МСК "
        + "награждает трёх самых активных игроков:\n"
        + icon("top", "🥇")
        + "<b>1.</b> 3 карты на выбор + 300 монет\n"
        + icon("cards", "🥈")
        + "<b>2.</b> карточка + 200 монет\n"
        + icon("packs", "🥉")
        + "<b>3.</b> карточка + 100 монет\n\n"
        + "Засчитываются сообщения от 3 символов, фото и стикеры — не чаще раза в 15 секунд, "
        + "минимум 10 за день. Текущий топ — команда /chattop прямо в чате.\n\n"
        + icon("challenge", "🎁")
        + "А за вступление в чат — эксклюзивная карта Ивана Морозова (MADE BY EPSTEIN): "
        + "меню → «Наши соцсети»."
    )


def salavat_event_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    return (
        icon("event", "🏒")
        + f"<b>Ивент «{economy.BS_EVENT_TITLE}»</b>\n\n"
        + f"Выиграйте {economy.BS_EVENT_WINS} матчей в @nhlplay_bot до 30.11 — и карта "
        + "<b>Марата Хуснутдинова</b> (OVR 77, Бостон) ваша.\n\n"
        + "Считаются победы, за которые бот начисляет награду за матч. Прогресс и карта — "
        + "кнопка «Земля Салавата» в меню бота."
    )


def salavat_bundle_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    return (
        icon("packs", "🎁")
        + f"<b>Набор «{economy.BS_BUNDLE_TITLE}» — {economy.BS_BUNDLE_PRICE_RUB} ₽</b>\n\n"
        + "• <b>Андрей Василевский</b>, OVR 78, вратарь — эксклюзив с огнём\n"
        + "• <b>Александр Жаровский</b>, OVR 77 — эксклюзив с огнём\n"
        + "• оформление «Башкортостан» для всех экранов бота\n"
        + f"• {economy.BS_BUNDLE_COINS} монет\n\n"
        + "Обе карты есть только в этом наборе. В продаже до 30.11.\n"
        + f"Купить: напишите @{economy.BS_BUNDLE_SELLER} — кнопка ниже откроет чат."
    )


def transfers_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    n = economy.TRANSFER_SBC_COUNT
    return (
        icon("cards", "🔁")
        + "<b>Новая коллекция — Transfers</b>\n\n"
        + "13 карт игроков, сменивших клуб в это трансферное окно: Марченко, Мерзликинс и Вуд "
        + "в «Торонто», Соколов и Зернов в «Ак Барсе», Дыбленко в «Торпедо» и другие. "
        + "OVR 72–76.\n\n"
        + icon("gift", "🎁")
        + "<b>Одна карта — в подарок каждому:</b> магазин → «Подарок Transfers», до 26.10. "
        + "Какая карта ваша, видно сразу.\n\n"
        + icon("cards", "🃏")
        + f"<b>Остальные — в «Трансферных сборках»:</b> сдайте {n} обычные карты клуба, "
        + f"из которого ушёл игрок, и получите его карту. Например, {n} карты «Коламбуса» → "
        + "Марченко."
    )


def creators_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    biggest = max(economy.TOURNAMENT_SIZES)
    return (
        icon("trophy", "🏆")
        + "<b>Креаторы в FACEOFF</b>\n\n"
        + "В боте появились официальные креаторы — авторы хоккейных каналов. Теперь они "
        + "проводят для вас:\n\n"
        + icon("challenge", "⚔️")
        + f"<b>Турниры</b> — на выбывание, сетка до {biggest} игроков, вход бесплатный. "
        + "Матчи как в рейтинге и начинаются сами, сетка обновляется в боте. Призы платит игра: "
        + "победителю — карта Team of the Week на выбор и монеты.\n\n"
        + icon("gift", "🎁")
        + "<b>Розыгрыши</b> — монеты, карты на выбор и карты из коллекции самого креатора. "
        + "Приз приходит в бот сразу после итогов.\n\n"
        + icon("top", "📊")
        + "<b>Поддержите креатора</b> — ваши матчи приносят ему очки месяца. Лучшие креаторы "
        + "месяца и самые активные фанаты креатора №1 получают награды.\n\n"
        + icon("play", "🏒")
        + "Ведёте канал о хоккее? Подайте заявку: меню → «Креаторы» → «Стать креатором»."
    )


def _creators_picture() -> bytes:
    from hockey_bot.bot.rendering_creators import render_announce

    return render_announce()


def allstar_text(reminder: bool = False) -> str:
    """All★Star: the start of «Переезд из ICE Cards» and the reminder two days before the end."""
    from html import escape

    from hockey_bot.bot.texts import icon
    from hockey_bot.game import allstar

    end = (allstar.END + timedelta(hours=3)).strftime("%d.%m")
    head = (
        f"<b>All★Star: осталось {economy.ALLSTAR_REMIND_DAYS} дня</b>"
        if reminder
        else "<b>All★Star: переезд из ICE Cards</b>"
    )
    return (
        icon("trophy", "⭐")
        + head
        + "\n\nПереезжайте со своей коллекцией — получите звезду All★Star!\n\n"
        + "Передайте карту из ICE Cards на аккаунт "
        + f"<b>{escape(economy.ALLSTAR_ICE_ACCOUNT)}</b> и подайте заявку в @nhlplay_bot:\n"
        + "• легендарная карта → карта U23 Stars на выбор\n"
        + "• хроматическая карта → карта Ural Stars на выбор\n"
        + "• карта 98–99 → карта RUS Stars или World Stars на выбор\n\n"
        + "12 карт All★Star — только за переезд, их нет в паках и магазине. "
        + f"Акция идёт до {end} включительно, подробности — в меню бота, кнопка "
        + "«All★Star: переезд из ICE»."
    )


def _allstar_picture() -> bytes:
    """The best card of each All★Star team, from the seed file (no database needed)."""
    from hockey_bot.bot.rendering import render_cards
    from hockey_bot.db.models import CardTemplate, UserCard
    from hockey_bot.game import allstar
    from hockey_bot.game.cards import _owned

    best: dict[str, dict] = {}
    for c in allstar.load_seed():
        team = allstar.tier_of(c["id"])
        if team not in best or c["base_ovr"] > best[team]["base_ovr"]:
            best[team] = c
    cards = []
    for c in best.values():
        tpl = CardTemplate(
            id=c["id"],
            collection=allstar.COLLECTION,
            league=c["league"],
            club=c["club"],
            club_ru=c["club_ru"],
            first_name=c["first_name"],
            last_name=c["last_name"],
            number=c.get("number"),
            position=c["position"],
            base_ovr=c["base_ovr"],
            stats=c["stats"],
            has_photo=bool(c.get("image")),
            images={},
        )
        cards.append(_owned(UserCard(id=0, template_id=tpl.id, level=0, source=""), tpl))
    return render_cards("All Star\nПереезд из ICE Cards", cards, "allstar")


def _allstar_reminder_at() -> str:
    from hockey_bot.game import allstar

    return (allstar.END - timedelta(days=economy.ALLSTAR_REMIND_DAYS)).isoformat()


def hunt_text() -> str:
    """«Охота за элитой»: the start post (players, the chat, the channel)."""
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import hunt

    end = (hunt.END + timedelta(hours=3) - timedelta(minutes=1)).strftime("%d.%m")
    steps = " · ".join(
        f"{n} — {f'{v} монет' if k == 'coins' else economy.COIN_PACKS[str(v)]['title']}"
        for n, k, v in economy.HUNT_STEPS
    )
    return (
        icon("trophy", "🎯")
        + f"<b>Ивент «{economy.HUNT_TITLE}» — до {end}</b>\n\n"
        + "Неделя охоты: играйте и собирайте жетоны.\n"
        + f"• победа в рейтинговом матче — {economy.HUNT_TOKENS_WIN}\n"
        + f"• «Вечерний кубок FACEOFF» в 21:00 МСК — {economy.HUNT_TOKENS_CUP}, "
        + f"победа в нём — {economy.HUNT_TOKENS_CUP_WIN}\n\n"
        + f"Ступени: {steps}.\n"
        + f"Топ-{economy.HUNT_TOP} охотников получает карту Team of the Season на выбор.\n\n"
        + "Новое в магазине — «Паки с шансами» за монеты, "
        + "в них есть Team of the Week и Team of the Season."
    )


def _hunt_picture() -> bytes:
    from hockey_bot.bot.rendering import render_summary

    return render_summary(hunt_text(), "screen")


GIFT_ICONS = {
    "coins": ("coin", "🪙"),
    "pack": ("packs", "🎁"),
    "pass_xp": ("pass", "🎟"),
    "card": ("trophy", "🏆"),
}
WEEKDAYS = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")


def gift_week_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy, giftweek

    lines = [
        icon("gift", "🎁") + "<b>Неделя подарков в FACEOFF</b>",
        "",
        "Семь дней подряд — подарок каждый день. Он лежит в магазине, забрать его можно только "
        "в свой день, так что заходите каждый день:",
        "",
    ]
    for i, (kind, _) in enumerate(economy.GIFT_WEEK):
        day = giftweek.day_date(i)
        lines.append(
            icon(*GIFT_ICONS[kind])
            + f"<b>{WEEKDAYS[day.weekday()]} {day:%d.%m}</b> — {giftweek.title(i)}"
        )
    lines += ["", "Первый подарок уже ждёт: меню → «Магазин»."]
    return "\n".join(lines)


def _totw_lines(rows: list[tuple[str, str, str]]) -> str:
    from hockey_bot.bot.texts import icon

    icons = {"G": ("goalie", "🥅"), "D": ("defense", "🛡")}
    return "\n".join(
        icon(*icons.get(pos, ("forward", "🏒"))) + f"<b>{name}</b> · {why}"
        for pos, name, why in rows
    )


def _totw_tail() -> str:
    from hockey_bot.bot.texts import icon

    return (
        "\n\n"
        + icon("shop", "🛒")
        + "Все шесть — уже в боте. Любую карту недели можно взять за 5000 монет, "
        + "не больше двух, до 25.10 — @nhlplay_bot"
    )


def totw3_khl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда недели КХЛ · Week 03</b> (12–18 октября)\n\n"
        + _totw_lines(
            [
                (
                    "G",
                    "Андрей Шутов (Барыс) · 77",
                    "лучший вратарь недели: 98,3% отражённых "
                    "бросков, «сухарь» против «Сибири» (1:0)",
                ),
                (
                    "D",
                    "Валерий Орехов (Металлург) · 77",
                    "лучший защитник недели: 5 (2+3) очков "
                    "за 3 матча и победный гол в овертайме против «Торпедо»",
                ),
                (
                    "RW",
                    "Шелдон Ремпал (Салават Юлаев) · 78",
                    "лучший нападающий недели: 4 (3+1) очка за 3 матча",
                ),
                (
                    "C",
                    "Майкл Маклауд (Авангард) · 76",
                    "первый хет-трик в КХЛ, «Автомобилисту» (4:2)",
                ),
                ("LW", "Даниэль Спронг (Автомобилист) · 76", "дубль против «Металлурга»"),
                (
                    "C",
                    "Максим Загребин (Салават Юлаев) · 76",
                    "лучший новичок недели: 3 (1+2) очка и победная шайба «Нефтехимику»",
                ),
            ]
        )
        + _totw_tail()
    )


def totw3_nhl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда недели НХЛ · Week 03</b> (12–18 октября)\n\n"
        + _totw_lines(
            [
                (
                    "LW",
                    "Брэди Ткачук (Флорида) · 78",
                    "10 (6+4) очков, лучший нападающий недели в лиге",
                ),
                ("C", "Сэм Райнхарт (Флорида) · 78", "8 (5+3) очков"),
                ("RW", "Марк Стоун (Вегас) · 77", "7 (4+3) очков"),
                ("D", "Сет Джонс (Флорида) · 77", "9 передач, лучший защитник недели"),
                ("D", "Нил Пионк (Виннипег) · 76", "5 (1+4) очков, «+4»"),
                ("G", "Илья Сорокин (Айлендерс) · 76", "2 победы из 2, 94,5% отражённых бросков"),
            ]
        )
        + _totw_tail()
    )


def _event_picture() -> bytes:
    from hockey_bot.bot import rendering, texts
    from hockey_bot.game import bashkortostan, economy

    view = bashkortostan.View(True, 0, economy.BS_EVENT_WINS, False)
    return rendering.render_summary(texts.bashkortostan_event_text(view), "bashkortostan")


def _bundle_picture() -> bytes:
    from hockey_bot.bot import rendering, texts

    return rendering.render_summary(texts.offer_text("bs_bundle"), "offer")


def _button(text: str, url: str | None = None, action: str | None = None) -> InlineKeyboardButton:
    if url:
        return InlineKeyboardButton(text=text, url=url)
    from hockey_bot.bot.callbacks import MenuCb

    return InlineKeyboardButton(text=text, callback_data=MenuCb(action=action).pack())


def _seller() -> str:
    from hockey_bot.bot.keyboards import seller_url

    return seller_url()


@dataclass(frozen=True, slots=True)
class Post:
    code: str
    image: str | Callable[[], bytes]  # a file under data/ or a renderer
    text: str | Callable[[], str]
    dm_buttons: Callable[[str], list[InlineKeyboardButton]]  # bot username -> buttons
    public_buttons: Callable[[str], list[InlineKeyboardButton]] | None = None  # chat + channel
    after: tuple[str, int] | None = None  # (code of an earlier post, seconds after it started)
    at: str | None = None  # not before this moment (UTC, ISO); a later post waits for it
    dm: bool = True  # False: only the public post, no message to the players
    channel_only: bool = False  # the public post goes to the channel, not to the chat


POSTS: tuple[Post, ...] = (
    Post(
        "chattop1",
        "announce/chat_top.jpg",
        chat_top_text,
        lambda bot: [_button("Зайти в чат", url="https://t.me/nhl_card")],
    ),
    # «Земля Салавата»: the event first, the bundle five minutes later; players, chat, channel
    Post(
        "salavat_event",
        _event_picture,
        salavat_event_text,
        lambda bot: [_button("Открыть ивент", action="bs")],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
    ),
    Post(
        "salavat_bundle",
        _bundle_picture,
        salavat_bundle_text,
        lambda bot: [
            _button("Купить", url=_seller()),
            _button("Что в наборе", action="offer_bs_bundle"),
        ],
        lambda bot: [_button("Купить", url=_seller())],
        after=("salavat_event", 300),
    ),
    # Transfers: players only (the gift and the challenges are in the bot)
    Post(
        "transfers",
        "announce/transfers.jpg",
        transfers_text,
        lambda bot: [
            _button("Забрать подарок", action="packs"),
            _button("Трансферные сборки", action="sbc"),
        ],
    ),
    # Creators: the launch of the section, to players, the chat and the channel
    Post(
        "creators_launch",
        _creators_picture,
        creators_text,
        lambda bot: [_button("Открыть «Креаторы»", action="creators")],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
    ),
    # TOTW Week 03: the channel only, KHL first and NHL a minute later
    Post(
        "totw3_khl",
        "announce/totw_03_khl.jpg",
        totw3_khl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        dm=False,
        channel_only=True,
    ),
    Post(
        "totw3_nhl",
        "announce/totw_03_nhl.jpg",
        totw3_nhl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        after=("totw3_khl", 60),
        dm=False,
        channel_only=True,
    ),
    # the same TOTW Week 03 posts to every player, with a button to the week's offer
    Post(
        "totw3_khl_dm",
        "announce/totw_03_khl.jpg",
        totw3_khl_text,
        lambda bot: [_button("Взять карту недели", action="packs")],
    ),
    Post(
        "totw3_nhl_dm",
        "announce/totw_03_nhl.jpg",
        totw3_nhl_text,
        lambda bot: [_button("Взять карту недели", action="packs")],
        after=("totw3_khl_dm", 60),
    ),
    # «Неделя подарков»: players only, the moment the first gift opens (13.10 12:00 MSK).
    # Timed posts stay last: run() sends the posts one by one and this one waits for its time.
    Post(
        "gift_week",
        "announce/gift_week.jpg",
        gift_week_text,
        lambda bot: [_button("Забрать подарок", action="packs")],
        at=economy.GIFT_WEEK_START,
    ),
    # «Охота за элитой»: players, the chat and the channel at noon of the first day
    Post(
        "hunt_start",
        _hunt_picture,
        hunt_text,
        lambda bot: [_button("Открыть ивент", action="hunt")],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        at=economy.HUNT_POST_AT,
    ),
    # All★Star «Переезд из ICE Cards»: players, the chat and the channel at the start (03.11)
    # and two days before the end
    Post(
        "allstar_start",
        _allstar_picture,
        allstar_text,
        lambda bot: [_button("Подать заявку", action="allstar")],
        lambda bot: [_button("Открыть бота", url=f"https://t.me/{bot}")],
        at=economy.ALLSTAR_START,
    ),
    Post(
        "allstar_reminder",
        _allstar_picture,
        lambda: allstar_text(reminder=True),
        lambda bot: [_button("Подать заявку", action="allstar")],
        lambda bot: [_button("Открыть бота", url=f"https://t.me/{bot}")],
        at=_allstar_reminder_at(),
    ),
)


async def _pending(sf, code: str, started: datetime | None = None) -> list[tuple[int, int]]:
    """Players who have not got the post yet. Only accounts that existed when the post started:
    a newcomer who joins later must not get old posts after every restart."""
    done = select(RewardGrant.user_id).where(RewardGrant.source_key == f"announce:{code}")
    async with sf() as session:
        query = select(User.id, User.tg_id).where(
            User.is_bot.is_(False), User.is_banned.is_(False), User.id.not_in(done)
        )
        if started is not None:
            query = query.where(User.created_at <= started)
        rows = await session.execute(query.order_by(User.id))
        return [(a, b) for a, b in rows.all()]


async def _started(sf, code: str, mark: bool) -> datetime | None:
    """When the post started going out (set once, so a restart keeps the 5 minutes)."""
    key = f"announce:{code}:at"
    async with sf() as session, session.begin():
        if mark:
            await session.execute(
                insert(AppSetting)
                .values(key=key, value={"at": datetime.now(UTC).isoformat()})
                .on_conflict_do_nothing(index_elements=["key"])
            )
        row = await session.get(AppSetting, key)
    return datetime.fromisoformat(row.value["at"]) if row else None


def _photo(post: Post) -> object:
    if callable(post.image):
        return BufferedInputFile(post.image(), f"{post.code}.jpg")
    return FSInputFile(project_root() / "data" / post.image)


async def _public(bot, sf, post: Post, text: str, username: str) -> None:
    """Once to our chat and our channel (recorded before sending: never twice)."""
    from hockey_bot.bot.community_sync import once, targets

    if post.public_buttons is None:
        return
    async with sf() as session, session.begin():
        first = await once(session, f"announce:{post.code}:public")
    if not first:
        return
    markup = InlineKeyboardMarkup(inline_keyboard=[[b] for b in post.public_buttons(username)])
    for target in [economy.SOCIAL_CARDS["channel"][1]] if post.channel_only else targets():
        try:
            await bot.send_photo(
                target, _photo(post), caption=text, parse_mode="HTML", reply_markup=markup
            )
        except Exception:
            log.warning("announce public post failed", exc_info=True)


async def send_post(bot, sf, post: Post, username: str = "nhlplay_bot") -> tuple[int, int]:
    if post.at:
        wait = (datetime.fromisoformat(post.at) - datetime.now(UTC)).total_seconds()
        if wait > 0:
            await asyncio.sleep(wait)
    if post.after:
        earlier, delay = post.after
        started = await _started(sf, earlier, mark=False)
        if started is None:  # the earlier post has not gone out yet
            return 0, 0
        wait = (started + timedelta(seconds=delay) - datetime.now(UTC)).total_seconds()
        if wait > 0:
            await asyncio.sleep(wait)
    started = await _started(sf, post.code, mark=True)
    text = post.text() if callable(post.text) else post.text
    await _public(bot, sf, post, text, username)
    if not post.dm:
        log.info(f"announce {post.code}: public only")
        return 0, 0
    markup = InlineKeyboardMarkup(inline_keyboard=[[b] for b in post.dm_buttons(username)])
    photo: object = _photo(post)
    sent = failed = 0
    for user_id, tg_id in await _pending(sf, post.code, started):
        try:
            msg = await bot.send_photo(
                tg_id, photo, caption=text, parse_mode="HTML", reply_markup=markup
            )
            if msg.photo:
                photo = msg.photo[-1].file_id  # upload once, then reuse
            sent += 1
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
            continue  # this player gets it on the next start
        except TelegramForbiddenError:
            failed += 1
        except Exception:
            log.warning("announce failed", exc_info=True)
            failed += 1
        async with sf() as session, session.begin():
            await grant_once(session, user_id, f"announce:{post.code}")
        await asyncio.sleep(0.05)
    log.info(f"announce {post.code}: sent {sent}, failed {failed}")
    return sent, failed


async def run(bot, sf) -> None:
    await asyncio.sleep(40)
    try:
        username = (await bot.get_me()).username or "nhlplay_bot"
    except Exception:
        username = "nhlplay_bot"
    for post in POSTS:
        try:
            await send_post(bot, sf, post, username)
        except Exception:
            log.exception("announce run failed")
