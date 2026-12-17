"""Переходы статусов заказа."""

TRANSITIONS = {
    "new": ["accepted", "rejected"],
    "accepted": ["cooking", "cancelled"],
    "cooking": ["delivering", "ready"],
    "delivering": ["done"],
    "ready": ["done"],
}


def allowed_targets(order: dict) -> list[str]:
    if order["status"] == "cooking":
        return ["delivering"] if order["delivery_type"] == "delivery" else ["ready"]
    return TRANSITIONS.get(order["status"], [])
