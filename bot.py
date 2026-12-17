"""Открытие Mini App по команде /start и передача контакта в веб-форму."""

import asyncio
import logging
import sys
from urllib.parse import urlsplit

from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart
from aiogram.types import (
    BotCommand, BotCommandScopeChat, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo,
)

import config
from db import database, repo
from utils.format import normalize_phone

log = logging.getLogger("bot")
router = Router()
router.message.filter(F.chat.type == "private")


@router.message(CommandStart())
async def start(message: Message) -> None:
    user = message.from_user
    await repo.upsert_user(user.id, user.username, user.first_name)
    await message.answer(
        "Nori — суши, роллы и сеты с доставкой или самовывозом.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Открыть меню", web_app=WebAppInfo(url=config.MINI_APP_URL))
        ]]),
    )


@router.message(F.contact)
async def share_contact(message: Message) -> None:
    if message.contact.user_id != message.from_user.id:
        return
    phone = normalize_phone(message.contact.phone_number)
    if phone:
        user = message.from_user
        await repo.upsert_user(user.id, user.username, user.first_name)
        await repo.update_user(user.id, phone=phone)


async def set_commands(bot: Bot) -> None:
    await bot.set_my_commands([BotCommand(command="start", description="Открыть меню Nori")])
    for chat_id in config.ADMIN_IDS:
        try:
            await bot.delete_my_commands(scope=BotCommandScopeChat(chat_id=chat_id))
        except TelegramAPIError:
            log.warning("Не удалось обновить команды в чате администратора %s", chat_id)


async def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    url = urlsplit(config.MINI_APP_URL)
    if not config.BOT_TOKEN or url.scheme != "https" or not url.hostname:
        raise SystemExit("Для запуска бота укажите BOT_TOKEN и публичный HTTPS-адрес MINI_APP_URL в .env.")

    await database.connect()
    try:
        async with Bot(config.BOT_TOKEN) as bot:
            dispatcher = Dispatcher()
            dispatcher.include_router(router)
            await set_commands(bot)
            await bot.delete_webhook(drop_pending_updates=False)
            await dispatcher.start_polling(bot, allowed_updates=["message"], close_bot_session=False)
    finally:
        await database.close()


if __name__ == "__main__":
    asyncio.run(main())
