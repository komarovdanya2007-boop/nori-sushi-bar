"""Каталог, корзина, оформление и история клиента."""

import hashlib
import json
from dataclasses import asdict

from aiohttp import web

import config
import texts as T
from db import database, repo
from mini_api.auth import DEMO, identity
from mini_api.common import APIError, json_body, number_field, path_id, request_id, response, text_field
from mini_api.media import product_image
from mini_api.notifications import MESSAGES
from utils.pricing import Shop, calc_totals, check_slot, closed_reason, load_shop
from utils.format import normalize_phone

routes = web.RouteTableDef()


def shop_info(shop: Shop) -> dict:
    return {
        "accepting": shop.accepting, "closed_reason": closed_reason(shop),
        "hours": shop.hours, "work_from": shop.work_from.strftime("%H:%M"),
        "work_to": shop.work_to.strftime("%H:%M"), "timezone": config.TZ.key,
        "min_order": shop.min_order, "delivery_price": shop.delivery_price, "free_from": shop.free_from,
        "pickup_discount": shop.pickup_discount, "address": shop.address, "phone": shop.phone, "zone": shop.zone,
    }


def product_info(item: dict) -> dict:
    fields = ("id", "category_id", "title", "description", "price", "weight_g", "pieces")
    return {**{field: item[field] for field in fields}, "image": product_image(item)}


@routes.get("/api/catalog")
async def catalog(request: web.Request) -> web.Response:
    categories = await repo.list_categories()
    products = [product_info(item) for item in await repo.list_catalog_products()]
    return response({
        "categories": [{"id": c["id"], "title": c["title"]} for c in categories],
        "products": products, "shop": shop_info(await load_shop()),
    })


def cart_data(items: list[dict], shop: Shop) -> dict:
    total = sum(item["price"] * item["qty"] for item in items if item["is_available"])
    return {
        "items": [{
            "product_id": i["product_id"], "title": i["title"], "price": i["price"], "qty": i["qty"],
            "available": bool(i["is_available"]), "image": product_image(i),
        } for i in items],
        "totals": {method: asdict(calc_totals(total, method, shop)) for method in ("delivery", "pickup")},
    }


async def user_cart(uid: int) -> dict:
    return cart_data(await repo.get_cart(uid), await load_shop())


@routes.get("/api/session")
async def session(request: web.Request) -> web.Response:
    user = await identity(request)
    return response({
        "profile": {
            "name": user["name"] or user["first_name"] or "", "phone": user["phone"] or "",
            "last_address": user["last_address"] or "", "is_admin": user["is_admin"],
            "email": user["email"], "mailing_opt_in": bool(user["mailing_opt_in"]),
            "demo": request.app[DEMO],
        },
        "cart": await user_cart(user["id"]),
    })


@routes.get("/api/cart")
async def get_cart(request: web.Request) -> web.Response:
    user = await identity(request)
    return response(await user_cart(user["id"]))


@routes.post("/api/cart")
async def change_cart(request: web.Request) -> web.Response:
    uid = (await identity(request))["id"]
    data = await json_body(request)
    action = data.get("action")
    async with database.transaction():
        if action == "clear":
            await repo.clear_cart(uid)
        else:
            pid = number_field(data.get("product_id"), 1, 2**53 - 1, "Не удалось определить блюдо.")
            if action == "remove":
                await repo.remove_from_cart(uid, [pid])
            elif action == "add":
                qty = number_field(data.get("qty"), 1, 20, "Выберите от 1 до 20 порций.")
                product = await repo.get_product(pid)
                if not product or not product["is_available"]:
                    raise APIError(409, T.PRODUCT_UNAVAILABLE)
                await repo.add_to_cart(uid, pid, qty)
            elif action == "decrease":
                await repo.change_cart_qty(uid, pid, -1)
            else:
                raise APIError(400, "Неизвестное действие с корзиной.")
        return response(await user_cart(uid))


def checkout_details(data: dict, shop: Shop) -> dict:
    method = data.get("delivery_type")
    if method not in ("delivery", "pickup"):
        raise APIError(400, "Выберите способ получения.")
    name = text_field(data.get("name"), 1, 50, T.NAME_INVALID)
    phone = normalize_phone(text_field(data.get("phone"), 1, 50, T.PHONE_INVALID))
    if not phone:
        raise APIError(400, T.PHONE_INVALID)
    address = text_field(data.get("address"), 5, 200, T.ADDRESS_INVALID) if method == "delivery" else None

    mode = data.get("time_mode")
    if mode == "asap":
        time_label = T.ASAP_LABEL
    elif mode == "scheduled":
        slot = text_field(data.get("time"), 1, 12, T.TIME_FORMAT_ERROR)
        time_label, problem = check_slot(slot, shop)
        if problem:
            raise APIError(400, problem)
    else:
        raise APIError(400, "Выберите время получения.")

    payment = data.get("payment")
    if payment not in ("cash", "card", "transfer"):
        raise APIError(400, "Выберите способ оплаты.")
    change = data.get("change_from") if payment == "cash" else None
    if change is not None:
        change = number_field(change, 1, 1_000_000, T.CHANGE_INVALID)
    comment = text_field(data.get("comment"), 0, 500, T.COMMENT_TOO_LONG)
    return {
        "delivery_type": method, "name": name, "phone": phone, "address": address, "delivery_time": time_label,
        "payment": payment, "change_from": change, "comment": comment or None,
    }


async def make_quote(uid: int, data: dict) -> tuple[dict, list[dict], str]:
    shop = await load_shop()
    reason = closed_reason(shop)
    if reason:
        raise APIError(409, reason)
    items = await repo.get_cart(uid)
    if not items:
        raise APIError(409, "Корзина пуста. Добавьте блюда из каталога.")
    unavailable = [i["title"] for i in items if not i["is_available"]]
    if unavailable:
        names = ", ".join(unavailable)
        raise APIError(409, f"Уберите недоступные блюда из корзины: {names}.")

    order = checkout_details(data, shop)
    items_total = sum(i["price"] * i["qty"] for i in items)
    totals = calc_totals(items_total, order["delivery_type"], shop)
    if totals.shortfall:
        raise APIError(400, T.min_order_alert(shop.min_order, totals.shortfall))
    if order["change_from"] is not None and order["change_from"] < totals.total:
        raise APIError(400, T.change_too_small(totals.total))
    order.update(asdict(totals))
    snapshot = [(i["product_id"], i["title"], i["price"], i["qty"]) for i in items]
    pickup_address = shop.address if order["delivery_type"] == "pickup" else None
    fingerprint = json.dumps([order, snapshot, pickup_address], ensure_ascii=False, sort_keys=True)
    revision = hashlib.sha256(fingerprint.encode()).hexdigest()
    return order, items, revision


@routes.post("/api/checkout/quote")
async def quote(request: web.Request) -> web.Response:
    uid = (await identity(request))["id"]
    data = await json_body(request)
    order, items, revision = await make_quote(uid, data)
    return response({
        "order": order, "revision": revision,
        "items": [{key: i[key] for key in ("product_id", "title", "price", "qty")} for i in items],
    })


@routes.post("/api/checkout")
async def checkout(request: web.Request) -> web.Response:
    uid = (await identity(request))["id"]
    data = await json_body(request)
    key = request_id(data.get("request_id"))
    async with database.transaction():
        existing = await repo.get_checkout_order(uid, key)
        if existing:
            return response({"order_id": existing})
        order, items, revision = await make_quote(uid, data)
        if revision != data.get("revision"):
            raise APIError(409, "Состав, цены или время заказа изменились. Проверьте заказ ещё раз.")
        order_id = await repo.create_order(uid, order, items)
        await repo.save_checkout_request(uid, key, order_id)

    messages = request.app[MESSAGES]
    messages.start(messages.new_order(order_id, uid, order["total"], order["delivery_type"]))
    return response({"order_id": order_id}, status=201)


def order_summary(order: dict) -> dict:
    fields = ("id", "status", "delivery_type", "total", "created_at", "updated_at")
    return {**{field: order[field] for field in fields}, "status_title": T.status_title(order)}


async def order_details(order: dict) -> dict:
    fields = (
        "name", "phone", "address", "delivery_time", "payment", "change_from", "comment",
        "items_total", "delivery_price", "discount", "cancel_reason",
    )
    return {
        **order_summary(order), **{field: order[field] for field in fields},
        "items": [{
            "product_id": item["product_id"], "title": item["title"], "price": item["price"],
            "qty": item["qty"], "image": product_image(item),
        } for item in await repo.get_order_items(order["id"])],
    }


async def own_order(uid: int, order_id: int) -> dict:
    order = await repo.get_order(order_id)
    if not order or order["user_id"] != uid:
        raise APIError(404, "Заказ не найден.")
    return order


@routes.get("/api/orders")
async def orders(request: web.Request) -> web.Response:
    uid = (await identity(request))["id"]
    return response({"orders": [order_summary(order) for order in await repo.list_user_orders(uid)]})


@routes.get(r"/api/orders/{id:[0-9]{1,16}}")
async def order(request: web.Request) -> web.Response:
    uid = (await identity(request))["id"]
    return response(await order_details(await own_order(uid, path_id(request))))


@routes.post(r"/api/orders/{id:[0-9]{1,16}}/cancel")
async def cancel_order(request: web.Request) -> web.Response:
    uid = (await identity(request))["id"]
    order_id = path_id(request)
    await own_order(uid, order_id)
    if not await repo.update_order_status(order_id, "cancelled", "new", T.CLIENT_CANCEL_REASON):
        raise APIError(409, T.CANCEL_TOO_LATE)
    messages = request.app[MESSAGES]
    messages.start(messages.cancelled(order_id))
    return response(await order_details(await repo.get_order(order_id)))


@routes.post(r"/api/orders/{id:[0-9]{1,16}}/repeat")
async def repeat_order(request: web.Request) -> web.Response:
    uid = (await identity(request))["id"]
    order_id = path_id(request)
    skipped = []
    added = 0
    async with database.transaction():
        await own_order(uid, order_id)
        for item in await repo.get_order_items(order_id):
            product = await repo.get_product(item["product_id"]) if item["product_id"] else None
            if product and product["is_available"]:
                await repo.add_to_cart(uid, product["id"], item["qty"])
                added += 1
            else:
                skipped.append(item["title"])
        if not added:
            raise APIError(409, T.REPEAT_NOTHING)
        return response({"cart": await user_cart(uid), "added": added, "skipped": skipped})
