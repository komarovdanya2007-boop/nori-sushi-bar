"""/start, главное меню, «О нас» и ответы на всё остальное."""
from aiogram import F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import texts as T
from db import repo
from handlers.common import private_router, reset_state
from keyboards import client as kb
from keyboards.callbacks import Nav
from utils.media import show_screen, system_photo
from utils.pricing import load_shop

router = private_router("start")
# Подключается последним: ловит то, что не обработали другие роутеры
fallback_router = private_router("fallback")


async def show_home(event: Message | CallbackQuery, note: str | None = None) -> None:
    count = await repo.cart_count(event.from_user.id)
    caption = f"<i>{note}</i>\n\n{T.WELCOME}" if note else T.WELCOME
    await show_screen(event, await system_photo("welcome.jpg"), caption, kb.main_menu(count))


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await reset_state(state, message.bot, message.chat.id)
    user = message.from_user
    await repo.upsert_user(user.id, user.username, user.first_name)
    await show_home(message)


@router.callback_query(Nav.filter(F.to == "home"))
async def nav_home(callback: CallbackQuery, state: FSMContext) -> None:
    await reset_state(state, callback.bot, callback.from_user.id)
    await show_home(callback)
    await callback.answer()


@router.callback_query(Nav.filter(F.to == "about"))
async def nav_about(callback: CallbackQuery, state: FSMContext) -> None:
    await reset_state(state, callback.bot, callback.from_user.id)
    shop = await load_shop()
    await show_screen(callback, await system_photo("about.jpg"), T.about(shop), kb.back_home())
    await callback.answer()


@fallback_router.callback_query()
async def stale_button(callback: CallbackQuery) -> None:
    await callback.answer(T.STALE_BUTTON, show_alert=True)


@fallback_router.message()
async def unknown_message(message: Message) -> None:
    await show_home(message, note=T.USE_BUTTONS)
