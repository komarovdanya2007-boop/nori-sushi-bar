"""Настройки заведения из админки."""
import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import texts as T
from db import repo
from handlers.admin.states import AdminSetting
from keyboards import admin as akb
from keyboards.callbacks import Adm, AdmSet
from utils.format import parse_int
from utils.media import edit_text_by_id, show_text
from utils.pricing import Shop, load_shop, parse_hhmm
from utils.tg import delete_message

router = Router(name="admin_settings")

TEXT = F.text & ~F.text.startswith("/")
MONEY_KEYS = {"min_order", "delivery_price", "free_delivery_from"}
TEXT_KEYS = {"cafe_address", "cafe_phone", "delivery_zone"}


def current_value(key: str, shop: Shop) -> str:
    return {
        "work_hours": shop.hours,
        "min_order": str(shop.min_order),
        "delivery_price": str(shop.delivery_price),
        "free_delivery_from": str(shop.free_from),
        "pickup_discount": str(shop.pickup_discount),
        "cafe_address": shop.address,
        "cafe_phone": shop.phone,
        "delivery_zone": shop.zone,
    }.get(key, "")


async def save_setting(key: str, text: str) -> str | None:
    """Проверяет и сохраняет значение. Возвращает текст ошибки или None."""
    text = text.strip()
    if key == "work_hours":
        parts = re.split(r"\s*[-–—]\s*", text)
        times = [parse_hhmm(p) for p in parts] if len(parts) == 2 else []
        if len(times) != 2 or not all(times):
            return T.ADM_HOURS_INVALID
        await repo.set_setting("work_from", f"{times[0]:%H:%M}")
        await repo.set_setting("work_to", f"{times[1]:%H:%M}")
        return None
    if key in MONEY_KEYS:
        value = parse_int(text, 0, 1_000_000)
        if value is None:
            return T.ADM_NUMBER_INVALID
        await repo.set_setting(key, str(value))
        return None
    if key == "pickup_discount":
        value = parse_int(text.rstrip("%"), 0, 90)
        if value is None:
            return T.ADM_DISCOUNT_INVALID
        await repo.set_setting(key, str(value))
        return None
    if key in TEXT_KEYS:
        if not 1 <= len(text) <= 300:
            return T.ADM_TEXT_INVALID
        await repo.set_setting(key, text)
        return None
    return T.ADM_TEXT_INVALID


@router.callback_query(Adm.filter(F.s == "settings"))
async def settings_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    shop = await load_shop()
    await show_text(callback, T.admin_settings(shop), akb.settings(shop.accepting))
    await callback.answer()


@router.callback_query(AdmSet.filter(F.key == "accepting_orders"))
async def toggle_accepting(callback: CallbackQuery) -> None:
    shop = await load_shop()
    await repo.set_setting("accepting_orders", "0" if shop.accepting else "1")
    shop = await load_shop()
    await show_text(callback, T.admin_settings(shop), akb.settings(shop.accepting))
    await callback.answer(T.accepting_toast(shop.accepting))


@router.callback_query(AdmSet.filter())
async def edit_setting(callback: CallbackQuery, callback_data: AdmSet, state: FSMContext) -> None:
    key = callback_data.key
    if key not in T.SETTINGS_BUTTONS:
        await callback.answer()
        return
    shop = await load_shop()
    msg = await show_text(callback, T.admin_setting_prompt(key, current_value(key, shop)),
                          akb.cancel_to(Adm(s="settings")))
    await state.set_state(AdminSetting.value)
    await state.set_data({"key": key, "panel_id": msg.message_id})
    await callback.answer()


@router.message(AdminSetting.value, TEXT)
async def setting_input(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await delete_message(message)
    error = await save_setting(data["key"], message.text)
    shop = await load_shop()
    if error:
        await edit_text_by_id(message.bot, message.chat.id, data["panel_id"],
                              T.admin_setting_prompt(data["key"], current_value(data["key"], shop), error),
                              akb.cancel_to(Adm(s="settings")))
        return
    await state.clear()
    await edit_text_by_id(message.bot, message.chat.id, data["panel_id"],
                          T.admin_settings(shop, T.ADM_SAVED), akb.settings(shop.accepting))
