"""Настройки заведения, расчёт суммы заказа и часы работы."""
import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta

import texts as T
from db import repo
from seed import DEFAULT_SETTINGS
from utils.format import now_local

PREORDER_MINUTES = 60


@dataclass
class Shop:
    accepting: bool
    work_from: time
    work_to: time
    min_order: int
    delivery_price: int
    free_from: int
    pickup_discount: int
    address: str
    phone: str
    zone: str

    @property
    def hours(self) -> str:
        return f"{self.work_from:%H:%M}–{self.work_to:%H:%M}"


def parse_hhmm(text: str) -> time | None:
    m = re.fullmatch(r"\s*(\d{1,2})[:.\s-]?(\d{2})\s*", text or "")
    if not m:
        return None
    h, mnt = int(m.group(1)), int(m.group(2))
    if h > 23 or mnt > 59:
        return None
    return time(h, mnt)


def _int(raw: dict, key: str) -> int:
    try:
        return int(raw.get(key) or DEFAULT_SETTINGS[key])
    except ValueError:
        return int(DEFAULT_SETTINGS[key])


async def load_shop() -> Shop:
    raw = {**DEFAULT_SETTINGS, **(await repo.get_settings())}
    return Shop(
        accepting=raw.get("accepting_orders") == "1",
        work_from=parse_hhmm(raw["work_from"]) or time(10, 0),
        work_to=parse_hhmm(raw["work_to"]) or time(23, 0),
        min_order=_int(raw, "min_order"),
        delivery_price=_int(raw, "delivery_price"),
        free_from=_int(raw, "free_delivery_from"),
        pickup_discount=_int(raw, "pickup_discount"),
        address=raw.get("cafe_address") or "",
        phone=raw.get("cafe_phone") or "",
        zone=raw.get("delivery_zone") or "",
    )


@dataclass
class Totals:
    items_total: int
    delivery_price: int
    discount: int
    total: int
    shortfall: int  # сколько не хватает до минимального заказа на доставку


def calc_totals(items_total: int, delivery_type: str, shop: Shop) -> Totals:
    if delivery_type == "pickup":
        discount = items_total * shop.pickup_discount // 100
        return Totals(items_total, 0, discount, items_total - discount, 0)
    delivery = 0 if items_total >= shop.free_from else shop.delivery_price
    shortfall = max(shop.min_order - items_total, 0)
    return Totals(items_total, delivery, 0, items_total + delivery, shortfall)


def _in_hours(t: time, shop: Shop) -> bool:
    start, end = shop.work_from, shop.work_to
    if start == end:
        return True  # круглосуточно
    if start < end:
        return start <= t < end
    return t >= start or t < end  # работа через полночь


def closed_reason(shop: Shop, now: datetime | None = None) -> str | None:
    """None — приём открыт, иначе текст, когда он откроется."""
    if not shop.accepting:
        return T.ORDERS_PAUSED
    now = now or now_local()
    if _in_hours(now.time(), shop):
        return None
    day = T.TODAY if now.time() < shop.work_from else T.TOMORROW
    return T.closed_until(day, f"{shop.work_from:%H:%M}")


def check_slot(text: str, shop: Shop, now: datetime | None = None) -> tuple[str | None, str | None]:
    """Проверяет время «ко времени». Возвращает (подпись для заказа, ошибка)."""
    slot = parse_hhmm(text)
    if slot is None:
        return None, T.TIME_FORMAT_ERROR
    now = now or now_local()
    candidate = now.replace(hour=slot.hour, minute=slot.minute, second=0, microsecond=0)
    if candidate < now:
        candidate += timedelta(days=1)
    earliest = now + timedelta(minutes=PREORDER_MINUTES)
    if candidate < earliest:
        return None, T.time_too_early(f"{earliest:%H:%M}")
    if not _in_hours(slot, shop):
        return None, T.time_out_of_hours(shop.hours)
    if candidate.date() == now.date():
        return T.time_label(f"{slot:%H:%M}"), None
    return T.time_label(f"{slot:%H:%M}", f"{candidate:%d.%m}"), None
