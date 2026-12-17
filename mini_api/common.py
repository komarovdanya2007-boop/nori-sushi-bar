"""Проверка данных на границе HTTP."""

import json
from uuid import UUID

from aiohttp import web


class APIError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


async def json_body(request: web.Request) -> dict:
    if request.content_type != "application/json":
        raise APIError(415, "Ожидаются данные в формате JSON.")
    try:
        data = await request.json()
    except (ValueError, UnicodeError) as exc:
        raise APIError(400, "Не удалось прочитать данные.") from exc
    if not isinstance(data, dict):
        raise APIError(400, "Не удалось прочитать данные.")
    return data


def text_field(value: object, minimum: int, maximum: int, message: str) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not minimum <= len(text) <= maximum or "\x00" in text:
        raise APIError(400, message)
    return text


def number_field(value: object, minimum: int, maximum: int, message: str) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise APIError(400, message)
    return value


def request_id(value: object) -> str:
    if not isinstance(value, str) or len(value) != 36:
        raise APIError(400, "Обновите страницу и повторите действие.")
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise APIError(400, "Обновите страницу и повторите действие.") from exc


def path_id(request: web.Request) -> int:
    return number_field(int(request.match_info["id"]), 1, 2**53 - 1, "Неверный номер.")


def response(data: dict, status: int = 200) -> web.Response:
    return web.json_response(data, status=status, dumps=lambda value: json.dumps(value, ensure_ascii=False))
