"""CallbackData-фабрики. Итоговая строка всегда короче 64 байт."""
from aiogram.filters.callback_data import CallbackData


# ---------------------------------------------------------------- клиент

class Nav(CallbackData, prefix="nav"):
    to: str  # home | menu | cart | orders | about


class Cat(CallbackData, prefix="cat"):
    id: int


class Prod(CallbackData, prefix="p"):
    id: int
    qty: int = 1
    a: str = "show"  # show | dec | inc | qty | add


class Cart(CallbackData, prefix="cart"):
    a: str  # dec | inc | item | del | clear | checkout
    pid: int = 0


class Co(CallbackData, prefix="co"):
    """Шаги оформления заказа."""
    a: str
    v: str = ""


class MyOrd(CallbackData, prefix="mo"):
    a: str  # open | photos | repeat | cancel | cancel_yes
    id: int = 0


# ---------------------------------------------------------------- админ

class Adm(CallbackData, prefix="adm"):
    s: str  # panel | orders | products | add | cats | stats | mail | settings


class AdmOrders(CallbackData, prefix="aol"):
    kind: str  # active | new | today


class AdmOpen(CallbackData, prefix="aoo"):
    id: int


class AdmStatus(CallbackData, prefix="ast"):
    id: int
    to: str


class AdmReason(CallbackData, prefix="arn"):
    id: int
    to: str
    r: int  # индекс причины, -1 — свой текст, -2 — назад


class AdmProd(CallbackData, prefix="apr"):
    a: str
    id: int = 0
    v: str = ""


class AdmCat(CallbackData, prefix="act"):
    a: str
    id: int = 0


class AdmSet(CallbackData, prefix="aset"):
    key: str


class AdmStats(CallbackData, prefix="asts"):
    days: int


class AdmMail(CallbackData, prefix="am"):
    a: str  # send | edit
