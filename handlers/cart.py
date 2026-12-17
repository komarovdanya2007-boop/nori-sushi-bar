"""Корзина."""
from aiogram import F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import texts as T
from db import repo
from handlers.common import private_router, reset_state
from keyboards import client as kb
from keyboards.callbacks import Cart, Nav
from utils.media import show_screen, system_photo
from utils.pricing import calc_totals, load_shop

router = private_router("cart")


async def show_cart(event: Message | CallbackQuery, user_id: int) -> None:
    """Цены пересчитываются из products при каждом показе."""
    items = await repo.get_cart(user_id)
    photo = await system_photo("cart.jpg")
    if not items:
        await show_screen(event, photo, T.CART_EMPTY, kb.empty_cart())
        return
    shop = await load_shop()
    items_total = sum(i["price"] * i["qty"] for i in items if i["is_available"])
    caption = T.cart_caption(
        items, calc_totals(items_total, "delivery", shop), calc_totals(items_total, "pickup", shop), shop,
    )
    await show_screen(event, photo, caption, kb.cart(items))


@router.callback_query(Nav.filter(F.to == "cart"))
async def nav_cart(callback: CallbackQuery, state: FSMContext) -> None:
    await reset_state(state, callback.bot, callback.from_user.id)
    await show_cart(callback, callback.from_user.id)
    await callback.answer()


@router.callback_query(Cart.filter(F.a.in_({"inc", "dec"})))
async def change_item(callback: CallbackQuery, callback_data: Cart) -> None:
    uid = callback.from_user.id
    note = None
    if callback_data.a == "inc":
        p = await repo.get_product(callback_data.pid)
        if not p or not p["is_available"]:
            note = T.PRODUCT_UNAVAILABLE
        else:
            before = next((i["qty"] for i in await repo.get_cart(uid) if i["product_id"] == p["id"]), 0)
            if before >= repo.MAX_CART_QTY:
                note = T.CART_MAX_QTY
            else:
                await repo.change_cart_qty(uid, p["id"], +1)
    elif await repo.change_cart_qty(uid, callback_data.pid, -1) == 0:
        note = T.ITEM_REMOVED
    await show_cart(callback, uid)
    await callback.answer(note)


@router.callback_query(Cart.filter(F.a == "item"))
async def item_info(callback: CallbackQuery, callback_data: Cart) -> None:
    item = next((i for i in await repo.get_cart(callback.from_user.id) if i["product_id"] == callback_data.pid), None)
    await callback.answer(T.cart_item_hint(item) if item else None)


@router.callback_query(Cart.filter(F.a == "del"))
async def delete_item(callback: CallbackQuery, callback_data: Cart) -> None:
    await repo.remove_from_cart(callback.from_user.id, [callback_data.pid])
    await show_cart(callback, callback.from_user.id)
    await callback.answer(T.ITEM_REMOVED)


@router.callback_query(Cart.filter(F.a == "clear"))
async def clear(callback: CallbackQuery) -> None:
    await repo.clear_cart(callback.from_user.id)
    await show_cart(callback, callback.from_user.id)
    await callback.answer(T.CART_CLEARED)
