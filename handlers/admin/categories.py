"""Категории: добавить, переименовать, порядок, скрыть."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import texts as T
from db import repo
from handlers.admin.states import AdminCategory
from keyboards import admin as akb
from keyboards.callbacks import Adm, AdmCat
from utils.media import edit_text_by_id, show_text
from utils.tg import delete_message

router = Router(name="admin_categories")

TEXT = F.text & ~F.text.startswith("/")


async def _list_view(note: str | None = None):
    cats = await repo.list_categories(include_hidden=True)
    return T.admin_categories(cats, note), akb.categories_list(cats)


async def _card_view(category_id: int, note: str | None = None):
    cat = await repo.get_category(category_id)
    if not cat:
        return await _list_view(T.ADM_CATEGORY_NOT_FOUND)
    products = await repo.list_products(category_id, only_available=False)
    return T.admin_category_card(cat, len(products), note), akb.category_card(cat)


@router.callback_query(Adm.filter(F.s == "cats"))
async def categories_list(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await show_text(callback, *await _list_view())
    await callback.answer()


@router.callback_query(AdmCat.filter(F.a == "open"))
async def open_category(callback: CallbackQuery, callback_data: AdmCat, state: FSMContext) -> None:
    await state.clear()
    await show_text(callback, *await _card_view(callback_data.id))
    await callback.answer()


@router.callback_query(AdmCat.filter(F.a.in_({"up", "down"})))
async def move_category(callback: CallbackQuery, callback_data: AdmCat) -> None:
    moved = await repo.move_category(callback_data.id, -1 if callback_data.a == "up" else 1)
    await show_text(callback, *await _card_view(callback_data.id))
    await callback.answer(T.ADM_MOVED if moved else T.ADM_CANT_MOVE)


@router.callback_query(AdmCat.filter(F.a == "toggle"))
async def toggle_category(callback: CallbackQuery, callback_data: AdmCat) -> None:
    await repo.toggle_category(callback_data.id)
    await show_text(callback, *await _card_view(callback_data.id))
    await callback.answer(T.ADM_SAVED)


@router.callback_query(AdmCat.filter(F.a == "rename"))
async def rename_start(callback: CallbackQuery, callback_data: AdmCat, state: FSMContext) -> None:
    cat = await repo.get_category(callback_data.id)
    if not cat:
        await callback.answer(T.ADM_CATEGORY_NOT_FOUND, show_alert=True)
        return
    msg = await show_text(callback, T.admin_category_rename_prompt(cat["title"]),
                          akb.cancel_to(AdmCat(a="open", id=cat["id"])))
    await state.set_state(AdminCategory.rename)
    await state.set_data({"category_id": cat["id"], "panel_id": msg.message_id})
    await callback.answer()


@router.callback_query(AdmCat.filter(F.a == "add"))
async def add_start(callback: CallbackQuery, state: FSMContext) -> None:
    msg = await show_text(callback, T.ADM_CATEGORY_ADD_PROMPT, akb.cancel_to(Adm(s="cats")))
    await state.set_state(AdminCategory.add)
    await state.set_data({"panel_id": msg.message_id})
    await callback.answer()


async def _title_or_error(message: Message) -> str | None:
    title = " ".join((message.text or "").split())
    return title if 1 <= len(title) <= 40 else None


@router.message(AdminCategory.rename, TEXT)
async def rename_input(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await delete_message(message)
    title = await _title_or_error(message)
    if not title:
        cat = await repo.get_category(data["category_id"])
        await edit_text_by_id(message.bot, message.chat.id, data["panel_id"],
                              T.admin_category_rename_prompt(cat["title"], T.ADM_CATEGORY_TITLE_INVALID),
                              akb.cancel_to(AdmCat(a="open", id=cat["id"])))
        return
    await state.clear()
    await repo.rename_category(data["category_id"], title)
    text, markup = await _card_view(data["category_id"], T.ADM_SAVED)
    await edit_text_by_id(message.bot, message.chat.id, data["panel_id"], text, markup)


@router.message(AdminCategory.add, TEXT)
async def add_input(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await delete_message(message)
    title = await _title_or_error(message)
    if not title:
        await edit_text_by_id(message.bot, message.chat.id, data["panel_id"],
                              f"{T.ADM_CATEGORY_ADD_PROMPT}\n\n<i>{T.ADM_CATEGORY_TITLE_INVALID}</i>",
                              akb.cancel_to(Adm(s="cats")))
        return
    await state.clear()
    await repo.add_category(title)
    text, markup = await _list_view(T.admin_category_added(title))
    await edit_text_by_id(message.bot, message.chat.id, data["panel_id"], text, markup)
