"""Администрирование заказов, меню, настроек и рассылки."""

from aiohttp import web

import config
import texts as T
from db import database, repo
from mini_api.auth import DEMO, identity
from mini_api.common import APIError, json_body, number_field, path_id, request_id, response, text_field
from mini_api.customer import order_details, order_summary, product_info, shop_info
from mini_api.media import store_photo, sync_products, uploaded_photo
from mini_api.notifications import MESSAGES
from utils.format import parse_int, since_iso
from utils.order_status import allowed_targets
from utils.pricing import load_shop, parse_hhmm

routes = web.RouteTableDef()


@web.middleware
async def require_admin(request: web.Request, handler):
    if request.path.startswith("/api/admin/"):
        await identity(request, admin=True)
    return await handler(request)


@routes.get("/api/admin/orders")
async def orders(request: web.Request) -> web.Response:
    kind = request.query.get("kind", "active")
    if kind not in ("active", "new", "today"):
        raise APIError(400, "Выберите список заказов.")
    today = since_iso(1)
    found = await repo.list_orders(kind, since_iso=today)
    counts = {key: await repo.count_orders(key, since_iso=today) for key in ("active", "new", "today")}
    return response({"orders": [{**order_summary(o), "name": o["name"]} for o in found], "counts": counts})


async def load_order(order_id: int) -> dict:
    order = await repo.get_order(order_id)
    if not order:
        raise APIError(404, "Заказ не найден.")
    return order


async def admin_order(order: dict) -> dict:
    return {
        **await order_details(order), "email": await repo.account_email(order["user_id"]),
        "targets": allowed_targets(order), "reasons": T.REASONS,
    }


@routes.get(r"/api/admin/orders/{id:[0-9]{1,16}}")
async def get_order(request: web.Request) -> web.Response:
    return response(await admin_order(await load_order(path_id(request))))


@routes.patch(r"/api/admin/orders/{id:[0-9]{1,16}}")
async def change_status(request: web.Request) -> web.Response:
    data = await json_body(request)
    order_id = path_id(request)
    async with database.transaction():
        order = await load_order(order_id)
        if order["status"] != data.get("expected"):
            raise APIError(409, T.STATUS_ALREADY_CHANGED)
        target = data.get("status")
        if target not in allowed_targets(order):
            raise APIError(400, "Этот переход статуса недоступен.")
        reason = None
        if target in ("rejected", "cancelled"):
            reason = text_field(data.get("reason"), 1, 200, "Укажите причину длиной до 200 символов.")
        if not await repo.update_order_status(order_id, target, order["status"], reason):
            raise APIError(409, T.STATUS_ALREADY_CHANGED)
        updated = await load_order(order_id)
    messages = request.app[MESSAGES]
    messages.start(messages.status(updated))
    return response(await admin_order(updated))


async def menu_info() -> dict:
    categories = await repo.list_categories(include_hidden=True)
    products = await repo.list_all_products()
    return {
        "categories": categories,
        "products": [{
            **product_info(product), "is_active": bool(product["is_active"]),
            "in_stop_list": bool(product["in_stop_list"]), "sort_order": product["sort_order"],
        } for product in products if not product["is_deleted"]],
    }


@routes.get("/api/admin/menu")
async def menu(request: web.Request) -> web.Response:
    return response(await menu_info())


def product_number(form, key: str, maximum: int, message: str, *, optional: bool = False) -> int | None:
    raw = form.get(key)
    if optional and raw in (None, ""):
        return None
    value = parse_int(raw, 1, maximum) if isinstance(raw, str) and len(raw) <= 24 else None
    if value is None:
        raise APIError(400, message)
    return value


def form_flag(form, key: str) -> bool:
    return form.get(key) == "1"


@routes.post("/api/admin/products")
@routes.put(r"/api/admin/products/{id:[0-9]{1,16}}")
async def save_product(request: web.Request) -> web.Response:
    product_id = path_id(request) if "id" in request.match_info else None
    form = await request.post()
    title = text_field(form.get("title"), 1, 60, T.ADM_TITLE_INVALID)
    description = text_field(form.get("description"), 0, 500, T.ADM_DESCRIPTION_INVALID)
    category_id = product_number(form, "category_id", 2**53 - 1, "Выберите категорию.")
    price = product_number(form, "price", 1_000_000, T.ADM_PRICE_INVALID)
    weight_g = product_number(form, "weight_g", 100_000, T.ADM_NUMBER_INVALID, optional=True)
    pieces = product_number(form, "pieces", 100_000, T.ADM_NUMBER_INVALID, optional=True)
    image = uploaded_photo(form.get("photo"))
    photo_path = None
    if image:
        photo_path = await store_photo(*image, demo=request.app[DEMO])
    try:
        async with database.transaction():
            if not await repo.get_category(category_id):
                raise APIError(404, "Категория не найдена.")
            if product_id is not None:
                product = await repo.get_product(product_id)
                if not product or product["is_deleted"]:
                    raise APIError(404, "Блюдо не найдено.")
                await repo.update_product(
                    product_id, category_id=category_id, title=title, description=description,
                    price=price, weight_g=weight_g, pieces=pieces,
                )
            else:
                product_id = await repo.add_product(category_id, title, description, price, weight_g, pieces)
            await repo.update_product(
                product_id, is_active=form_flag(form, "is_active"), in_stop_list=form_flag(form, "in_stop_list"),
            )
            if photo_path:
                await repo.update_product(
                    product_id, photo_path=photo_path.relative_to(config.BASE_DIR).as_posix(),
                    photo_file_id=None,
                )
    except APIError:
        if photo_path is not None:
            photo_path.unlink(missing_ok=True)
        raise
    return response({"id": product_id})


@routes.delete(r"/api/admin/products/{id:[0-9]{1,16}}")
async def delete_product(request: web.Request) -> web.Response:
    product_id = path_id(request)
    if not await repo.get_product(product_id):
        raise APIError(404, "Блюдо не найдено.")
    await repo.delete_product(product_id)
    return response({})


def category_title(value: object) -> str:
    return " ".join(text_field(value, 1, 40, "Введите название категории до 40 символов.").split())


@routes.post("/api/admin/categories")
async def add_category(request: web.Request) -> web.Response:
    data = await json_body(request)
    await repo.add_category(category_title(data.get("title")))
    return response(await menu_info(), status=201)


@routes.patch(r"/api/admin/categories/{id:[0-9]{1,16}}")
async def update_category(request: web.Request) -> web.Response:
    data = await json_body(request)
    cid = path_id(request)
    async with database.transaction():
        category = await repo.get_category(cid)
        if not category:
            raise APIError(404, "Категория не найдена.")
        if "title" in data:
            await repo.rename_category(cid, category_title(data["title"]))
        if type(data.get("is_active")) is bool and data["is_active"] != bool(category["is_active"]):
            await repo.toggle_category(cid)
        if data.get("direction") in (-1, 1):
            await repo.move_category(cid, int(data["direction"]))
    return response(await menu_info())


@routes.post("/api/admin/photos/sync")
async def photos(request: web.Request) -> web.Response:
    return response(await sync_products())


@routes.get("/api/admin/stats")
async def stats(request: web.Request) -> web.Response:
    days = request.query.get("days", "1")
    if days not in ("1", "7", "30"):
        raise APIError(400, "Выберите период статистики.")
    return response(await repo.order_stats(since_iso(int(days))))


@routes.get("/api/admin/settings")
async def settings(request: web.Request) -> web.Response:
    return response(shop_info(await load_shop()))


@routes.put("/api/admin/settings")
async def save_settings(request: web.Request) -> web.Response:
    data = await json_body(request)
    if type(data.get("accepting")) is not bool:
        raise APIError(400, "Укажите, открыт ли приём заказов.")
    values = {"accepting_orders": "1" if data["accepting"] else "0"}
    for key in ("work_from", "work_to"):
        value = parse_hhmm(text_field(data.get(key), 1, 12, T.ADM_HOURS_INVALID))
        if not value:
            raise APIError(400, T.ADM_HOURS_INVALID)
        values[key] = value.strftime("%H:%M")
    for key in ("min_order", "delivery_price", "free_delivery_from"):
        values[key] = str(number_field(data.get(key), 0, 1_000_000, T.ADM_NUMBER_INVALID))
    values["pickup_discount"] = str(number_field(data.get("pickup_discount"), 0, 90, T.ADM_DISCOUNT_INVALID))
    for key, source in (("cafe_address", "address"), ("cafe_phone", "phone"), ("delivery_zone", "zone")):
        values[key] = text_field(data.get(source), 1, 300, T.ADM_TEXT_INVALID)
    async with database.transaction():
        for key, value in values.items():
            await repo.set_setting(key, value)
    return response(shop_info(await load_shop()))


@routes.get("/api/admin/mailing")
async def mailing(request: web.Request) -> web.Response:
    return response({
        "recipients": len(await repo.mailing_emails()),
        "report": request.app[MESSAGES].mailing,
    })


@routes.post("/api/admin/mailing")
async def send_mailing(request: web.Request) -> web.Response:
    form = await request.post()
    key = request_id(form.get("request_id"))
    image = uploaded_photo(form.get("photo"), mailing=True)
    limit = 1024 if image else 4096
    text = text_field(form.get("text"), 0, limit, f"Текст рассылки должен быть до {limit} символов.")
    if not text and image is None:
        raise APIError(400, "Добавьте текст или фотографию.")
    photo = (image[0], f"mailing{image[1]}") if image else None
    recipients = await repo.mailing_emails()
    report = request.app[MESSAGES].start_mailing(key, text, photo, recipients)
    return response({"recipients": len(recipients), "report": report}, status=202)
