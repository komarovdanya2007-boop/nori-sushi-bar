"""Все тексты бота. Разметка — HTML. Ввод клиента и админа экранируется через esc().

E.header("ключ", "<b>Заголовок</b>") ставит перед заголовком премиум-эмодзи
(если TEXT_EMOJI_ENABLED=true). Ключи и ID — в emoji.HEADER_EMOJI.
"""
import emoji as E
from utils.format import esc, fit_caption, fmt_dt, number, pretty_phone, price, short

BAR_NAME = "Суши-бар"

# ================================================================ кнопки клиента

BTN_MENU = "Меню"
BTN_ORDERS = "Мои заказы"
BTN_ABOUT = "О нас"
BTN_BACK = "Назад"
BTN_HOME = "Главное меню"
BTN_TO_MENU = "В меню"
BTN_TO_CATEGORY = "К категории"
BTN_PREV = "‹"
BTN_NEXT = "›"
BTN_MINUS = "−"
BTN_PLUS = "+"
BTN_CLEAR = "Очистить"
BTN_CHECKOUT = "Оформить заказ"
BTN_CONTINUE = "Продолжить покупки"
BTN_CANCEL = "Отмена"
BTN_DELIVERY = "Доставка"
BTN_PICKUP = "Самовывоз"
BTN_SEND_PHONE = "Отправить номер"
BTN_ASAP = "Как можно скорее"
BTN_AT_TIME = "Ко времени"
BTN_NO_CHANGE = "Без сдачи"
BTN_SKIP = "Пропустить"
BTN_CONFIRM = "Подтвердить"
BTN_EDIT = "Изменить"
BTN_SHOW_PHOTOS = "Показать фото заказа"
BTN_REPEAT = "Повторить заказ"
BTN_CANCEL_ORDER = "Отменить заказ"
BTN_YES_CANCEL = "Да, отменить"
BTN_NO = "Нет"
BTN_ORDERS_LIST = "К списку заказов"
BTN_OPEN_ORDER = "Открыть заказ"

PAYMENT_BUTTONS = {"cash": "Наличные", "card": "Картой при получении", "transfer": "Переводом"}
PAYMENT_NAMES = {"cash": "наличные", "card": "картой при получении", "transfer": "переводом"}


def btn_cart(count: int) -> str:
    return f"Корзина ({count})" if count else "Корзина"


def btn_keep(value: str) -> str:
    return f"Оставить: {short(value, 30)}"


def btn_add_to_cart(total: int) -> str:
    return f"В корзину · {price(total)}"


def product_button(p: dict) -> str:
    return f"{p['title']} — {price(p['price'])}"


def qty_button(qty: int) -> str:
    return f"{qty} шт"


def cart_item_button(item: dict) -> str:
    return short(f"{item['title']} × {item['qty']}", 28)


def cart_remove_button(item: dict) -> str:
    return f"Убрать: {short(item['title'], 22)} — нет в наличии"


# ================================================================ статусы

STATUS_NAMES = {
    "new": "Новый",
    "accepted": "Принят",
    "cooking": "Готовится",
    "delivering": "В пути",
    "ready": "Готов к выдаче",
    "done": "Выполнен",
    "rejected": "Отклонён",
    "cancelled": "Отменён",
}
CLIENT_CANCEL_REASON = "Отменён клиентом"


def status_title(order: dict) -> str:
    if order["status"] == "cancelled" and order.get("cancel_reason") == CLIENT_CANCEL_REASON:
        return CLIENT_CANCEL_REASON
    return STATUS_NAMES.get(order["status"], order["status"])


def _reason_line(order: dict) -> list[str]:
    reason = order.get("cancel_reason")
    if order["status"] in ("rejected", "cancelled") and reason and reason != CLIENT_CANCEL_REASON:
        return [f"Причина: {esc(reason)}"]
    return []


# ================================================================ главное меню, «О нас»

WELCOME = (
    E.header("home", f"<b>{BAR_NAME}</b>") + "\n\n"
    "Роллы, суши, сеты и горячее — с доставкой или самовывозом.\n"
    "Выберите блюда в меню, соберите корзину и оформите заказ. Оплата — при получении."
)
USE_BUTTONS = "Пользуйтесь кнопками под сообщением."
STALE_BUTTON = "Эта кнопка устарела. Откройте меню заново: /start"
ERROR_GENERIC = "Что-то пошло не так. Попробуйте ещё раз или нажмите /start"


def about(shop) -> str:
    return (
        E.header("about", "<b>О нас</b>") + "\n\n"
        f"Адрес: {esc(shop.address)}\n"
        f"Телефон: {esc(shop.phone)}\n"
        f"Часы работы: {shop.hours}\n"
        f"Зона доставки: {esc(shop.zone)}\n\n"
        f"Доставка — {price(shop.delivery_price)}, бесплатно от {price(shop.free_from)}. "
        f"Минимальный заказ на доставку — {price(shop.min_order)}.\n"
        f"Самовывоз — скидка {shop.pickup_discount}%.\n"
        "Оплата при получении: наличными, картой или переводом."
    )


# ================================================================ меню и карточка блюда

MENU_CAPTION = E.header("menu", "<b>Меню</b>") + "\n\nВыберите категорию:"
CATEGORY_UNAVAILABLE = "Категория сейчас недоступна"
PRODUCT_UNAVAILABLE = "Это блюдо сейчас недоступно"


def category_caption(title: str, has_products: bool) -> str:
    body = "Выберите блюдо:" if has_products else "Здесь пока пусто — загляните в другие категории."
    return E.header("menu", f"<b>{esc(title)}</b>") + f"\n\n{body}"


def weight_text(p: dict) -> str:
    parts = []
    if p.get("weight_g"):
        parts.append(f"{number(p['weight_g'])} г")
    if p.get("pieces"):
        parts.append(f"{p['pieces']} шт")
    return " · ".join(parts)


def product_caption(p: dict) -> str:
    lines = [f"<b>{esc(p['title'])}</b>"]
    if p.get("description"):
        lines += ["", esc(p["description"])]
    lines.append("")
    if p.get("weight_g"):
        lines.append(f"Вес: {number(p['weight_g'])} г")
    if p.get("pieces"):
        lines.append(f"Количество: {p['pieces']} шт")
    lines.append(f"Цена: <b>{price(p['price'])}</b>")
    return "\n".join(lines)


def qty_limit(min_qty: int, max_qty: int) -> str:
    return f"Количество — от {min_qty} до {max_qty}"


def qty_hint(qty: int) -> str:
    return f"Количество: {qty} шт"


def added(title: str, qty: int) -> str:
    return f"Добавлено: {title} × {qty}"


# ================================================================ корзина

CART_EMPTY = E.header("cart", "<b>Корзина пуста</b>") + "\n\nДобавьте блюда из меню — и возвращайтесь сюда."
CART_EMPTY_ALERT = "Корзина пуста"
CART_CLEARED = "Корзина очищена"
CART_MAX_QTY = "Больше добавить нельзя"
ITEM_REMOVED = "Позиция удалена"


def cart_item_hint(item: dict) -> str:
    return f"{item['title']}: {item['qty']} × {price(item['price'])} = {price(item['qty'] * item['price'])}"


def cart_caption(items: list[dict], delivery, pickup, shop) -> str:
    lines = []
    for n, item in enumerate(items, start=1):
        if item["is_available"]:
            lines.append(f"{n}. {esc(item['title'])} × {item['qty']} — {price(item['price'] * item['qty'])}")
        else:
            lines.append(f"{n}. <s>{esc(item['title'])}</s> — нет в наличии")

    tail = [
        "",
        f"Товары: {price(delivery.items_total)}",
        f"Доставка: {price(delivery.delivery_price) if delivery.delivery_price else 'бесплатно'}",
        f"<b>Итого: {price(delivery.total)}</b>",
        "",
    ]
    if delivery.shortfall:
        tail.append(f"До минимального заказа на доставку ({price(shop.min_order)}) "
                    f"не хватает {price(delivery.shortfall)}.")
    elif delivery.delivery_price:
        tail.append(f"Бесплатная доставка от {price(shop.free_from)} — "
                    f"добавьте ещё на {price(shop.free_from - delivery.items_total)}.")
    if pickup.discount:
        tail.append(f"Самовывоз — скидка {shop.pickup_discount}%, итого {price(pickup.total)}.")
    return fit_caption([E.header("cart", "<b>Корзина</b>"), ""], lines, tail)


def removed_unavailable(titles: list[str]) -> str:
    return short("Сейчас недоступны и убраны из корзины: " + ", ".join(titles), 190)


# ================================================================ оформление заказа

CHECKOUT_CANCELLED = "Оформление отменено, корзина сохранена"
CHECKOUT_RESTART = "Давайте проверим данные ещё раз"
ORDER_IN_PROGRESS = "Заказ уже оформляется…"
ORDER_CREATED_TOAST = "Заказ оформлен!"
SEND_TEXT = "Пришлите ответ текстом"
USE_STEP_BUTTONS = "Выберите вариант кнопкой ниже"
NAME_INVALID = "Имя — от 1 до 50 символов"
PHONE_INVALID = "Не похоже на номер: нужно 10–15 цифр, можно с «+», например +7 900 123-45-67"
ADDRESS_INVALID = "Адрес — от 5 до 200 символов: улица, дом, квартира"
CHANGE_INVALID = "Введите сумму числом, например 2000"
COMMENT_TOO_LONG = "Комментарий — до 500 символов"
PHONE_KB_MESSAGE = "Нажмите кнопку «Отправить номер» ниже или напишите номер сообщением."
PHONE_PLACEHOLDER = "+7 900 123-45-67"
KEYBOARD_HIDDEN = "…"

ASAP_LABEL = "как можно скорее"
TIME_FORMAT_ERROR = "Не получилось разобрать время. Введите в формате ЧЧ:ММ, например 19:30"
TODAY = "сегодня"
TOMORROW = "завтра"
ORDERS_PAUSED = "Приём заказов временно приостановлен. Меню можно посмотреть, а заказ — оформить чуть позже."


def closed_until(day: str, hhmm: str) -> str:
    return f"Сейчас мы закрыты. Приём заказов откроется {day} в {hhmm}."


def time_too_early(hhmm: str) -> str:
    return f"Слишком рано: заказ ко времени — не раньше {hhmm}"


def time_out_of_hours(hours: str) -> str:
    return f"Это время вне часов работы ({hours})"


def time_label(hhmm: str, date: str | None = None) -> str:
    return f"к {hhmm}, {date}" if date else f"к {hhmm}"


def min_order_alert(min_order: int, shortfall: int) -> str:
    return (f"Минимальный заказ на доставку — {price(min_order)}. Не хватает {price(shortfall)}. "
            "Добавьте блюда или выберите самовывоз.")


def change_too_small(total: int) -> str:
    return f"Сумма должна быть не меньше суммы заказа — {price(total)}"


def co_header(step: int, total: int | None) -> str:
    counter = f"шаг {step} из {total}" if total else f"шаг {step}"
    return E.header("checkout", "<b>Оформление заказа</b>") + f" · {counter}"


def _step(header: str, body: str, error: str | None) -> str:
    parts = [header]
    if error:
        parts.append(f"<b>{esc(error)}</b>")
    parts.append(body)
    return "\n\n".join(parts)


def co_delivery(header: str, items_total: int, shop, error: str | None = None) -> str:
    body = (
        f"Как получить заказ? Сумма товаров: <b>{price(items_total)}</b>\n\n"
        f"<b>Доставка</b> — {price(shop.delivery_price)}, бесплатно от {price(shop.free_from)}, "
        f"минимальный заказ {price(shop.min_order)}.\n"
        f"<b>Самовывоз</b> — скидка {shop.pickup_discount}%, без минимальной суммы. "
        f"Адрес: {esc(shop.address)}"
    )
    if items_total < shop.min_order:
        body += f"\n\nДля доставки не хватает {price(shop.min_order - items_total)}."
    return _step(header, body, error)


def co_name(header: str, error: str | None = None) -> str:
    return _step(header, "Как к вам обращаться? Напишите имя.", error)


def co_phone(header: str, error: str | None = None) -> str:
    return _step(header, "Телефон для связи: нажмите «Отправить номер» внизу экрана "
                         "или напишите номер, например +7 900 123-45-67.", error)


def co_address(header: str, error: str | None = None) -> str:
    return _step(header, "Адрес доставки одной строкой: улица, дом, квартира, подъезд, этаж.\n"
                         "Например: ул. Ленина 5, кв 12, под. 2, эт. 4", error)


def co_time(header: str, shop, error: str | None = None) -> str:
    return _step(header, f"Когда привезти или приготовить заказ?\nМы работаем {shop.hours}.", error)


def co_time_input(header: str, shop, error: str | None = None) -> str:
    return _step(header, "Напишите время в формате ЧЧ:ММ, например 19:30.\n"
                         f"Не раньше чем через 60 минут и в часы работы ({shop.hours}).", error)


def co_payment(header: str, total: int, error: str | None = None) -> str:
    return _step(header, f"Как будете оплачивать? К оплате: <b>{price(total)}</b>\n"
                         "Оплата при получении.", error)


def co_change(header: str, total: int, error: str | None = None) -> str:
    return _step(header, f"С какой суммы подготовить сдачу? Заказ на {price(total)}.\n"
                         "Напишите сумму или нажмите «Без сдачи».", error)


def co_comment(header: str, error: str | None = None) -> str:
    return _step(header, "Комментарий к заказу — например, «без васаби» или «позвоните за 10 минут».\n"
                         "Напишите его или нажмите «Пропустить».", error)


def payment_text(payment: str | None, change_from: int | None) -> str:
    text = PAYMENT_NAMES.get(payment or "", payment or "—")
    if payment == "cash":
        text += f", сдача с {price(change_from)}" if change_from else ", без сдачи"
    return text


def receive_text(delivery_type: str, address: str | None, shop_address: str) -> str:
    if delivery_type == "pickup":
        return f"Самовывоз — {esc(shop_address)}"
    return f"Доставка — {esc(address)}"


def _items_lines(items: list[dict]) -> list[str]:
    return [f"{esc(i['title'])} × {i['qty']} — {price(i['price'] * i['qty'])}" for i in items]


def _totals_lines(items_total: int, delivery_price: int, discount: int, total: int, delivery_type: str) -> list[str]:
    lines = [f"Товары: {price(items_total)}"]
    if delivery_type == "delivery":
        lines.append(f"Доставка: {price(delivery_price) if delivery_price else 'бесплатно'}")
    elif discount:
        lines.append(f"Скидка за самовывоз: −{price(discount)}")
    lines.append(f"<b>Итого: {price(total)}</b>")
    return lines


def co_summary(data: dict, items: list[dict], totals, shop, error: str | None = None) -> str:
    title = E.header("check", "<b>Проверьте заказ</b>")
    head = [title, ""]
    if error:
        head = [title, "", f"<b>{esc(error)}</b>", ""]
    tail = [""] + _totals_lines(totals.items_total, totals.delivery_price, totals.discount, totals.total,
                                data["delivery_type"])
    tail += [
        "",
        f"Получение: {receive_text(data['delivery_type'], data.get('address'), shop.address)}",
        f"Имя: {esc(data.get('name'))}",
        f"Телефон: {pretty_phone(data.get('phone'))}",
        f"Время: {esc(data.get('time_label'))}",
        f"Оплата: {payment_text(data.get('payment'), data.get('change_from'))}",
    ]
    if data.get("comment"):
        tail.append(f"Комментарий: {esc(short(data['comment'], 200))}")
    return fit_caption(head, _items_lines(items), tail)


def order_accepted(order_id: int, total: int) -> str:
    return (E.header("done", f"<b>Заказ №{order_id} принят в обработку</b>") + "\n\n"
            f"К оплате при получении: {price(total)}.\n"
            "Мы пришлём сообщение, когда статус заказа изменится.")


def album_caption(order_id: int, items: list[dict]) -> str:
    lines = [f"{esc(i['title'])} × {i['qty']}" for i in items]
    return fit_caption([E.header("orders", f"<b>Заказ №{order_id}</b>")], lines, [])


# ================================================================ мои заказы

MY_ORDERS = E.header("orders", "<b>Мои заказы</b>") + "\n\nПоследние 10 заказов — нажмите, чтобы открыть:"
MY_ORDERS_EMPTY = E.header("orders", "<b>Мои заказы</b>") + "\n\nВы ещё ничего не заказывали."
ORDER_NOT_FOUND = "Заказ не найден"
ORDER_CANCELLED_BY_YOU = "Заказ отменён"
CANCEL_TOO_LATE = "Заказ уже в работе, отменить его через бота нельзя. Позвоните нам — телефон в разделе «О нас»."
REPEAT_NOTHING = "Ни одно блюдо из этого заказа сейчас недоступно"


def order_button(order: dict) -> str:
    return (f"№{order['id']} · {fmt_dt(order['created_at'], '%d.%m')} · "
            f"{price(order['total'])} · {status_title(order)}")


def order_card_client(order: dict, items: list[dict], shop) -> str:
    head = [
        E.header("orders", f"<b>Заказ №{order['id']}</b>") + f" от {fmt_dt(order['created_at'])}",
        f"Статус: <b>{status_title(order)}</b>",
        *_reason_line(order),
        "",
    ]
    tail = [""] + _totals_lines(order["items_total"], order["delivery_price"], order["discount"],
                                order["total"], order["delivery_type"])
    tail += [
        "",
        f"Получение: {receive_text(order['delivery_type'], order['address'], shop.address)}",
        f"Время: {esc(order['delivery_time'])}",
        f"Оплата: {payment_text(order['payment'], order['change_from'])}",
    ]
    if order.get("comment"):
        tail.append(f"Комментарий: {esc(short(order['comment'], 200))}")
    return fit_caption(head, _items_lines(items), tail)


def cancel_question(order_id: int) -> str:
    return f"Отменить заказ №{order_id}? Подтвердите кнопкой"


def repeat_result(added_count: int, skipped: list[str]) -> str:
    text = f"В корзину добавлено позиций: {added_count}."
    if skipped:
        text += " Недоступны: " + ", ".join(skipped)
    return short(text, 190)


def status_notification(order: dict) -> str:
    lines = [E.header("notify", f"<b>Заказ №{order['id']}: {status_title(order).lower()}</b>"),
             *_reason_line(order)]
    return "\n".join(lines)


# ================================================================ админка: общее

ADMIN_ONLY = "Эти кнопки — только для администраторов"
ADMIN_PANEL = E.header("admin", "<b>Панель администратора</b>") + "\n\nВыберите раздел:"
ADM_BTN_ORDERS = "Заказы"
ADM_BTN_PRODUCTS = "Блюда"
ADM_BTN_ADD_PRODUCT = "Добавить блюдо"
ADM_BTN_CATEGORIES = "Категории"
ADM_BTN_STATS = "Статистика"
ADM_BTN_MAILING = "Рассылка"
ADM_BTN_SETTINGS = "Настройки"
ADM_BTN_PANEL = "В панель"
ADM_SAVED = "Сохранено"
ADM_DELETED = "Удалено"

CMD_START = "Главное меню"
CMD_ADMIN = "Панель администратора"
CMD_EMOJI_ID = "Узнать ID премиум-эмодзи"
CMD_SYNC_PHOTOS = "Пересканировать папку media"

# ================================================================ админка: заказы

ADMIN_ORDERS_MENU = E.header("orders", "<b>Заказы</b>") + "\n\nВыберите список:"
ORDER_LIST_TITLES = {"active": "Активные", "new": "Новые", "today": "За сегодня"}
ADMIN_ACTIONS = {
    "accepted": "Принять",
    "rejected": "Отклонить",
    "cooking": "Готовится",
    "cancelled": "Отменить",
    "delivering": "Передан курьеру",
    "ready": "Готов к выдаче",
    "done": "Выполнен",
}
REASONS = ["Нет в наличии", "Не доставляем по адресу", "Не дозвонились"]
BTN_CUSTOM_REASON = "Свой текст"
REASON_PLACEHOLDER = "Причина"
STATUS_ALREADY_CHANGED = "Статус заказа уже изменён — карточка обновлена"
CHOOSE_REASON = "Выберите причину"


def orders_kind_button(kind: str, count: int) -> str:
    return f"{ORDER_LIST_TITLES[kind]} ({count})"


def admin_orders_list(kind: str, count: int) -> str:
    title = E.header("orders", f"<b>Заказы · {ORDER_LIST_TITLES[kind].lower()}</b>")
    if not count:
        return f"{title}\n\nЗаказов нет."
    note = " Показаны последние 30." if count >= 30 else ""
    return f"{title}\n\nНажмите на заказ, чтобы открыть карточку.{note}"


def admin_order_button(order: dict) -> str:
    return (f"№{order['id']} · {fmt_dt(order['created_at'], '%d.%m %H:%M')} · "
            f"{price(order['total'])} · {status_title(order)}")


def admin_order_card(order: dict, items: list[dict], user: dict | None) -> str:
    title = "НОВЫЙ ЗАКАЗ" if order["status"] == "new" else "ЗАКАЗ"
    status = f"Статус: <b>{status_title(order)}</b>"
    if order["updated_at"] != order["created_at"]:
        status += f" · {fmt_dt(order['updated_at'], '%H:%M')}"

    client = [esc(order["name"]), order["phone"] or ""]
    if user and user.get("username"):
        client.append("@" + esc(user["username"]))
    totals = f"Товары: {price(order['items_total'])}"
    if order["delivery_type"] == "delivery":
        totals += f" · Доставка: {price(order['delivery_price']) if order['delivery_price'] else 'бесплатно'}"
    elif order["discount"]:
        totals += f" · Скидка за самовывоз: −{price(order['discount'])}"

    payment = PAYMENT_NAMES.get(order["payment"], order["payment"])
    if order["payment"] == "cash" and order["change_from"]:
        payment += f", сдача с {order['change_from']}"

    head = [
        E.header("notify" if order["status"] == "new" else "orders", f"<b>{title} №{order['id']}</b>")
        + f" · {fmt_dt(order['created_at'])}",
        status,
        f"Клиент: {', '.join(c for c in client if c)}",
        f"Получение: {'Доставка — ' + esc(order['address']) if order['delivery_type'] == 'delivery' else 'Самовывоз'}",
        f"Время: {esc(order['delivery_time'])}",
        f"Оплата: {payment}",
        "",
    ]
    tail = [totals, f"<b>ИТОГО: {price(order['total'])}</b>"]
    if order.get("comment"):
        tail.append(f"Комментарий: {esc(order['comment'])}")
    tail += _reason_line(order)
    return fit_caption(head, _items_lines(items), tail, limit=4000)


def reason_prompt(order_id: int) -> str:
    return f"Напишите причину для заказа №{order_id} ответом на это сообщение."


def status_changed(order_id: int, status: str) -> str:
    return f"Заказ №{order_id}: {STATUS_NAMES[status].lower()}"


def admin_client_cancelled(order_id: int) -> str:
    return f"Клиент отменил заказ №{order_id}."


# ================================================================ админка: блюда

ADM_PRODUCTS_TITLE = E.header("products", "<b>Блюда</b>") + "\n\nВыберите категорию:"
ADM_ADD_CHOOSE_CATEGORY = E.header("add", "<b>Новое блюдо</b>") + "\n\nВыберите категорию:"
ADM_NEED_CATEGORY = "Сначала добавьте категорию"
ADM_PRODUCT_ADDED = "Блюдо добавлено"
ADM_PRODUCT_NOT_FOUND = "Блюдо не найдено"
ADM_CATEGORY_NOT_FOUND = "Категория не найдена"
ADM_TITLE_INVALID = "Название — от 1 до 60 символов"
ADM_DESCRIPTION_INVALID = "Описание — до 500 символов"
ADM_PRICE_INVALID = "Цена — целое число от 1, например 590"
ADM_NUMBER_INVALID = "Нужно целое число, например 250"
ADM_SEND_PHOTO = "Пришлите фото (как фото, не файлом)"
ADM_SEND_TEXT = "Пришлите значение текстом"
ADM_BTN_ADD_HERE = "Добавить блюдо сюда"
ADM_BTN_DELETE = "Удалить"
ADM_BTN_DELETE_YES = "Да, удалить"
BTN_PRODUCT_CATEGORY = "Категория"

PRODUCT_FIELDS = {
    "title": "Название",
    "description": "Описание",
    "price": "Цена",
    "weight_g": "Вес",
    "pieces": "Штуки",
    "photo": "Фото",
}

_EDIT_HINTS = {
    "title": "Пришлите новое название (до 60 символов).",
    "description": "Пришлите новое описание (до 500 символов) или «-», чтобы очистить.",
    "price": "Пришлите новую цену в рублях, например 590.",
    "weight_g": "Пришлите вес в граммах числом или «-», чтобы убрать.",
    "pieces": "Пришлите количество штук числом или «-», чтобы убрать.",
    "photo": "Пришлите новое фото блюда (как фото, не файлом).",
}

_ADD_HINTS = {
    "title": "Шаг 1 из 6. Пришлите название блюда.",
    "description": "Шаг 2 из 6. Пришлите описание (1–2 предложения) или нажмите «Пропустить».",
    "price": "Шаг 3 из 6. Пришлите цену в рублях, например 590.",
    "weight_g": "Шаг 4 из 6. Пришлите вес в граммах или нажмите «Пропустить».",
    "pieces": "Шаг 5 из 6. Пришлите количество штук или нажмите «Пропустить».",
    "photo": "Шаг 6 из 6. Пришлите фото блюда или нажмите «Пропустить» — будет заглушка.",
}


def stop_list_button(in_stop_list: int) -> str:
    return "Убрать из стоп-листа" if in_stop_list else "В стоп-лист"


def visibility_button(is_active: int) -> str:
    return "Скрыть" if is_active else "Показать"


def admin_category_button(cat: dict) -> str:
    hidden = " · скрыта" if not cat["is_active"] else ""
    return f"{cat['title']} ({cat.get('products_count', 0)}){hidden}"


def admin_product_button(p: dict) -> str:
    marks = ("" if p["is_active"] else " [скрыто]") + (" [стоп]" if p["in_stop_list"] else "")
    return f"{p['title']} — {price(p['price'])}{marks}"


def _note(note: str | None) -> str:
    return f"\n\n<i>{esc(note)}</i>" if note else ""


def admin_products_list(cat: dict, products: list[dict], note: str | None = None) -> str:
    hidden = " (скрыта)" if not cat["is_active"] else ""
    body = "Выберите блюдо. [стоп] — в стоп-листе, [скрыто] — не видно клиентам." if products \
        else "Блюд пока нет."
    return E.header("products", f"<b>{esc(cat['title'])}</b>") + f"{hidden}\n\n{body}{_note(note)}"


def admin_product_card(p: dict, note: str | None = None) -> str:
    if p["in_stop_list"]:
        status = "в стоп-листе"
    elif not p["is_active"]:
        status = "скрыто от клиентов"
    else:
        status = "в продаже"
    if p.get("photo_path"):
        photo = f"файл {esc(p['photo_path'])}"
    elif p.get("photo_file_id"):
        photo = "загружено через Telegram"
    else:
        photo = "нет — показывается заглушка"
    lines = [
        E.header("products", f"<b>{esc(p['title'])}</b>"),
        f"Категория: {esc(p.get('category_title', ''))}",
        f"Цена: {price(p['price'])}",
        f"Вес / штуки: {weight_text(p) or '—'}",
        f"Описание: {esc(short(p['description'], 500)) if p['description'] else '—'}",
        "",
        f"Статус: {status}",
        f"Фото: {photo}",
    ]
    return "\n".join(lines) + _note(note)


def admin_edit_prompt(field: str, p: dict, error: str | None = None) -> str:
    text = f"<b>{esc(p['title'])}</b> · {PRODUCT_FIELDS[field].lower()}\n\n{_EDIT_HINTS[field]}"
    if field == "price":
        text += f"\nСейчас: {price(p['price'])}"
    return text + (f"\n\n<b>{esc(error)}</b>" if error else "")


def admin_add_prompt(field: str, data: dict, error: str | None = None) -> str:
    lines = [E.header("add", "<b>Новое блюдо</b>") + f" · {esc(data.get('category_title', ''))}"]
    if data.get("title"):
        lines.append(f"Название: {esc(data['title'])}")
    if data.get("description"):
        lines.append(f"Описание: {esc(short(data['description'], 100))}")
    if data.get("price"):
        lines.append(f"Цена: {price(data['price'])}")
    if weight_text(data):
        lines.append(f"Вес / штуки: {weight_text(data)}")
    lines += ["", _ADD_HINTS[field]]
    if error:
        lines += ["", f"<b>{esc(error)}</b>"]
    return "\n".join(lines)


def admin_delete_question(p: dict) -> str:
    return (f"Удалить «{esc(p['title'])}»?\n\n"
            "Блюдо пропадёт из меню и корзин, история заказов сохранится.")


def admin_deleted(title: str) -> str:
    return f"Блюдо «{title}» удалено"


def admin_choose_category(p: dict) -> str:
    return f"<b>{esc(p['title'])}</b>\n\nВыберите новую категорию:"


# ================================================================ админка: категории

ADM_BTN_ADD_CATEGORY = "Добавить категорию"
ADM_BTN_RENAME = "Переименовать"
ADM_BTN_UP = "Выше"
ADM_BTN_DOWN = "Ниже"
ADM_MOVED = "Порядок изменён"
ADM_CANT_MOVE = "Дальше двигать некуда"
ADM_CATEGORY_ADD_PROMPT = E.header("add", "<b>Новая категория</b>") + "\n\nПришлите название (до 40 символов)."
ADM_CATEGORY_TITLE_INVALID = "Название — от 1 до 40 символов"


def admin_categories(cats: list[dict], note: str | None = None) -> str:
    body = ("Порядок здесь — как в меню. Нажмите на категорию, чтобы переименовать, сдвинуть или скрыть."
            if cats else "Категорий пока нет.")
    return E.header("categories", "<b>Категории</b>") + f"\n\n{body}{_note(note)}"


def admin_category_card(cat: dict, products_count: int, note: str | None = None) -> str:
    status = "видна клиентам" if cat["is_active"] else "скрыта"
    return (E.header("categories", f"<b>{esc(cat['title'])}</b>")
            + f"\n\nБлюд: {products_count}\nСтатус: {status}{_note(note)}")


def admin_category_rename_prompt(title: str, error: str | None = None) -> str:
    text = E.header("categories", f"<b>{esc(title)}</b>") + "\n\nПришлите новое название (до 40 символов)."
    return text + (f"\n\n<b>{esc(error)}</b>" if error else "")


def admin_category_added(title: str) -> str:
    return f"Категория «{title}» добавлена"


# ================================================================ админка: статистика

STATS_PERIODS = {1: "Сегодня", 7: "7 дней", 30: "30 дней"}


def admin_stats(days: int, st: dict) -> str:
    period = "сегодня" if days == 1 else f"{days} дней"
    lines = [
        E.header("stats", f"<b>Статистика · {period}</b>"),
        "",
        f"Заказов: {st['orders_count']} (выполнено {st['done_count']}, "
        f"отклонено и отменено {st['cancelled_count']})",
        f"Выручка: {price(st['revenue'])} — только выполненные",
        f"Средний чек: {price(st['avg_check'])}",
        "",
        "<b>Топ-5 блюд</b>",
    ]
    if st["top"]:
        lines += [f"{n}. {esc(t['title'])} — {t['qty']} шт · {price(t['amount'])}"
                  for n, t in enumerate(st["top"], start=1)]
    else:
        lines.append("Пока нет продаж")
    return "\n".join(lines)


# ================================================================ админка: рассылка

MAIL_PROMPT = (E.header("mail", "<b>Рассылка</b>")
               + "\n\nПришлите текст сообщения. Нужна картинка — пришлите фото с подписью.\n"
               "Форматирование (жирный, курсив, ссылки) сохранится.")
MAIL_PREVIEW_TITLE = "Предпросмотр — так сообщение увидят клиенты:"
MAIL_WRONG_CONTENT = "Пришлите текст или фото с подписью."


def mail_confirm(recipients: int) -> str:
    return f"Отправить рассылку? Получателей: {recipients}."


def mail_send_button(recipients: int) -> str:
    return f"Отправить ({recipients})"


def mail_started(recipients: int) -> str:
    return f"Рассылка запущена, получателей: {recipients}. Когда закончу — пришлю отчёт сюда."


def mail_report(delivered: int, failed: int) -> str:
    return E.header("mail", "<b>Рассылка завершена</b>") + f"\n\nДоставлено: {delivered}\nОшибок: {failed}"


# ================================================================ админка: настройки

SETTINGS_BUTTONS = {
    "work_hours": "Часы работы",
    "min_order": "Мин. заказ",
    "delivery_price": "Доставка",
    "free_delivery_from": "Бесплатно от",
    "pickup_discount": "Скидка самовывоза",
    "cafe_address": "Адрес",
    "cafe_phone": "Телефон",
    "delivery_zone": "Зона доставки",
}
_SETTING_HINTS = {
    "work_hours": "Пришлите часы работы в формате 10:00-23:00.",
    "min_order": "Пришлите минимальную сумму заказа на доставку в рублях.",
    "delivery_price": "Пришлите стоимость доставки в рублях.",
    "free_delivery_from": "Пришлите сумму, от которой доставка бесплатная.",
    "pickup_discount": "Пришлите скидку на самовывоз в процентах (0–90).",
    "cafe_address": "Пришлите адрес заведения.",
    "cafe_phone": "Пришлите телефон заведения.",
    "delivery_zone": "Опишите зону доставки.",
}
ADM_HOURS_INVALID = "Формат: 10:00-23:00"
ADM_DISCOUNT_INVALID = "Скидка — число от 0 до 90"
ADM_TEXT_INVALID = "Текст — от 1 до 300 символов"


def accepting_button(accepting: bool) -> str:
    return "Приём заказов: включён" if accepting else "Приём заказов: выключен"


def accepting_toast(accepting: bool) -> str:
    return "Приём заказов включён" if accepting else "Приём заказов выключен"


def admin_settings(shop, note: str | None = None) -> str:
    return (
        E.header("admin", "<b>Настройки</b>") + "\n\n"
        f"Приём заказов: {'включён' if shop.accepting else 'выключен'}\n"
        f"Часы работы: {shop.hours}\n"
        f"Минимальный заказ на доставку: {price(shop.min_order)}\n"
        f"Доставка: {price(shop.delivery_price)}, бесплатно от {price(shop.free_from)}\n"
        f"Скидка на самовывоз: {shop.pickup_discount}%\n"
        f"Адрес: {esc(shop.address)}\n"
        f"Телефон: {esc(shop.phone)}\n"
        f"Зона доставки: {esc(shop.zone)}"
        f"{_note(note)}"
    )


def admin_setting_prompt(key: str, current: str, error: str | None = None) -> str:
    text = (E.header("admin", f"<b>{SETTINGS_BUTTONS[key]}</b>")
            + f"\n\n{_SETTING_HINTS[key]}\nСейчас: {esc(current)}")
    return text + (f"\n\n<b>{esc(error)}</b>" if error else "")


# ================================================================ служебные команды

EMOJI_PROMPT = "Пришлите или перешлите сообщение с премиум-эмодзи — я верну их ID."
EMOJI_NOT_FOUND = "В сообщении нет премиум-эмодзи (custom emoji из наборов Telegram Premium)."


def emoji_ids(found: list[tuple[str, str]]) -> str:
    lines = [E.header("emoji", "<b>ID премиум-эмодзи</b>"), ""]
    lines += [f"{E.tg_emoji(emoji_id, char or '?')} — <code>{emoji_id}</code>" for char, emoji_id in found]
    lines += ["", "Вставьте ID в .env (например, <code>EMOJI_MENU=…</code>) и перезапустите бота."]
    return "\n".join(lines)


def sync_report(updated: int, missing: list[str], missing_system: list[str]) -> str:
    lines = [E.header("sync", "<b>Фото пересканированы</b>"), "", f"Блюд с фото из папки: {updated}"]
    if missing:
        lines.append("Файл не найден (будет заглушка или прежнее фото): " + esc(", ".join(missing)))
    if missing_system:
        lines.append("Нет служебных фото: " + esc(", ".join(missing_system)))
    lines.append("Кэш служебных фото сброшен.")
    return "\n".join(lines)
