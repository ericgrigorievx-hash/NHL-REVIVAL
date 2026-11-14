"""The main menu: eight buttons, everything else in three sections and the shop, and one hint
«Сейчас: …» with the player's next step."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import delete, select

from hockey_bot.bot import keyboards
from hockey_bot.db.models import LineupSlot, Pack, Quest, User
from hockey_bot.game import nextstep, packs, quests, shop

from .test_game_services import new_player


def labels(markup) -> list[str]:
    return [b.text for row in markup.inline_keyboard for b in row]


def test_main_menu_is_short_and_nothing_is_lost():
    main = labels(keyboards.main_menu("Обучение · шаг 1 из 5"))
    running = bool(keyboards._event_buttons(datetime.now(UTC)))
    assert len(main) == 9 + running  # 8, the tutorial and one running event (it was 27)
    assert main[0] == "Найти соперника"
    for name in ("Состав", "Коллекция", "Задания", "Магазин", "Играть ещё", "Рейтинги", "Ещё…"):
        assert name in main
    # every button of the old menu is still reachable in one press
    reachable = (
        str(keyboards.play_more())
        + str(keyboards.tasks_menu())
        + str(keyboards.more_menu())
        + str(keyboards.shop(_shop_view(), []))
    )
    for action in (
        "challenge",
        "career",
        "history",
        "quests",
        "sbc",
        "ach",
        "pass",
        "plus",
        "credits",
        "themes",
        "promo",
        "profile",
        "trades",
        "creators",
        "friends",
        "social",
        "help",
        "support",
        "docs",
    ):  # fmt: skip (the finished NHL vs KHL event is gone)
        assert f"m:{action}" in reachable, action
    # one event in the main menu, all of them in «Играть ещё»
    events = keyboards._event_buttons(datetime.now(UTC))
    assert not events or events[0].text in main and sum(b.text in main for b in events) == 1
    assert all(b.text in labels(keyboards.play_more()) for b in events)


def test_labels_fit_on_a_phone():
    """On a phone a third of the row shows ~5 letters («Магаз…»), a half ~12 («Земля Сала…»)."""
    for markup in (
        keyboards.main_menu("Обучение · шаг 1 из 5"),
        keyboards.play_more(),
        keyboards.tasks_menu(),
        keyboards.more_menu(),
    ):
        for row in markup.inline_keyboard:
            assert len(row) <= 2, [b.text for b in row]
            if len(row) == 2:
                assert all(len(b.text) <= 12 for b in row), [b.text for b in row]
    shop_rows = keyboards.shop(_shop_view(), []).inline_keyboard
    assert all(len(row) <= 2 for row in shop_rows)


def _shop_view():
    from types import SimpleNamespace

    return SimpleNamespace(
        gift_ready=False,
        gift_week=None,
        transfer_gift=None,
        hyper=(),
        live_free=None,
        plus_ready=False,
        offers=[],
        promo_left=None,
        cards=[],
        prices=[],
        bought=set(),
    )


@pytest.mark.db
async def test_hint_goes_step_by_step(session_factory):
    sf = session_factory
    uid = await new_player(sf, 9951)
    now = datetime.now(UTC)

    async def hint() -> str:
        async with sf() as s:
            return await nextstep.hint(s, await s.get(User, uid), now)

    async with sf() as s, s.begin():
        first = await s.scalar(select(LineupSlot).where(LineupSlot.user_id == uid).limit(1))
        slot, card_id = first.slot, first.user_card_id
        await s.delete(first)
    assert "пустой слот" in await hint()

    async with sf() as s, s.begin():
        s.add(LineupSlot(user_id=uid, slot=slot, user_card_id=card_id))
        waiting = list(await packs.list_unopened(s, uid))
    if waiting:
        assert "карта на выбор" in await hint()
        async with sf() as s, s.begin():
            await s.execute(delete(Pack).where(Pack.user_id == uid))
    assert "Подарок дня" in await hint()

    async with sf() as s, s.begin():
        await shop.daily_gift(s, await s.get(User, uid, with_for_update=True), now)
        await quests.ensure(s, uid, now, False)
        await s.execute(delete(Pack).where(Pack.user_id == uid))  # the gift may be a card to choose
    assert "Квесты дня: 0 из" in await hint()

    async with sf() as s, s.begin():
        for q in await quests.current(s, uid, now):
            q.completed_at = now
    assert "Найти соперника" in await hint()
    assert await _count_quests(sf, uid) > 0


async def _count_quests(sf, uid: int) -> int:
    async with sf() as s:
        return len((await s.scalars(select(Quest).where(Quest.user_id == uid))).all())


@pytest.mark.db
async def test_sections_through_the_bot(session_factory):
    from .test_e2e_bot import make_world, onboard

    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        anna = await onboard(tg, dp, bot, 9961, "Анна", "Играть за НХЛ")
        await anna.send("/menu")
        menu = tg.last(9961)
        assert "Сейчас:" in menu.text
        await anna.press_button("Задания", menu)
        assert "Квесты" in tg.last(9961).text and tg.last(9961).find_button("Сборки")
        await anna.press_button("Меню", tg.last(9961))
        await anna.press_button("Играть ещё", tg.last(9961))
        assert tg.last(9961).find_button("Вызвать друга")
        await anna.press_button("Меню", tg.last(9961))
        await anna.press_button("Ещё…", tg.last(9961))
        assert tg.last(9961).find_button("Поддержка")
    finally:
        await runner.stop()


def test_halloween_is_the_main_event_while_it_runs():
    from hockey_bot.game import halloween

    during = halloween.START + (halloween.END - halloween.START) / 2
    events = keyboards._event_buttons(during)
    assert events[0].text == "Хэллоуин"


def test_finished_events_are_not_in_the_menus(monkeypatch):
    from datetime import UTC, datetime

    texts_now = [b.text for b in keyboards._event_buttons(datetime(2026, 12, 20, tzinfo=UTC))]
    assert "NHL vs KHL" not in texts_now  # the season event is over
    monkeypatch.setattr(keyboards, "_event_buttons", lambda now: [])
    rows = keyboards.main_menu().inline_keyboard  # nothing running: no event row, no crash
    labels = [b.text for r in rows for b in r]
    assert "Найти соперника" in labels and "Играть ещё" in labels
    assert "NHL vs KHL" not in [b.text for r in keyboards.play_more().inline_keyboard for b in r]
