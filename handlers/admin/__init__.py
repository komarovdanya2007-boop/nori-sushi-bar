"""Админ-часть: заявки, блюда, категории, статистика, рассылка, настройки."""
from aiogram import Router

from handlers.admin import categories, mailing, orders, panel, products, service, settings, stats
from middlewares.admin import AdminOnlyMiddleware


def get_router() -> Router:
    router = Router(name="admin")
    # Все кнопки и команды админки — только для ADMIN_IDS
    router.message.middleware(AdminOnlyMiddleware())
    router.callback_query.middleware(AdminOnlyMiddleware())
    router.include_routers(
        orders.router,
        panel.router,
        service.router,
        products.router,
        categories.router,
        stats.router,
        mailing.router,
        settings.router,
    )
    return router
