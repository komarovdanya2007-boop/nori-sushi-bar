"""Функции-репозитории: весь SQL бота живёт здесь."""
from datetime import datetime, timezone
from typing import Any, Iterable

from db.database import get_db, transaction

# Блюдо доступно клиенту: не скрыто, не в стоп-листе, не удалено, категория видна
AVAILABLE_SQL = "(p.is_active = 1 AND p.in_stop_list = 0 AND p.is_deleted = 0 AND c.is_active = 1)"

FINAL_STATUSES = ("done", "rejected", "cancelled")
MAX_CART_QTY = 99


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


async def _one(sql: str, params: Iterable[Any] = ()) -> dict | None:
    async with get_db().execute(sql, tuple(params)) as cur:
        row = await cur.fetchone()
    return dict(row) if row else None


async def _all(sql: str, params: Iterable[Any] = ()) -> list[dict]:
    async with get_db().execute(sql, tuple(params)) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def _scalar(sql: str, params: Iterable[Any] = ()) -> Any:
    async with get_db().execute(sql, tuple(params)) as cur:
        row = await cur.fetchone()
    return row[0] if row else None


async def _write(sql: str, params: Iterable[Any] = ()) -> tuple[int, int]:
    """Выполняет запись, возвращает (lastrowid, rowcount)."""
    async with transaction() as db:
        cur = await db.execute(sql, tuple(params))
        return cur.lastrowid or 0, cur.rowcount


# ---------------------------------------------------------------- users

async def upsert_user(
    user_id: int, username: str | None, first_name: str | None, *, unblock: bool = True
) -> None:
    await _write(
        """
        INSERT INTO users (id, username, first_name, created_at) VALUES (?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            username = excluded.username,
            first_name = excluded.first_name,
            is_blocked = CASE WHEN ? THEN 0 ELSE users.is_blocked END
        """,
        (user_id, username, first_name, now_iso(), unblock),
    )


async def get_user(user_id: int) -> dict | None:
    return await _one("SELECT * FROM users WHERE id = ?", (user_id,))


_USER_FIELDS = {"name", "phone", "last_address"}


async def update_user(user_id: int, **fields: Any) -> None:
    fields = {k: v for k, v in fields.items() if k in _USER_FIELDS}
    if not fields:
        return
    sets = ", ".join(f"{k} = ?" for k in fields)
    await _write(f"UPDATE users SET {sets} WHERE id = ?", (*fields.values(), user_id))


async def set_user_blocked(user_id: int, blocked: bool = True) -> None:
    await _write("UPDATE users SET is_blocked = ? WHERE id = ?", (int(blocked), user_id))


async def get_mailing_user_ids() -> list[int]:
    rows = await _all("SELECT id FROM users WHERE is_blocked = 0 ORDER BY id")
    return [r["id"] for r in rows]


# ---------------------------------------------------------------- web accounts

async def account_by_email(email: str) -> dict | None:
    return await _one("SELECT user_id, password_hash FROM web_accounts WHERE email = ?", (email,))


async def account_email(user_id: int) -> str | None:
    return await _scalar("SELECT email FROM web_accounts WHERE user_id = ?", (user_id,))


async def mailing_emails() -> list[str]:
    rows = await _all("SELECT email FROM web_accounts WHERE mailing_opt_in = 1 ORDER BY email")
    return [row["email"] for row in rows]


async def set_mailing_opt_in(user_id: int, enabled: bool) -> None:
    await _write("UPDATE web_accounts SET mailing_opt_in = ? WHERE user_id = ?", (enabled, user_id))


async def create_web_account(name: str, email: str, password_hash: str) -> int:
    # Отрицательные ID отделяют новые аккаунты от ранее сохранённых пользователей Telegram.
    async with transaction() as db:
        cursor = await db.execute(
            """
            INSERT INTO users (id, name, created_at)
            SELECT COALESCE(MIN(id), 0) - 1, ?, ? FROM users WHERE id < 0
            """,
            (name, now_iso()),
        )
        user_id = cursor.lastrowid
        await db.execute(
            "INSERT INTO web_accounts (user_id, email, password_hash) VALUES (?, ?, ?)",
            (user_id, email, password_hash),
        )
    return user_id


async def get_registration(challenge_hash: str) -> dict | None:
    return await _one("SELECT * FROM web_registrations WHERE challenge_hash = ?", (challenge_hash,))


async def save_registration(registration: dict, prune_before: int) -> None:
    async with transaction() as db:
        await db.execute("DELETE FROM web_registrations WHERE created_at <= ?", (prune_before,))
        await db.execute(
            """
            INSERT INTO web_registrations
                (challenge_hash, name, email, password_hash, code_hash, created_at, expires_at, resend_at, attempts_left)
            VALUES
                (:challenge_hash, :name, :email, :password_hash, :code_hash, :created_at, :expires_at, :resend_at, :attempts_left)
            """,
            registration,
        )


async def change_registration_code(challenge_hash: str, expected_hash: str, values: dict) -> bool:
    _, changed = await _write(
        """
        UPDATE web_registrations
           SET code_hash = ?, expires_at = ?, resend_at = ?, attempts_left = ?
         WHERE challenge_hash = ? AND code_hash = ?
        """,
        (values["code_hash"], values["expires_at"], values["resend_at"], values["attempts_left"],
         challenge_hash, expected_hash),
    )
    return bool(changed)


async def record_wrong_code(challenge_hash: str) -> None:
    await _write(
        "UPDATE web_registrations SET attempts_left = attempts_left - 1 WHERE challenge_hash = ?",
        (challenge_hash,),
    )


async def delete_registration(challenge_hash: str) -> None:
    await _write("DELETE FROM web_registrations WHERE challenge_hash = ?", (challenge_hash,))


async def get_web_session(token_hash: str, now: int) -> dict | None:
    return await _one(
        """
        SELECT u.*, a.email, a.mailing_opt_in
          FROM web_sessions s
          JOIN web_accounts a ON a.user_id = s.user_id
          JOIN users u ON u.id = a.user_id
         WHERE s.token_hash = ? AND s.expires_at > ?
        """,
        (token_hash, now),
    )


async def save_web_session(token_hash: str, user_id: int, expires_at: int, now: int, previous: str | None) -> None:
    async with transaction() as db:
        await db.execute("DELETE FROM web_sessions WHERE expires_at <= ? OR token_hash = ?", (now, previous))
        await db.execute(
            "INSERT INTO web_sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (token_hash, user_id, expires_at),
        )


async def delete_web_session(token_hash: str) -> None:
    await _write("DELETE FROM web_sessions WHERE token_hash = ?", (token_hash,))


async def take_auth_attempts(buckets: list[tuple[str, int, int]], now: int) -> bool:
    async with transaction() as db:
        await db.execute("DELETE FROM auth_limits WHERE expires_at <= ?", (now,))
        for key, limit, _ in buckets:
            attempts = await _scalar("SELECT attempts FROM auth_limits WHERE bucket = ?", (key,)) or 0
            if attempts >= limit:
                return False
        await db.executemany(
            """
            INSERT INTO auth_limits (bucket, attempts, expires_at) VALUES (?, 1, ?)
            ON CONFLICT(bucket) DO UPDATE SET attempts = attempts + 1
            """,
            [(key, now + window) for key, _, window in buckets],
        )
    return True


# ---------------------------------------------------------------- categories

async def list_categories(include_hidden: bool = False) -> list[dict]:
    return await _all(
        """
        SELECT c.*,
               (SELECT COUNT(*) FROM products p
                 WHERE p.category_id = c.id AND p.is_deleted = 0) AS products_count
          FROM categories c
         WHERE ? OR c.is_active = 1
         ORDER BY c.sort_order, c.id
        """,
        (int(include_hidden),),
    )


async def get_category(category_id: int) -> dict | None:
    return await _one("SELECT * FROM categories WHERE id = ?", (category_id,))


async def count_categories() -> int:
    return await _scalar("SELECT COUNT(*) FROM categories") or 0


async def add_category(title: str) -> int:
    async with transaction() as db:
        async with db.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM categories") as cur:
            sort_order = (await cur.fetchone())[0]
        cur = await db.execute(
            "INSERT INTO categories (title, sort_order) VALUES (?, ?)", (title, sort_order)
        )
        return cur.lastrowid


async def rename_category(category_id: int, title: str) -> None:
    await _write("UPDATE categories SET title = ? WHERE id = ?", (title, category_id))


async def toggle_category(category_id: int) -> None:
    await _write("UPDATE categories SET is_active = 1 - is_active WHERE id = ?", (category_id,))


async def move_category(category_id: int, direction: int) -> bool:
    """Сдвигает категорию вверх (-1) или вниз (+1). False — сдвигать некуда."""
    async with transaction() as db:
        async with db.execute("SELECT id FROM categories ORDER BY sort_order, id") as cur:
            ids = [r[0] for r in await cur.fetchall()]
        if category_id not in ids:
            return False
        i = ids.index(category_id)
        j = i + direction
        if j < 0 or j >= len(ids):
            return False
        ids[i], ids[j] = ids[j], ids[i]
        await db.executemany(
            "UPDATE categories SET sort_order = ? WHERE id = ?",
            [(pos + 1, cid) for pos, cid in enumerate(ids)],
        )
        return True


# ---------------------------------------------------------------- products

async def list_products(category_id: int, only_available: bool = True) -> list[dict]:
    condition = AVAILABLE_SQL if only_available else "p.is_deleted = 0"
    return await _all(
        f"""
        SELECT p.*, {AVAILABLE_SQL} AS is_available
          FROM products p JOIN categories c ON c.id = p.category_id
         WHERE p.category_id = ? AND {condition}
         ORDER BY p.sort_order, p.id
        """,
        (category_id,),
    )


async def get_product(product_id: int) -> dict | None:
    return await _one(
        f"""
        SELECT p.*, c.title AS category_title, {AVAILABLE_SQL} AS is_available
          FROM products p JOIN categories c ON c.id = p.category_id
         WHERE p.id = ?
        """,
        (product_id,),
    )


async def list_all_products() -> list[dict]:
    return await _all("SELECT * FROM products ORDER BY id")


async def list_catalog_products() -> list[dict]:
    return await _all(
        f"""
        SELECT p.* FROM products p JOIN categories c ON c.id = p.category_id
         WHERE {AVAILABLE_SQL}
         ORDER BY c.sort_order, c.id, p.sort_order, p.id
        """
    )


async def add_product(
    category_id: int,
    title: str,
    description: str,
    price: int,
    weight_g: int | None = None,
    pieces: int | None = None,
    photo_path: str | None = None,
    photo_file_id: str | None = None,
) -> int:
    async with transaction() as db:
        async with db.execute(
            "SELECT COALESCE(MAX(sort_order), 0) + 1 FROM products WHERE category_id = ?",
            (category_id,),
        ) as cur:
            sort_order = (await cur.fetchone())[0]
        cur = await db.execute(
            """
            INSERT INTO products (category_id, title, description, price, weight_g, pieces,
                                  photo_path, photo_file_id, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (category_id, title, description, price, weight_g, pieces,
             photo_path, photo_file_id, sort_order),
        )
        return cur.lastrowid


_PRODUCT_FIELDS = {
    "category_id", "title", "description", "price", "weight_g", "pieces",
    "photo_path", "photo_file_id", "sort_order", "is_active", "in_stop_list",
}


async def update_product(product_id: int, **fields: Any) -> None:
    fields = {k: v for k, v in fields.items() if k in _PRODUCT_FIELDS}
    if not fields:
        return
    sets = ", ".join(f"{k} = ?" for k in fields)
    await _write(f"UPDATE products SET {sets} WHERE id = ?", (*fields.values(), product_id))


async def toggle_product_flag(product_id: int, flag: str) -> None:
    if flag not in {"is_active", "in_stop_list"}:
        raise ValueError(flag)
    await _write(f"UPDATE products SET {flag} = 1 - {flag} WHERE id = ?", (product_id,))


async def delete_product(product_id: int) -> None:
    """Мягкое удаление: блюдо пропадает из меню и корзин, история заказов цела."""
    async with transaction() as db:
        await db.execute("UPDATE products SET is_deleted = 1 WHERE id = ?", (product_id,))
        await db.execute("DELETE FROM cart_items WHERE product_id = ?", (product_id,))


async def set_product_file_id(product_id: int, file_id: str | None) -> None:
    await _write("UPDATE products SET photo_file_id = ? WHERE id = ?", (file_id, product_id))


# ---------------------------------------------------------------- cart

async def get_cart(user_id: int) -> list[dict]:
    """Позиции корзины с актуальными ценами и доступностью."""
    return await _all(
        f"""
        SELECT ci.product_id, ci.qty, p.title, p.price, p.photo_path, p.photo_file_id,
               {AVAILABLE_SQL} AS is_available
          FROM cart_items ci
          JOIN products p ON p.id = ci.product_id
          JOIN categories c ON c.id = p.category_id
         WHERE ci.user_id = ?
         ORDER BY ci.rowid
        """,
        (user_id,),
    )


async def cart_count(user_id: int) -> int:
    return await _scalar("SELECT COUNT(*) FROM cart_items WHERE user_id = ?", (user_id,)) or 0


async def add_to_cart(user_id: int, product_id: int, qty: int) -> None:
    await _write(
        """
        INSERT INTO cart_items (user_id, product_id, qty) VALUES (?, ?, ?)
        ON CONFLICT(user_id, product_id) DO UPDATE SET qty = MIN(qty + excluded.qty, ?)
        """,
        (user_id, product_id, min(qty, MAX_CART_QTY), MAX_CART_QTY),
    )


async def change_cart_qty(user_id: int, product_id: int, delta: int) -> int:
    """Меняет количество, при 0 удаляет позицию. Возвращает новое количество."""
    async with transaction() as db:
        async with db.execute(
            "SELECT qty FROM cart_items WHERE user_id = ? AND product_id = ?",
            (user_id, product_id),
        ) as cur:
            row = await cur.fetchone()
        if not row:
            return 0
        qty = min(row[0] + delta, MAX_CART_QTY)
        if qty <= 0:
            await db.execute(
                "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?", (user_id, product_id)
            )
            return 0
        await db.execute(
            "UPDATE cart_items SET qty = ? WHERE user_id = ? AND product_id = ?",
            (qty, user_id, product_id),
        )
        return qty


async def remove_from_cart(user_id: int, product_ids: Iterable[int]) -> None:
    async with transaction() as db:
        await db.executemany(
            "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?",
            [(user_id, pid) for pid in product_ids],
        )


async def clear_cart(user_id: int) -> None:
    await _write("DELETE FROM cart_items WHERE user_id = ?", (user_id,))


# ---------------------------------------------------------------- orders

async def create_order(user_id: int, order: dict, items: list[dict]) -> int:
    """Сохраняет заказ и состав (цены на момент заказа), очищает корзину."""
    now = now_iso()
    async with transaction() as db:
        cur = await db.execute(
            """
            INSERT INTO orders (user_id, status, delivery_type, name, phone, address, delivery_time,
                                payment, change_from, comment, items_total, delivery_price,
                                discount, total, created_at, updated_at)
            VALUES (?, 'new', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id, order["delivery_type"], order["name"], order["phone"],
                order.get("address"), order["delivery_time"], order["payment"],
                order.get("change_from"), order.get("comment"), order["items_total"],
                order["delivery_price"], order["discount"], order["total"], now, now,
            ),
        )
        order_id = cur.lastrowid
        await db.executemany(
            "INSERT INTO order_items (order_id, product_id, title, price, qty) VALUES (?, ?, ?, ?, ?)",
            [(order_id, i["product_id"], i["title"], i["price"], i["qty"]) for i in items],
        )
        await db.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
        await db.execute(
            "UPDATE users SET name = ?, phone = ?, last_address = COALESCE(?, last_address) WHERE id = ?",
            (order["name"], order["phone"], order.get("address"), user_id),
        )
        return order_id


async def get_order(order_id: int) -> dict | None:
    return await _one("SELECT * FROM orders WHERE id = ?", (order_id,))


async def get_checkout_order(user_id: int, request_id: str) -> int | None:
    return await _scalar(
        "SELECT order_id FROM checkout_requests WHERE user_id = ? AND request_id = ?",
        (user_id, request_id),
    )


async def save_checkout_request(user_id: int, request_id: str, order_id: int) -> None:
    await _write(
        "INSERT INTO checkout_requests (user_id, request_id, order_id) VALUES (?, ?, ?)",
        (user_id, request_id, order_id),
    )


async def get_order_items(order_id: int) -> list[dict]:
    return await _all(
        """
        SELECT oi.*, p.photo_path, p.photo_file_id
          FROM order_items oi LEFT JOIN products p ON p.id = oi.product_id
         WHERE oi.order_id = ?
         ORDER BY oi.id
        """,
        (order_id,),
    )


async def list_user_orders(user_id: int, limit: int = 10) -> list[dict]:
    return await _all(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC LIMIT ?", (user_id, limit)
    )


async def update_order_status(
    order_id: int, status: str, expected: str, cancel_reason: str | None = None
) -> bool:
    """Меняет статус, только если текущий равен expected (защита от двойных нажатий)."""
    _, rowcount = await _write(
        """
        UPDATE orders SET status = ?, cancel_reason = COALESCE(?, cancel_reason), updated_at = ?
         WHERE id = ? AND status = ?
        """,
        (status, cancel_reason, now_iso(), order_id, expected),
    )
    return rowcount > 0


async def set_order_admin_message(order_id: int, message_id: int) -> None:
    await _write("UPDATE orders SET admin_message_id = ? WHERE id = ?", (message_id, order_id))


async def list_orders(kind: str, since_iso: str | None = None, limit: int = 30) -> list[dict]:
    """kind: active — не финальные, new — новые, today — созданные после since_iso."""
    final = ",".join(f"'{s}'" for s in FINAL_STATUSES)
    if kind == "new":
        return await _all("SELECT * FROM orders WHERE status = 'new' ORDER BY id DESC LIMIT ?", (limit,))
    if kind == "today":
        return await _all(
            "SELECT * FROM orders WHERE created_at >= ? ORDER BY id DESC LIMIT ?", (since_iso, limit)
        )
    return await _all(
        f"SELECT * FROM orders WHERE status NOT IN ({final}) ORDER BY id DESC LIMIT ?", (limit,)
    )


async def count_orders(kind: str, since_iso: str | None = None) -> int:
    final = ",".join(f"'{s}'" for s in FINAL_STATUSES)
    if kind == "new":
        return await _scalar("SELECT COUNT(*) FROM orders WHERE status = 'new'") or 0
    if kind == "today":
        return await _scalar("SELECT COUNT(*) FROM orders WHERE created_at >= ?", (since_iso,)) or 0
    return await _scalar(f"SELECT COUNT(*) FROM orders WHERE status NOT IN ({final})") or 0


async def order_stats(since_iso: str) -> dict:
    row = await _one(
        """
        SELECT COUNT(*) AS orders_count,
               COALESCE(SUM(CASE WHEN status = 'done' THEN total END), 0) AS revenue,
               COALESCE(SUM(status = 'done'), 0) AS done_count,
               COALESCE(SUM(status IN ('rejected', 'cancelled')), 0) AS cancelled_count
          FROM orders WHERE created_at >= ?
        """,
        (since_iso,),
    )
    top = await _all(
        """
        SELECT oi.title AS title, SUM(oi.qty) AS qty, SUM(oi.qty * oi.price) AS amount
          FROM order_items oi JOIN orders o ON o.id = oi.order_id
         WHERE o.created_at >= ? AND o.status NOT IN ('rejected', 'cancelled')
         GROUP BY COALESCE(oi.product_id, oi.title)
         ORDER BY qty DESC, amount DESC
         LIMIT 5
        """,
        (since_iso,),
    )
    row["top"] = top
    row["avg_check"] = row["revenue"] // row["done_count"] if row["done_count"] else 0
    return row


# ---------------------------------------------------------------- settings

async def get_settings() -> dict[str, str]:
    rows = await _all("SELECT key, value FROM settings")
    return {r["key"]: r["value"] for r in rows}


async def get_setting(key: str, default: str | None = None) -> str | None:
    value = await _scalar("SELECT value FROM settings WHERE key = ?", (key,))
    return default if value is None else value


async def set_setting(key: str, value: str | None) -> None:
    await _write(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


async def delete_settings_prefix(prefix: str) -> None:
    await _write("DELETE FROM settings WHERE key LIKE ?", (prefix + "%",))


async def insert_default_settings(defaults: dict[str, str]) -> None:
    async with transaction() as db:
        await db.executemany(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", list(defaults.items())
        )
