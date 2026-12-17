"""Служебные команды: /emoji_id и /sync_photos."""
import logging
from pathlib import Path

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

import config
import texts as T
from db import repo
from handlers.admin.states import AdminService
from utils.media import PLACEHOLDER, SYSTEM_DIR, forget_system_cache

log = logging.getLogger(__name__)
router = Router(name="admin_service")

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
SYSTEM_PHOTOS = ("welcome.jpg", "menu_cover.jpg", "cart.jpg", "order_done.jpg", "about.jpg", PLACEHOLDER)


def extract_custom_emoji(message: Message | None) -> list[tuple[str, str]]:
    """[(символ-заменитель, custom_emoji_id), ...] без повторов."""
    if not message:
        return []
    found: list[tuple[str, str]] = []
    text = message.text or message.caption or ""
    for entity in message.entities or message.caption_entities or []:
        if entity.type == "custom_emoji" and entity.custom_emoji_id:
            found.append((entity.extract_from(text), entity.custom_emoji_id))
    if message.sticker and message.sticker.custom_emoji_id:
        found.append((message.sticker.emoji or "", message.sticker.custom_emoji_id))
    unique, seen = [], set()
    for char, emoji_id in found:
        if emoji_id not in seen:
            seen.add(emoji_id)
            unique.append((char, emoji_id))
    return unique


@router.message(Command("emoji_id"))
async def cmd_emoji_id(message: Message, state: FSMContext) -> None:
    found = extract_custom_emoji(message) or extract_custom_emoji(message.reply_to_message)
    if found:
        await message.answer(T.emoji_ids(found))
        return
    await state.set_state(AdminService.emoji)
    await message.answer(T.EMOJI_PROMPT)


@router.message(AdminService.emoji)
async def emoji_message(message: Message, state: FSMContext) -> None:
    await state.clear()
    found = extract_custom_emoji(message)
    await message.answer(T.emoji_ids(found) if found else T.EMOJI_NOT_FOUND)


@router.message(Command("sync_photos"))
async def cmd_sync_photos(message: Message) -> None:
    products_dir = config.MEDIA_DIR / "products"
    files = {}
    if products_dir.exists():
        files = {f.stem.lower(): f for f in products_dir.iterdir() if f.suffix.lower() in IMAGE_EXT}

    updated, missing = 0, []
    for p in await repo.list_all_products():
        if p["is_deleted"]:
            continue
        # Ищем файл по текущему имени из photo_path или по id блюда (например, 12.jpg)
        candidates = [str(p["id"])]
        if p["photo_path"]:
            candidates.insert(0, Path(p["photo_path"]).stem.lower())
        found = next((files[c] for c in candidates if c in files), None)
        if found:
            rel = found.relative_to(config.BASE_DIR).as_posix()
            await repo.update_product(p["id"], photo_path=rel, photo_file_id=None)
            updated += 1
        elif p["photo_path"]:
            missing.append(p["title"])

    await forget_system_cache()
    missing_system = [name for name in SYSTEM_PHOTOS if not (SYSTEM_DIR / name).exists()]
    log.info("sync_photos: обновлено %d, без файла %d", updated, len(missing))
    await message.answer(T.sync_report(updated, missing, missing_system))
