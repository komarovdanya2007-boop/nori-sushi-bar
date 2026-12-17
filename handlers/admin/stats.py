"""Статистика за сегодня / 7 / 30 дней."""
from aiogram import F, Router
from aiogram.types import CallbackQuery

import texts as T
from db import repo
from keyboards import admin as akb
from keyboards.callbacks import Adm, AdmStats
from utils.format import since_iso
from utils.media import show_text

router = Router(name="admin_stats")


async def _show(callback: CallbackQuery, days: int) -> None:
    stats = await repo.order_stats(since_iso(days))
    await show_text(callback, T.admin_stats(days, stats), akb.stats())
    await callback.answer()


@router.callback_query(Adm.filter(F.s == "stats"))
async def stats_today(callback: CallbackQuery) -> None:
    await _show(callback, 1)


@router.callback_query(AdmStats.filter())
async def stats_period(callback: CallbackQuery, callback_data: AdmStats) -> None:
    await _show(callback, callback_data.days if callback_data.days in (1, 7, 30) else 1)
