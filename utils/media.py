"""Отправка экранов «фото + подпись + кнопки» с кэшем file_id.

Сначала фото берётся из локального файла, после первой отправки его file_id
сохраняется (блюда — в products.photo_file_id, служебные — в settings)
и дальше бот шлёт уже file_id.
"""
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, TypeVar

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (
    CallbackQuery, FSInputFile, InlineKeyboardMarkup, InputMediaPhoto, Message,
)

import config
from db import repo
from utils.tg import delete_message, is_not_modified

log = logging.getLogger(__name__)

SYSTEM_DIR = config.MEDIA_DIR / "system"
PLACEHOLDER = "placeholder.jpg"
_FILE_ID_KEY = "file_id:"

_system_file_ids: dict[str, str] = {}   # имя служебного фото -> file_id
_unique_ids: dict[str, str] = {}        # file_id -> file_unique_id (чтобы не перезаливать то же фото)

R = TypeVar("R")


@dataclass
class Photo:
    kind: str               # "system" | "product"
    key: str                # имя файла служебного фото или id блюда
    path: Path | None
    file_id: str | None

    @property
    def available(self) -> bool:
        return bool(self.file_id) or bool(self.path and self.path.exists())


async def system_photo(name: str) -> Photo:
    file_id = _system_file_ids.get(name)
    if file_id is None:
        file_id = await repo.get_setting(_FILE_ID_KEY + name)
        if file_id:
            _system_file_ids[name] = file_id
    path = SYSTEM_DIR / name
    if not file_id and not path.exists():
        if name != PLACEHOLDER:
            log.warning("Нет служебного фото %s — используется заглушка", path)
            return await system_photo(PLACEHOLDER)
        log.error("Нет даже заглушки %s — экран будет без фото", path)
    return Photo("system", name, path, file_id)


async def product_photo(product: dict) -> Photo:
    """Фото блюда: file_id → локальный файл → заглушка (с предупреждением в лог)."""
    pid = product.get("product_id") or product.get("id")
    path = config.BASE_DIR / product["photo_path"] if product.get("photo_path") else None
    if product.get("photo_file_id") or (path and path.exists()):
        return Photo("product", str(pid), path, product.get("photo_file_id"))
    if path:
        log.warning("Фото блюда %s не найдено: %s — используется заглушка", pid, path)
    return await system_photo(PLACEHOLDER)


async def forget_system_cache() -> None:
    _system_file_ids.clear()
    await repo.delete_settings_prefix(_FILE_ID_KEY)


async def _remember(photo: Photo, message: Message | bool | None, sent_file_id: str | None) -> None:
    if not isinstance(message, Message) or not message.photo:
        return
    largest = message.photo[-1]
    _unique_ids[largest.file_id] = largest.file_unique_id
    if sent_file_id:
        _unique_ids[sent_file_id] = largest.file_unique_id
        return
    # Фото ушло файлом — запоминаем file_id
    photo.file_id = largest.file_id
    if photo.kind == "system":
        _system_file_ids[photo.key] = largest.file_id
        await repo.set_setting(_FILE_ID_KEY + photo.key, largest.file_id)
    else:
        await repo.set_product_file_id(int(photo.key), largest.file_id)


async def _forget(photo: Photo) -> None:
    photo.file_id = None
    if photo.kind == "system":
        _system_file_ids.pop(photo.key, None)
        await repo.set_setting(_FILE_ID_KEY + photo.key, None)
    else:
        await repo.set_product_file_id(int(photo.key), None)


def _is_file_error(error: TelegramBadRequest) -> bool:
    msg = error.message.lower()
    return not is_not_modified(error) and any(s in msg for s in ("file", "media_empty", "photo_invalid"))


async def _with_photo(photo: Photo, call: Callable[[str | FSInputFile], Awaitable[R]]) -> tuple[R, str | None]:
    """Пробует отправить по file_id, при ошибке файла — заново с диска."""
    if photo.file_id:
        try:
            return await call(photo.file_id), photo.file_id
        except TelegramBadRequest as e:
            if not _is_file_error(e) or not (photo.path and photo.path.exists()):
                raise
            log.warning("file_id фото %s устарел (%s), отправляю файл", photo.key, e.message)
            await _forget(photo)
    return await call(FSInputFile(photo.path)), None


async def send_screen(
    bot: Bot, chat_id: int, photo: Photo, caption: str, markup: InlineKeyboardMarkup | None = None
) -> Message:
    if not photo.available:
        return await bot.send_message(chat_id, caption, reply_markup=markup)
    msg, sent_id = await _with_photo(
        photo, lambda media: bot.send_photo(chat_id, media, caption=caption, reply_markup=markup)
    )
    await _remember(photo, msg, sent_id)
    return msg


async def edit_screen(
    bot: Bot,
    chat_id: int,
    message_id: int | None,
    photo: Photo,
    caption: str,
    markup: InlineKeyboardMarkup | None = None,
    caption_only: bool = False,
) -> int:
    """Редактирует экран по id сообщения. Если нельзя — отправляет новый. Возвращает id."""
    if message_id and photo.available:
        try:
            if caption_only:
                await bot.edit_message_caption(
                    chat_id=chat_id, message_id=message_id, caption=caption, reply_markup=markup
                )
            else:
                res, sent_id = await _with_photo(photo, lambda media: bot.edit_message_media(
                    chat_id=chat_id, message_id=message_id,
                    media=InputMediaPhoto(media=media, caption=caption), reply_markup=markup,
                ))
                await _remember(photo, res, sent_id)
            return message_id
        except TelegramBadRequest as e:
            if is_not_modified(e):
                return message_id
            log.info("Не удалось отредактировать сообщение %s: %s — отправляю новое", message_id, e.message)
    msg = await send_screen(bot, chat_id, photo, caption, markup)
    return msg.message_id


async def show_screen(
    event: Message | CallbackQuery,
    photo: Photo,
    caption: str,
    markup: InlineKeyboardMarkup | None = None,
    delete_old: bool | None = None,
) -> Message:
    """Показывает экран: на нажатие кнопки — редактирует текущее сообщение,
    на текстовое сообщение — отправляет новое."""
    bot = event.bot
    if isinstance(event, Message):
        return await send_screen(bot, event.chat.id, photo, caption, markup)

    msg = event.message
    if isinstance(msg, Message) and msg.photo and photo.available:
        try:
            same = bool(photo.file_id) and _unique_ids.get(photo.file_id) == msg.photo[-1].file_unique_id
            if same:
                await msg.edit_caption(caption=caption, reply_markup=markup)
            else:
                res, sent_id = await _with_photo(photo, lambda media: msg.edit_media(
                    media=InputMediaPhoto(media=media, caption=caption), reply_markup=markup,
                ))
                await _remember(photo, res, sent_id)
            return msg
        except TelegramBadRequest as e:
            if is_not_modified(e):
                return msg
            log.info("Не удалось отредактировать экран: %s — отправляю новый", e.message)

    chat_id = msg.chat.id if msg else event.from_user.id
    new = await send_screen(bot, chat_id, photo, caption, markup)
    # Старый экран с фото удаляем, а текстовые уведомления оставляем в истории
    if delete_old if delete_old is not None else bool(isinstance(msg, Message) and msg.photo):
        await delete_message(msg)
    return new


async def show_text(
    event: Message | CallbackQuery, text: str, markup: InlineKeyboardMarkup | None = None
) -> Message:
    """Текстовый экран (админка): редактирует текущее сообщение или шлёт новое."""
    if isinstance(event, Message):
        return await event.answer(text, reply_markup=markup)
    msg = event.message
    if isinstance(msg, Message) and msg.text is not None:
        try:
            await msg.edit_text(text, reply_markup=markup)
            return msg
        except TelegramBadRequest as e:
            if is_not_modified(e):
                return msg
            log.info("Не удалось отредактировать текст: %s", e.message)
    chat_id = msg.chat.id if msg else event.from_user.id
    new = await event.bot.send_message(chat_id, text, reply_markup=markup)
    if isinstance(msg, Message) and msg.photo:
        await delete_message(msg)
    return new


async def edit_text_by_id(
    bot: Bot, chat_id: int, message_id: int | None, text: str, markup: InlineKeyboardMarkup | None = None
) -> int:
    if message_id:
        try:
            await bot.edit_message_text(text=text, chat_id=chat_id, message_id=message_id, reply_markup=markup)
            return message_id
        except TelegramBadRequest as e:
            if is_not_modified(e):
                return message_id
            log.info("Не удалось отредактировать сообщение %s: %s", message_id, e.message)
    msg = await bot.send_message(chat_id, text, reply_markup=markup)
    return msg.message_id


async def send_album(bot: Bot, chat_id: int, photos: list[Photo], caption: str) -> None:
    """Альбом до 10 фото, подпись у первого. Одно фото шлётся обычным сообщением."""
    photos = [p for p in photos if p.available][:10]
    if not photos:
        await bot.send_message(chat_id, caption)
        return
    if len(photos) == 1:
        await send_screen(bot, chat_id, photos[0], caption)
        return

    def build(use_file_ids: bool) -> list[InputMediaPhoto]:
        media = []
        for i, p in enumerate(photos):
            source = p.file_id if (p.file_id and (use_file_ids or not (p.path and p.path.exists()))) \
                else FSInputFile(p.path)
            media.append(InputMediaPhoto(media=source, caption=caption if i == 0 else None))
        return media

    try:
        messages = await bot.send_media_group(chat_id, build(use_file_ids=True))
        sent_with_ids = True
    except TelegramBadRequest as e:
        if not _is_file_error(e):
            raise
        log.warning("Альбом по file_id не отправился (%s), отправляю файлы", e.message)
        messages = await bot.send_media_group(chat_id, build(use_file_ids=False))
        sent_with_ids = False

    for p, m in zip(photos, messages):
        used_file = not p.file_id or (not sent_with_ids and p.path and p.path.exists())
        await _remember(p, m, None if used_file else p.file_id)
