"""Блюда: список, карточка, редактирование, стоп-лист, удаление и добавление."""
from typing import Any

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import texts as T
from db import repo
from handlers.admin.states import AdminAdd, AdminEdit
from keyboards import admin as akb
from keyboards.callbacks import Adm, AdmProd
from utils.format import parse_int
from utils.media import edit_screen, edit_text_by_id, product_photo, send_screen, show_screen, show_text
from utils.tg import delete_message, safe_delete

router = Router(name="admin_products")

TEXT = F.text & ~F.text.startswith("/")
ADD_ORDER = ["title", "description", "price", "weight_g", "pieces", "photo"]
SKIPPABLE = {"description", "weight_g", "pieces", "photo"}


def parse_field(field: str, text: str) -> tuple[bool, Any]:
    """(True, значение) или (False, текст ошибки)."""
    text = (text or "").strip()
    if field == "title":
        return (True, text) if 1 <= len(text) <= 60 else (False, T.ADM_TITLE_INVALID)
    if field == "description":
        if text == "-":
            return True, ""
        return (True, text) if 1 <= len(text) <= 500 else (False, T.ADM_DESCRIPTION_INVALID)
    if field == "price":
        value = parse_int(text, 1, 1_000_000)
        return (True, value) if value else (False, T.ADM_PRICE_INVALID)
    if field in {"weight_g", "pieces"}:
        if text == "-":
            return True, None
        value = parse_int(text, 1, 100_000)
        return (True, value) if value else (False, T.ADM_NUMBER_INVALID)
    return False, T.ADM_SEND_PHOTO


def _field_of(state_name: str | None) -> str:
    return (state_name or ":").split(":", 1)[1]


# ---------------------------------------------------------------- списки и карточка

async def show_product_card(event: Message | CallbackQuery, product_id: int, note: str | None = None) -> None:
    p = await repo.get_product(product_id)
    if not p or p["is_deleted"]:
        await show_text(event, T.ADM_PRODUCT_NOT_FOUND, akb.to_panel())
        return
    await show_screen(event, await product_photo(p), T.admin_product_card(p, note), akb.product_card(p), delete_old=True)


async def _refresh_card(bot: Bot, chat_id: int, message_id: int, product_id: int,
                        note: str | None = None, caption_only: bool = True) -> None:
    p = await repo.get_product(product_id)
    await edit_screen(bot, chat_id, message_id, await product_photo(p), T.admin_product_card(p, note),
                      akb.product_card(p), caption_only=caption_only)


@router.callback_query(Adm.filter(F.s == "products"))
async def products_root(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    cats = await repo.list_categories(include_hidden=True)
    await show_text(callback, T.ADM_PRODUCTS_TITLE, akb.products_categories(cats))
    await callback.answer()


@router.callback_query(AdmProd.filter(F.a == "cat"))
async def products_in_category(callback: CallbackQuery, callback_data: AdmProd, state: FSMContext) -> None:
    await state.clear()
    cat = await repo.get_category(callback_data.id)
    if not cat:
        await callback.answer(T.ADM_CATEGORY_NOT_FOUND, show_alert=True)
        return
    products = await repo.list_products(cat["id"], only_available=False)
    await show_text(callback, T.admin_products_list(cat, products), akb.products_list(products, cat["id"]))
    await callback.answer()


@router.callback_query(AdmProd.filter(F.a == "open"))
async def open_product(callback: CallbackQuery, callback_data: AdmProd, state: FSMContext) -> None:
    await state.clear()
    await show_product_card(callback, callback_data.id)
    await callback.answer()


@router.callback_query(AdmProd.filter(F.a.in_({"stop", "hide"})))
async def toggle_flag(callback: CallbackQuery, callback_data: AdmProd) -> None:
    flag = "in_stop_list" if callback_data.a == "stop" else "is_active"
    await repo.toggle_product_flag(callback_data.id, flag)
    await show_product_card(callback, callback_data.id)
    await callback.answer(T.ADM_SAVED)


@router.callback_query(AdmProd.filter(F.a == "del"))
async def delete_ask(callback: CallbackQuery, callback_data: AdmProd) -> None:
    p = await repo.get_product(callback_data.id)
    if not p:
        await callback.answer(T.ADM_PRODUCT_NOT_FOUND, show_alert=True)
        return
    await show_screen(callback, await product_photo(p), T.admin_delete_question(p),
                      akb.product_delete_confirm(p["id"]), delete_old=True)
    await callback.answer()


@router.callback_query(AdmProd.filter(F.a == "del_yes"))
async def delete_confirm(callback: CallbackQuery, callback_data: AdmProd) -> None:
    p = await repo.get_product(callback_data.id)
    if not p:
        await callback.answer(T.ADM_PRODUCT_NOT_FOUND, show_alert=True)
        return
    await repo.delete_product(p["id"])
    cat = await repo.get_category(p["category_id"])
    products = await repo.list_products(cat["id"], only_available=False)
    await show_text(callback, T.admin_products_list(cat, products, T.admin_deleted(p["title"])),
                    akb.products_list(products, cat["id"]))
    await callback.answer(T.ADM_DELETED)


# ---------------------------------------------------------------- редактирование полей

@router.callback_query(AdmProd.filter(F.a == "chcat"))
async def choose_category(callback: CallbackQuery, callback_data: AdmProd, state: FSMContext) -> None:
    await state.clear()
    p = await repo.get_product(callback_data.id)
    if not p:
        await callback.answer(T.ADM_PRODUCT_NOT_FOUND, show_alert=True)
        return
    cats = await repo.list_categories(include_hidden=True)
    await show_screen(callback, await product_photo(p), T.admin_choose_category(p),
                      akb.product_choose_category(cats, p["id"]), delete_old=True)
    await callback.answer()


@router.callback_query(AdmProd.filter(F.a == "setcat"))
async def set_category(callback: CallbackQuery, callback_data: AdmProd) -> None:
    cat = await repo.get_category(int(callback_data.v or 0))
    if not cat:
        await callback.answer(T.ADM_CATEGORY_NOT_FOUND, show_alert=True)
        return
    await repo.update_product(callback_data.id, category_id=cat["id"])
    await show_product_card(callback, callback_data.id, T.ADM_SAVED)
    await callback.answer(T.ADM_SAVED)


@router.callback_query(AdmProd.filter(F.a == "edit"))
async def edit_field(callback: CallbackQuery, callback_data: AdmProd, state: FSMContext) -> None:
    p = await repo.get_product(callback_data.id)
    field = callback_data.v
    if not p or field not in T.PRODUCT_FIELDS:
        await callback.answer(T.ADM_PRODUCT_NOT_FOUND, show_alert=True)
        return
    msg = await show_screen(callback, await product_photo(p), T.admin_edit_prompt(field, p),
                            akb.cancel_to(AdmProd(a="open", id=p["id"])), delete_old=True)
    await state.set_state(AdminEdit.value)
    await state.set_data({"pid": p["id"], "field": field, "card_id": msg.message_id})
    await callback.answer()


async def _edit_error(message: Message, state: FSMContext, error: str) -> None:
    data = await state.get_data()
    p = await repo.get_product(data["pid"])
    card_id = await edit_screen(
        message.bot, message.chat.id, data["card_id"], await product_photo(p),
        T.admin_edit_prompt(data["field"], p, error), akb.cancel_to(AdmProd(a="open", id=p["id"])),
        caption_only=True,
    )
    await state.update_data(card_id=card_id)


@router.message(AdminEdit.value, F.photo)
async def edit_photo_input(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await delete_message(message)
    if data["field"] != "photo":
        await _edit_error(message, state, T.ADM_SEND_TEXT)
        return
    await state.clear()
    await repo.update_product(data["pid"], photo_file_id=message.photo[-1].file_id, photo_path=None)
    await _refresh_card(message.bot, message.chat.id, data["card_id"], data["pid"], T.ADM_SAVED, caption_only=False)


@router.message(AdminEdit.value, TEXT)
async def edit_text_input(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await delete_message(message)
    ok, value = parse_field(data["field"], message.text)
    if not ok:
        await _edit_error(message, state, value)
        return
    await state.clear()
    await repo.update_product(data["pid"], **{data["field"]: value})
    await _refresh_card(message.bot, message.chat.id, data["card_id"], data["pid"], T.ADM_SAVED)


@router.message(AdminEdit.value)
async def edit_wrong_input(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await delete_message(message)
    await _edit_error(message, state, T.ADM_SEND_PHOTO if data["field"] == "photo" else T.ADM_SEND_TEXT)


# ---------------------------------------------------------------- добавление блюда

@router.callback_query(Adm.filter(F.s == "add"))
async def add_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    cats = await repo.list_categories(include_hidden=True)
    if not cats:
        await callback.answer(T.ADM_NEED_CATEGORY, show_alert=True)
        return
    await show_text(callback, T.ADM_ADD_CHOOSE_CATEGORY, akb.add_choose_category(cats))
    await callback.answer()


@router.callback_query(AdmProd.filter(F.a.in_({"add", "addcat"})))
async def add_with_category(callback: CallbackQuery, callback_data: AdmProd, state: FSMContext) -> None:
    cat = await repo.get_category(callback_data.id)
    if not cat:
        await callback.answer(T.ADM_CATEGORY_NOT_FOUND, show_alert=True)
        return
    await state.clear()
    await state.set_state(AdminAdd.title)
    data = {"category_id": cat["id"], "category_title": cat["title"]}
    msg = await show_text(callback, T.admin_add_prompt("title", data), akb.add_step(False))
    await state.set_data({**data, "panel_id": msg.message_id})
    await callback.answer()


async def _add_prompt(bot: Bot, chat_id: int, state: FSMContext, field: str, error: str | None = None) -> None:
    await state.set_state(getattr(AdminAdd, field))
    data = await state.get_data()
    panel_id = await edit_text_by_id(bot, chat_id, data.get("panel_id"),
                                     T.admin_add_prompt(field, data, error), akb.add_step(field in SKIPPABLE))
    await state.update_data(panel_id=panel_id)


async def _add_next(bot: Bot, chat_id: int, state: FSMContext, field: str) -> None:
    i = ADD_ORDER.index(field)
    if i + 1 < len(ADD_ORDER):
        await _add_prompt(bot, chat_id, state, ADD_ORDER[i + 1])
    else:
        await _add_finish(bot, chat_id, state)


async def _add_finish(bot: Bot, chat_id: int, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    product_id = await repo.add_product(
        category_id=data["category_id"], title=data["title"], description=data.get("description") or "",
        price=data["price"], weight_g=data.get("weight_g"), pieces=data.get("pieces"),
        photo_file_id=data.get("photo_file_id"),
    )
    await safe_delete(bot, chat_id, data.get("panel_id"))
    p = await repo.get_product(product_id)
    await send_screen(bot, chat_id, await product_photo(p), T.admin_product_card(p, T.ADM_PRODUCT_ADDED),
                      akb.product_card(p))


@router.message(AdminAdd.photo, F.photo)
async def add_photo(message: Message, state: FSMContext) -> None:
    await state.update_data(photo_file_id=message.photo[-1].file_id)
    await delete_message(message)
    await _add_finish(message.bot, message.chat.id, state)


@router.message(StateFilter(AdminAdd), TEXT)
async def add_text(message: Message, state: FSMContext) -> None:
    field = _field_of(await state.get_state())
    await delete_message(message)
    ok, value = parse_field(field, message.text)
    if not ok:
        await _add_prompt(message.bot, message.chat.id, state, field, value)
        return
    await state.update_data(**{field: value})
    await _add_next(message.bot, message.chat.id, state, field)


@router.message(StateFilter(AdminAdd))
async def add_wrong_input(message: Message, state: FSMContext) -> None:
    field = _field_of(await state.get_state())
    await delete_message(message)
    await _add_prompt(message.bot, message.chat.id, state, field,
                      T.ADM_SEND_PHOTO if field == "photo" else T.ADM_SEND_TEXT)


@router.callback_query(StateFilter(AdminAdd), AdmProd.filter(F.a == "skip"))
async def add_skip(callback: CallbackQuery, state: FSMContext) -> None:
    field = _field_of(await state.get_state())
    if field not in SKIPPABLE:
        await callback.answer()
        return
    if field != "photo":
        await state.update_data(**{field: "" if field == "description" else None})
    await _add_next(callback.bot, callback.message.chat.id, state, field)
    await callback.answer()
