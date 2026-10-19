"""Russian texts of the creators section: hub, creator pages, the panel, tournaments, giveaways,
posts for a creator's channel and background notices. HTML; user strings are escaped.

The covers in bot/rendering_creators.py read these lines (first line = title, fixed prefixes
such as «Старт:», «Приз:»), so a changed prefix must change there too.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from html import escape

from hockey_bot.bot.texts import icon
from hockey_bot.db.models import Creator, Giveaway, Tournament, TournamentEntry
from hockey_bot.game import creators, economy, giveaways, tournaments

MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
STATUS = {
    "registration": "Регистрация открыта",
    "checkin": "Идёт подтверждение участия",
    "running": "Идёт турнир",
    "finished": "Завершён",
    "cancelled": "Отменён",
}
PLACE_NAMES = {1: "1 место", 2: "2 место", 3: "3–4 место", 5: "5–8 место", 9: "9–16 место"}


def when(moment: datetime) -> str:
    return f"{moment + MSK:%d.%m в %H:%M} МСК"


def hhmm(moment: datetime) -> str:
    return f"{moment + MSK:%H:%M}"


def place_name(place: int | None) -> str:
    if place is None:
        return "—"
    return PLACE_NAMES.get(place, f"{place}–{place * 2 - 2} место")


def handle(creator: Creator | None) -> str:
    return escape(creator.handle) if creator else "FACEOFF"


def rewards_line(rewards) -> str:
    return " + ".join(creators.reward_title(kind, value) for kind, value in rewards)


def plural(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


# --- hub, list, creator page -------------------------------------------------------------------


def hub(
    live: list[Tournament],
    open_giveaways: list[Giveaway],
    table: list[creators.Standing],
    by_id: dict[int, Creator],
    supported: Creator | None,
    is_creator: bool,
) -> str:
    lines = [
        icon("trophy", "🏆") + "<b>Креаторы FACEOFF</b>",
        "",
        "Официальные авторы проводят турниры и розыгрыши. Все призы платит игра.",
        f"Сейчас: {len(live)} {plural(len(live), 'турнир', 'турнира', 'турниров')} · "
        f"{len(open_giveaways)} {plural(len(open_giveaways), 'розыгрыш', 'розыгрыша', 'розыгрышей')}",
    ]
    if live:
        lines += ["", icon("challenge", "⚔️") + "<b>Турниры</b>"]
        for t in live[:4]:
            lines.append(
                f"• {escape(t.title)} · {handle(by_id.get(t.creator_id))} · "
                + (
                    f"старт {when(t.starts_at)}"
                    if t.status in tournaments.OPEN
                    else STATUS[t.status].lower()
                )
            )
    if open_giveaways:
        lines += ["", icon("gift", "🎁") + "<b>Розыгрыши</b>"]
        for g in open_giveaways[:4]:
            lines.append(
                f"• {g.prize_label} · {handle(by_id.get(g.creator_id))} · итоги {when(g.ends_at)}"
            )
    ranked = [s for s in table if s.points > 0][:3]
    if ranked:
        lines += ["", icon("top", "📊") + "<b>Креаторы месяца</b>"]
        for i, s in enumerate(ranked, start=1):
            lines.append(f"{i}. {handle(s.creator)} — {s.points} очк. · {s.supporters} фанатов")
    lines.append("")
    if supported is not None:
        lines.append(f"Вы поддерживаете {handle(supported)}: ваши матчи приносят ему очки месяца.")
    else:
        lines.append(
            "Поддержите креатора: каждый ваш рейтинговый матч приносит ему очки, а самые "
            "активные фанаты лучшего креатора месяца получают награду."
        )
    if is_creator:
        lines.append("Ваша панель креатора — кнопка ниже или /creator.")
    return "\n".join(lines)


def creator_list(table: list[creators.Standing]) -> str:
    lines = [icon("profile", "👤") + "<b>Официальные креаторы</b>", ""]
    if not table:
        lines.append("Пока ни одного — станьте первым: «Стать креатором».")
    for i, s in enumerate(table, start=1):
        lines.append(f"{i}. {handle(s.creator)} — {s.points} очк. · {s.supporters} фанатов")
    lines += ["", "Очки месяца — матчи фанатов креатора. Итоги — 1-го числа."]
    return "\n".join(lines)


def creator_page(
    creator: Creator,
    supporters: int,
    points: int,
    place: int | None,
    live: list[Tournament],
    open_giveaways: list[Giveaway],
    mine: bool,
) -> str:
    lines = [
        icon("profile", "👤") + f"<b>{handle(creator)}</b>",
        f"Официальный креатор FACEOFF · {escape(creator.title)}",
        "",
        f"Фанатов: {supporters}",
        f"Очки месяца: {points}" + (f" · место #{place}" if place else ""),
        f"Канал: {escape(creator.channel_url)}",
    ]
    if live:
        lines += ["", "<b>Турниры</b>"]
        lines += [f"• {escape(t.title)} · {STATUS[t.status].lower()}" for t in live]
    if open_giveaways:
        lines += ["", "<b>Розыгрыши</b>"]
        lines += [f"• {g.prize_label} · итоги {when(g.ends_at)}" for g in open_giveaways]
    lines.append("")
    if mine:
        lines.append(icon("check", "✅") + "Вы поддерживаете этого креатора.")
    else:
        lines.append(
            "Нажмите «Поддержать»: ваши рейтинговые и турнирные матчи будут приносить "
            f"{handle(creator)} очки месяца. Сменить креатора можно раз в неделю."
        )
    return "\n".join(lines)


# --- applications ------------------------------------------------------------------------------

APPLY_INTRO = (
    icon("trophy", "🏆") + "<b>Стать официальным креатором</b>\n\n"
    "Креатор FACEOFF получает:\n"
    "• значок официального креатора и свою страницу в боте;\n"
    "• свою эксклюзивную карту в зелёной коллекции Creators — она есть только у него;\n"
    "• креаторское оформление всех экранов бота;\n"
    "• турниры для зрителей в пару кнопок: сетка, матчи и призы — автоматически;\n"
    "• розыгрыши призов от игры или своих монет и карт: итоги и призы приходят победителям "
    "сами, вам — готовый пост для канала;\n"
    "• очки месяца от фанатов и награды лучшим креаторам месяца.\n\n"
    f"Кто может подать заявку: игрок с {economy.CREATOR_APPLY_MIN_MATCHES}+ матчами и своим "
    "каналом (Telegram, YouTube, TikTok, Twitch). Заявку рассматривает команда FACEOFF."
)
APPLY_CHANNEL = (
    icon("help", "❓") + "<b>Заявка · шаг 1 из 3</b>\n\n"
    "Пришлите ссылку на ваш канал одним сообщением: <code>@канал</code>, "
    "<code>t.me/канал</code> или полную ссылку на YouTube, TikTok, Twitch."
)


def count(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def apply_subscribers_ask(channel: str) -> str:
    return (
        icon("help", "❓") + "<b>Заявка · шаг 2 из 3</b>\n\n"
        f"Канал: {escape(channel)}\n\n"
        "Сколько у канала подписчиков? Пришлите число: <code>12000</code>, "
        "<code>12 000</code> или <code>12к</code>. Мы сверим его с каналом."
    )


def apply_text_ask(channel: str, subscribers: int) -> str:
    return (
        icon("help", "❓") + "<b>Заявка · шаг 3 из 3</b>\n\n"
        f"Канал: {escape(channel)}\n"
        f"Подписчиков: {count(subscribers)}\n\n"
        "Теперь одним сообщением расскажите о себе: о чём контент, как часто выходят посты "
        "или стримы и что хотите делать в FACEOFF."
    )


APPLY_SENT = (
    icon("check", "✅") + "<b>Заявка отправлена</b>\n\n"
    "Команда FACEOFF посмотрит канал и ответит здесь, в боте. Обычно — в течение суток."
)


def application_admin(
    app_id: int,
    name: str,
    tg_id: int,
    matches: int,
    channel: str,
    subscribers: int | None,
    text: str,
) -> str:
    return (
        f"<b>Заявка в креаторы #{app_id}</b>\n"
        f"Игрок: {escape(name)} (tg {tg_id})\n"
        f"Матчей: {matches}\n"
        f"Канал: {escape(channel)}\n"
        f"Подписчиков: {count(subscribers) if subscribers else '—'} (со слов автора)\n\n"
        f"{escape(text)}"
    )


def application_decided(base: str, approved: bool, by: str) -> str:
    verdict = "Одобрена" if approved else "Отклонена"
    return f"{base}\n\n<b>{verdict}</b> · {escape(by)}"


# --- panel -------------------------------------------------------------------------------------


def panel(creator: Creator, stats: creators.PanelStats, link: str) -> str:
    place = f" · место #{stats.place} из {stats.creators}" if stats.place else ""
    card = (
        "Ваша карта креатора в коллекции — она есть только у вас."
        if creator.card_template_id
        else "Ваша карта креатора в работе — она будет только у вас."
    )
    return "\n".join(
        [
            icon("trophy", "🏆") + f"<b>Панель креатора · {handle(creator)}</b>",
            "",
            f"Фанатов: {stats.supporters}",
            f"Очки месяца: {stats.month_points}{place}",
            f"Пришли по ссылке: {stats.joined} · играют: {stats.joined_playing}",
            "",
            card,
            "",
            f"Ваша ссылка для зрителей: {link}",
            "Новый игрок по ней сразу становится вашим фанатом.",
        ]
    )


def invite_post(creator: Creator, link: str) -> str:
    return "\n".join(
        [
            icon("play", "🏒") + f"<b>{handle(creator)} в FACEOFF</b>",
            "",
            "Хоккейные карточки НХЛ и КХЛ и живые матчи за минуту прямо в Telegram.",
            "Заходите по ссылке — будете в моей команде фанатов, вместе поднимемся в топ "
            "креаторов месяца.",
            "",
            link,
        ]
    )


# --- tournaments -------------------------------------------------------------------------------


def tournament(
    t: Tournament,
    creator: Creator | None,
    entry: TournamentEntry | None,
    link: str,
    is_owner: bool,
    my_game_line: str | None = None,
) -> str:
    lines = [
        icon("challenge", "⚔️") + f"<b>{escape(t.title)}</b>",
        f"Организатор: {handle(creator)}",
        "",
        f"Старт: {when(t.starts_at)}",
        f"Статус: {STATUS[t.status]}",
        f"Места: {t.players} из {t.size}",
        f"Формат: {economy.TOURNAMENT_RULES[t.rule]}",
        "Матчи — как в рейтинге: 4 отрезка, выбор тактики, очки карт и монеты.",
    ]
    if t.status == "cancelled" and t.cancel_reason:
        lines.append(f"Причина: {escape(t.cancel_reason)}")
    prizes = (
        tournaments.planned_prizes(t.size, t.kind)
        if t.status in tournaments.OPEN
        else tournaments.planned_prizes(t.players, t.kind)
    )
    lines += ["", icon("gift", "🎁") + "<b>Призы</b>"]
    for place, rewards in sorted(prizes.items()):
        lines.append(f"• {place_name(place)}: {rewards_line(rewards)}")
    kind, value = economy.TOURNAMENT_PARTICIPATION
    lines.append(f"• Каждому участнику: {creators.reward_title(kind, value)}")
    if t.status in tournaments.OPEN:
        if t.kind == "daily":
            full = economy.DAILY_TOURNAMENT_PRIZES[-1][0]
        else:
            full = economy.TOURNAMENT_PRIZES[1][0]
        lines.append(
            f"Призы за полную сетку; если стартует меньше {full} игроков — призы малого кубка."
        )
    lines.append("")
    if entry is None:
        if t.status in tournaments.OPEN:
            lines.append(
                f"Вход бесплатный. Нужно {economy.TOURNAMENT_ENTRY_MIN_MATCHES}+ матчей. "
                f"Подтверждение участия — за {economy.TOURNAMENT_CHECKIN_MINUTES} минут до старта."
            )
    elif t.status == "registration":
        lines.append(
            icon("check", "✅") + "Вы зарегистрированы. За "
            f"{economy.TOURNAMENT_CHECKIN_MINUTES} минут до старта бот попросит подтвердить участие."
        )
    elif t.status == "checkin":
        lines.append(
            icon("check", "✅") + "Участие подтверждено, состав зафиксирован."
            if entry.confirmed_at
            else icon("help", "❓")
            + "<b>Подтвердите участие</b> — без этого турнир начнётся без вас."
        )
    elif t.status == "running":
        if entry.place:
            lines.append(f"Вы выбыли · итог: {place_name(entry.place)}. Награды — после финала.")
        else:
            lines.append(my_game_line or "Вы в игре! Следующий матч начнётся сам.")
    elif t.status == "finished" and entry.place:
        lines.append(f"Ваш итог: {place_name(entry.place)}.")
    if t.status in tournaments.OPEN:
        lines += ["", f"Ссылка на турнир: {link}"]
    if is_owner and t.status in tournaments.OPEN:
        lines.append("Вы организатор: отправьте пост в канал — кнопка «Пост для канала».")
    return "\n".join(lines)


def tournament_list(rows: list[Tournament], by_id: dict[int, Creator], title: str) -> str:
    lines = [icon("challenge", "⚔️") + f"<b>{title}</b>", ""]
    if not rows:
        lines.append("Сейчас турниров нет. Следите за каналами креаторов.")
    for t in rows:
        state = (
            f"старт {when(t.starts_at)}"
            if t.status in tournaments.OPEN
            else STATUS[t.status].lower()
        )
        lines.append(
            f"• {escape(t.title)} · {handle(by_id.get(t.creator_id))} · {t.players}/{t.size} · {state}"
        )
    return "\n".join(lines)


def bracket(b: tournaments.Bracket) -> str:
    lines = [icon("challenge", "⚔️") + f"<b>Сетка · {escape(b.tournament.title)}</b>"]
    if not b.games:
        lines += ["", "Сетка появится после старта турнира."]
        return "\n".join(lines)

    def who(uid: int | None) -> str:
        if uid is None:
            return "ожидается"
        seed = b.seeds.get(uid)
        return escape(b.names.get(uid, "Игрок")) + (f" ({seed})" if seed else "")

    for round_no in range(1, b.rounds + 1):
        lines += ["", f"<b>{tournaments.round_name(round_no, b.rounds)}</b>"]
        for g in [g for g in b.games if g.round == round_no]:
            if g.status == "done":
                loser = g.away_user_id if g.winner_user_id == g.home_user_id else g.home_user_id
                if loser is None:
                    lines.append(f"• {who(g.winner_user_id)} проход")
                else:
                    lines.append(f"• {who(g.winner_user_id)} {g.score} {who(loser)}")
            else:
                live = " · идёт матч" if g.status == "playing" else ""
                lines.append(f"• {who(g.home_user_id)} — {who(g.away_user_id)}{live}")
    return "\n".join(lines)


def tournament_post(t: Tournament, creator: Creator | None, link: str) -> str:
    """Announcement for the creator's channel: forward it as is."""
    first = tournaments.planned_prizes(t.size, t.kind).get(1, ())
    return "\n".join(
        [
            icon("challenge", "⚔️") + f"<b>Турнир {escape(t.title)}</b>",
            "",
            f"Старт: {when(t.starts_at)}",
            f"Места: {t.size} · вход бесплатный",
            f"Формат: {economy.TOURNAMENT_RULES[t.rule]}",
            f"Главный приз: {rewards_line(first)}",
            "",
            f"Организатор: {handle(creator)} · FACEOFF",
            f"Регистрация: {link}",
        ]
    )


def tournament_result_post(
    t: Tournament, creator: Creator | None, top: list[tuple[int, str]]
) -> str:
    lines = [icon("trophy", "🏆") + f"<b>Итоги · {escape(t.title)}</b>", ""]
    for place, name in top:
        lines.append(f"{place_name(place)}: {escape(name)}")
    lines += [
        "",
        f"Участников: {t.players}",
        f"Организатор: {handle(creator)} · FACEOFF",
        "Спасибо всем, кто играл! Следующий турнир — скоро.",
    ]
    return "\n".join(lines)


def create_size() -> str:
    return (
        icon("challenge", "⚔️") + "<b>Новый турнир · шаг 1 из 3</b>\n\n"
        "Сколько мест в сетке? Турнир на выбывание, вход бесплатный, призы платит игра. "
        f"Если к старту подтвердят меньше {economy.TOURNAMENT_MIN_PLAYERS}, турнир отменится "
        "сам; призы считаются по числу реальных участников."
    )


def create_rule(size: int) -> str:
    rules = "\n".join(f"• {text}" for text in economy.TOURNAMENT_RULES.values())
    return (
        icon("challenge", "⚔️")
        + f"<b>Новый турнир · шаг 2 из 3</b>\n\nСетка на {size}. Формат звена:\n{rules}"
    )


def create_time(size: int, rule: str) -> str:
    return (
        icon("challenge", "⚔️") + f"<b>Новый турнир · шаг 3 из 3</b>\n\nСетка на {size} · "
        f"{economy.TOURNAMENT_RULES[rule].split(':')[0]}.\nКогда старт? Время московское."
    )


def create_confirm(size: int, rule: str, starts_at: datetime, creator: Creator) -> str:
    prizes = tournaments.planned_prizes(size)
    lines = [
        icon("challenge", "⚔️") + "<b>Проверьте турнир</b>",
        "",
        f"Название: Кубок {handle(creator)} (можно изменить после создания)",
        f"Старт: {when(starts_at)}",
        f"Места: {size}",
        f"Формат: {economy.TOURNAMENT_RULES[rule]}",
        "",
        "<b>Призы при полной сетке</b>",
    ]
    for place, rewards in sorted(prizes.items()):
        lines.append(f"• {place_name(place)}: {rewards_line(rewards)}")
    return "\n".join(lines)


TNAME_ASK = (
    icon("help", "❓")
    + "<b>Название турнира</b>\n\nПришлите новое название одним сообщением, 3–40 символов."
)


# --- giveaways ---------------------------------------------------------------------------------


def giveaway(g: Giveaway, creator: Creator | None, joined: bool, link: str, is_owner: bool) -> str:
    lines = [
        icon("gift", "🎁") + f"<b>Розыгрыш · {handle(creator)}</b>",
        "",
        f"Приз: {g.prize_label}",
        f"Победителей: {g.winners}",
        f"Итоги: {when(g.ends_at)}",
        f"Участников: {g.entries}",
        "",
    ]
    if g.status == "drawn":
        lines.append("Розыгрыш завершён, призы у победителей.")
    elif g.status == "cancelled":
        lines.append("Розыгрыш отменён.")
    elif joined:
        lines.append(
            icon("check", "✅") + "Вы участвуете. Если выиграете, бот напишет и сразу выдаст приз."
        )
    else:
        payer = (
            "его платит креатор, приз уже у бота"
            if giveaways.funded_by_creator(g)
            else ("его платит игра")
        )
        lines.append(
            f"Нажмите «Участвовать». Приз выдаётся сразу после итогов, {payer}. "
            f"Нужно {economy.GIVEAWAY_ENTRY_MIN_MATCHES}+ матчей."
        )
    if g.status == "open":
        lines += ["", f"Ссылка: {link}"]
        if is_owner:
            lines.append("Вы автор: отправьте пост в канал — кнопка «Пост для канала».")
    return "\n".join(lines)


def giveaway_post(g: Giveaway, creator: Creator | None, link: str) -> str:
    return "\n".join(
        [
            icon("gift", "🎁") + f"<b>Розыгрыш от {handle(creator)}</b>",
            "",
            f"Приз: {g.prize_label}",
            f"Победителей: {g.winners}",
            f"Итоги: {when(g.ends_at)}",
            "",
            "Участвовать — по ссылке, приз придёт в бот сразу после итогов:",
            link,
        ]
    )


def giveaway_result_post(g: Giveaway, creator: Creator | None, names: list[str]) -> str:
    lines = [
        icon("trophy", "🏆") + f"<b>Итоги розыгрыша · {handle(creator)}</b>",
        "",
        f"Приз: {g.prize_label}",
        f"Участников: {g.entries}",
        "",
        "<b>Победители</b>",
    ]
    lines += [f"• {escape(n)}" for n in names] or ["• участников не было"]
    lines += ["", "Призы уже в FACEOFF у победителей. Поздравляем!"]
    return "\n".join(lines)


def wizard_prize(prize: str) -> str:
    """The prize being set up: a GIVEAWAY_PRIZES code or «own_coins=<each>»."""
    if prize.startswith("own_coins="):
        return f"{prize.split('=')[1]} монет от креатора"
    return giveaways.prize_title(prize)


def create_prize() -> str:
    lines = [
        icon("gift", "🎁") + "<b>Новый розыгрыш · шаг 1 из 3</b>",
        "",
        "<b>Призы от игры</b>",
    ]
    lines += [
        f"• {spec['title']} — до {spec['max_winners']} победителей"
        for spec in economy.GIVEAWAY_PRIZES.values()
    ]
    lines += [
        f"Не больше {economy.GIVEAWAY_PER_WEEK} таких розыгрышей за неделю.",
        "",
        "<b>Ваши призы</b>",
        "• Свои монеты — сумма каждому победителю, списывается сразу",
        f"• Свои карты — до {economy.GIVEAWAY_OWN_CARDS_MAX} карт, по одной каждому победителю",
        "Ваши призы бот держит у себя до итогов; что не разыграно, вернётся вам. "
        "Сами вы в своём розыгрыше не участвуете.",
    ]
    return "\n".join(lines)


def create_own_coins() -> str:
    return (
        icon("gift", "🎁")
        + "<b>Свои монеты · шаг 2 из 4</b>\n\nСколько монет получит каждый победитель? "
        "Вся сумма спишется с вашего баланса при запуске."
    )


def create_own_cards(selected: list, page: int, pages: int) -> str:
    lines = [
        icon("cards", "🃏") + "<b>Свои карты · шаг 2 из 3</b>",
        "",
        f"Выберите до {economy.GIVEAWAY_OWN_CARDS_MAX} карт — по одной каждому победителю. "
        "Подходят карты, которые можно обменять: не из состава, не эксклюзивы.",
        "",
    ]
    if selected:
        lines.append(f"<b>Выбрано: {len(selected)}</b>")
        lines += [f"• {escape(c.short_name)} · OVR {c.ovr}" for c in selected]
    else:
        lines.append("Пока ничего не выбрано.")
    if pages > 1:
        lines.append(f"Страница {page + 1} из {pages}")
    return "\n".join(lines)


def create_winners(prize: str) -> str:
    step = "шаг 3 из 4" if prize.startswith("own_coins=") else "шаг 2 из 3"
    return (
        icon("gift", "🎁") + f"<b>Новый розыгрыш · {step}</b>\n\nПриз: {wizard_prize(prize)}.\n"
        "Сколько победителей?"
    )


def create_duration(prize: str, count: int) -> str:
    if prize == "own_cards":
        what = f"Карты креатора × {count}"
    elif prize.startswith("own_coins="):
        each = int(prize.split("=")[1])
        what = f"{each} монет × {count} — спишется {each * count} монет"
    else:
        what = f"{wizard_prize(prize)} × {count}"
    return (
        icon("gift", "🎁")
        + f"<b>Новый розыгрыш · последний шаг</b>\n\n{what}.\nСколько длится розыгрыш?"
    )


# --- notices -----------------------------------------------------------------------------------


def notice(
    kind: str,
    p: dict,
    t: Tournament | None,
    g: Giveaway | None,
    creator: Creator | None,
    names: dict[int, str],
) -> str:
    title = escape(t.title) if t else ""
    if kind == "creator_approved":
        return (
            icon("trophy", "🏆") + "<b>Вы — официальный креатор FACEOFF!</b>\n\n"
            "Креаторское оформление уже включено на всех экранах (меню → «Оформление»). "
            "Откройте панель: турниры, розыгрыши, ссылка для зрителей и пост для канала. "
            "Свою эксклюзивную карту мы сделаем вместе — напишите в поддержку, какого игрока "
            "хотите на ней видеть."
        )
    if kind == "creator_declined":
        return (
            icon("help", "❓") + "<b>Заявка в креаторы отклонена</b>\n\n"
            f"Можно подать новую через {economy.CREATOR_APPLY_COOLDOWN_DAYS} дней — когда канал "
            "подрастёт. Спасибо, что играете в FACEOFF!"
        )
    if kind == "t_remind":
        return (
            icon("challenge", "⚔️") + f"<b>{title}: старт через "
            f"{economy.DAILY_TOURNAMENT_REMIND_MINUTES} минут</b>\n\n"
            "Вы записаны, но ещё не подтвердили участие. Нажмите «Подтвердить участие» — "
            "иначе турнир начнётся без вас."
        )
    if kind == "t_checkin":
        return (
            icon("challenge", "⚔️") + f"<b>{title}: старт в {hhmm(t.starts_at)} МСК</b>\n\n"
            "Подтвердите участие — состав зафиксируется для всех матчей турнира. "
            "Без подтверждения турнир начнётся без вас."
        )
    if kind == "t_missed":
        return (
            icon("help", "❓")
            + f"<b>{title}</b>\n\nВы не подтвердили участие — турнир начался без вас."
        )
    if kind == "t_cancelled":
        return icon("help", "❓") + f"<b>{title} отменён</b>\n\n{escape(p.get('reason', ''))}"
    if kind == "t_started":
        return (
            icon("challenge", "⚔️") + f"<b>{title} начался!</b>\n\n"
            f"Участников: {p['players']}, ваш номер посева: {p['seed']}.\n"
            "Матчи начинаются сами, как только соперник известен и свободен. Не уходите в "
            f"другой матч: кто занят дольше {economy.TOURNAMENT_WALKOVER_MINUTES} минут, "
            "получает техническое поражение."
        )
    if kind == "t_match":
        rival = escape(names.get(p["rival_id"], "соперник"))
        return (
            icon("vs", "🆚")
            + f"<b>{title} · {p['round']}</b>\n\nВаш соперник: {rival}. Матч начинается — табло ниже."
        )
    if kind == "t_out":
        return (
            icon("challenge", "⚔️") + f"<b>{title} · {p['round']}</b>\n\n"
            f"Поражение {escape(p['score'])} — вы выбыли. Итог: {place_name(p['place'])}.\n"
            "Награды придут после финала."
        )
    if kind == "t_result":
        got = ", ".join(escape(r) for r in p.get("rewards") or []) or "—"
        head = "Вы чемпион!" if p.get("place") == 1 else f"Ваш итог: {place_name(p.get('place'))}"
        return icon("trophy", "🏆") + f"<b>{title} завершён</b>\n\n{head}\nНаграды: {got}"
    if kind == "creator_card":
        return (
            icon("trophy", "🏆") + "<b>Ваша карта креатора готова!</b>\n\n"
            f"{escape(str(p.get('card', '')))} — уже в коллекции. Эта карта есть только у вас: "
            "её нельзя выиграть, купить или обменять."
        )
    if kind == "gw_won":
        return (
            icon("gift", "🎁") + f"<b>Вы выиграли в розыгрыше {handle(creator)}!</b>\n\n"
            f"Приз: {escape(p['prize'])} — уже у вас."
        )
    if kind == "support_top":
        got = ", ".join(escape(r) for r in p.get("rewards") or []) or "—"
        return (
            icon("trophy", "🏆") + f"<b>Креаторы месяца: вы #{p['place']}</b>\n\n"
            f"Ваши фанаты принесли {p['points']} очков. Награда: {got}"
        )
    if kind == "support_fan":
        got = ", ".join(escape(r) for r in p.get("rewards") or []) or "—"
        return (
            icon("trophy", "🏆") + f"<b>{handle(creator)} — креатор месяца!</b>\n\n"
            f"Вы были среди самых активных фанатов. Награда: {got}"
        )
    return ""
