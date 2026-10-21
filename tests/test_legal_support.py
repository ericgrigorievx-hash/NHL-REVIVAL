"""Documents, prices page, web site and the support ticket flow."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from aiohttp.test_utils import TestClient, TestServer

from hockey_bot.bot import legal, web
from hockey_bot.game import economy, support
from hockey_bot.game.errors import GameError

from .test_e2e_bot import ADMIN_TG, make_world, onboard
from .test_game_services import new_player


def test_documents_fit_telegram_and_show_real_prices():
    for key in ("terms", "privacy", "prices", "support"):
        text = legal.as_telegram(key)
        assert len(text) < 4096, key
        assert "FACEOFF" in text
    prices = legal.as_telegram("prices")
    assert f"{economy.PLUS_PRICE_RUB:,}".replace(",", " ") + " ₽" in prices
    assert f"{economy.CAP_HIT_PACK_PRICE_RUB} ₽" in prices
    assert "без автопродления" in prices.lower()
    assert "с 19.10.2026 00:00 до 02.11.2026 00:00 (МСК)" in prices
    assert "5 октября 2026" in legal.as_telegram("terms")


async def test_web_pages():
    async with TestClient(TestServer(web.build_app())) as client:
        for path in ("/", "/agreement", "/privacy", "/prices", "/support", "/terms.html"):
            resp = await client.get(path)
            assert resp.status == 200, path
            body = await resp.text()
            assert "FACEOFF" in body and "<script" not in body
        assert "Политика конфиденциальности" in await (await client.get("/privacy")).text()
        assert (await client.get("/nope")).status == 404


@pytest.mark.db
async def test_ticket_service(session_factory):
    sf = session_factory
    uid = await new_player(sf, 8801)
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        assert not await support.waiting(s, uid, now)
        await support.start(s, uid, now)
    async with sf() as s:
        assert await support.waiting(s, uid, now + timedelta(minutes=5))
        assert not await support.waiting(s, uid, now + timedelta(minutes=20))
    async with sf() as s, s.begin():
        ticket = await support.submit(s, uid, "  Не пришёл пак  ")
        tid = ticket.id
    async with sf() as s:
        assert not await support.waiting(s, uid, now)
        assert [t.id for t, _ in await support.open_tickets(s)] == [tid]
    async with sf() as s, s.begin():
        t, u = await support.answer(s, tid, "Выдали, проверьте коллекцию", now)
        assert t.status == "answered" and u.id == uid
    async with sf() as s, s.begin():
        for i in range(support.OPEN_LIMIT):
            await support.submit(s, uid, f"вопрос {i}")
    async with sf() as s, s.begin():
        with pytest.raises(GameError):
            await support.submit(s, uid, "ещё")


@pytest.mark.db
async def test_support_through_bot(session_factory):
    from .fake_telegram import FakePlayer

    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        p = await onboard(tg, dp, bot, 8802, "Вика", "Играть за НХЛ")
        await p.send("/prices")
        assert "FACEOFF+" in tg.last(8802).text and "Карта Cap Hit на выбор" in tg.last(8802).text
        await p.send("/terms")
        assert "Пользовательское соглашение" in tg.last(8802).text
        await p.send("/support")
        assert "Опишите вопрос" in tg.last(8802).text
        await p.send("Оплатил FACEOFF+, подписка не появилась")
        assert "отправлено" in tg.last(8802).text
        ticket = tg.last(ADMIN_TG).text
        assert "Обращение №" in ticket and "подписка не появилась" in ticket
        number = ticket.split("№", 1)[1].split()[0]
        admin = FakePlayer(tg, dp, bot, ADMIN_TG, "Админ")
        await admin.send(f"/reply {number} Проверили, FACEOFF+ выдан")
        assert "отправлен" in tg.last(ADMIN_TG).text
        assert "FACEOFF+ выдан" in tg.last(8802).text
        # after the ticket, ordinary text is not a ticket anymore
        await p.send("привет")
        assert "Обращение" not in tg.last(8802).text
        # leaving the prompt by another command or button: a later question is not a ticket
        await p.send("/support")
        await p.send("/shop")
        await p.send("Чем отличаются НХЛ и КХЛ?")
        assert "Обращение" not in tg.last(8802).text
        await p.send("/support")
        await p.send("/menu")
        await p.send("ещё вопрос")
        assert "Обращение" not in tg.last(8802).text
    finally:
        await runner.stop()


def test_support_prompt_ends_on_other_actions():
    assert support.leaves_prompt("/shop", None)
    assert support.leaves_prompt("/start", None)
    assert support.leaves_prompt(None, "m:play")
    assert not support.leaves_prompt("Не пришёл пак", None)
    assert not support.leaves_prompt("/cancel", None)
    assert not support.leaves_prompt("/paysupport@hockey_test_bot", None)
    assert not support.leaves_prompt("/start support", None)
    assert not support.leaves_prompt(None, "m:support_cancel")
