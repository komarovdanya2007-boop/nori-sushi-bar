"""Проверка админа: кнопки и команды админки работают только для ADMIN_IDS."""
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, TelegramObject, User

import config
import texts as T


def is_admin(user_id: int | None) -> bool:
    return user_id in config.ADMIN_IDS


class AdminOnlyMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user: User | None = data.get("event_from_user")
        if user and is_admin(user.id):
            return await handler(event, data)
        if isinstance(event, CallbackQuery):
            await event.answer(T.ADMIN_ONLY, show_alert=True)
        return None
