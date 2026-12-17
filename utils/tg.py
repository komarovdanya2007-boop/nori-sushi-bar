"""Безопасные обёртки над Telegram API."""
import logging
from typing import Awaitable, Callable, TypeVar

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.types import Message, ReplyKeyboardRemove

import texts as T
from db import repo

log = logging.getLogger(__name__)

R = TypeVar("R")


def is_not_modified(error: TelegramBadRequest) -> bool:
    return "message is not modified" in error.message.lower()


def is_gone(error: TelegramBadRequest) -> bool:
    """Сообщение удалено или его нельзя редактировать."""
    msg = error.message.lower()
    return any(s in msg for s in (
        "message to edit not found", "message can't be edited", "message to delete not found",
        "there is no media in the message", "there is no caption", "there is no text",
        "message identifier is not specified", "message_id_invalid",
    ))


async def safe_delete(bot: Bot, chat_id: int, message_id: int | None) -> None:
    if not message_id:
        return
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except TelegramAPIError:
        pass


async def delete_message(message: Message | None) -> None:
    if isinstance(message, Message):
        await safe_delete(message.bot, message.chat.id, message.message_id)


async def send_to_user(user_id: int, call: Callable[[], Awaitable[R]]) -> R | None:
    """Отправка клиенту: если бот заблокирован — ставим is_blocked = 1 и не падаем."""
    try:
        return await call()
    except TelegramForbiddenError:
        log.info("Пользователь %s заблокировал бота", user_id)
        await repo.set_user_blocked(user_id, True)
    except TelegramBadRequest as e:
        if "chat not found" in e.message.lower() or "user is deactivated" in e.message.lower():
            await repo.set_user_blocked(user_id, True)
        else:
            log.warning("Не удалось отправить сообщение %s: %s", user_id, e.message)
    return None


async def remove_reply_keyboard(bot: Bot, chat_id: int, keyboard_message_id: int | None) -> None:
    """Убирает reply-клавиатуру («Отправить номер») и служебное сообщение с ней."""
    await safe_delete(bot, chat_id, keyboard_message_id)
    try:
        msg = await bot.send_message(chat_id, T.KEYBOARD_HIDDEN, reply_markup=ReplyKeyboardRemove())
        await safe_delete(bot, chat_id, msg.message_id)
    except TelegramAPIError:
        pass
