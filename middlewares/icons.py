"""Если Telegram отклонил запрос из-за премиум-эмодзи — логируем, отключаем их
до перезапуска и повторяем запрос без них.

Порядок отката: сначала <tg-emoji> в тексте, затем иконки в кнопках.
Если эмодзи в тексте уже отключены, теги вырезаются ещё до отправки.

Telegram может и не вернуть ошибку, а молча заменить премиум-эмодзи обычными
(так бывает, когда у владельца бота нет Telegram Premium). Это видно по ответу:
в сообщении нет custom_emoji. Тогда бот пишет предупреждение в лог и отключает
эмодзи в тексте, чтобы клиенты не видели обычные эмодзи-заменители.
"""
import logging

from aiogram.client.session.middlewares.base import BaseRequestMiddleware, NextRequestMiddlewareType
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import TelegramMethod
from aiogram.methods.base import TelegramType
from aiogram.types import InlineKeyboardMarkup, InputMedia, Message, ReplyKeyboardMarkup

from emoji import disable_icons, disable_text_emoji, icons_enabled, strip_tg_emoji, text_emoji_enabled

log = logging.getLogger(__name__)

NO_PREMIUM_HINT = (
    "Премиум-эмодзи и иконки кнопок работают, только если у аккаунта-владельца бота "
    "(того, кто создал его в @BotFather) есть Telegram Premium, или бот купил юзернейм на Fragment"
)

# Ошибки, которые точно не связаны с эмодзи — их не повторяем
_UNRELATED = ("not modified", "not found", "can't be edited", "query is too old", "blocked", "deactivated")


def _unrelated(error: TelegramBadRequest) -> bool:
    return any(s in error.message.lower() for s in _UNRELATED)


def _buttons(markup: object):
    if isinstance(markup, InlineKeyboardMarkup):
        rows = markup.inline_keyboard
    elif isinstance(markup, ReplyKeyboardMarkup):
        rows = markup.keyboard
    else:
        return []
    return [b for row in rows for b in row]


def _strip_media(media: InputMedia) -> tuple[InputMedia, bool]:
    caption = getattr(media, "caption", None)
    stripped = strip_tg_emoji(caption)
    if stripped == caption:
        return media, False
    # InputMedia заморожены — подменяем копией
    return media.model_copy(update={"caption": stripped}), True


def _snapshot(method: TelegramMethod) -> dict:
    snap = {attr: getattr(method, attr) for attr in ("text", "caption", "media") if hasattr(method, attr)}
    if isinstance(snap.get("media"), list):
        snap["media"] = list(snap["media"])
    return snap


def _restore(method: TelegramMethod, snap: dict) -> None:
    for attr, value in snap.items():
        setattr(method, attr, list(value) if isinstance(value, list) else value)


def _strip_text_emoji(method: TelegramMethod) -> bool:
    """Убирает <tg-emoji> из text/caption метода и подписей медиа. True — что-то убрано."""
    changed = False
    for attr in ("text", "caption"):
        value = getattr(method, attr, None)
        if isinstance(value, str):
            stripped = strip_tg_emoji(value)
            if stripped != value:
                setattr(method, attr, stripped)
                changed = True
    media = getattr(method, "media", None)
    if isinstance(media, list):
        for i, item in enumerate(media):
            media[i], item_changed = _strip_media(item)
            changed |= item_changed
    elif isinstance(media, InputMedia):
        method.media, media_changed = _strip_media(media)
        changed |= media_changed
    return changed


def _has_tg_emoji(method: TelegramMethod) -> bool:
    values = [getattr(method, "text", None), getattr(method, "caption", None)]
    media = getattr(method, "media", None)
    for item in media if isinstance(media, list) else [media]:
        values.append(getattr(item, "caption", None))
    return any(isinstance(v, str) and "<tg-emoji" in v for v in values)


def _check_applied(method: TelegramMethod, result: object) -> None:
    """Проверяет по ответу Telegram, что премиум-эмодзи не заменили обычными."""
    if not text_emoji_enabled() or not _has_tg_emoji(method):
        return
    message = result[0] if isinstance(result, list) and result else result
    if not isinstance(message, Message):
        return
    entities = (message.entities or []) + (message.caption_entities or [])
    if any(e.type == "custom_emoji" for e in entities):
        return
    sent_icons = [b for b in _buttons(getattr(method, "reply_markup", None)) if b.icon_custom_emoji_id]
    kept_icons = [b for b in _buttons(message.reply_markup) if b.icon_custom_emoji_id]
    icons_note = ""
    if icons_enabled() and sent_icons and not kept_icons:
        icons_note = " Иконки кнопок Telegram тоже не сохранил."
    log.warning("Telegram заменил премиум-эмодзи в тексте обычными.%s %s.", icons_note, NO_PREMIUM_HINT)
    disable_text_emoji("Telegram заменил их обычными эмодзи")


class IconFallbackMiddleware(BaseRequestMiddleware):
    async def __call__(
        self,
        make_request: NextRequestMiddlewareType[TelegramType],
        bot,
        method: TelegramMethod[TelegramType],
    ):
        if not text_emoji_enabled():
            _strip_text_emoji(method)
        try:
            result = await make_request(bot, method)
            _check_applied(method, result)
            return result
        except TelegramBadRequest as e:
            error = e
        if _unrelated(error):
            raise error
        reason = f"Telegram ответил «{error.message}»"

        # 1. Пробуем без премиум-эмодзи в тексте
        original = _snapshot(method)
        has_text_emoji = _strip_text_emoji(method)
        if has_text_emoji:
            try:
                result = await make_request(bot, method)
                disable_text_emoji(reason)
                return result
            except TelegramBadRequest as e:
                if _unrelated(e):
                    raise
            _restore(method, original)

        # 2. Пробуем без иконок в кнопках (текст — как был)
        buttons = [b for b in _buttons(getattr(method, "reply_markup", None)) if b.icon_custom_emoji_id]
        if not buttons:
            raise error
        for b in buttons:
            b.icon_custom_emoji_id = None
        try:
            result = await make_request(bot, method)
            disable_icons(reason)
            return result
        except TelegramBadRequest as e:
            if not has_text_emoji or _unrelated(e):
                raise

        # 3. Мешало и то и другое
        _strip_text_emoji(method)
        result = await make_request(bot, method)
        disable_text_emoji(reason)
        disable_icons(reason)
        return result
