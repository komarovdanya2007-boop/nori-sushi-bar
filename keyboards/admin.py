"""Клавиатуры админ-части."""
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup

import texts as T
from emoji import DANGER, SUCCESS, btn
from keyboards.callbacks import (
    Adm, AdmCat, AdmMail, AdmOpen, AdmOrders, AdmProd, AdmReason, AdmSet, AdmStats, AdmStatus,
)
from keyboards.client import markup, pairs
from utils.order_status import allowed_targets

# Кнопки смены статуса: (целевой статус, иконка, цвет)
_STATUS_BUTTONS = {
    "accepted": ("confirm", SUCCESS),
    "rejected": ("cancel", DANGER),
    "cooking": ("clock", None),
    "cancelled": ("cancel", DANGER),
    "delivering": ("delivery", None),
    "ready": ("pickup", None),
    "done": ("confirm", None),
}

def back_btn(callback: CallbackData, text: str = T.BTN_BACK):
    return btn(text, callback, icon="back")


def cancel_btn(callback: CallbackData):
    return btn(T.BTN_CANCEL, callback, icon="cancel", style=DANGER)


def panel() -> InlineKeyboardMarkup:
    return markup(
        [btn(T.ADM_BTN_ORDERS, Adm(s="orders"), icon="admin"),
         btn(T.ADM_BTN_PRODUCTS, Adm(s="products"), icon="admin")],
        [btn(T.ADM_BTN_ADD_PRODUCT, Adm(s="add"), icon="add"),
         btn(T.ADM_BTN_CATEGORIES, Adm(s="cats"), icon="admin")],
        [btn(T.ADM_BTN_STATS, Adm(s="stats"), icon="stats"),
         btn(T.ADM_BTN_MAILING, Adm(s="mail"), icon="admin")],
        [btn(T.ADM_BTN_SETTINGS, Adm(s="settings"), icon="admin")],
    )


def to_panel() -> InlineKeyboardMarkup:
    return markup([back_btn(Adm(s="panel"), T.ADM_BTN_PANEL)])


def cancel_to(callback: CallbackData) -> InlineKeyboardMarkup:
    return markup([cancel_btn(callback)])


# ---------------------------------------------------------------- заказы

def orders_menu(counts: dict[str, int]) -> InlineKeyboardMarkup:
    return markup(
        *[[btn(T.orders_kind_button(kind, counts[kind]), AdmOrders(kind=kind), icon="orders")]
          for kind in ("active", "new", "today")],
        [back_btn(Adm(s="panel"))],
    )


def orders_list(orders: list[dict]) -> InlineKeyboardMarkup:
    rows = [[btn(T.admin_order_button(o), AdmOpen(id=o["id"]))] for o in orders]
    rows.append([back_btn(Adm(s="orders"))])
    return markup(*rows)


def order_actions(order: dict) -> InlineKeyboardMarkup | None:
    buttons = []
    for target in allowed_targets(order):
        icon, style = _STATUS_BUTTONS[target]
        buttons.append(btn(T.ADMIN_ACTIONS[target], AdmStatus(id=order["id"], to=target), icon=icon, style=style))
    return markup(buttons) if buttons else None


def reasons(order_id: int, target: str) -> InlineKeyboardMarkup:
    rows = [[btn(text, AdmReason(id=order_id, to=target, r=i))] for i, text in enumerate(T.REASONS)]
    rows.append([btn(T.BTN_CUSTOM_REASON, AdmReason(id=order_id, to=target, r=-1))])
    rows.append([back_btn(AdmReason(id=order_id, to=target, r=-2))])
    return markup(*rows)


# ---------------------------------------------------------------- блюда

def products_categories(cats: list[dict]) -> InlineKeyboardMarkup:
    rows = pairs([btn(T.admin_category_button(c), AdmProd(a="cat", id=c["id"])) for c in cats])
    rows.append([back_btn(Adm(s="panel"))])
    return markup(*rows)


def products_list(products: list[dict], category_id: int) -> InlineKeyboardMarkup:
    rows = [[btn(T.admin_product_button(p), AdmProd(a="open", id=p["id"]))] for p in products]
    rows.append([btn(T.ADM_BTN_ADD_HERE, AdmProd(a="add", id=category_id), icon="add")])
    rows.append([back_btn(Adm(s="products"))])
    return markup(*rows)


def product_card(p: dict) -> InlineKeyboardMarkup:
    pid = p["id"]

    def edit(field: str):
        return btn(T.PRODUCT_FIELDS[field], AdmProd(a="edit", id=pid, v=field))

    return markup(
        [edit("title"), edit("description")],
        [edit("price"), edit("weight_g"), edit("pieces")],
        [edit("photo"), btn(T.BTN_PRODUCT_CATEGORY, AdmProd(a="chcat", id=pid))],
        [btn(T.stop_list_button(p["in_stop_list"]), AdmProd(a="stop", id=pid)),
         btn(T.visibility_button(p["is_active"]), AdmProd(a="hide", id=pid))],
        [btn(T.ADM_BTN_DELETE, AdmProd(a="del", id=pid), icon="trash", style=DANGER)],
        [back_btn(AdmProd(a="cat", id=p["category_id"]))],
    )


def product_delete_confirm(product_id: int) -> InlineKeyboardMarkup:
    return markup([
        btn(T.ADM_BTN_DELETE_YES, AdmProd(a="del_yes", id=product_id), icon="trash", style=DANGER),
        back_btn(AdmProd(a="open", id=product_id), T.BTN_NO),
    ])


def product_choose_category(cats: list[dict], product_id: int) -> InlineKeyboardMarkup:
    rows = pairs([btn(c["title"], AdmProd(a="setcat", id=product_id, v=str(c["id"]))) for c in cats])
    rows.append([back_btn(AdmProd(a="open", id=product_id))])
    return markup(*rows)


def add_choose_category(cats: list[dict]) -> InlineKeyboardMarkup:
    rows = pairs([btn(c["title"], AdmProd(a="addcat", id=c["id"])) for c in cats])
    rows.append([cancel_btn(Adm(s="panel"))])
    return markup(*rows)


def add_step(skippable: bool) -> InlineKeyboardMarkup:
    skip = [btn(T.BTN_SKIP, AdmProd(a="skip"))] if skippable else None
    return markup(skip, [cancel_btn(Adm(s="panel"))])


# ---------------------------------------------------------------- категории

def categories_list(cats: list[dict]) -> InlineKeyboardMarkup:
    rows = pairs([btn(T.admin_category_button(c), AdmCat(a="open", id=c["id"])) for c in cats])
    rows.append([btn(T.ADM_BTN_ADD_CATEGORY, AdmCat(a="add"), icon="add")])
    rows.append([back_btn(Adm(s="panel"))])
    return markup(*rows)


def category_card(cat: dict) -> InlineKeyboardMarkup:
    cid = cat["id"]
    return markup(
        [btn(T.ADM_BTN_RENAME, AdmCat(a="rename", id=cid))],
        [btn(T.ADM_BTN_UP, AdmCat(a="up", id=cid)), btn(T.ADM_BTN_DOWN, AdmCat(a="down", id=cid))],
        [btn(T.visibility_button(cat["is_active"]), AdmCat(a="toggle", id=cid))],
        [back_btn(Adm(s="cats"))],
    )


# ---------------------------------------------------------------- статистика, рассылка, настройки

def stats() -> InlineKeyboardMarkup:
    return markup(
        [btn(T.STATS_PERIODS[d], AdmStats(days=d), icon="stats") for d in (1, 7, 30)],
        [back_btn(Adm(s="panel"))],
    )


def mail_confirm(recipients: int) -> InlineKeyboardMarkup:
    return markup(
        [btn(T.mail_send_button(recipients), AdmMail(a="send"), icon="confirm", style=SUCCESS)],
        [btn(T.BTN_EDIT, AdmMail(a="edit"))],
        [cancel_btn(Adm(s="panel"))],
    )


def settings(accepting: bool) -> InlineKeyboardMarkup:
    rows = [[btn(T.accepting_button(accepting), AdmSet(key="accepting_orders"),
                 icon="confirm" if accepting else "cancel")]]
    rows += pairs([btn(title, AdmSet(key=key)) for key, title in T.SETTINGS_BUTTONS.items()])
    rows.append([back_btn(Adm(s="panel"))])
    return markup(*rows)
