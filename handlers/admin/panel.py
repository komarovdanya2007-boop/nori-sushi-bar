"""/admin и раздел «Заказы»."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import texts as T
from db import repo
from keyboards import admin as akb
from keyboards.callbacks import Adm, AdmOpen, AdmOrders
from utils.format import since_iso
from utils.media import show_text

router = Router(name="admin_panel")


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(T.ADMIN_PANEL, reply_markup=akb.panel())


@router.callback_query(Adm.filter(F.s == "panel"))
async def open_panel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await show_text(callback, T.ADMIN_PANEL, akb.panel())
    await callback.answer()


@router.callback_query(Adm.filter(F.s == "orders"))
async def orders_menu(callback: CallbackQuery) -> None:
    today = since_iso(1)
    counts = {kind: await repo.count_orders(kind, today) for kind in ("active", "new", "today")}
    await show_text(callback, T.ADMIN_ORDERS_MENU, akb.orders_menu(counts))
    await callback.answer()


@router.callback_query(AdmOrders.filter())
async def orders_list(callback: CallbackQuery, callback_data: AdmOrders) -> None:
    orders = await repo.list_orders(callback_data.kind, since_iso(1))
    await show_text(callback, T.admin_orders_list(callback_data.kind, len(orders)), akb.orders_list(orders))
    await callback.answer()


@router.callback_query(AdmOpen.filter())
async def open_order(callback: CallbackQuery, callback_data: AdmOpen) -> None:
    order = await repo.get_order(callback_data.id)
    if not order:
        await callback.answer(T.ORDER_NOT_FOUND, show_alert=True)
        return
    items = await repo.get_order_items(order["id"])
    user = await repo.get_user(order["user_id"])
    # Карточка отдельным сообщением: её кнопки меняют статус так же, как в чате заявок
    await callback.message.answer(T.admin_order_card(order, items, user), reply_markup=akb.order_actions(order))
    await callback.answer()
