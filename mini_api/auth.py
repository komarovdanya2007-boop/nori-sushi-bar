"""Регистрация, подтверждение email и веб-сессии."""

import asyncio
import hashlib
import hmac
import re
import secrets
import time
from ipaddress import ip_address

from aiohttp import web

import config
from db import database, repo
from mini_api.common import APIError, json_body, response, text_field
from mini_api.mail import MAILER, MailDeliveryError

routes = web.RouteTableDef()
DEMO = web.AppKey("demo", bool)
DEMO_ADMIN_EMAIL = "admin@nori.test"
PASSWORD_WORKERS = web.AppKey("password_workers", asyncio.Semaphore)
SESSION_COOKIE = "nori_session"
SESSION_LIFETIME = 7 * 24 * 60 * 60
REGISTRATION_LIFETIME = 30 * 60
CODE_LIFETIME = 10 * 60
CODE_COOLDOWN = 60
CODE_ATTEMPTS = 5
RATE_WINDOW = 15 * 60

TOKEN_FORMAT = re.compile(r"[A-Za-z0-9_-]{43}")
EMAIL_LOCAL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_\x60{}|~-]+")
EMAIL_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
LOGIN_ERROR = "Проверьте почту и пароль."


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def normalize_email(value: object) -> str:
    message = "Укажите действующий адрес электронной почты."
    email = text_field(value, 3, 254, message)
    local, separator, domain = email.rpartition("@")
    try:
        domain = domain.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise APIError(400, message) from exc
    labels = domain.split(".")
    if (
        not separator or not EMAIL_LOCAL.fullmatch(local) or len(local) > 64
        or local.startswith(".") or local.endswith(".") or ".." in local
        or len(labels) < 2 or not all(EMAIL_LABEL.fullmatch(label) for label in labels)
        or len(local) + len(domain) + 1 > 254
    ):
        raise APIError(400, message)
    return local.casefold() + "@" + domain


def password_field(value: object, *, registering: bool = False) -> str:
    if not isinstance(value, str) or not (12 if registering else 1) <= len(value) <= 128 or "\x00" in value:
        raise APIError(400, "Введите пароль от 12 до 128 символов." if registering else LOGIN_ERROR)
    return value


def password_digest(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024**2, dklen=32,
    )


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt${salt.hex()}${password_digest(password, salt).hex()}"


def matches_password(password: str, saved: str | None) -> bool:
    # Неизвестный адрес проходит такой же расчёт, как существующий аккаунт.
    if saved is not None:
        _, salt, expected = saved.split("$")
        expected_bytes = bytes.fromhex(expected)
        salt_bytes = bytes.fromhex(salt)
    else:
        expected_bytes, salt_bytes = bytes(32), bytes(16)
    matched = hmac.compare_digest(password_digest(password, salt_bytes), expected_bytes)
    return saved is not None and matched


def code_digest(token: str, code: str) -> str:
    return hmac.digest(token.encode("ascii"), code.encode("ascii"), "sha256").hex()


def make_code(token: str, now: int) -> tuple[str, dict]:
    code = f"{secrets.randbelow(1_000_000):06d}"
    return code, {
        "code_hash": code_digest(token, code),
        "expires_at": now + CODE_LIFETIME,
        "resend_at": now + CODE_COOLDOWN,
        "attempts_left": CODE_ATTEMPTS,
    }


def demo_preview(request: web.Request) -> bool:
    return request.app[DEMO] and request.remote == "127.0.0.1" and request.headers.get("X-Sushi-Demo") == "1"


def client_ip(request: web.Request) -> str:
    peer = request.remote or ""
    if peer == "127.0.0.1":
        peer = request.headers.get("X-Sushi-Client-IP", peer)
    try:
        return str(ip_address(peer))
    except ValueError:
        return "unknown"


async def rate_limit(
    request: web.Request, action: str, *, per_ip: int, email: str | None = None, per_email: int = 0,
) -> None:
    buckets = [(digest(f"{action}:ip:{client_ip(request)}"), per_ip, RATE_WINDOW)]
    if email:
        buckets.append((digest(f"{action}:email:{email}"), per_email, RATE_WINDOW))
    if not await repo.take_auth_attempts(buckets, int(time.time())):
        raise APIError(429, "Слишком много попыток. Попробуйте через несколько минут.")


def session_key(request: web.Request) -> str | None:
    token = request.cookies.get(SESSION_COOKIE, "")
    return digest(token) if TOKEN_FORMAT.fullmatch(token) else None


async def identity(request: web.Request, *, admin: bool = False) -> dict:
    key = session_key(request)
    user = await repo.get_web_session(key, int(time.time())) if key else None
    if not user:
        raise APIError(401, "Войдите в аккаунт, чтобы продолжить.")
    if request.app[DEMO]:
        is_admin = user["email"] == DEMO_ADMIN_EMAIL
    else:
        is_admin = user["email"] in config.ADMIN_EMAILS
    if admin and not is_admin:
        raise APIError(403, "Этот раздел доступен сотрудникам.")
    return {**user, "is_admin": is_admin}


def set_session_cookie(request: web.Request, reply: web.Response, token: str, max_age: int) -> None:
    reply.set_cookie(
        SESSION_COOKIE, token, max_age=max_age, path="/", httponly=True, samesite="Lax",
        secure=not demo_preview(request),
    )


async def open_session(request: web.Request, uid: int, *, created: bool = False) -> web.Response:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    await repo.save_web_session(digest(token), uid, now + SESSION_LIFETIME, now, session_key(request))
    reply = response({"authenticated": True, "created": created}, status=201 if created else 200)
    set_session_cookie(request, reply, token, SESSION_LIFETIME)
    return reply


def require_mailer(request: web.Request) -> None:
    if not demo_preview(request) and not request.app[MAILER]:
        raise APIError(503, "Отправка кодов сейчас недоступна. Попробуйте позже.")


async def deliver_code(request: web.Request, email: str, code: str) -> None:
    if demo_preview(request):
        return
    try:
        await request.app[MAILER].send(
            email, "Код подтверждения Nori",
            f"Ваш код подтверждения для регистрации на сайте Nori: {code}.\n"
            "Код действует 10 минут. Если вы не запрашивали код, проигнорируйте письмо.",
        )
    except MailDeliveryError as exc:
        raise APIError(503, "Письмо не отправилось. Попробуйте запросить код ещё раз.") from exc


def challenge_response(
    request: web.Request, token: str, email: str, code: str, values: dict,
) -> web.Response:
    now = int(time.time())
    result = {
        "challenge": token,
        "email": email,
        "resend_in": max(0, values["resend_at"] - now),
    }
    if demo_preview(request):
        result["demo_code"] = code
    return response(result, status=202)


def challenge_token(data: dict) -> str:
    value = data.get("challenge")
    if not isinstance(value, str) or not TOKEN_FORMAT.fullmatch(value):
        raise APIError(400, "Начните регистрацию заново.")
    return value


async def pending_registration(key: str, now: int) -> dict:
    pending = await repo.get_registration(key)
    if not pending or pending["created_at"] + REGISTRATION_LIFETIME <= now:
        raise APIError(410, "Регистрация истекла. Заполните форму заново.")
    return pending


@routes.post("/api/auth/register")
async def register(request: web.Request) -> web.Response:
    data = await json_body(request)
    email = normalize_email(data.get("email"))
    name = text_field(data.get("name"), 1, 50, "Имя должно содержать от 1 до 50 символов.")
    password = password_field(data.get("password"), registering=True)
    require_mailer(request)
    await rate_limit(request, "code", per_ip=30, email=email, per_email=5)
    async with request.app[PASSWORD_WORKERS]:
        hashed = await asyncio.to_thread(hash_password, password)
    token = secrets.token_urlsafe(32)
    key = digest(token)
    now = int(time.time())
    code, values = make_code(token, now)
    await repo.save_registration({
        "challenge_hash": key, "name": name, "email": email, "password_hash": hashed, "created_at": now, **values,
    }, prune_before=now - REGISTRATION_LIFETIME)
    try:
        await deliver_code(request, email, code)
    except APIError:
        await repo.delete_registration(key)
        raise
    return challenge_response(request, token, email, code, values)


@routes.post("/api/auth/resend")
async def resend(request: web.Request) -> web.Response:
    token = challenge_token(await json_body(request))
    key = digest(token)
    require_mailer(request)
    now = int(time.time())
    pending = await pending_registration(key, now)
    if pending["resend_at"] > now:
        raise APIError(429, "Подождите минуту между запросами кода.")
    await rate_limit(request, "code", per_ip=30, email=pending["email"], per_email=5)
    code, values = make_code(token, int(time.time()))
    while values["code_hash"] == pending["code_hash"]:
        code, values = make_code(token, int(time.time()))
    if not await repo.change_registration_code(key, pending["code_hash"], values):
        raise APIError(409, "Запрос уже обработан. Проверьте последнее письмо.")
    try:
        await deliver_code(request, pending["email"], code)
    except APIError:
        await repo.change_registration_code(key, values["code_hash"], pending)
        raise
    return challenge_response(request, token, pending["email"], code, values)


@routes.post("/api/auth/verify")
async def verify(request: web.Request) -> web.Response:
    data = await json_body(request)
    token = challenge_token(data)
    code = data.get("code")
    if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
        raise APIError(400, "Введите шесть цифр из письма.")
    await rate_limit(request, "verify", per_ip=60)
    key = digest(token)
    now = int(time.time())
    async with database.transaction():
        pending = await pending_registration(key, now)
        if pending["expires_at"] <= now:
            raise APIError(410, "Срок действия кода истёк. Запросите новый.")
        if pending["attempts_left"] <= 0:
            raise APIError(429, "Попытки закончились. Запросите новый код.")
        if hmac.compare_digest(code_digest(token, code), pending["code_hash"]):
            await repo.delete_registration(key)
            if await repo.account_by_email(pending["email"]):
                return response({"authenticated": False, "created": False})
            uid = await repo.create_web_account(pending["name"], pending["email"], pending["password_hash"])
            return await open_session(request, uid, created=True)
        await repo.record_wrong_code(key)
    raise APIError(400, "Код не подошёл. Проверьте цифры и попробуйте ещё раз.")


@routes.post("/api/auth/login")
async def login(request: web.Request) -> web.Response:
    data = await json_body(request)
    email = normalize_email(data.get("email"))
    password = password_field(data.get("password"))
    await rate_limit(request, "login", per_ip=60, email=email, per_email=10)
    account = await repo.account_by_email(email)
    async with request.app[PASSWORD_WORKERS]:
        matches = await asyncio.to_thread(matches_password, password, account["password_hash"] if account else None)
    if not matches or not account:
        raise APIError(401, LOGIN_ERROR)
    return await open_session(request, account["user_id"])


@routes.post("/api/auth/logout")
async def logout(request: web.Request) -> web.Response:
    key = session_key(request)
    if key:
        await repo.delete_web_session(key)
    reply = response({"authenticated": False})
    set_session_cookie(request, reply, "", 0)
    return reply


@routes.patch("/api/account")
async def account_preferences(request: web.Request) -> web.Response:
    user = await identity(request)
    data = await json_body(request)
    enabled = data.get("mailing_opt_in")
    if type(enabled) is not bool:
        raise APIError(400, "Выберите, хотите ли вы получать новости.")
    await repo.set_mailing_opt_in(user["id"], enabled)
    return response({"mailing_opt_in": enabled})
