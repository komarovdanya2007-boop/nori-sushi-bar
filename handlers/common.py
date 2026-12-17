"""Общие функции хендлеров."""
from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.fsm.context import FSMContext

from utils.tg import remove_reply_keyboard


def private_router(name: str) -> Router:
    """Роутер клиентской части: работает только в личке с ботом."""
    router = Router(name=name)
    router.message.filter(F.chat.type == ChatType.PRIVATE)
    router.callback_query.filter(F.message.chat.type == ChatType.PRIVATE)
    return router


async def reset_state(state: FSMContext, bot: Bot, chat_id: int) -> None:
    """Выходит из пошагового сценария (и убирает клавиатуру «Отправить номер»)."""
    if await state.get_state() is None:
        return
    data = await state.get_data()
    if data.get("kb_msg_id"):
        await remove_reply_keyboard(bot, chat_id, data["kb_msg_id"])
    await state.clear()
