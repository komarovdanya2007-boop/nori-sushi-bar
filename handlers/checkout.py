"""Оформление заказа (FSM).

Все шаги показываются в одном сообщении-«панели» (фото cart.jpg): на нажатия
кнопок оно редактируется, ответы клиента текстом удаляются, а панель обновляется.
"""
import asyncio
import logging
from collections import defaultdict
from typing import Awaitable, Callable

from aiogram import F
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import texts as T
from db import repo
from handlers.admin.orders import notify_new_order
from handlers.cart import show_cart
from handlers.common import private_router, reset_state
from keyboards import client as kb
from keyboards.callbacks import Cart, Co
from utils.format import normalize_phone, parse_int, pretty_phone
from utils.media import edit_screen, product_photo, send_album, send_screen, show_screen, system_photo
from utils.pricing import Totals, calc_totals, check_slot, closed_reason, load_shop
from utils.tg import delete_message, remove_reply_keyboard, send_to_user

log = logging.getLogger(__name__)
router = private_router("checkout")

Event = Message | CallbackQuery
TEXT = F.text & ~F.text.startswith("/")


class Checkout(StatesGroup):
    delivery = State()
    name = State()
    phone = State()
    address = State()
    time = State()
    time_input = State()
    payment = State()
    change = State()
    comment = State()
    confirm = State()


# Замок на пользователя: повторное «Подтвердить» не создаст второй заказ
_order_locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)


# ---------------------------------------------------------------- помощники

async def _render(event: Event, state: FSMContext, caption: str, markup, phone_keyboard: bool = False) -> None:
    bot, uid = event.bot, event.from_user.id
    data = await state.get_data()
    photo = await system_photo("cart.jpg")
    if isinstance(event, CallbackQuery):
        panel_id = (await show_screen(event, photo, caption, markup)).message_id
    else:
        await delete_message(event)
        panel_id = await edit_screen(bot, uid, data.get("panel_id"), photo, caption, markup, caption_only=True)

    updates: dict = {"panel_id": panel_id}
    kb_msg_id = data.get("kb_msg_id")
    if phone_keyboard and not kb_msg_id:
        msg = await bot.send_message(uid, T.PHONE_KB_MESSAGE, reply_markup=kb.phone_reply_keyboard())
        updates["kb_msg_id"] = msg.message_id
    elif not phone_keyboard and kb_msg_id:
        await remove_reply_keyboard(bot, uid, kb_msg_id)
        updates["kb_msg_id"] = None
    await state.update_data(**updates)


def _header(data: dict, step: str) -> str:
    steps = ["delivery", "name", "phone"]
    if data.get("delivery_type") != "pickup":
        steps.append("address")
    steps += ["time", "payment", "comment"]
    total = len(steps) if data.get("delivery_type") else None
    return T.co_header(steps.index(step) + 1, total)


async def _cart(uid: int) -> tuple[list[dict], int]:
    items = [i for i in await repo.get_cart(uid) if i["is_available"]]
    return items, sum(i["price"] * i["qty"] for i in items)


async def _totals(uid: int, data: dict) -> Totals:
    _, items_total = await _cart(uid)
    return calc_totals(items_total, data.get("delivery_type") or "delivery", await load_shop())


async def _profile(uid: int) -> dict:
    return await repo.get_user(uid) or {}


# ---------------------------------------------------------------- шаги

async def step_delivery(event: Event, state: FSMContext, error: str | None = None) -> None:
    await state.set_state(Checkout.delivery)
    data = await state.get_data()
    _, items_total = await _cart(event.from_user.id)
    caption = T.co_delivery(_header(data, "delivery"), items_total, await load_shop(), error)
    await _render(event, state, caption, kb.co_delivery())


async def step_name(event: Event, state: FSMContext, error: str | None = None) -> None:
    await state.set_state(Checkout.name)
    data = await state.get_data()
    current = data.get("name") or (await _profile(event.from_user.id)).get("name")
    await _render(event, state, T.co_name(_header(data, "name"), error), kb.co_keep(current))


async def step_phone(event: Event, state: FSMContext, error: str | None = None) -> None:
    await state.set_state(Checkout.phone)
    data = await state.get_data()
    current = data.get("phone") or (await _profile(event.from_user.id)).get("phone")
    await _render(
        event, state, T.co_phone(_header(data, "phone"), error),
        kb.co_keep(pretty_phone(current)), phone_keyboard=True,
    )


async def step_address(event: Event, state: FSMContext, error: str | None = None) -> None:
    await state.set_state(Checkout.address)
    data = await state.get_data()
    current = data.get("address") or (await _profile(event.from_user.id)).get("last_address")
    await _render(event, state, T.co_address(_header(data, "address"), error), kb.co_keep(current))


async def step_time(event: Event, state: FSMContext, error: str | None = None) -> None:
    await state.set_state(Checkout.time)
    data = await state.get_data()
    caption = T.co_time(_header(data, "time"), await load_shop(), error)
    await _render(event, state, caption, kb.co_time())


async def step_time_input(event: Event, state: FSMContext, error: str | None = None) -> None:
    await state.set_state(Checkout.time_input)
    data = await state.get_data()
    caption = T.co_time_input(_header(data, "time"), await load_shop(), error)
    await _render(event, state, caption, kb.co_nav_only())


async def step_payment(event: Event, state: FSMContext, error: str | None = None) -> None:
    await state.set_state(Checkout.payment)
    data = await state.get_data()
    totals = await _totals(event.from_user.id, data)
    await _render(event, state, T.co_payment(_header(data, "payment"), totals.total, error), kb.co_payment())


async def step_change(event: Event, state: FSMContext, error: str | None = None) -> None:
    await state.set_state(Checkout.change)
    data = await state.get_data()
    totals = await _totals(event.from_user.id, data)
    await _render(event, state, T.co_change(_header(data, "payment"), totals.total, error), kb.co_change())


async def step_comment(event: Event, state: FSMContext, error: str | None = None) -> None:
    await state.set_state(Checkout.comment)
    data = await state.get_data()
    await _render(event, state, T.co_comment(_header(data, "comment"), error), kb.co_comment(data.get("comment")))


async def step_confirm(event: Event, state: FSMContext, error: str | None = None) -> None:
    await state.set_state(Checkout.confirm)
    data = await state.get_data()
    items, items_total = await _cart(event.from_user.id)
    shop = await load_shop()
    totals = calc_totals(items_total, data["delivery_type"], shop)
    await _render(event, state, T.co_summary(data, items, totals, shop, error), kb.co_confirm())


Step = Callable[..., Awaitable[None]]

STEPS: dict[str, Step] = {
    Checkout.delivery.state: step_delivery,
    Checkout.name.state: step_name,
    Checkout.phone.state: step_phone,
    Checkout.address.state: step_address,
    Checkout.time.state: step_time,
    Checkout.time_input.state: step_time_input,
    Checkout.payment.state: step_payment,
    Checkout.change.state: step_change,
    Checkout.comment.state: step_comment,
    Checkout.confirm.state: step_confirm,
}
TEXT_STEPS = {
    Checkout.name.state, Checkout.phone.state, Checkout.address.state,
    Checkout.time_input.state, Checkout.change.state, Checkout.comment.state,
}


# ---------------------------------------------------------------- старт, назад, отмена

@router.callback_query(Cart.filter(F.a == "checkout"))
async def start_checkout(callback: CallbackQuery, state: FSMContext) -> None:
    uid = callback.from_user.id
    reason = closed_reason(await load_shop())
    if reason:
        await callback.answer(reason, show_alert=True)
        return

    cart = await repo.get_cart(uid)
    unavailable = [i for i in cart if not i["is_available"]]
    if unavailable:
        await repo.remove_from_cart(uid, [i["product_id"] for i in unavailable])
        await show_cart(callback, uid)
        await callback.answer(T.removed_unavailable([i["title"] for i in unavailable]), show_alert=True)
        return
    if not cart:
        await show_cart(callback, uid)
        await callback.answer(T.CART_EMPTY_ALERT)
        return

    await reset_state(state, callback.bot, uid)
    await state.set_data({"panel_id": callback.message.message_id})
    await step_delivery(callback, state)
    await callback.answer()


@router.callback_query(Co.filter(F.a == "back"))
async def go_back(callback: CallbackQuery, state: FSMContext) -> None:
    current = await state.get_state()
    data = await state.get_data()
    pickup = data.get("delivery_type") == "pickup"
    previous: dict[str, Step] = {
        Checkout.name.state: step_delivery,
        Checkout.phone.state: step_name,
        Checkout.address.state: step_phone,
        Checkout.time.state: step_phone if pickup else step_address,
        Checkout.time_input.state: step_time,
        Checkout.payment.state: step_time,
        Checkout.change.state: step_payment,
        Checkout.comment.state: step_change if data.get("payment") == "cash" else step_payment,
        Checkout.confirm.state: step_comment,
    }
    step = previous.get(current)
    if step is None:
        # «Назад» с первого шага (или устаревшая кнопка) — в корзину
        await reset_state(state, callback.bot, callback.from_user.id)
        await show_cart(callback, callback.from_user.id)
    else:
        await step(callback, state)
    await callback.answer()


@router.callback_query(Co.filter(F.a == "cancel"))
async def cancel_checkout(callback: CallbackQuery, state: FSMContext) -> None:
    await reset_state(state, callback.bot, callback.from_user.id)
    await show_cart(callback, callback.from_user.id)
    await callback.answer(T.CHECKOUT_CANCELLED)


# ---------------------------------------------------------------- 1. способ получения

@router.callback_query(Checkout.delivery, Co.filter(F.a == "type"))
async def choose_type(callback: CallbackQuery, callback_data: Co, state: FSMContext) -> None:
    delivery_type = "pickup" if callback_data.v == "pickup" else "delivery"
    if delivery_type == "delivery":
        _, items_total = await _cart(callback.from_user.id)
        shop = await load_shop()
        shortfall = calc_totals(items_total, "delivery", shop).shortfall
        if shortfall:
            await callback.answer(T.min_order_alert(shop.min_order, shortfall), show_alert=True)
            return
    await state.update_data(delivery_type=delivery_type)
    await step_name(callback, state)
    await callback.answer()


# ---------------------------------------------------------------- 2. имя

@router.callback_query(Checkout.name, Co.filter(F.a == "keep"))
async def keep_name(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    current = data.get("name") or (await _profile(callback.from_user.id)).get("name")
    if current:
        await state.update_data(name=current)
        await step_phone(callback, state)
    else:
        await step_name(callback, state)
    await callback.answer()


@router.message(Checkout.name, TEXT)
async def input_name(message: Message, state: FSMContext) -> None:
    name = " ".join(message.text.split())
    if not 1 <= len(name) <= 50:
        await step_name(message, state, T.NAME_INVALID)
        return
    await state.update_data(name=name)
    await repo.update_user(message.from_user.id, name=name)
    await step_phone(message, state)


# ---------------------------------------------------------------- 3. телефон

async def _after_phone(event: Event, state: FSMContext, phone: str) -> None:
    await state.update_data(phone=phone)
    await repo.update_user(event.from_user.id, phone=phone)
    data = await state.get_data()
    if data.get("delivery_type") == "pickup":
        await step_time(event, state)
    else:
        await step_address(event, state)


@router.callback_query(Checkout.phone, Co.filter(F.a == "keep"))
async def keep_phone(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    current = data.get("phone") or (await _profile(callback.from_user.id)).get("phone")
    if current:
        await _after_phone(callback, state, current)
    else:
        await step_phone(callback, state)
    await callback.answer()


@router.message(Checkout.phone, F.contact)
async def input_contact(message: Message, state: FSMContext) -> None:
    phone = normalize_phone(message.contact.phone_number)
    if not phone:
        await step_phone(message, state, T.PHONE_INVALID)
        return
    await _after_phone(message, state, phone)


@router.message(Checkout.phone, TEXT)
async def input_phone(message: Message, state: FSMContext) -> None:
    phone = normalize_phone(message.text)
    if not phone:
        await step_phone(message, state, T.PHONE_INVALID)
        return
    await _after_phone(message, state, phone)


# ---------------------------------------------------------------- 4. адрес

@router.callback_query(Checkout.address, Co.filter(F.a == "keep"))
async def keep_address(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    current = data.get("address") or (await _profile(callback.from_user.id)).get("last_address")
    if current:
        await state.update_data(address=current)
        await step_time(callback, state)
    else:
        await step_address(callback, state)
    await callback.answer()


@router.message(Checkout.address, TEXT)
async def input_address(message: Message, state: FSMContext) -> None:
    address = " ".join(message.text.split())
    if not 5 <= len(address) <= 200:
        await step_address(message, state, T.ADDRESS_INVALID)
        return
    await state.update_data(address=address)
    await step_time(message, state)


# ---------------------------------------------------------------- 5. время

@router.callback_query(Checkout.time, Co.filter(F.a == "asap"))
async def time_asap(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(time_label=T.ASAP_LABEL)
    await step_payment(callback, state)
    await callback.answer()


@router.callback_query(Checkout.time, Co.filter(F.a == "at"))
async def time_at(callback: CallbackQuery, state: FSMContext) -> None:
    await step_time_input(callback, state)
    await callback.answer()


@router.message(Checkout.time_input, TEXT)
async def input_time(message: Message, state: FSMContext) -> None:
    label, error = check_slot(message.text, await load_shop())
    if error:
        await step_time_input(message, state, error)
        return
    await state.update_data(time_label=label)
    await step_payment(message, state)


# ---------------------------------------------------------------- 6. оплата

@router.callback_query(Checkout.payment, Co.filter(F.a == "pay"))
async def choose_payment(callback: CallbackQuery, callback_data: Co, state: FSMContext) -> None:
    if callback_data.v not in T.PAYMENT_NAMES:
        await callback.answer()
        return
    await state.update_data(payment=callback_data.v, change_from=None)
    if callback_data.v == "cash":
        await step_change(callback, state)
    else:
        await step_comment(callback, state)
    await callback.answer()


@router.callback_query(Checkout.change, Co.filter(F.a == "skip"))
async def skip_change(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(change_from=None)
    await step_comment(callback, state)
    await callback.answer()


@router.message(Checkout.change, TEXT)
async def input_change(message: Message, state: FSMContext) -> None:
    amount = parse_int(message.text, 1, 1_000_000)
    totals = await _totals(message.from_user.id, await state.get_data())
    if amount is None:
        await step_change(message, state, T.CHANGE_INVALID)
        return
    if amount < totals.total:
        await step_change(message, state, T.change_too_small(totals.total))
        return
    await state.update_data(change_from=amount)
    await step_comment(message, state)


# ---------------------------------------------------------------- 7. комментарий

@router.callback_query(Checkout.comment, Co.filter(F.a == "skip"))
async def skip_comment(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(comment=None)
    await step_confirm(callback, state)
    await callback.answer()


@router.callback_query(Checkout.comment, Co.filter(F.a == "keep"))
async def keep_comment(callback: CallbackQuery, state: FSMContext) -> None:
    await step_confirm(callback, state)
    await callback.answer()


@router.message(Checkout.comment, TEXT)
async def input_comment(message: Message, state: FSMContext) -> None:
    comment = message.text.strip()
    if len(comment) > 500:
        await step_comment(message, state, T.COMMENT_TOO_LONG)
        return
    await state.update_data(comment=comment)
    await step_confirm(message, state)


# ---------------------------------------------------------------- 8. проверка и подтверждение

@router.callback_query(Checkout.confirm, Co.filter(F.a == "edit"))
async def edit_order(callback: CallbackQuery, state: FSMContext) -> None:
    await step_delivery(callback, state)
    await callback.answer()


@router.callback_query(Checkout.confirm, Co.filter(F.a == "confirm"))
async def confirm_order(callback: CallbackQuery, state: FSMContext) -> None:
    uid = callback.from_user.id
    lock = _order_locks[uid]
    if lock.locked():
        await callback.answer(T.ORDER_IN_PROGRESS)
        return

    async with lock:
        if await state.get_state() != Checkout.confirm.state:
            await callback.answer(T.STALE_BUTTON, show_alert=True)
            return
        data = await state.get_data()
        shop = await load_shop()

        reason = closed_reason(shop)
        if reason:
            await callback.answer(reason, show_alert=True)
            return

        required = ["delivery_type", "name", "phone", "time_label", "payment"]
        if data.get("delivery_type") == "delivery":
            required.append("address")
        if not all(data.get(k) for k in required):
            await step_delivery(callback, state, T.CHECKOUT_RESTART)
            await callback.answer()
            return

        # Стоп-лист мог измениться, пока клиент оформлял заказ
        cart = await repo.get_cart(uid)
        unavailable = [i for i in cart if not i["is_available"]]
        if unavailable:
            await repo.remove_from_cart(uid, [i["product_id"] for i in unavailable])
            note = T.removed_unavailable([i["title"] for i in unavailable])
            if len(unavailable) == len(cart):
                await reset_state(state, callback.bot, uid)
                await show_cart(callback, uid)
            else:
                await step_confirm(callback, state, note)
            await callback.answer(note, show_alert=True)
            return
        if not cart:
            await reset_state(state, callback.bot, uid)
            await show_cart(callback, uid)
            await callback.answer(T.CART_EMPTY_ALERT)
            return

        items_total = sum(i["price"] * i["qty"] for i in cart)
        totals = calc_totals(items_total, data["delivery_type"], shop)
        if data["delivery_type"] == "delivery" and totals.shortfall:
            await step_delivery(callback, state)
            await callback.answer(T.min_order_alert(shop.min_order, totals.shortfall), show_alert=True)
            return

        order_id = await repo.create_order(uid, {
            "delivery_type": data["delivery_type"],
            "name": data["name"],
            "phone": data["phone"],
            "address": data.get("address") if data["delivery_type"] == "delivery" else None,
            "delivery_time": data["time_label"],
            "payment": data["payment"],
            "change_from": data.get("change_from") if data["payment"] == "cash" else None,
            "comment": data.get("comment"),
            "items_total": totals.items_total,
            "delivery_price": totals.delivery_price,
            "discount": totals.discount,
            "total": totals.total,
        }, cart)
        await state.clear()

    log.info("Новый заказ №%s от %s на %s ₽", order_id, uid, totals.total)
    await callback.answer(T.ORDER_CREATED_TOAST)
    await delete_message(callback.message)

    bot = callback.bot
    try:
        items = await repo.get_order_items(order_id)
        photos = [await product_photo(i) for i in items]
        await send_to_user(uid, lambda: send_album(bot, uid, photos, T.album_caption(order_id, items)))
        done = await system_photo("order_done.jpg")
        await send_to_user(uid, lambda: send_screen(
            bot, uid, done, T.order_accepted(order_id, totals.total), kb.order_done()
        ))
    except TelegramAPIError:
        log.exception("Не удалось отправить клиенту подтверждение заказа №%s", order_id)
    await notify_new_order(bot, order_id)


# ---------------------------------------------------------------- ввод не того типа

@router.message(StateFilter(Checkout))
async def wrong_input(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    error = T.SEND_TEXT if current in TEXT_STEPS else T.USE_STEP_BUTTONS
    await STEPS[current](message, state, error)
