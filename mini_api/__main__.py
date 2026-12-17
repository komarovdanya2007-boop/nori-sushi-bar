"""Локальный HTTP-сервис за SvelteKit."""

import argparse
import asyncio
import logging
import os
import sqlite3
import sys

from aiohttp import web

import config
import seed
from db import database
from mini_api import admin, auth, customer, media
from mini_api.common import APIError, response
from mini_api.mail import MAILER, configured_mailer
from mini_api.notifications import MESSAGES, Notifications

log = logging.getLogger(__name__)
DEMO_DB_PATH = config.BASE_DIR / "bot.demo.db"


@web.middleware
async def handle_errors(request: web.Request, handler):
    try:
        return await handler(request)
    except APIError as exc:
        return response({"error": str(exc)}, status=exc.status)
    except web.HTTPException as exc:
        if exc.status == 413:
            return response({"error": "Размер запроса слишком большой."}, status=413)
        raise
    except (ValueError, UnicodeError):
        return response({"error": "Не удалось прочитать данные."}, status=400)
    except sqlite3.OperationalError as exc:
        if "locked" in str(exc):
            return response({"error": "База занята. Повторите действие через несколько секунд."}, status=503)
        log.exception("Ошибка SQLite")
        return response({"error": "Сервис временно недоступен."}, status=500)


async def security_headers(request: web.Request, outgoing: web.StreamResponse) -> None:
    outgoing.headers["X-Content-Type-Options"] = "nosniff"
    if "Cache-Control" not in outgoing.headers:
        outgoing.headers["Cache-Control"] = "no-store"


async def resources(app: web.Application):
    demo = app[auth.DEMO]
    path = DEMO_DB_PATH if demo else config.DB_PATH
    app[MAILER] = None if demo else configured_mailer()
    app[MESSAGES] = Notifications(app[MAILER], demo)
    try:
        await database.connect(path)
        async with database.transaction():
            await seed.seed()
        yield
    finally:
        await app[MESSAGES].close()
        await database.close()


def create_app(*, demo: bool = False) -> web.Application:
    app = web.Application(
        middlewares=[handle_errors, admin.require_admin], client_max_size=6 * 1024 * 1024,
    )
    app[auth.DEMO] = demo
    app[auth.PASSWORD_WORKERS] = asyncio.Semaphore(2)
    app.cleanup_ctx.append(resources)
    app.on_response_prepare.append(security_headers)
    app.add_routes(auth.routes)
    app.add_routes(customer.routes)
    app.add_routes(media.routes)
    app.add_routes(admin.routes)
    return app


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Сервер сайта Nori")
    parser.add_argument("--demo", action="store_true", help="Отдельная база и показ кодов в локальном режиме")
    parser.add_argument("--port", type=int, default=int(os.environ.get("MINI_API_PORT", "8081")))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    web.run_app(create_app(demo=args.demo), host="127.0.0.1", port=args.port, access_log=None)


if __name__ == "__main__":
    main()
