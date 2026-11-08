"""Admin commands. Available only to Telegram ids from ADMIN_IDS."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta
from html import escape

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.filters import Command, CommandObject
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    ForceReply,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy import select

from hockey_bot.bot.callbacks import AdminCb
from hockey_bot.db.models import Broadcast, ErrorLog, Match, RealMatch
from hockey_bot.game import admin, economy, predictions, support
from hockey_bot.game.errors import GameError
from hockey_bot.game.matches import export_for_replay, load_segments
from hockey_bot.sim.engine import replay
from hockey_bot.sim.types import Lineup, Tactic

log = logging.getLogger(__name__)

ADMIN_HELP = (
    "<b>Админ-команды</b>\n"
    "/bears — итоги розыгрыша мишек; /bears post — отправить их ещё раз\n"
    "/user &lt;tg_id|#id&gt; — карточка игрока\n"
    "/find_card &lt;фамилия&gt; — найти id карточки\n"
    "/give_card &lt;tg_id|#id&gt; &lt;card_id&gt; [уровень 0–5]\n"
    "/give_coins &lt;tg_id|#id&gt; &lt;сумма&gt; (можно отрицательную)\n"
    "/set_balance &lt;tg_id|#id&gt; &lt;баланс&gt;\n"
    "/mm_stop и /mm_start — остановить или запустить подбор\n"
    "/bots_off и /bots_on — выключить или включить ботов-соперников\n"
    "/tickets — открытые обращения в поддержку\n"
    "/suspects — подозрения в автокликере; /check_user и /uncheck &lt;tg_id&gt;\n"
    "/unblock &lt;tg_id&gt; — снять бан, блок матчей и проваленные проверки\n"
    "/reply &lt;номер&gt; &lt;текст&gt; — ответить на обращение\n"
    "/cancel_match &lt;id&gt; — отменить зависший матч (без наград)\n"
    "/replay &lt;id&gt; — воспроизвести матч по seed и выгрузить JSON\n"
    "/broadcast &lt;текст&gt; — рассылка (с подтверждением)\n"
    "/errors — последние ошибки\n"
    "/give_plus &lt;tg_id|#id&gt; &lt;дни&gt; — выдать FACEOFF+ для теста\n"
    "/sp_bundle &lt;tg_id|#id&gt; — выдать «Ранний доступ» (Стимпанк)\n"
    "/hw_bundle &lt;tg_id|#id&gt; — выдать «Набор Хэллоуина»\n"
    "/elite_ok &lt;tg_id|#id&gt; — подтвердить розовую аву «Элиты FACEOFF» (бот её не видит)\n"
    "/elite_stats — сколько людей в «Элите FACEOFF», сердечки, цели, топ-5\n"
    "/give_pass &lt;tg_id|#id&gt; — выдать FACEOFF Pass+ на текущий сезон\n"
    "/starter &lt;tg_id|#id&gt; — выдать «Стартовый набор» (только первая покупка)\n"
    "/give_sp &lt;tg_id|#id&gt; &lt;шестерёнки&gt; &lt;чертежи&gt; — для теста\n"
    "/give_pack &lt;tg_id|#id&gt; &lt;single|standard|pick72|pick75|pick:коллекция&gt; — выдать карты на выбор\n"
    "/stats [дни] — статистика бота за сегодня или за N дней\n"
    "/ad &lt;время МСК&gt; [расход ₽] — приток с момента рекламы: /ad 12:00 1500, /ad 08.11 12:00\n"
    "/salavat_check &lt;ник|tg_id|#id&gt; — победы в «Земле Салавата» и забрал ли Хуснутдинова\n"
    "/promo_stats — промокоды блогеров: активации и ссылки\n"
    "/contest_stats — розыгрыш с партнёром: участники и билеты\n"
    "/creators_admin — креаторы, заявки и команды для них\n"
    "/real_open — реальные матчи без расчёта (id для правки)\n"
    "/real_result &lt;id&gt; &lt;хозяева&gt; &lt;гости&gt; — вписать итоговый счёт (с ОТ/буллитами)"
)


def build_giver_router() -> Router:
    """/bs_bundle, /hw_bundle, /sp_bundle, /give_pass and /starter <tg_id|#id>: what the seller
    sells by hand («Земля Салавата», the Halloween bundle, Steampunk early access, FACEOFF Pass+,
    «Стартовый набор»), for one account only.

    The seller takes the payment himself until the provider is on, so only his Telegram id
    may give it (economy.BS_BUNDLE_GIVER_TG_ID), whether he is in ADMIN_IDS or not.
    """
    router = Router(name="bs_giver")
    router.message.filter(F.from_user.id == economy.BS_BUNDLE_GIVER_TG_ID)

    @router.message(Command("bs_bundle"))
    async def cmd_bs_bundle(message: Message, command: CommandObject, sf) -> None:
        parts = (command.args or "").split()
        if not parts:
            await message.answer("Формат: /bs_bundle &lt;tg_id|#id&gt;")
            return
        try:
            async with sf() as s, s.begin():
                user, got = await admin.give_bs_bundle(s, message.from_user.id, parts[0])
        except GameError as exc:
            await message.answer(exc.message)
            return
        await message.answer(
            f"«{economy.BS_BUNDLE_TITLE}» игроку #{user.id}: "
            + escape("; ".join(got) or "уже выдан")
        )

    @router.message(Command("hw_bundle"))
    async def cmd_hw_bundle(message: Message, command: CommandObject, sf) -> None:
        parts = (command.args or "").split()
        if not parts:
            await message.answer("Формат: /hw_bundle &lt;tg_id|#id&gt;")
            return
        try:
            async with sf() as s, s.begin():
                user, got = await admin.give_hw_bundle(s, message.from_user.id, parts[0])
        except GameError as exc:
            await message.answer(exc.message)
            return
        await message.answer(
            f"Набор Хэллоуина игроку #{user.id}: " + escape("; ".join(got) or "уже выдан")
        )

    @router.message(Command("sp_bundle"))
    async def cmd_sp_bundle(message: Message, command: CommandObject, sf) -> None:
        parts = (command.args or "").split()
        if not parts:
            await message.answer("Формат: /sp_bundle &lt;tg_id|#id&gt;")
            return
        try:
            async with sf() as s, s.begin():
                user, got = await admin.give_sp_bundle(s, message.from_user.id, parts[0])
        except GameError as exc:
            await message.answer(exc.message)
            return
        await message.answer(
            f"Ранний доступ игроку #{user.id}: " + escape("; ".join(got) or "уже выдан")
        )

    @router.message(Command("pass_boost"))
    async def cmd_pass_boost_seller(message: Message, command: CommandObject, sf) -> None:
        await _pass_boost(message, command, sf)

    @router.message(Command("give_pass"))
    async def cmd_give_pass(message: Message, command: CommandObject, sf) -> None:
        parts = (command.args or "").split()
        if not parts:
            await message.answer("Формат: /give_pass &lt;tg_id|#id&gt;")
            return
        try:
            async with sf() as s, s.begin():
                user, new = await admin.give_pass(
                    s, message.from_user.id, parts[0], datetime.now(UTC)
                )
        except GameError as exc:
            await message.answer(exc.message)
            return
        await message.answer(pass_given_text(user.id, new))

    @router.message(Command("starter"))
    async def cmd_starter(message: Message, command: CommandObject, sf) -> None:
        parts = (command.args or "").split()
        if not parts:
            await message.answer("Формат: /starter &lt;tg_id|#id&gt;")
            return
        try:
            async with sf() as s, s.begin():
                user, got = await admin.give_starter(s, message.from_user.id, parts[0])
        except GameError as exc:
            await message.answer(exc.message)
            return
        await message.answer(starter_given_text(user.id, got))

    return router


STARTER_ASK = (
    f"«{economy.STARTER_TITLE}»: ответьте на это сообщение tg_id игрока или его #id — "
    "набор выдастся сразу."
)


def starter_given_text(user_id: int, got: list[str]) -> str:
    return f"«{economy.STARTER_TITLE}» игроку #{user_id}: " + escape("; ".join(got) or "уже выдан")


def pass_boost_text(user_id: int, levels: int) -> str:
    if not levels:
        return f"«Рывок» у игрока #{user_id} уже был в этом сезоне."
    return f"FACEOFF Pass+ «Рывок» выдан игроку #{user_id}: Pass+ и +{levels} уровней."


async def _pass_boost(message: Message, command: CommandObject, sf) -> None:
    parts = (command.args or "").split()
    if not parts:
        await message.answer("Формат: /pass_boost &lt;tg_id|#id&gt;")
        return
    try:
        async with sf() as s, s.begin():
            user, levels = await admin.give_pass_boost(
                s, message.from_user.id, parts[0], datetime.now(UTC)
            )
    except GameError as exc:
        await message.answer(exc.message)
        return
    await message.answer(pass_boost_text(user.id, levels))


def pass_given_text(user_id: int, new: bool) -> str:
    if not new:
        return f"FACEOFF Pass+ у игрока #{user_id} уже есть на этот сезон."
    return f"FACEOFF Pass+ выдан игроку #{user_id} на текущий сезон."


def build_router(admin_ids: frozenset[int]) -> Router:
    router = Router(name="admin")
    router.message.filter(F.from_user.id.in_(admin_ids))
    router.callback_query.filter(F.from_user.id.in_(admin_ids))

    def args(command: CommandObject, n: int) -> list[str]:
        parts = (command.args or "").split()
        if len(parts) < n:
            raise GameError("Не хватает аргументов. Справка: /admin")
        return parts

    async def run(message: Message, coro_factory) -> None:
        try:
            text = await coro_factory()
        except GameError as exc:
            text = exc.message
        except ValueError:
            text = "Неверный формат числа."
        await message.answer(text)

    @router.message(Command("admin"))
    async def cmd_admin(message: Message) -> None:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=f"Выдать «{economy.STARTER_TITLE}»",
                        callback_data=AdminCb(action="starter").pack(),
                    )
                ]
            ]
        )
        await message.answer(ADMIN_HELP, reply_markup=kb)

    @router.callback_query(AdminCb.filter(F.action == "starter"))
    async def on_starter_button(query: CallbackQuery) -> None:
        """The panel button: ask for the player; the reply to this exact message gives the set."""
        await query.answer()
        await query.message.answer(
            STARTER_ASK,
            reply_markup=ForceReply(input_field_placeholder="tg_id или #id"),
        )

    @router.message(F.reply_to_message.text == STARTER_ASK, F.text)
    async def on_starter_reply(message: Message, sf) -> None:
        ref = message.text.strip().split()[0]
        try:
            async with sf() as s, s.begin():
                user, got = await admin.give_starter(s, message.from_user.id, ref)
        except GameError as exc:
            await message.answer(exc.message)
            return
        await message.answer(starter_given_text(user.id, got))

    @router.message(Command("bears"))
    async def cmd_bears(message: Message, command: CommandObject, sf) -> None:
        """/bears — the draw of the bear giveaway; /bears post — send the result again."""
        from hockey_bot.bot.tricksync import post_bears
        from hockey_bot.db.models import User
        from hockey_bot.game import bears

        async with sf() as s:
            res = await bears.result(s)
            pool = len(await bears.entrants(s, admin_ids))
            users = [await s.get(User, uid) for uid in (res or {}).get("user_ids", [])]
        if res is None:
            await message.answer(
                f"Розыгрыш ещё не проведён. Участников сейчас: {pool}. "
                f"Окно: {bears.START:%d.%m %H:%M}–{bears.END:%d.%m %H:%M} UTC."
            )
            return
        lines = "\n".join(
            f"{i}. {escape(u.display_name)} · tg {u.tg_id} · #{u.id}"
            for i, u in enumerate((u for u in users if u), 1)
        )
        text = (
            f"<b>{escape(economy.BEARS['title'])}</b>\n"
            f"Разыгран: {escape(str(res.get('at', '')))}\n"
            f"Участников при розыгрыше: {res.get('entrants', '?')} (сейчас по матчам: {pool})\n\n"
            f"Победители:\n{lines or 'никого'}"
        )
        if (command.args or "").strip() == "post":
            report = await post_bears(message.bot, admin_ids, users)
            text += "\n\nОтправка:\n" + "\n".join(
                f"{escape(chat)}: {'доставлено' if err is None else escape(err)}"
                for chat, err in report.items()
            )
        else:
            text += "\n\n/bears post — отправить итоги в канал и админам ещё раз."
        await message.answer(text)

    @router.message(Command("stats"))
    async def cmd_stats(message: Message, command: CommandObject, sf) -> None:
        """/stats — today since midnight MSK; /stats 7 — the last 7 days (up to 90)."""
        from datetime import timedelta

        from hockey_bot.bot import texts
        from hockey_bot.bot.presentation import show
        from hockey_bot.game import stats
        from hockey_bot.game.rewards import day_start

        raw = (command.args or "").strip()
        days = min(90, int(raw)) if raw.isdigit() and int(raw) > 0 else 1
        since = day_start(datetime.now(UTC)) - timedelta(days=days - 1)
        async with sf() as s:
            report = await stats.day_report(s, since)
        await show(message, texts.admin_stats_text(report, days), None, visual="admin_stats")

    @router.message(Command("ad"))
    async def cmd_ad(message: Message, command: CommandObject, sf) -> None:
        """/ad 12:00 [1500] — the players who came since 12:00 MSK today and the payback."""
        from hockey_bot.bot import texts
        from hockey_bot.game import stats

        async def do():
            parts = (command.args or "").split()
            cost = None
            if len(parts) > 1:
                last = parts[-1].lower().rstrip("₽р").removesuffix("руб").rstrip(".")
                if last.isdigit() and int(last) > 23:  # an hour is at most 23
                    cost, parts = int(last), parts[:-1]
            since = stats.parse_since(" ".join(parts), datetime.now(UTC))
            async with sf() as s:
                report = await stats.ad_report(s, since, cost)
            return texts.admin_ad_text(report)

        await run(message, do)

    @router.message(Command("salavat_check"))
    async def cmd_salavat_check(message: Message, command: CommandObject, sf) -> None:
        from hockey_bot.bot import texts
        from hockey_bot.game import bashkortostan

        async def do():
            ref = (command.args or "").strip()
            if not ref:
                raise GameError("Укажите ник, Telegram ID или #id: /salavat_check treezy")
            async with sf() as s:
                rows = await bashkortostan.admin_check(s, ref)
            return texts.admin_salavat_check_text(rows)

        await run(message, do)

    @router.message(Command("contest_stats"))
    async def cmd_contest_stats(message: Message, sf) -> None:
        from hockey_bot.game import contest

        async with sf() as s:
            st = await contest.stats(s)
        await message.answer(
            f"<b>{contest.C['title']}</b>\n"
            f"Участников: {st.entries} (из них новых аккаунтов: {st.since_post})\n"
            f"Билетов: {st.tickets}\n"
            f"Итоги: {(contest.END + timedelta(hours=3)):%d.%m %H:%M} МСК"
        )

    @router.message(Command("promo_stats"))
    async def cmd_promo_stats(message: Message, sf) -> None:
        from hockey_bot.game import promo

        async with sf() as s:
            rows = await promo.stats(s)
        me = await message.bot.get_me()
        lines = ["<b>Промокоды</b>"] + [
            f"<code>{r.code}</code> · {escape(r.blogger)} · {r.used}/{r.limit}\n"
            f"{promo.link(me.username or 'nhlplay_bot', r.code)}"
            for r in rows
        ]
        await message.answer("\n".join(lines) if rows else "Промокодов нет.")

    @router.message(Command("user"))
    async def cmd_user(message: Message, command: CommandObject, sf) -> None:
        async def do():
            (ref,) = args(command, 1)[:1]
            async with sf() as s:
                info = await admin.user_info(s, ref)
            u = info.user
            return (
                f"#{u.id} · tg {u.tg_id} · {escape(u.display_name)}\n"
                f"Сторона: {u.side} · эло {u.rating} · монеты {u.coins}\n"
                f"Матчи {u.matches_played} (В {u.wins} / ПОТ {u.ot_losses} / П {u.losses})\n"
                f"Карточки: {info.cards} · активный матч: {u.active_match_id or '—'}\n"
                f"Создан: {u.created_at:%Y-%m-%d %H:%M} UTC · бан: {'да' if u.is_banned else 'нет'}"
            )

        await run(message, do)

    @router.message(Command("find_card"))
    async def cmd_find(message: Message, command: CommandObject, sf) -> None:
        async def do():
            query = (command.args or "").strip()
            if not query:
                raise GameError("Укажите фамилию: /find_card mcdavid")
            async with sf() as s:
                rows = await admin.search_templates(s, query)
            if not rows:
                return "Ничего не найдено."
            return "\n".join(f"<code>{t.id}</code> · {t.position} · {t.base_ovr}" for t in rows)

        await run(message, do)

    @router.message(Command("give_card"))
    async def cmd_give_card(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 2)
            level = int(parts[2]) if len(parts) > 2 else 0
            async with sf() as s, s.begin():
                user, card = await admin.give_card(
                    s, message.from_user.id, parts[0], parts[1], level
                )
            return f"Выдано игроку #{user.id}: {escape(card.name)} ({card.collection_name}, OVR {card.ovr})"

        await run(message, do)

    @router.message(Command("give_plus"))
    async def cmd_give_plus(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 2)
            async with sf() as s, s.begin():
                user, until = await admin.give_plus(
                    s, message.from_user.id, parts[0], int(parts[1]), datetime.now(UTC)
                )
            return f"FACEOFF+ игроку #{user.id} до {until:%d.%m.%Y %H:%M} UTC"

        await run(message, do)

    @router.message(Command("sp_bundle"))
    async def cmd_sp_bundle(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 1)
            async with sf() as s, s.begin():
                user, got = await admin.give_sp_bundle(s, message.from_user.id, parts[0])
            return f"Ранний доступ игроку #{user.id}: " + escape("; ".join(got) or "уже выдан")

        await run(message, do)

    @router.message(Command("hw_bundle"))
    async def cmd_hw_bundle(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 1)
            async with sf() as s, s.begin():
                user, got = await admin.give_hw_bundle(s, message.from_user.id, parts[0])
            return f"Набор Хэллоуина игроку #{user.id}: " + escape("; ".join(got) or "уже выдан")

        await run(message, do)

    @router.message(Command("elite_stats"))
    async def cmd_elite_stats(message: Message, sf) -> None:
        from hockey_bot.game import elite

        async with sf() as s:
            st = await elite.stats(s)
        goals = ", ".join(str(n) for n in st.goals) or "пока нет"
        top = "\n".join(f"{p.place}. {escape(p.name)} — {p.hearts}" for p in st.top) or "—"
        await message.answer(
            "<b>Элита FACEOFF</b>\n\n"
            f"Вступили: <b>{st.joined}</b>\n"
            f"Сейчас с розовой авой (счётчик): <b>{st.pink}</b>\n"
            f"Сердечек заработано: {st.earned}, потрачено: {st.spent}\n"
            f"Взятые цели: {goals}\n\n<b>Топ-5</b>\n{top}"
        )

    @router.message(Command("elite_ok"))
    async def cmd_elite_ok(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 1)
            async with sf() as s, s.begin():
                user, got = await admin.elite_ok(
                    s, message.from_user.id, parts[0], datetime.now(UTC)
                )
            state = "вступил в элиту, карта выдана" if got.joined else "ава подтверждена"
            return f"Элита FACEOFF, игрок #{user.id}: {state}"

        await run(message, do)

    @router.message(Command("give_pass"))
    async def cmd_give_pass(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 1)
            async with sf() as s, s.begin():
                user, new = await admin.give_pass(
                    s, message.from_user.id, parts[0], datetime.now(UTC)
                )
            return pass_given_text(user.id, new)

        await run(message, do)

    @router.message(Command("starter"))
    async def cmd_starter(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 1)
            async with sf() as s, s.begin():
                user, got = await admin.give_starter(s, message.from_user.id, parts[0])
            return starter_given_text(user.id, got)

        await run(message, do)

    @router.message(Command("give_sp"))
    async def cmd_give_sp(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 3)
            async with sf() as s, s.begin():
                user = await admin.give_sp(
                    s, message.from_user.id, parts[0], int(parts[1]), int(parts[2])
                )
            return f"Стимпанк игроку #{user.id}: +{parts[1]} шестерёнок, +{parts[2]} чертежей"

        await run(message, do)

    @router.message(Command("give_pack"))
    async def cmd_give_pack(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 2)
            async with sf() as s, s.begin():
                user = await admin.give_pack(s, message.from_user.id, parts[0], parts[1])
            return f"Выбор {escape(parts[1])} выдан игроку #{user.id}: он в «Магазине»"

        await run(message, do)

    @router.message(Command("real_open"))
    async def cmd_real_open(message: Message, sf) -> None:
        async def do():
            now = datetime.now(UTC)
            async with sf() as s:
                rows = (
                    await s.scalars(
                        select(RealMatch)
                        .where(RealMatch.settled_at.is_(None), RealMatch.starts_at <= now)
                        .order_by(RealMatch.starts_at)
                        .limit(30)
                    )
                ).all()
            if not rows:
                return "Все начавшиеся матчи рассчитаны."
            return "\n".join(
                f"<code>{m.id}</code> · {m.league} · {m.starts_at:%d.%m %H:%M} UTC · "
                f"{escape(m.home_name)} — {escape(m.away_name)} · {m.status}"
                for m in rows
            )

        await run(message, do)

    @router.message(Command("real_result"))
    async def cmd_real_result(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 3)
            now = datetime.now(UTC)
            async with sf() as s, s.begin():
                m = await predictions.set_result(
                    s, int(parts[0]), int(parts[1]), int(parts[2]), now
                )
            return (
                f"Счёт записан: {escape(m.home_name)} {m.home_score}:{m.away_score} "
                f"{escape(m.away_name)}. Прогнозы рассчитаются при следующей синхронизации."
            )

        await run(message, do)

    @router.message(Command("give_coins"))
    async def cmd_give_coins(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 2)
            async with sf() as s, s.begin():
                user = await admin.give_coins(s, message.from_user.id, parts[0], int(parts[1]))
            return f"Баланс игрока #{user.id}: {user.coins} монет"

        await run(message, do)

    @router.message(Command("set_balance"))
    async def cmd_set_balance(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 2)
            async with sf() as s, s.begin():
                user = await admin.set_balance(s, message.from_user.id, parts[0], int(parts[1]))
            return f"Баланс игрока #{user.id} установлен: {user.coins} монет"

        await run(message, do)

    @router.message(Command("mm_stop", "mm_start"))
    async def cmd_mm(message: Message, command: CommandObject, sf) -> None:
        enabled = command.command == "mm_start"
        async with sf() as s, s.begin():
            await admin.toggle_matchmaking(s, message.from_user.id, enabled)
        await message.answer(
            "Подбор матчей " + ("запущен." if enabled else "остановлен. Идущие матчи доигрываются.")
        )

    @router.message(Command("suspects"))
    async def cmd_suspects(message: Message, sf) -> None:
        from hockey_bot.game import antibot

        async with sf() as s:
            rows = await antibot.suspects(s)
        if not rows:
            await message.answer("Подозрений нет.")
            return
        lines = ["<b>Проверки на автокликер</b>"]
        for u in rows:
            state = "ждёт проверку" if antibot.needs_check(u) else "прошёл"
            lines.append(
                f"{escape(u.display_name)} · <code>{u.tg_id}</code> · {state} · "
                f"{escape(u.check_reason or '')} · {u.check_required_at:%d.%m %H:%M} UTC"
            )
        await message.answer("\n".join(lines)[:4000])

    @router.message(Command("check_user", "uncheck"))
    async def cmd_check_user(message: Message, command: CommandObject, sf) -> None:
        from sqlalchemy import select as sel

        from hockey_bot.db.models import User
        from hockey_bot.game import antibot

        raw = (command.args or "").strip()
        if not raw.isdigit():
            await message.answer("Формат: /check_user &lt;tg_id&gt; или /uncheck &lt;tg_id&gt;")
            return
        force = message.text.split()[0].lstrip("/").split("@")[0] == "check_user"
        now = datetime.now(UTC)
        async with sf() as s, s.begin():
            user = await s.scalar(sel(User).where(User.tg_id == int(raw)))
            if user is None:
                await message.answer("Игрок не найден.")
                return
            if force:
                user.check_passed_at = None
                antibot.require(user, "вручную админом", now)
            else:
                user.check_passed_at = now
        await message.answer("Проверка назначена." if force else "Проверка снята.")

    @router.message(Command("unblock"))
    async def cmd_unblock(message: Message, command: CommandObject, sf) -> None:
        """Full release: ban, 7-day match block, failed checks and a pending human check."""
        from sqlalchemy import select as sel

        from hockey_bot.db.models import User

        raw = (command.args or "").strip()
        if not raw.isdigit():
            await message.answer("Формат: /unblock &lt;tg_id&gt;")
            return
        now = datetime.now(UTC)
        async with sf() as s, s.begin():
            user = await s.scalar(sel(User).where(User.tg_id == int(raw)))
            if user is None:
                await message.answer("Игрок не найден.")
                return
            was = []
            if user.is_banned:
                was.append("бан")
            if user.match_block_until and user.match_block_until > now:
                was.append(f"блок матчей до {user.match_block_until:%d.%m %H:%M} UTC")
            if user.check_fails:
                was.append(f"проваленных проверок {user.check_fails}")
            user.is_banned = False
            user.match_block_until = None
            user.check_fails = 0
            user.check_passed_at = now
        await message.answer(
            f"Игрок {escape(user.display_name)} разблокирован: "
            + (", ".join(was) if was else "ограничений не было")
            + ". Матчи и рейтинг снова доступны."
        )

    @router.message(Command("tickets"))
    async def cmd_tickets(message: Message, sf) -> None:
        async with sf() as s:
            rows = await support.open_tickets(s)
        if not rows:
            await message.answer("Открытых обращений нет.")
            return
        lines = ["<b>Открытые обращения</b>"]
        for t, u in rows:
            lines.append(
                f"\n<b>№{t.id}</b> · {escape(u.display_name)} · {t.created_at:%d.%m %H:%M} UTC\n"
                f"{escape(t.text[:300])}"
            )
        lines.append("\nОтветить: /reply &lt;номер&gt; &lt;текст&gt;")
        await message.answer("\n".join(lines)[:4000])

    @router.message(Command("reply"))
    async def cmd_reply(message: Message, command: CommandObject, sf) -> None:
        raw = (command.args or "").strip().split(maxsplit=1)
        if len(raw) < 2 or not raw[0].lstrip("№#").isdigit():
            await message.answer("Формат: /reply &lt;номер&gt; &lt;текст ответа&gt;")
            return
        try:
            async with sf() as s, s.begin():
                ticket, user = await support.answer(
                    s, int(raw[0].lstrip("№#")), raw[1], datetime.now(UTC)
                )
        except GameError as exc:
            await message.answer(exc.message)
            return
        try:
            await message.bot.send_message(
                user.tg_id,
                f"<b>Ответ поддержки FACEOFF · обращение №{ticket.id}</b>\n\n"
                f"{escape(ticket.answer or '')}\n\nЕщё вопрос — /support",
            )
        except TelegramForbiddenError:
            await message.answer(f"Ответ сохранён, но игрок заблокировал бота (№{ticket.id}).")
            return
        await message.answer(f"Ответ на обращение №{ticket.id} отправлен.")

    @router.message(Command("bots_off", "bots_on"))
    async def cmd_bots(message: Message, sf) -> None:
        enabled = message.text.split()[0].lstrip("/").split("@")[0] == "bots_on"
        async with sf() as s, s.begin():
            await admin.toggle_bots(s, message.from_user.id, enabled)
        await message.answer(
            "Боты-соперники "
            + ("включены." if enabled else "выключены. Идущие матчи доигрываются.")
        )

    @router.message(Command("cancel_match"))
    async def cmd_cancel(message: Message, command: CommandObject, sf, notifier) -> None:
        async def do():
            match_id = int(args(command, 1)[0])
            async with sf() as s, s.begin():
                await admin.admin_cancel_match(s, message.from_user.id, match_id)
            await notifier.match_updated(match_id)
            return f"Матч #{match_id} отменён, игроки освобождены."

        await run(message, do)

    @router.message(Command("replay"))
    async def cmd_replay(message: Message, command: CommandObject, sf) -> None:
        try:
            match_id = int(args(command, 1)[0])
        except (GameError, ValueError):
            await message.answer("Использование: /replay &lt;id матча&gt;")
            return
        async with sf() as s:
            match = await s.get(Match, match_id)
            if match is None:
                await message.answer("Матч не найден.")
                return
            segments = await load_segments(s, match_id)
        data = export_for_replay(match, segments)
        state, _ = replay(
            data["seed"],
            Lineup.from_list(data["home_lineup"]),
            Lineup.from_list(data["away_lineup"]),
            [(Tactic(h), Tactic(a)) for h, a in data["tactics"]],
        )
        got = [state.home.score, state.away.score]
        verdict = "совпадает" if data["final_score"] in (None, got) else "НЕ совпадает"
        await message.answer_document(
            BufferedInputFile(
                json.dumps(data, ensure_ascii=False, indent=1).encode(), f"match_{match_id}.json"
            ),
            caption=(
                f"Матч #{match_id} · seed {match.seed} · движок {match.engine_version}\n"
                f"Пересчёт: {got[0]}:{got[1]} · в базе: {data['final_score']} · {verdict}\n"
                "Локально: python -m hockey_bot.sim replay match_N.json"
            ),
        )

    @router.message(Command("errors"))
    async def cmd_errors(message: Message, sf) -> None:
        async with sf() as s:
            rows = (await s.scalars(select(ErrorLog).order_by(ErrorLog.id.desc()).limit(5))).all()
        if not rows:
            await message.answer("Ошибок нет.")
            return
        await message.answer(
            "\n\n".join(
                f"#{r.id} {r.created_at:%m-%d %H:%M} · {escape(r.where)} · {escape(r.error_type)}\n"
                f"{escape(r.message[:300])}"
                for r in rows
            )
        )

    @router.message(Command("broadcast"))
    async def cmd_broadcast(message: Message, command: CommandObject, sf) -> None:
        text = (command.args or "").strip()
        if not text:
            await message.answer(
                "Использование: /broadcast &lt;текст&gt;. HTML-разметка Telegram разрешена."
            )
            return
        async with sf() as s, s.begin():
            row = Broadcast(admin_tg_id=message.from_user.id, text=text, status="pending")
            s.add(row)
            await s.flush()
            recipients = len(await admin.broadcast_recipients(s))
            bid = row.id
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=f"Отправить ({recipients})",
                        callback_data=AdminCb(action="bc_go", ref=bid).pack(),
                    ),
                    InlineKeyboardButton(
                        text="Отмена", callback_data=AdminCb(action="bc_no", ref=bid).pack()
                    ),
                ]
            ]
        )
        await message.answer(f"Предпросмотр рассылки #{bid}:\n\n{text}", reply_markup=kb)

    @router.callback_query(AdminCb.filter(F.action.in_({"bc_go", "bc_no"})))
    async def on_broadcast(query: CallbackQuery, callback_data: AdminCb, sf, bot: Bot) -> None:
        async with sf() as s, s.begin():
            row = await s.get(Broadcast, callback_data.ref, with_for_update=True)
            if row is None or row.status != "pending":
                await query.answer("Эта рассылка уже обработана.", show_alert=True)
                return
            row.status = "sending" if callback_data.action == "bc_go" else "cancelled"
            text = row.text
            await admin.audit(
                s,
                query.from_user.id,
                "broadcast",
                None,
                {"broadcast_id": row.id, "action": row.status},
            )
        if callback_data.action == "bc_no":
            await query.answer("Отменено")
            return
        await query.answer("Рассылка запущена")
        asyncio.create_task(_send_broadcast(bot, sf, callback_data.ref, text, query.from_user.id))

    return router


async def _send_broadcast(bot: Bot, sf, broadcast_id: int, text: str, admin_chat: int) -> None:
    async with sf() as s:
        recipients = await admin.broadcast_recipients(s)
    sent = failed = 0
    for chat_id in recipients:
        try:
            await bot.send_message(chat_id, text)
            sent += 1
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
            failed += 1
        except TelegramForbiddenError:
            failed += 1
        except Exception:
            log.warning("broadcast send failed", exc_info=True)
            failed += 1
        await asyncio.sleep(0.05)  # ~20 messages per second, below Telegram limits
    async with sf() as s, s.begin():
        row = await s.get(Broadcast, broadcast_id)
        row.status, row.sent, row.failed, row.finished_at = "done", sent, failed, datetime.now(UTC)
    await bot.send_message(
        admin_chat, f"Рассылка #{broadcast_id} завершена: доставлено {sent}, ошибок {failed}."
    )
