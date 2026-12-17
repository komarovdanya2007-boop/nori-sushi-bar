"""«Мои заказы»: история, фото заказа, повтор и отмена."""
from aiogram import F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

import texts as T
from db import repo
from handlers.admin.orders import on_client_cancel
from handlers.cart import show_cart
from handlers.common import private_router, reset_state
from keyboards import client as kb
from keyboards.callbacks import MyOrd, Nav
from utils.media import product_photo, send_album, send_screen, show_screen, system_photo
from utils.pricing import load_shop
from utils.tg import delete_message, is_not_modified

router = private_router("my_orders")


async def _own_order(callback: CallbackQuery, order_id: int) -> dict | None:
    order = await repo.get_order(order_id)
    if not order or order["user_id"] != callback.from_user.id:
        await callback.answer(T.ORDER_NOT_FOUND, show_alert=True)
        return None
    return order


async def _card(order: dict) -> str:
    items = await repo.get_order_items(order["id"])
    return T.order_card_client(order, items, await load_shop())


@router.callback_query(Nav.filter(F.to == "orders"))
async def nav_orders(callback: CallbackQuery, state: FSMContext) -> None:
    await reset_state(state, callback.bot, callback.from_user.id)
    orders = await repo.list_user_orders(callback.from_user.id, 10)
    caption = T.MY_ORDERS if orders else T.MY_ORDERS_EMPTY
    await show_screen(callback, await system_photo("order_done.jpg"), caption, kb.my_orders(orders))
    await callback.answer()


@router.callback_query(MyOrd.filter(F.a == "open"))
async def open_order(callback: CallbackQuery, callback_data: MyOrd) -> None:
    order = await _own_order(callback, callback_data.id)
    if not order:
        return
    await show_screen(callback, await system_photo("order_done.jpg"), await _card(order), kb.my_order_card(order))
    await callback.answer()


@router.callback_query(MyOrd.filter(F.a == "photos"))
async def order_photos(callback: CallbackQuery, callback_data: MyOrd) -> None:
    order = await _own_order(callback, callback_data.id)
    if not order:
        return
    await callback.answer()
    items = await repo.get_order_items(order["id"])
    photos = [await product_photo(i) for i in items]
    uid = callback.from_user.id
    await send_album(callback.bot, uid, photos, T.album_caption(order["id"], items))
    # Карточку переносим под альбом, чтобы кнопки были внизу
    await delete_message(callback.message)
    await send_screen(
        callback.bot, uid, await system_photo("order_done.jpg"), await _card(order), kb.my_order_card(order)
    )


@router.callback_query(MyOrd.filter(F.a == "repeat"))
async def repeat_order(callback: CallbackQuery, callback_data: MyOrd) -> None:
    order = await _own_order(callback, callback_data.id)
    if not order:
        return
    added, skipped = [], []
    for item in await repo.get_order_items(order["id"]):
        p = await repo.get_product(item["product_id"]) if item["product_id"] else None
        if p and p["is_available"]:
            await repo.add_to_cart(callback.from_user.id, p["id"], item["qty"])
            added.append(p["title"])
        else:
            skipped.append(item["title"])
    if not added:
        await callback.answer(T.REPEAT_NOTHING, show_alert=True)
        return
    await show_cart(callback, callback.from_user.id)
    await callback.answer(T.repeat_result(len(added), skipped), show_alert=bool(skipped))


@router.callback_query(MyOrd.filter(F.a == "cancel"))
async def cancel_ask(callback: CallbackQuery, callback_data: MyOrd) -> None:
    order = await _own_order(callback, callback_data.id)
    if not order:
        return
    if order["status"] != "new":
        await show_screen(callback, await system_photo("order_done.jpg"), await _card(order), kb.my_order_card(order))
        await callback.answer(T.CANCEL_TOO_LATE, show_alert=True)
        return
    try:
        await callback.message.edit_reply_markup(reply_markup=kb.my_order_cancel_confirm(order["id"]))
    except TelegramBadRequest as e:
        if not is_not_modified(e):
            raise
    await callback.answer(T.cancel_question(order["id"]))


@router.callback_query(MyOrd.filter(F.a == "cancel_yes"))
async def cancel_confirm(callback: CallbackQuery, callback_data: MyOrd) -> None:
    order = await _own_order(callback, callback_data.id)
    if not order:
        return
    ok = await repo.update_order_status(order["id"], "cancelled", expected="new",
                                        cancel_reason=T.CLIENT_CANCEL_REASON)
    order = await repo.get_order(order["id"])
    await show_screen(callback, await system_photo("order_done.jpg"), await _card(order), kb.my_order_card(order))
    if not ok:
        await callback.answer(T.CANCEL_TOO_LATE, show_alert=True)
        return
    await callback.answer(T.ORDER_CANCELLED_BY_YOU)
    await on_client_cancel(callback.bot, order["id"])
