"""Состояния FSM админки."""
from aiogram.fsm.state import State, StatesGroup


class AdminReason(StatesGroup):
    text = State()  # своя причина отказа/отмены


class AdminEdit(StatesGroup):
    value = State()  # новое значение поля блюда


class AdminAdd(StatesGroup):
    title = State()
    description = State()
    price = State()
    weight_g = State()
    pieces = State()
    photo = State()


class AdminCategory(StatesGroup):
    add = State()
    rename = State()


class AdminMail(StatesGroup):
    content = State()
    confirm = State()


class AdminSetting(StatesGroup):
    value = State()


class AdminService(StatesGroup):
    emoji = State()
