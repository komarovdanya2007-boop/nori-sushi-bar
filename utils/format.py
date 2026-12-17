"""Форматирование цен, телефонов, дат и пользовательского ввода."""
import html
import re
from datetime import datetime, timedelta, timezone

import config

NBSP = " "


def price(value: int | None) -> str:
    """1290 -> «1 290 ₽»."""
    value = int(value or 0)
    return f"{value:,}".replace(",", NBSP) + f"{NBSP}₽"


def number(value: int) -> str:
    return f"{int(value):,}".replace(",", NBSP)


def esc(text: object) -> str:
    """Экранирует ввод пользователя для HTML."""
    return html.escape(str(text if text is not None else ""), quote=False)


def short(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def to_local(iso: str) -> datetime:
    return datetime.fromisoformat(iso).astimezone(config.TZ)


def fmt_dt(iso: str, fmt: str = "%d.%m.%Y %H:%M") -> str:
    return to_local(iso).strftime(fmt)


def now_local() -> datetime:
    return datetime.now(config.TZ)


def since_iso(days: int) -> str:
    """Начало периода в UTC ISO: days=1 — с полуночи сегодня (по TZ), иначе — N суток назад."""
    now = now_local()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0) if days <= 1 else now - timedelta(days=days)
    return start.astimezone(timezone.utc).isoformat(timespec="seconds")


_PHONE_CHARS = re.compile(r"^\+?[\d\s\-()]+$")


def normalize_phone(text: str) -> str | None:
    """Проверяет телефон (10–15 цифр, допускается +) и приводит к виду +79001234567."""
    text = (text or "").strip()
    if not _PHONE_CHARS.match(text):
        return None
    digits = re.sub(r"\D", "", text)
    if not 10 <= len(digits) <= 15:
        return None
    if len(digits) == 11 and digits[0] == "8":
        digits = "7" + digits[1:]
    elif len(digits) == 10 and digits[0] == "9" and not text.startswith("+"):
        digits = "7" + digits
    return "+" + digits


def pretty_phone(phone: str | None) -> str:
    """+79001234567 -> +7 900 123-45-67, остальные номера как есть."""
    if not phone:
        return ""
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 11 and digits[0] == "7":
        return f"+7 {digits[1:4]} {digits[4:7]}-{digits[7:9]}-{digits[9:]}"
    return phone


def plural(n: int, one: str, few: str, many: str) -> str:
    n = abs(n) % 100
    if 11 <= n <= 19:
        return many
    n %= 10
    if n == 1:
        return one
    if 2 <= n <= 4:
        return few
    return many


CAPTION_LIMIT = 1024


def fit_caption(head: list[str], lines: list[str], tail: list[str], limit: int = CAPTION_LIMIT) -> str:
    """Собирает подпись в лимит Telegram: при нехватке места сокращает
    список строк (lines), а заголовок и хвост с итогами сохраняет."""
    text = "\n".join(head + lines + tail)
    if len(text) <= limit:
        return text
    kept = list(lines)
    while kept:
        kept.pop()
        candidate = "\n".join(head + kept + [f"… и ещё {len(lines) - len(kept)}"] + tail)
        if len(candidate) <= limit:
            return candidate
    return "\n".join(head + tail)[:limit]


def parse_int(text: str | None, min_value: int = 0, max_value: int = 10_000_000) -> int | None:
    digits = re.sub(r"[\s ₽руб.]", "", (text or "").strip().lower())
    if not digits.isdigit():
        return None
    value = int(digits)
    return value if min_value <= value <= max_value else None
