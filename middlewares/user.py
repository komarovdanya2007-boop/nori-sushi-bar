"""Регистрация пользователя в таблице users при любом действии в личке."""
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import Chat, TelegramObject, User

from db import repo


class RegisterUserMiddleware(BaseMiddleware):
    def __init__(self) -> None:
        # Кэш, чтобы не писать в базу на каждое нажатие
        self._seen: dict[int, tuple[str | None, str | None]] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user: User | None = data.get("event_from_user")
        chat: Chat | None = data.get("event_chat")
        if user and not user.is_bot and chat and chat.type == ChatType.PRIVATE:
            key = (user.username, user.first_name)
            if self._seen.get(user.id) != key:
                await repo.upsert_user(user.id, user.username, user.first_name)
                self._seen[user.id] = key
        return await handler(event, data)
