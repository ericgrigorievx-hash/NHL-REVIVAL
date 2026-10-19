"""The creators section through the real aiogram handlers and the real runner: an application,
the admin's decision, the panel, a tournament made by the wizard, its post and the link, a
giveaway — every screen is a rendered picture."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from hockey_bot.db.models import Creator, Giveaway, Tournament, User

from .test_e2e_bot import ADMIN_TG, make_world, onboard

pytestmark = pytest.mark.db


async def make_veteran(session_factory, tg_id: int) -> None:
    async with session_factory() as s, s.begin():
        await s.execute(
            update(User)
            .where(User.tg_id == tg_id)
            .values(matches_played=15, created_at=datetime.now(UTC) - timedelta(days=10))
        )


async def wait_for(tg, chat_id: int, needle: str, timeout: float = 5.0):
    for _ in range(int(timeout / 0.05)):
        found = [m for m in tg.chat(chat_id) if needle in m.text]
        if found:
            return found[-1]
        await asyncio.sleep(0.05)
    raise AssertionError(
        f"{needle!r} not in chat {chat_id}: {[m.text[:60] for m in tg.chat(chat_id)]}"
    )


async def test_application_panel_tournament_and_giveaway(session_factory):
    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        anna = await onboard(tg, dp, bot, 311, "Анна", "Играть за НХЛ")
        boris = await onboard(tg, dp, bot, 322, "Борис", "Играть за КХЛ")
        await make_veteran(session_factory, 311)
        await make_veteran(session_factory, 322)

        # «Ещё…» in the menu opens the hub; a player applies in two messages
        await anna.send("/menu")
        await anna.press_button("m:more")
        await anna.press_button("m:creators")
        hub = tg.last(311)
        assert hub.photo and "Креаторы FACEOFF" in hub.text
        await anna.press_button("Стать креатором", hub)
        assert "Стать официальным креатором" in tg.last(311).text
        await anna.press_button("Подать заявку")
        assert "шаг 1 из 3" in tg.last(311).text
        await anna.send("не ссылка")
        assert "Не похоже на ссылку" in tg.last(311).text
        await anna.send("t.me/anna_hockey")
        assert "шаг 2 из 3" in tg.last(311).text
        await anna.send("много")
        assert "цифрами" in tg.last(311).text
        await anna.send("12 к")
        assert "Подписчиков: 12 000" in tg.last(311).text and "шаг 3 из 3" in tg.last(311).text
        await anna.send("Канал про НХЛ, 12 000 подписчиков, стримы по пятницам")
        assert "Заявка отправлена" in tg.last(311).text

        # the admin gets the application with buttons and approves it
        card = await wait_for(tg, ADMIN_TG, "Заявка в креаторы")
        assert "Подписчиков: 12 000" in card.text
        assert "@anna_hockey" in card.text or "anna_hockey" in card.text
        await anna.send("/creators")  # a non-admin cannot press the admin's button
        answer = await anna.press(card, card.find_button("Одобрить"))
        assert answer and "администратор" in answer
        admin = type(anna)(tg, dp, bot, ADMIN_TG, "Админ")
        await admin.press(card, card.find_button("Одобрить"))
        assert "Одобрена" in tg.messages[(card.chat_id, card.message_id)].text
        approved = await wait_for(tg, 311, "официальный креатор FACEOFF!")
        assert approved.photo

        # the panel and a tournament through the wizard
        await anna.send("/creator")
        panel = tg.last(311)
        assert panel.photo and "Панель креатора · @anna_hockey" in panel.text
        await anna.press_button("Создать турнир", panel)
        await anna.press_button("8 игроков")
        await anna.press_button("Открытый")
        times = [d for _, d in tg.last(311).buttons() if d.startswith("cr:tc_ok")]
        await anna.press(tg.last(311), times[-1])
        assert "Проверьте турнир" in tg.last(311).text
        await anna.press_button("Создать турнир")
        screen = tg.last(311)
        assert screen.photo and "Кубок @anna_hockey #1" in screen.text
        await anna.press_button("Пост для канала", screen)
        post = tg.last(311)
        assert post.photo and "Регистрация: https://t.me/hockey_test_bot?start=t_" in post.text
        async with session_factory() as s:
            t = await s.scalar(select(Tournament).where(Tournament.kind == "creator"))
            creator = await s.scalar(select(Creator))
        assert t.creator_id == creator.id and t.size == 8

        # another player opens the link and joins
        await boris.send(f"/start t_{t.id}")
        await boris.press_button("Участвовать", tg.last(322))
        assert "Вы зарегистрированы" in tg.last(322).text
        async with session_factory() as s:
            assert (await s.get(Tournament, t.id)).players == 1

        # Anna's link makes Boris her fan at once (he supported nobody before)
        await boris.send(f"/start c_{creator.id}")
        page = tg.last(322)
        assert page.photo and "@anna_hockey" in page.text
        assert "Вы поддерживаете этого креатора" in page.text
        assert page.find_button("Поддержать") is None

        await anna.send("/creator")
        await anna.press_button("Создать розыгрыш")
        await anna.press_button("1000 монет")
        await anna.press_button("3")
        await anna.press_button("1 час")
        gscreen = tg.last(311)
        assert gscreen.photo and "Приз: 1000 монет" in gscreen.text
        async with session_factory() as s:
            g = await s.scalar(select(Giveaway).order_by(Giveaway.id))
            await s.execute(
                update(User)
                .where(User.tg_id == 322)
                .values(created_at=datetime(2026, 1, 1, tzinfo=UTC))
            )
            await s.commit()
        await boris.send(f"/start g_{g.id}")
        await boris.press_button("Участвовать", tg.last(322))
        assert "Вы участвуете" in tg.last(322).text

        # a second giveaway from Anna's own coins: 100 to each of 3 winners, held at once
        await anna.send("/creator")
        await anna.press_button("Создать розыгрыш")
        await anna.press_button("Свои монеты")
        await anna.press_button("100 монет")
        await anna.press_button("3")
        assert "спишется 300 монет" in tg.last(311).text
        await anna.press_button("1 час")
        own = tg.last(311)
        assert own.photo and "Приз: 100 монет от креатора" in own.text
        assert own.find_button("Участвовать") is None  # never in her own giveaway
        async with session_factory() as s:
            assert (await s.scalar(select(User).where(User.tg_id == 311))).coins == 0

        # the giveaway ends: Boris gets his prize message, Anna her post for the channel
        async with session_factory() as s, s.begin():
            await s.execute(
                update(Giveaway).where(Giveaway.id == g.id).values(ends_at=datetime.now(UTC))
            )
        won = await wait_for(tg, 322, "Вы выиграли в розыгрыше @anna_hockey")
        assert won.photo and "1000 монет" in won.text
        result = await wait_for(tg, 311, "Итоги розыгрыша · @anna_hockey")
        assert result.photo and "Борис" in result.text
    finally:
        await runner.stop()
        await bot.session.close()
