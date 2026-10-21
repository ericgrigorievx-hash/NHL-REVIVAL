from datetime import UTC, datetime
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import EditMessageMedia, SendPhoto
from aiogram.types import CallbackQuery, Chat, Message, User
from PIL import Image

from hockey_bot.bot import keyboards, presentation, rendering
from hockey_bot.bot.notifier import TelegramNotifier
from hockey_bot.game.cards import OwnedCard
from hockey_bot.sim.types import Side


def card(level=0, name="Александр Оченьдлиннаяфамилия"):
    return OwnedCard(
        1,
        "missing",
        level,
        "default",
        "KHL",
        "CLUB",
        "Клуб",
        "Александр",
        name,
        10,
        "C",
        72,
        dict.fromkeys(["SKT", "SHT", "PAS", "HND", "DEF", "PHY"], 72),
        "test",
    )


def test_adaptive_layout_and_long_names():
    short = rendering.render_summary("Профиль\nРейтинг: 1000")
    long = rendering.render_summary("Профиль\n" + "Оченьдлинноеимябезпробелов" * 14)
    with Image.open(BytesIO(short)) as a, Image.open(BytesIO(long)) as b:
        assert a.width == b.width == rendering.WIDTH
        assert b.height > a.height
        assert b.width + b.height < 10000
    assert all(
        rendering.font(28).getlength(line) <= 780 for line in rendering.wrap("W" * 200, 28, 780)
    )


def test_card_levels_empty_slots_and_multiple_pack_rows():
    assert rendering.asset_name("one", 0) != rendering.asset_name("one", 5)
    for kind, cards in [
        ("card", [card(5)]),
        ("pack", [card() for _ in range(6)]),
        ("lineup", [(s, None) for s in ["LW", "C", "RW", "LD", "RD", "G"]]),
    ]:
        data = rendering.render_cards("Сила звена: 72", cards, kind)
        with Image.open(BytesIO(data)) as image:
            assert image.width == rendering.WIDTH
            assert image.height >= 320


def test_caption_entities_unicode_and_action_tail():
    text = "<b>Матч #1</b>\n" + "&lt; &amp; 🏒" * 500 + "\nВыберите тактику"
    result = rendering.caption(text)
    assert len(result.encode("utf-16-le")) <= 2048
    assert result.startswith("Матч #1") and result.endswith("Выберите тактику")
    assert rendering.caption("<b>A &amp; B</b>") == "A & B"


def target(bot, photo=False, text="Состав"):
    message = Message(
        message_id=12,
        date=datetime.now(UTC),
        chat=Chat(id=123, type="private"),
        text=None if photo else text,
        caption=text if photo else None,
        photo=[{"file_id": "a", "file_unique_id": "a", "width": 900, "height": 1200}]
        if photo
        else None,
    ).as_(bot)
    return CallbackQuery(
        id="test",
        from_user=User(id=123, is_bot=False, first_name="Игрок"),
        chat_instance="test",
        message=message,
    ).as_(bot)


async def test_photo_upload_released_on_success_and_failure(monkeypatch):
    monkeypatch.setattr(presentation, "render", AsyncMock(return_value=b"jpeg-data"))
    for fail in [False, True]:
        bot = Bot("123456:TEST")
        uploads = []

        async def request(method, uploads=uploads, fail=fail, **kwargs):
            if isinstance(method, EditMessageMedia):
                uploads.append(method.media.media)
                assert method.media.media.data == b"jpeg-data"
                if fail:
                    raise RuntimeError("network down")
            return True

        monkeypatch.setattr(bot.session, "__call__", request)
        monkeypatch.setattr(
            bot.session, "make_request", lambda bot, method, **kw: request(method, **kw)
        )
        if fail:
            with pytest.raises(RuntimeError):
                await presentation.show(target(bot), "Карточка", visual="card")
        else:
            await presentation.show(target(bot), "Карточка", visual="card")
        assert uploads and uploads[0].data == b""
        await bot.session.close()


async def test_failed_photo_falls_back_to_text(monkeypatch):
    bot = Bot("123456:TEST")
    methods = []
    monkeypatch.setattr(presentation, "render", AsyncMock(return_value=b"jpeg"))

    async def request(bot, method, **kw):
        methods.append(method)
        if isinstance(method, (EditMessageMedia, SendPhoto)):
            raise TelegramBadRequest(method=method, message="invalid photo")
        return True

    monkeypatch.setattr(bot.session, "make_request", request)
    await presentation.show(target(bot), "Состав", keyboards.back_to_menu(), visual="lineup")
    assert methods[-1].__api_method__ == "editMessageText"
    await bot.session.close()


async def test_photo_to_text_and_preserved_match_board(monkeypatch):
    bot = Bot("123456:TEST")
    methods = []

    async def request(bot, method, **kw):
        methods.append(method.__api_method__)
        return True

    monkeypatch.setattr(bot.session, "make_request", request)
    await presentation.show(target(bot, photo=True), "Меню", visual=None)
    assert methods == ["editMessageReplyMarkup", "sendMessage", "deleteMessage"]
    methods.clear()
    await presentation.show(target(bot, photo=True, text="Матч #12"), "Меню", visual=None)
    assert methods == ["sendMessage"]
    await bot.session.close()


async def test_notifier_edits_same_board_and_releases_upload(monkeypatch):
    bot = SimpleNamespace(edit_message_media=AsyncMock(return_value=True))
    notifier = TelegramNotifier(bot, None)
    from hockey_bot.bot import notifier as module

    monkeypatch.setattr(module, "render", AsyncMock(return_value=b"jpeg"))
    match = SimpleNamespace(
        home_chat_id=123, away_chat_id=456, home_message_id=12, away_message_id=13
    )
    await notifier._render(match, Side.HOME, "Матч #1\nВыберите тактику", keyboards.tactics(1, 1))
    args = bot.edit_message_media.call_args.kwargs
    assert args["message_id"] == 12
    assert args["media"].media.data == b""
    assert args["reply_markup"].inline_keyboard


def test_caption_non_bmp_title_stays_within_telegram_limit():
    text = "🏒" * 100 + "\n" + "a" * 1500
    assert len(rendering.caption(text).encode("utf-16-le")) <= 2048


async def test_render_failure_keeps_navigation(monkeypatch):
    bot = Bot("123456:TEST")
    methods = []
    monkeypatch.setattr(presentation, "render", AsyncMock(return_value=None))

    async def request(bot, method, **kw):
        methods.append(method)
        return True

    monkeypatch.setattr(bot.session, "make_request", request)
    await presentation.show(target(bot), "Состав", keyboards.back_to_menu(), visual="lineup")
    assert methods[-1].__api_method__ == "editMessageText"
    assert methods[-1].reply_markup.inline_keyboard
    await bot.session.close()


async def test_notifier_retry_retains_upload_until_sent(monkeypatch):
    from aiogram.exceptions import TelegramRetryAfter

    from hockey_bot.bot import notifier as module

    calls = []

    async def edit(**kwargs):
        upload = kwargs["media"].media
        assert upload.data == b"jpeg"
        calls.append(upload)
        if len(calls) == 1:
            raise TelegramRetryAfter(
                method=EditMessageMedia(**kwargs), message="wait", retry_after=1
            )
        return True

    bot = SimpleNamespace(edit_message_media=edit)
    notifier = TelegramNotifier(bot, None)
    monkeypatch.setattr(module, "render", AsyncMock(return_value=b"jpeg"))
    monkeypatch.setattr(module.asyncio, "sleep", AsyncMock())
    match = SimpleNamespace(
        home_chat_id=123, away_chat_id=456, home_message_id=12, away_message_id=13
    )
    await notifier._render(match, Side.HOME, "Матч #1", None)
    assert len(calls) == 2 and calls[0].data == b""


def test_match_render_uses_large_score_and_adapts_names():
    short = rendering.render_summary("Матч #1\nАнна (КХЛ)  2 : 1  Борис (НХЛ)", "match")
    long = rendering.render_summary("Матч #1\n" + "Оченьдлинноеимя" * 5 + "  2 : 1  Борис", "match")
    with Image.open(BytesIO(short)) as a, Image.open(BytesIO(long)) as b:
        assert b.height > a.height


@pytest.mark.parametrize("count", [0, 1, 6])
def test_collection_render_page_sizes(count):
    data = rendering.render_cards(
        "Коллекция · 123 карточки · стр. 20/21", [card() for _ in range(count)], "collection"
    )
    with Image.open(BytesIO(data)) as image:
        assert image.width == rendering.WIDTH
        assert 320 <= image.height < 2000


def test_goal_line_score_is_from_the_player_side():
    from hockey_bot.bot import texts
    from hockey_bot.sim.types import SimEvent

    goal = SimEvent(7.6, "goal", Side.AWAY, "Sawchuk", score=(0, 1))
    names = {Side.HOME: "Гоша", Side.AWAY: "Olga"}
    assert texts.event_line(goal, Side.AWAY, names).endswith("(вы) — 1:0")
    assert texts.event_line(goal, Side.HOME, names).endswith("(соперник) — 0:1")


async def test_offer_caption_hides_the_picture_code(monkeypatch):
    from hockey_bot.bot import texts

    bot = Bot("123456:TEST")
    methods = []
    render = AsyncMock(return_value=b"jpeg")
    monkeypatch.setattr(presentation, "render", render)

    async def request(bot, method, **kw):
        methods.append(method)
        return True

    monkeypatch.setattr(bot.session, "make_request", request)
    await presentation.show(target(bot), texts.offer_text("starter"), visual="offer")
    assert render.call_args.args[0].startswith("Акция: starter")
    caption = methods[-1].media.caption
    assert "Акция:" not in caption and "starter" not in caption.split("\n")[0]
    await bot.session.close()
