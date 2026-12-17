"""Заявки админам и смена статусов заказа."""
import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, ForceReply, Message, ReplyParameters

import config
import texts as T
from db import repo
from handlers.admin.states import AdminReason
from keyboards import admin as akb
from keyboards import client as kb
from keyboards.callbacks import AdmReason, AdmStatus
from utils.format import short
from utils.media import product_photo, send_album
from utils.tg import is_not_modified, safe_delete, send_to_user

log = logging.getLogger(__name__)
router = Router(name="admin_orders")

NEEDS_REASON = {"rejected", "cancelled"}
Card = tuple[int, int]  # (chat_id, message_id) карточки заявки


async def _load(order_id: int) -> tuple[dict | None, list[dict], dict | None]:
    order = await repo.get_order(order_id)
    if not order:
        return None, [], None
    return order, await repo.get_order_items(order_id), await repo.get_user(order["user_id"])


async def notify_new_order(bot: Bot, order_id: int) -> None:
    """Альбом фото блюд + карточка заявки с кнопками в ADMIN_CHAT_ID."""
    chat_id = config.ADMIN_CHAT_ID
    if not chat_id:
        log.warning("ADMIN_CHAT_ID и ADMIN_IDS не заданы — заявка №%s никому не отправлена", order_id)
        return
    order, items, user = await _load(order_id)
    try:
        photos = [await product_photo(i) for i in items]
        await send_album(bot, chat_id, photos, T.album_caption(order_id, items))
    except TelegramAPIError as e:
        log.warning("Альбом заказа №%s админам не отправлен: %s", order_id, e)
    try:
        msg = await bot.send_message(
            chat_id, T.admin_order_card(order, items, user), reply_markup=akb.order_actions(order)
        )
        await repo.set_order_admin_message(order_id, msg.message_id)
    except TelegramAPIError:
        log.exception("Не удалось отправить заявку №%s в чат %s", order_id, chat_id)


async def refresh_admin_cards(bot: Bot, order_id: int, extra: Card | None = None) -> None:
    """Обновляет строку статуса и кнопки в карточке заявки (и в копии из /admin)."""
    order, items, user = await _load(order_id)
    if not order:
        return
    targets: list[Card] = []
    if config.ADMIN_CHAT_ID and order["admin_message_id"]:
        targets.append((config.ADMIN_CHAT_ID, order["admin_message_id"]))
    if extra and extra not in targets:
        targets.append(extra)
    text = T.admin_order_card(order, items, user)
    for chat_id, message_id in targets:
        try:
            await bot.edit_message_text(
                text=text, chat_id=chat_id, message_id=message_id, reply_markup=akb.order_actions(order)
            )
        except TelegramBadRequest as e:
            if not is_not_modified(e):
                log.info("Карточку заказа №%s не обновить: %s", order_id, e.message)


async def apply_status(bot: Bot, order: dict, target: str, reason: str | None, card: Card | None) -> bool:
    ok = await repo.update_order_status(order["id"], target, expected=order["status"], cancel_reason=reason)
    if not ok:
        return False
    log.info("Заказ №%s: %s -> %s", order["id"], order["status"], target)
    await refresh_admin_cards(bot, order["id"], card)
    updated = await repo.get_order(order["id"])
    uid = updated["user_id"]
    await send_to_user(uid, lambda: bot.send_message(
        uid, T.status_notification(updated), reply_markup=kb.open_order(updated["id"])
    ))
    return True


async def on_client_cancel(bot: Bot, order_id: int) -> None:
    """Клиент отменил заказ: карточка получает пометку, в чат админов — короткое сообщение."""
    await refresh_admin_cards(bot, order_id)
    order = await repo.get_order(order_id)
    if not config.ADMIN_CHAT_ID or not order:
        return
    reply = None
    if order["admin_message_id"]:
        reply = ReplyParameters(message_id=order["admin_message_id"], allow_sending_without_reply=True)
    try:
        await bot.send_message(config.ADMIN_CHAT_ID, T.admin_client_cancelled(order_id), reply_parameters=reply)
    except TelegramAPIError as e:
        log.warning("Не удалось сообщить админам об отмене №%s: %s", order_id, e)


def _card_of(callback: CallbackQuery) -> Card | None:
    msg = callback.message
    return (msg.chat.id, msg.message_id) if msg else None


@router.callback_query(AdmStatus.filter())
async def change_status(callback: CallbackQuery, callback_data: AdmStatus) -> None:
    order = await repo.get_order(callback_data.id)
    if not order:
        await callback.answer(T.ORDER_NOT_FOUND, show_alert=True)
        return
    if callback_data.to not in akb.allowed_targets(order):
        await refresh_admin_cards(callback.bot, order["id"], _card_of(callback))
        await callback.answer(T.STATUS_ALREADY_CHANGED, show_alert=True)
        return
    if callback_data.to in NEEDS_REASON:
        await callback.message.edit_reply_markup(reply_markup=akb.reasons(order["id"], callback_data.to))
        await callback.answer(T.CHOOSE_REASON)
        return
    if await apply_status(callback.bot, order, callback_data.to, None, _card_of(callback)):
        await callback.answer(T.status_changed(order["id"], callback_data.to))
    else:
        await refresh_admin_cards(callback.bot, order["id"], _card_of(callback))
        await callback.answer(T.STATUS_ALREADY_CHANGED, show_alert=True)


@router.callback_query(AdmReason.filter())
async def choose_reason(callback: CallbackQuery, callback_data: AdmReason, state: FSMContext) -> None:
    order = await repo.get_order(callback_data.id)
    if not order:
        await callback.answer(T.ORDER_NOT_FOUND, show_alert=True)
        return
    if callback_data.r == -2 or callback_data.to not in akb.allowed_targets(order):
        # «Назад» или статус уже сменил другой админ — возвращаем обычные кнопки
        await refresh_admin_cards(callback.bot, order["id"], _card_of(callback))
        await callback.answer(None if callback_data.r == -2 else T.STATUS_ALREADY_CHANGED)
        return
    if callback_data.r == -1:
        # ForceReply: в группе с privacy mode бот получит ответ на своё сообщение
        prompt = await callback.message.answer(
            T.reason_prompt(order["id"]), reply_markup=ForceReply(input_field_placeholder=T.REASON_PLACEHOLDER)
        )
        await state.set_state(AdminReason.text)
        await state.set_data({
            "order_id": order["id"], "to": callback_data.to,
            "card": list(_card_of(callback) or ()), "prompt_id": prompt.message_id,
        })
        await callback.answer()
        return
    if not 0 <= callback_data.r < len(T.REASONS):
        await callback.answer()
        return
    if await apply_status(callback.bot, order, callback_data.to, T.REASONS[callback_data.r], _card_of(callback)):
        await callback.answer(T.status_changed(order["id"], callback_data.to))
    else:
        await refresh_admin_cards(callback.bot, order["id"], _card_of(callback))
        await callback.answer(T.STATUS_ALREADY_CHANGED, show_alert=True)


@router.message(AdminReason.text, F.text & ~F.text.startswith("/"))
async def custom_reason(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    await safe_delete(message.bot, message.chat.id, data.get("prompt_id"))
    order = await repo.get_order(data["order_id"])
    if not order or data["to"] not in akb.allowed_targets(order):
        await message.answer(T.STATUS_ALREADY_CHANGED)
        return
    card = tuple(data["card"]) if data.get("card") else None
    if await apply_status(message.bot, order, data["to"], short(message.text, 300), card):
        await message.reply(T.status_changed(order["id"], data["to"]))
    else:
        await message.answer(T.STATUS_ALREADY_CHANGED)
