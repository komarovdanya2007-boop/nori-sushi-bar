"""Доступ к фотографиям существующего меню и загрузка из админки."""

import asyncio
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from aiohttp import web

import config
from db import database, repo
from mini_api.auth import DEMO
from mini_api.common import APIError, path_id

routes = web.RouteTableDef()
PRODUCT_DIR = config.MEDIA_DIR / "products"
SYSTEM_DIR = config.MEDIA_DIR / "system"
DEMO_DIR = config.BASE_DIR / ".demo-media" / "products"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
SYSTEM_PHOTOS = {"welcome.jpg", "menu_cover.jpg", "about.jpg", "placeholder.jpg"}
PHOTO_LIMIT = 5 * 1024 * 1024
PHOTO_CACHE = {"Cache-Control": "public, max-age=300"}


def image_kind(content: bytes) -> tuple[str, str] | None:
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return ".webp", "image/webp"
    return None


def uploaded_photo(value: object, *, mailing: bool = False) -> tuple[bytes, str] | None:
    if value is None:
        return None
    if not isinstance(value, web.FileField):
        raise APIError(400, "Выберите файл с фотографией.")
    content = value.file.read(PHOTO_LIMIT + 1)
    if len(content) > PHOTO_LIMIT:
        raise APIError(400, "Фото должно занимать до 5 МБ.")
    kind = image_kind(content)
    if kind is None or (mailing and kind[0] == ".webp"):
        formats = "JPEG или PNG" if mailing else "JPEG, PNG или WebP"
        raise APIError(400, f"Выберите фото в формате {formats}.")
    return content, kind[0]


async def store_photo(content: bytes, suffix: str, demo: bool) -> Path:
    directory = DEMO_DIR if demo else PRODUCT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{uuid4().hex}{suffix}"
    await asyncio.to_thread(path.write_bytes, content)
    return path


def product_image(item: dict) -> str:
    pid = item.get("product_id", item.get("id"))
    if not pid:
        return "/api/photos/system/placeholder.jpg"
    version = sha256(f"{item.get('photo_path')}|{item.get('photo_file_id')}".encode()).hexdigest()[:12]
    return f"/api/photos/product/{pid}?v={version}"


def local_photo(item: dict, demo: bool) -> Path | None:
    if not item["photo_path"]:
        return None
    path = (config.BASE_DIR / item["photo_path"]).resolve()
    roots = (PRODUCT_DIR, DEMO_DIR) if demo else (PRODUCT_DIR,)
    if path.suffix.lower() in IMAGE_EXT and any(path.is_relative_to(root.resolve()) for root in roots):
        if path.is_file():
            return path
    return None


@routes.get("/api/photos/system/{name}")
async def system_photo(request: web.Request) -> web.FileResponse:
    name = request.match_info["name"]
    if name not in SYSTEM_PHOTOS:
        raise web.HTTPNotFound()
    return web.FileResponse(SYSTEM_DIR / name, headers=PHOTO_CACHE)


@routes.get(r"/api/photos/product/{id:[0-9]{1,16}}")
async def photo(request: web.Request) -> web.StreamResponse:
    product = await repo.get_product(path_id(request))
    if product:
        path = local_photo(product, request.app[DEMO])
        if path:
            return web.FileResponse(path, headers=PHOTO_CACHE)
    return web.FileResponse(SYSTEM_DIR / "placeholder.jpg", headers=PHOTO_CACHE)


async def sync_products() -> dict:
    directory = sorted(PRODUCT_DIR.iterdir()) if PRODUCT_DIR.is_dir() else []
    files = {
        f.stem.lower(): f for f in directory
        if f.is_file() and f.suffix.lower() in IMAGE_EXT
    }
    updated, missing = 0, 0
    async with database.transaction():
        for item in await repo.list_all_products():
            if item["is_deleted"]:
                continue
            existing = Path(item["photo_path"] or "").stem.lower()
            path = files.get(existing) or files.get(str(item["id"]))
            if path:
                await repo.update_product(
                    item["id"], photo_path=path.relative_to(config.BASE_DIR).as_posix(), photo_file_id=None
                )
                updated += 1
            elif item["photo_path"]:
                missing += 1
        await repo.delete_settings_prefix("file_id:")
    return {"updated": updated, "missing": missing}
