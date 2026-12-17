"""Категории и карточка блюда."""
from aiogram import F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

import texts as T
from db import repo
from handlers.common import private_router, reset_state
from keyboards import client as kb
from keyboards.callbacks import Cat, Nav, Prod
from utils.media import product_photo, show_screen, system_photo
from utils.tg import is_not_modified

router = private_router("menu")

MIN_QTY, MAX_QTY = 1, 20


async def show_menu(callback: CallbackQuery) -> None:
    cats = await repo.list_categories()
    count = await repo.cart_count(callback.from_user.id)
    await show_screen(callback, await system_photo("menu_cover.jpg"), T.MENU_CAPTION, kb.categories(cats, count))


async def show_category(callback: CallbackQuery, category_id: int) -> bool:
    cat = await repo.get_category(category_id)
    if not cat or not cat["is_active"]:
        await show_menu(callback)
        return False
    products = await repo.list_products(category_id)
    count = await repo.cart_count(callback.from_user.id)
    await show_screen(
        callback, await system_photo("menu_cover.jpg"),
        T.category_caption(cat["title"], bool(products)), kb.category(products, count),
    )
    return True


async def show_product(callback: CallbackQuery, product_id: int, qty: int, markup_only: bool = False) -> bool:
    """Карточка блюда. False — блюдо недоступно (тогда показывается категория)."""
    p = await repo.get_product(product_id)
    if not p or not p["is_available"]:
        if p:
            await show_category(callback, p["category_id"])
        else:
            await show_menu(callback)
        return False

    siblings = [x["id"] for x in await repo.list_products(p["category_id"])]
    prev_id = next_id = None
    if len(siblings) > 1:
        i = siblings.index(p["id"])
        prev_id = siblings[i - 1]
        next_id = siblings[(i + 1) % len(siblings)]

    count = await repo.cart_count(callback.from_user.id)
    markup = kb.product(p, qty, prev_id, next_id, count)
    if markup_only:
        try:
            await callback.message.edit_reply_markup(reply_markup=markup)
        except TelegramBadRequest as e:
            if not is_not_modified(e):
                raise
    else:
        await show_screen(callback, await product_photo(p), T.product_caption(p), markup)
    return True


@router.callback_query(Nav.filter(F.to == "menu"))
async def nav_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await reset_state(state, callback.bot, callback.from_user.id)
    await show_menu(callback)
    await callback.answer()


@router.callback_query(Cat.filter())
async def open_category(callback: CallbackQuery, callback_data: Cat) -> None:
    if await show_category(callback, callback_data.id):
        await callback.answer()
    else:
        await callback.answer(T.CATEGORY_UNAVAILABLE, show_alert=True)


@router.callback_query(Prod.filter(F.a == "show"))
async def open_product(callback: CallbackQuery, callback_data: Prod) -> None:
    if await show_product(callback, callback_data.id, 1):
        await callback.answer()
    else:
        await callback.answer(T.PRODUCT_UNAVAILABLE, show_alert=True)


@router.callback_query(Prod.filter(F.a.in_({"inc", "dec"})))
async def change_qty(callback: CallbackQuery, callback_data: Prod) -> None:
    qty = callback_data.qty + (1 if callback_data.a == "inc" else -1)
    if not MIN_QTY <= qty <= MAX_QTY:
        await callback.answer(T.qty_limit(MIN_QTY, MAX_QTY))
        return
    if await show_product(callback, callback_data.id, qty, markup_only=True):
        await callback.answer()
    else:
        await callback.answer(T.PRODUCT_UNAVAILABLE, show_alert=True)


@router.callback_query(Prod.filter(F.a == "qty"))
async def qty_info(callback: CallbackQuery, callback_data: Prod) -> None:
    await callback.answer(T.qty_hint(callback_data.qty))


@router.callback_query(Prod.filter(F.a == "add"))
async def add_to_cart(callback: CallbackQuery, callback_data: Prod) -> None:
    p = await repo.get_product(callback_data.id)
    if not p or not p["is_available"]:
        await show_product(callback, callback_data.id, 1)
        await callback.answer(T.PRODUCT_UNAVAILABLE, show_alert=True)
        return
    qty = max(MIN_QTY, min(callback_data.qty, MAX_QTY))
    await repo.add_to_cart(callback.from_user.id, p["id"], qty)
    # Сбрасываем счётчик на 1 и обновляем число позиций в кнопке корзины
    await show_product(callback, p["id"], 1, markup_only=True)
    await callback.answer(T.added(p["title"], qty))
