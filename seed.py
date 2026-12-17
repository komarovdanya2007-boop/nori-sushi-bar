"""Стартовое меню (раздел 6 ТЗ) и настройки по умолчанию."""
import logging

import config
from db import repo
from db.database import transaction

log = logging.getLogger(__name__)

CATEGORIES = ["Роллы", "Суши", "Сеты", "Горячее и напитки"]

PRODUCTS = [
    {
        "file": "philadelphia.jpg", "title": "Филадельфия", "category": "Роллы",
        "weight_g": 260, "pieces": 8, "price": 590,
        "description": "Классический ролл в нежном слайсе лосося со сливочным сыром и свежим огурцом.",
    },
    {
        "file": "california.jpg", "title": "Калифорния", "category": "Роллы",
        "weight_g": 240, "pieces": 8, "price": 490,
        "description": "Ролл в оранжевой икре тобико с крабом, авокадо, огурцом и сливочным сыром.",
    },
    {
        "file": "baked_salmon.jpg", "title": "Запечённый с лососем", "category": "Роллы",
        "weight_g": 280, "pieces": 8, "price": 560,
        "description": "Тёплый ролл под румяной шапкой из лосося, с соусом унаги и кунжутом. "
                       "Внутри — краб, огурец и сливочный сыр.",
    },
    {
        "file": "nigiri_salmon.jpg", "title": "Нигири лосось", "category": "Суши",
        "weight_g": 40, "pieces": 2, "price": 190,
        "description": "Охлаждённый лосось на подушке из риса для суши.",
    },
    {
        "file": "gunkan_tobiko.jpg", "title": "Гункан тобико", "category": "Суши",
        "weight_g": 40, "pieces": 2, "price": 210,
        "description": "Рис в листе нори с хрустящей икрой летучей рыбы тобико.",
    },
    {
        "file": "set_classic.jpg", "title": "Сет «Классика»", "category": "Сеты",
        "weight_g": 750, "pieces": 28, "price": 1490,
        "description": "Филадельфия, Калифорния, ролл с угрём и ролл с тунцом — "
                       "любимые вкусы на одной доске.",
    },
    {
        "file": "set_party.jpg", "title": "Сет «Большая компания»", "category": "Сеты",
        "weight_g": 1800, "pieces": 60, "price": 3690,
        "description": "Запечённые и классические роллы, маки, нигири с лососем, тунцом, креветкой "
                       "и угрём, гунканы с икрой — хватит на большую компанию.",
    },
    {
        "file": "miso.jpg", "title": "Мисо-суп", "category": "Горячее и напитки",
        "weight_g": 300, "pieces": None, "price": 250,
        "description": "Японский суп на пасте мисо с тофу, водорослями вакаме и зелёным луком. "
                       "Порция 300 мл.",
    },
    {
        "file": "udon_chicken.jpg", "title": "Удон с курицей", "category": "Горячее и напитки",
        "weight_g": 320, "pieces": None, "price": 420,
        "description": "Пшеничная лапша удон, обжаренная с курицей, брокколи, болгарским перцем "
                       "и морковью в соусе терияки, с кунжутом.",
    },
    {
        "file": "mochi.jpg", "title": "Моти", "category": "Горячее и напитки",
        "weight_g": None, "pieces": 3, "price": 290,
        "description": "Японский десерт из рисового теста: клубника, матча и ваниль.",
    },
]

# Настройки, которые админ меняет в /admin → Настройки
DEFAULT_SETTINGS = {
    "accepting_orders": "1",
    "work_from": "10:00",
    "work_to": "23:00",
    "min_order": "800",
    "delivery_price": "200",
    "free_delivery_from": "2000",
    "pickup_discount": "10",
    "cafe_address": "г. Москва, ул. Пушкина, 10",
    "cafe_phone": "+7 900 000-00-00",
    "delivery_zone": "В пределах 5 км от заведения",
}


async def seed() -> None:
    """Добавляет недостающие настройки и стартовое меню, если категорий нет."""
    await repo.insert_default_settings(DEFAULT_SETTINGS)
    if await repo.count_categories():
        return

    products_dir = config.MEDIA_DIR / "products"
    async with transaction() as db:
        category_ids = {}
        for pos, title in enumerate(CATEGORIES, start=1):
            cur = await db.execute(
                "INSERT INTO categories (title, sort_order) VALUES (?, ?)", (title, pos)
            )
            category_ids[title] = cur.lastrowid

        for pos, p in enumerate(PRODUCTS, start=1):
            if not (products_dir / p["file"]).exists():
                log.warning("Нет фото %s для «%s» — будет заглушка", p["file"], p["title"])
            await db.execute(
                """
                INSERT INTO products (category_id, title, description, price, weight_g, pieces,
                                      photo_path, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    category_ids[p["category"]], p["title"], p["description"], p["price"],
                    p["weight_g"], p["pieces"], f"media/products/{p['file']}", pos,
                ),
            )
    log.info("Стартовое меню добавлено: %d категорий, %d блюд", len(CATEGORIES), len(PRODUCTS))
