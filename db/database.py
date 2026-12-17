"""Подключение к SQLite и создание таблиц."""
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

import aiosqlite

import config

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id           INTEGER PRIMARY KEY,
    username     TEXT,
    first_name   TEXT,
    name         TEXT,
    phone        TEXT,
    last_address TEXT,
    is_blocked   INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS web_accounts (
    user_id       INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    mailing_opt_in INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS web_registrations (
    challenge_hash TEXT PRIMARY KEY,
    email          TEXT NOT NULL,
    name           TEXT NOT NULL,
    password_hash  TEXT NOT NULL,
    code_hash      TEXT NOT NULL,
    created_at     INTEGER NOT NULL,
    expires_at     INTEGER NOT NULL,
    resend_at      INTEGER NOT NULL,
    attempts_left  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS web_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES web_accounts(user_id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS auth_limits (
    bucket     TEXT PRIMARY KEY,
    attempts   INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active  INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS products (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id   INTEGER NOT NULL REFERENCES categories(id),
    title         TEXT NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    price         INTEGER NOT NULL,
    weight_g      INTEGER,
    pieces        INTEGER,
    photo_path    TEXT,
    photo_file_id TEXT,
    sort_order    INTEGER NOT NULL DEFAULT 0,
    is_active     INTEGER NOT NULL DEFAULT 1,
    in_stop_list  INTEGER NOT NULL DEFAULT 0,
    is_deleted    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS cart_items (
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id),
    qty        INTEGER NOT NULL CHECK (qty > 0),
    PRIMARY KEY (user_id, product_id)
);

CREATE TABLE IF NOT EXISTS orders (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER NOT NULL REFERENCES users(id),
    status           TEXT NOT NULL DEFAULT 'new',
    delivery_type    TEXT NOT NULL,
    name             TEXT,
    phone            TEXT,
    address          TEXT,
    delivery_time    TEXT,
    payment          TEXT,
    change_from      INTEGER,
    comment          TEXT,
    items_total      INTEGER NOT NULL DEFAULT 0,
    delivery_price   INTEGER NOT NULL DEFAULT 0,
    discount         INTEGER NOT NULL DEFAULT 0,
    total            INTEGER NOT NULL DEFAULT 0,
    cancel_reason    TEXT,
    admin_message_id INTEGER,
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER REFERENCES products(id),
    title      TEXT NOT NULL,
    price      INTEGER NOT NULL,
    qty        INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS checkout_requests (
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    request_id TEXT NOT NULL,
    order_id   INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, request_id)
);

CREATE INDEX IF NOT EXISTS idx_products_category ON products(category_id);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_created ON orders(created_at);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_web_registrations_created ON web_registrations(created_at);
CREATE INDEX IF NOT EXISTS idx_web_sessions_expiry ON web_sessions(expires_at);
CREATE INDEX IF NOT EXISTS idx_auth_limits_expiry ON auth_limits(expires_at);
"""

_db: aiosqlite.Connection | None = None
_reader: aiosqlite.Connection | None = None
_writer: asyncio.Task | None = None
_write_lock = asyncio.Lock()


async def connect(path: Path | str = config.DB_PATH) -> aiosqlite.Connection:
    global _db, _reader
    _db = await aiosqlite.connect(path)
    _db.row_factory = aiosqlite.Row
    try:
        await _db.execute("PRAGMA foreign_keys = ON")
        await _db.execute("PRAGMA journal_mode = WAL")
        await _db.executescript(SCHEMA)
        if path != ":memory:":
            _reader = await aiosqlite.connect(path)
            _reader.row_factory = aiosqlite.Row
            await _reader.execute("PRAGMA query_only = ON")
    except BaseException:
        await close()
        raise
    log.info("База данных подключена: %s", path)
    return _db


def get_db() -> aiosqlite.Connection:
    if _db is None:
        raise RuntimeError("База данных не подключена, вызовите connect()")
    if _writer is asyncio.current_task() or _reader is None:
        return _db
    return _reader


@asynccontextmanager
async def transaction() -> AsyncIterator[aiosqlite.Connection]:
    """Вложенные вызовы репозитория работают в транзакции текущей задачи."""
    global _writer
    db = _db
    if db is None:
        raise RuntimeError("База данных не подключена, вызовите connect()")
    task = asyncio.current_task()
    if _writer is task:
        yield db
        return
    async with _write_lock:
        _writer = task
        try:
            await db.execute("BEGIN IMMEDIATE")
            yield db
            await db.commit()
        except BaseException:
            await db.rollback()
            raise
        finally:
            _writer = None


async def close() -> None:
    global _db, _reader
    if _reader is not None:
        await _reader.close()
        _reader = None
    if _db is not None:
        await _db.close()
        _db = None
