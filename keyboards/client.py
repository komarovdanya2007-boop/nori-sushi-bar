"""Клавиатуры клиентской части."""
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup

import texts as T
from emoji import DANGER, PRIMARY, SUCCESS, btn, reply_btn
from keyboards.callbacks import Cart, Cat, Co, MyOrd, Nav, Prod


def markup(*rows: list[InlineKeyboardButton] | None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[list(r) for r in rows if r])


def pairs(buttons: list[InlineKeyboardButton]) -> list[list[InlineKeyboardButton]]:
    return [buttons[i:i + 2] for i in range(0, len(buttons), 2)]


def cart_btn(count: int) -> InlineKeyboardButton:
    return btn(T.btn_cart(count), Nav(to="cart"), icon="cart")


# ---------------------------------------------------------------- главное меню

def main_menu(cart_count: int) -> InlineKeyboardMarkup:
    return markup(
        [btn(T.BTN_MENU, Nav(to="menu"), icon="menu"), cart_btn(cart_count)],
        [btn(T.BTN_ORDERS, Nav(to="orders"), icon="orders"),
         btn(T.BTN_ABOUT, Nav(to="about"), icon="profile")],
    )


def back_home() -> InlineKeyboardMarkup:
    return markup([btn(T.BTN_BACK, Nav(to="home"), icon="back")])


# ---------------------------------------------------------------- меню

def categories(cats: list[dict], cart_count: int) -> InlineKeyboardMarkup:
    rows = pairs([btn(c["title"], Cat(id=c["id"])) for c in cats])
    rows.append([btn(T.BTN_BACK, Nav(to="home"), icon="back"), cart_btn(cart_count)])
    return markup(*rows)


def category(products: list[dict], cart_count: int) -> InlineKeyboardMarkup:
    rows = [[btn(T.product_button(p), Prod(id=p["id"]))] for p in products]
    rows.append([btn(T.BTN_BACK, Nav(to="menu"), icon="back"), cart_btn(cart_count)])
    return markup(*rows)


def product(p: dict, qty: int, prev_id: int | None, next_id: int | None, cart_count: int) -> InlineKeyboardMarkup:
    pid = p["id"]
    arrows = []
    if prev_id:
        arrows.append(btn(T.BTN_PREV, Prod(id=prev_id)))
    if next_id:
        arrows.append(btn(T.BTN_NEXT, Prod(id=next_id)))
    return markup(
        [
            btn(T.BTN_MINUS, Prod(id=pid, qty=qty, a="dec"), icon="remove"),
            btn(T.qty_button(qty), Prod(id=pid, qty=qty, a="qty")),
            btn(T.BTN_PLUS, Prod(id=pid, qty=qty, a="inc"), icon="add"),
        ],
        [btn(T.btn_add_to_cart(p["price"] * qty), Prod(id=pid, qty=qty, a="add"), icon="add", style=PRIMARY)],
        arrows,
        [btn(T.BTN_TO_CATEGORY, Cat(id=p["category_id"]), icon="back"), cart_btn(cart_count)],
    )


# ---------------------------------------------------------------- корзина

def cart(items: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for item in items[:30]:
        pid = item["product_id"]
        if item["is_available"]:
            rows.append([
                btn(T.BTN_MINUS, Cart(a="dec", pid=pid), icon="remove"),
                btn(T.cart_item_button(item), Cart(a="item", pid=pid)),
                btn(T.BTN_PLUS, Cart(a="inc", pid=pid), icon="add"),
            ])
        else:
            rows.append([btn(T.cart_remove_button(item), Cart(a="del", pid=pid), icon="cancel")])
    rows.append([
        btn(T.BTN_CLEAR, Cart(a="clear"), icon="trash", style=DANGER),
        btn(T.BTN_CHECKOUT, Cart(a="checkout"), style=SUCCESS),
    ])
    rows.append([btn(T.BTN_CONTINUE, Nav(to="menu"), icon="menu")])
    return markup(*rows)


def empty_cart() -> InlineKeyboardMarkup:
    return markup([btn(T.BTN_TO_MENU, Nav(to="menu"), icon="menu")])


# ---------------------------------------------------------------- оформление

def _co_nav() -> list[InlineKeyboardButton]:
    return [
        btn(T.BTN_BACK, Co(a="back"), icon="back"),
        btn(T.BTN_CANCEL, Co(a="cancel"), icon="cancel", style=DANGER),
    ]


def co_delivery() -> InlineKeyboardMarkup:
    return markup(
        [btn(T.BTN_DELIVERY, Co(a="type", v="delivery"), icon="delivery"),
         btn(T.BTN_PICKUP, Co(a="type", v="pickup"), icon="pickup")],
        _co_nav(),
    )


def co_keep(current: str | None) -> InlineKeyboardMarkup:
    """Шаг с текстовым вводом и кнопкой «Оставить: …»."""
    keep = [btn(T.btn_keep(current), Co(a="keep"))] if current else None
    return markup(keep, _co_nav())


def co_nav_only() -> InlineKeyboardMarkup:
    return markup(_co_nav())


def phone_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[reply_btn(T.BTN_SEND_PHONE, icon="phone", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder=T.PHONE_PLACEHOLDER,
    )


def co_time() -> InlineKeyboardMarkup:
    return markup(
        [btn(T.BTN_ASAP, Co(a="asap"), icon="clock"), btn(T.BTN_AT_TIME, Co(a="at"), icon="clock")],
        _co_nav(),
    )


def co_payment() -> InlineKeyboardMarkup:
    return markup(
        *[[btn(name, Co(a="pay", v=code), icon="cash")] for code, name in T.PAYMENT_BUTTONS.items()],
        _co_nav(),
    )


def co_change() -> InlineKeyboardMarkup:
    return markup([btn(T.BTN_NO_CHANGE, Co(a="skip"))], _co_nav())


def co_comment(current: str | None) -> InlineKeyboardMarkup:
    row = [btn(T.BTN_SKIP, Co(a="skip"))]
    if current:
        row.insert(0, btn(T.btn_keep(current), Co(a="keep")))
    return markup(row, _co_nav())


def co_confirm() -> InlineKeyboardMarkup:
    return markup(
        [btn(T.BTN_CONFIRM, Co(a="confirm"), icon="confirm", style=SUCCESS)],
        [btn(T.BTN_EDIT, Co(a="edit"))],
        _co_nav(),
    )


def order_done() -> InlineKeyboardMarkup:
    return markup(
        [btn(T.BTN_ORDERS, Nav(to="orders"), icon="orders")],
        [btn(T.BTN_HOME, Nav(to="home"), icon="menu")],
    )


# ---------------------------------------------------------------- мои заказы

def my_orders(orders: list[dict]) -> InlineKeyboardMarkup:
    rows = [[btn(T.order_button(o), MyOrd(a="open", id=o["id"]))] for o in orders]
    if not orders:
        rows.append([btn(T.BTN_TO_MENU, Nav(to="menu"), icon="menu")])
    rows.append([btn(T.BTN_BACK, Nav(to="home"), icon="back")])
    return markup(*rows)


def my_order_card(order: dict) -> InlineKeyboardMarkup:
    oid = order["id"]
    cancel = None
    if order["status"] == "new":
        cancel = [btn(T.BTN_CANCEL_ORDER, MyOrd(a="cancel", id=oid), icon="cancel", style=DANGER)]
    return markup(
        [btn(T.BTN_SHOW_PHOTOS, MyOrd(a="photos", id=oid))],
        [btn(T.BTN_REPEAT, MyOrd(a="repeat", id=oid), icon="cart")],
        cancel,
        [btn(T.BTN_ORDERS_LIST, Nav(to="orders"), icon="back")],
    )


def my_order_cancel_confirm(order_id: int) -> InlineKeyboardMarkup:
    return markup(
        [btn(T.BTN_YES_CANCEL, MyOrd(a="cancel_yes", id=order_id), icon="cancel", style=DANGER),
         btn(T.BTN_NO, MyOrd(a="open", id=order_id), icon="back")],
    )


def open_order(order_id: int) -> InlineKeyboardMarkup:
    return markup([btn(T.BTN_OPEN_ORDER, MyOrd(a="open", id=order_id), icon="orders")])
