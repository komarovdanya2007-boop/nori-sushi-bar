"""ID премиум-эмодзи для иконок кнопок и заголовков сообщений, хелперы для кнопок.

ID иконок кнопок берутся из .env (EMOJI_MENU=..., EMOJI_CART=...) или прописываются
прямо в словаре ICONS. ID эмодзи в заголовках — в словаре HEADER_EMOJI.
Узнать ID можно командой /emoji_id.
Если ID пустой — кнопка создаётся без иконки, бот работает и без Premium.
"""
import html
import logging
import re

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, KeyboardButton

import config

log = logging.getLogger(__name__)

ICON_KEYS = (
    "menu",      # Меню — сетка из 4 квадратов
    "cart",      # Корзина
    "orders",    # Мои заказы — список / чек
    "profile",   # О нас, профиль — силуэт человека
    "back",      # Назад — стрелка влево
    "add",       # В корзину, «+»
    "remove",    # «−»
    "confirm",   # Подтвердить, Принять — галочка
    "cancel",    # Отмена, Отклонить — крестик
    "trash",     # Очистить корзину — урна
    "delivery",  # Доставка, Передан курьеру
    "pickup",    # Самовывоз
    "phone",     # Отправить номер
    "clock",     # Время, Готовится
    "cash",      # Оплата
    "admin",     # Пункты /admin — шестерёнка
    "stats",     # Статистика — график
)

ICONS: dict[str, str] = {key: config.EMOJI.get(key, "") for key in ICON_KEYS}

# Текстовый символ вместо иконки, пока премиум-иконки для ключа нет
TEXT_FALLBACK = {"back": "◁ "}

# Премиум-эмодзи перед заголовками сообщений: ключ -> (custom_emoji_id, эмодзи-заменитель).
# Заменитель Telegram покажет там, где премиум-эмодзи недоступны.
HEADER_EMOJI: dict[str, tuple[str, str]] = {
    "home": ("5873147866364514353", "🏘️"),       # Дом — приветствие
    "menu": ("5778672437122045013", "📦"),        # Приложения — меню
    "cart": ("5884479287171485878", "📦"),        # Коробка — корзина
    "checkout": ("5870676941614354370", "🖋️"),   # Карандаш — оформление заказа
    "check": ("5870633910337015697", "✅"),       # Галочка — проверка заказа
    "done": ("6041731551845159060", "🎉"),        # Ура — заказ принят
    "orders": ("5870528606328852614", "📁"),      # Файл — мои заказы, карточка заказа
    "about": ("6028435952299413210", "ℹ️"),       # Инфо — о нас
    "notify": ("6039486778597970865", "🔔"),      # Уведомление — статус заказа, новая заявка
    "admin": ("5870982283724328568", "⚙️"),       # Настройки — админ-панель, настройки
    "products": ("6035128606563241721", "🖼️"),   # Медиа фото — блюда
    "add": ("5870753782874246579", "✍️"),         # Писать — новое блюдо, новая категория
    "categories": ("5886285355279193209", "🏷️"),  # Бирка — категории
    "stats": ("5870921681735781843", "📊"),       # Статистика
    "mail": ("6039422865189638057", "📣"),        # Рупор — рассылка
    "emoji": ("5870764288364252592", "🙂"),       # Смайл — /emoji_id
    "sync": ("5345906554510012647", "🔄"),        # Загрузка — /sync_photos
}

# Цвета кнопок (Bot API 9.4+)
SUCCESS = "success"
DANGER = "danger"
PRIMARY = "primary"

_state = {"enabled": config.ICONS_ENABLED, "text": config.TEXT_EMOJI_ENABLED}

_TG_EMOJI_RE = re.compile(r'<tg-emoji emoji-id="\d+">[^<]*</tg-emoji> ?')


def icons_enabled() -> bool:
    return _state["enabled"]


def disable_icons(reason: str) -> None:
    """Выключает иконки до перезапуска (например, у владельца нет Premium)."""
    if _state["enabled"]:
        log.warning("Иконки кнопок отключены до перезапуска: %s", reason)
    _state["enabled"] = False


def text_emoji_enabled() -> bool:
    return _state["text"]


def disable_text_emoji(reason: str) -> None:
    """Выключает премиум-эмодзи в тексте сообщений до перезапуска."""
    if _state["text"]:
        log.warning("Премиум-эмодзи в заголовках отключены до перезапуска: %s", reason)
    _state["text"] = False


def tg_emoji(emoji_id: str, fallback: str) -> str:
    """HTML-тег премиум-эмодзи (или просто заменитель, если выключено)."""
    if not _state["text"]:
        return html.escape(fallback)
    return f'<tg-emoji emoji-id="{emoji_id}">{html.escape(fallback)}</tg-emoji>'


def header(key: str, text: str) -> str:
    """Заголовок с премиум-эмодзи впереди: «<tg-emoji …>…</tg-emoji> <b>Меню</b>».
    Если эмодзи выключены — возвращает текст без изменений."""
    pair = HEADER_EMOJI.get(key)
    if not pair or not _state["text"]:
        return text
    return f"{tg_emoji(*pair)} {text}"


def strip_tg_emoji(text: str | None) -> str | None:
    """Убирает теги <tg-emoji> вместе с заменителями."""
    if not text or "<tg-emoji" not in text:
        return text
    return _TG_EMOJI_RE.sub("", text)


def icon_id(icon: str | None) -> str | None:
    if not icon or not _state["enabled"]:
        return None
    return ICONS.get(icon) or None


def btn(
    text: str,
    callback_data: str | CallbackData,
    icon: str | None = None,
    style: str | None = None,
) -> InlineKeyboardButton:
    """Inline-кнопка с премиум-иконкой (если ID задан) и цветом."""
    if isinstance(callback_data, CallbackData):
        callback_data = callback_data.pack()
    custom_id = icon_id(icon)
    if not custom_id and icon in TEXT_FALLBACK:
        text = TEXT_FALLBACK[icon] + text
    return InlineKeyboardButton(
        text=text,
        callback_data=callback_data,
        icon_custom_emoji_id=custom_id,
        style=style,
    )


def reply_btn(
    text: str,
    icon: str | None = None,
    style: str | None = None,
    request_contact: bool = False,
) -> KeyboardButton:
    """Reply-кнопка с премиум-иконкой."""
    return KeyboardButton(
        text=text,
        icon_custom_emoji_id=icon_id(icon),
        style=style,
        request_contact=request_contact or None,
    )
