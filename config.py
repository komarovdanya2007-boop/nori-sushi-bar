"""Чтение настроек из .env."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent

# Читаем .env без записи в os.environ: переменная TZ в окружении процесса
# на Windows ломает локальное время в логах. Переменные окружения важнее .env.
_env: dict[str, str] = {k: v or "" for k, v in dotenv_values(BASE_DIR / ".env").items()}
_env.update(os.environ)


def _get(key: str, default: str = "") -> str:
    return (_env.get(key) or default).strip()


def _bool(key: str, default: bool) -> bool:
    value = _get(key)
    if not value:
        return default
    return value.lower() in {"1", "true", "yes", "on", "да"}


def _int_list(key: str) -> list[int]:
    result = []
    for part in _get(key).replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            result.append(int(part))
    return result


BOT_TOKEN = _get("BOT_TOKEN")
MINI_APP_URL = _get("MINI_APP_URL").rstrip("/")
BOT_USERNAME = _get("BOT_USERNAME").lstrip("@")
ADMIN_IDS: set[int] = set(_int_list("ADMIN_IDS"))
ADMIN_EMAILS = {
    item.strip().casefold() for item in _get("ADMIN_EMAILS").split(",") if item.strip()
}
SITE_URL = _get("SITE_URL").rstrip("/")
SMTP_HOST = _get("SMTP_HOST")
SMTP_SECURITY = _get("SMTP_SECURITY", "ssl").lower()
SMTP_PORT = _get("SMTP_PORT", "587" if SMTP_SECURITY == "starttls" else "465")
SMTP_USER = _get("SMTP_USER")
SMTP_PASSWORD = _get("SMTP_PASSWORD")
SMTP_FROM = _get("SMTP_FROM", SMTP_USER)

_admin_chat = _get("ADMIN_CHAT_ID")
if _admin_chat.lstrip("-").isdigit():
    ADMIN_CHAT_ID: int | None = int(_admin_chat)
else:
    # Если чат не задан — заявки уходят первому админу в личку
    ADMIN_CHAT_ID = min(ADMIN_IDS) if ADMIN_IDS else None

TZ = ZoneInfo(_get("TZ", "Europe/Moscow"))

ICONS_ENABLED = _bool("ICONS_ENABLED", True)
# Премиум-эмодзи <tg-emoji> в заголовках сообщений
TEXT_EMOJI_ENABLED = _bool("TEXT_EMOJI_ENABLED", False)
# EMOJI_MENU=123 -> {"menu": "123"}
EMOJI: dict[str, str] = {
    key[len("EMOJI_"):].lower(): value.strip()
    for key, value in _env.items()
    if key.startswith("EMOJI_") and value
}

DB_PATH = BASE_DIR / _get("SUSHI_DB_PATH", "bot.db")
MEDIA_DIR = BASE_DIR / "media"
LOG_PATH = BASE_DIR / "bot.log"
