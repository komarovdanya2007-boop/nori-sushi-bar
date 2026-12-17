"""Рассылка: текст (и по желанию фото) → предпросмотр → отправка всем."""
import asyncio
import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import texts as T
from db import repo
from handlers.admin.states import AdminMail
from keyboards import admin as akb
from keyboards.callbacks import Adm, AdmMail
from utils.media import show_text
from utils.tg import safe_delete

log = logging.getLogger(__name__)
router = Router(name="admin_mailing")

PAUSE = 0.05


async def _send(bot: Bot, chat_id: int, text: str, photo_id: str | None) -> None:
    if photo_id:
        await bot.send_photo(chat_id, photo_id, caption=text or None)
    else:
        await bot.send_message(chat_id, text)


@router.callback_query(Adm.filter(F.s == "mail"))
@router.callback_query(AdmMail.filter(F.a == "edit"))
async def mail_start(callback: CallbackQuery, state: FSMContext) -> None:
    msg = await show_text(callback, T.MAIL_PROMPT, akb.cancel_to(Adm(s="panel")))
    await state.set_state(AdminMail.content)
    await state.set_data({"panel_id": msg.message_id})
    await callback.answer()


@router.message(AdminMail.content, F.photo | (F.text & ~F.text.startswith("/")))
async def mail_content(message: Message, state: FSMContext) -> None:
    text = message.html_text if (message.text or message.caption) else ""
    photo_id = message.photo[-1].file_id if message.photo else None
    data = await state.get_data()
    await safe_delete(message.bot, message.chat.id, data.get("panel_id"))
    await state.set_state(AdminMail.confirm)
    await state.set_data({"text": text, "photo_id": photo_id})

    recipients = len(await repo.get_mailing_user_ids())
    await message.answer(T.MAIL_PREVIEW_TITLE)
    await _send(message.bot, message.chat.id, text, photo_id)
    await message.answer(T.mail_confirm(recipients), reply_markup=akb.mail_confirm(recipients))


@router.message(AdminMail.content)
async def mail_wrong_content(message: Message) -> None:
    await message.answer(T.MAIL_WRONG_CONTENT)


@router.callback_query(AdminMail.confirm, AdmMail.filter(F.a == "send"))
async def mail_send(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()  # повторное нажатие не запустит вторую рассылку
    await callback.answer()
    user_ids = await repo.get_mailing_user_ids()
    await show_text(callback, T.mail_started(len(user_ids)))
    log.info("Рассылка запущена: %d получателей", len(user_ids))

    bot = callback.bot
    delivered = failed = 0
    for uid in user_ids:
        for attempt in range(2):
            try:
                await _send(bot, uid, data["text"], data.get("photo_id"))
                delivered += 1
            except TelegramRetryAfter as e:
                if attempt == 0:
                    await asyncio.sleep(e.retry_after)
                    continue
                failed += 1
            except TelegramForbiddenError:
                await repo.set_user_blocked(uid, True)
                failed += 1
            except TelegramAPIError as e:
                if "chat not found" in str(e).lower() or "deactivated" in str(e).lower():
                    await repo.set_user_blocked(uid, True)
                log.info("Рассылка: %s не доставлено: %s", uid, e)
                failed += 1
            break
        await asyncio.sleep(PAUSE)

    log.info("Рассылка завершена: доставлено %d, ошибок %d", delivered, failed)
    await show_text(callback, T.mail_report(delivered, failed), akb.to_panel())
