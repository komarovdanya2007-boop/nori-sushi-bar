"""Почтовые уведомления о заказах и рассылки по подписке."""

import asyncio
import logging
from collections.abc import Coroutine

from aiohttp import web

import config
import texts as T
from db import repo
from mini_api.common import APIError
from mini_api.mail import Attachment, MailDeliveryError, Mailer
from utils.format import price

log = logging.getLogger(__name__)


class Notifications:
    def __init__(self, mailer: Mailer | None, demo: bool):
        self.mailer = mailer
        self.demo = demo
        self.jobs: set[asyncio.Task] = set()
        self.mailing: dict | None = None

    def start(self, job: Coroutine) -> None:
        task = asyncio.create_task(job)
        self.jobs.add(task)
        task.add_done_callback(self.finish)

    def finish(self, task: asyncio.Task) -> None:
        self.jobs.discard(task)
        if not task.cancelled() and task.exception() is not None:
            log.error("Ошибка фоновой отправки писем (%s)", type(task.exception()).__name__)

    async def close(self) -> None:
        for task in self.jobs:
            task.cancel()
        await asyncio.gather(*self.jobs, return_exceptions=True)

    async def send(
        self, email: str, subject: str, text: str, photo: Attachment | None = None,
    ) -> bool:
        if not self.mailer:
            return False
        try:
            await self.mailer.send(email, subject, text, photo)
        except MailDeliveryError:
            return False
        return True

    async def new_order(self, order_id: int, user_id: int, total: int, delivery_type: str) -> None:
        if not self.mailer:
            return
        method = "Доставка" if delivery_type == "delivery" else "Самовывоз"
        await self.to_client(user_id, order_id, f"Заказ №{order_id} оформлен. Сумма {price(total)}.")
        await self.to_staff(order_id, f"Новый заказ №{order_id}\n{method} · {price(total)}")

    async def status(self, order: dict) -> None:
        if not self.mailer:
            return
        message = f"Заказ №{order['id']} · {T.status_title(order)}"
        if order["cancel_reason"]:
            message += f"\n{order['cancel_reason']}"
        await self.to_client(order["user_id"], order["id"], message)

    async def cancelled(self, order_id: int) -> None:
        if self.mailer:
            await self.to_staff(order_id, f"Клиент отменил заказ №{order_id}.")

    async def to_client(self, user_id: int, order_id: int, text: str) -> None:
        email = await repo.account_email(user_id)
        if email:
            if config.SITE_URL:
                text += f"\n\nЗаказ: {config.SITE_URL}/orders/{order_id}"
            await self.send(email, f"Заказ №{order_id} · Nori", text)

    async def to_staff(self, order_id: int, text: str) -> None:
        if config.SITE_URL:
            text += f"\n\nЗаявка: {config.SITE_URL}/admin/orders/{order_id}"
        for email in config.ADMIN_EMAILS:
            await self.send(email, f"Заявка №{order_id} · Nori", text)

    def start_mailing(self, key: str, text: str, photo: Attachment | None, recipients: list[str]) -> dict:
        if self.mailing and self.mailing["id"] == key:
            return self.mailing
        if self.mailing and self.mailing["running"]:
            raise APIError(409, "Предыдущая рассылка ещё выполняется.")
        if not self.mailer and not self.demo:
            raise APIError(503, "Рассылку можно отправлять после подключения почты.")
        self.mailing = {
            "id": key, "total": len(recipients), "delivered": 0, "failed": 0, "running": True,
            "demo": self.demo,
        }
        self.start(self.send_mailing(self.mailing, text, photo, recipients))
        return self.mailing

    async def send_mailing(self, report: dict, text: str, photo: Attachment | None, recipients: list[str]) -> None:
        text += "\n\nПодпиской можно управлять в аккаунте Nori."
        if config.SITE_URL:
            text += f"\n{config.SITE_URL}/account"
        try:
            for email in recipients:
                delivered = self.demo or await self.send(email, "Новости Nori", text, photo)
                report["delivered" if delivered else "failed"] += 1
        finally:
            report["running"] = False


MESSAGES = web.AppKey("messages", Notifications)
