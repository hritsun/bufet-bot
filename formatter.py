from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

KYIV = ZoneInfo("Europe/Kyiv")


def _short_number(order: dict) -> str:
    ocn = order.get("order_client_number")
    if ocn is None:
        return str(order.get("id", "?"))
    return str(ocn)[-3:]


def _parse_kyiv_time(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=KYIV)
    except (ValueError, TypeError):
        return None


def _format_payment(status: str | None) -> str:
    if status == "Online":
        return "\U0001f4b3 Оплачено онлайн"
    if status == "Cash":
        return "\U0001f4b5 Готівкою на місці"
    return status or "невідомо"


def _most_expensive_product(order: dict) -> dict | None:
    products = order.get("products") or []
    if not products:
        return None
    best = max(products, key=lambda p: float(p.get("price", 0)))
    return best.get("product")


def format_new_order(order: dict) -> tuple[str, str | None, list[dict] | None]:
    """Returns (html_text, image_url_or_none, inline_buttons_data)."""
    num = _short_number(order)
    org = order.get("organization") or {}
    address = escape(org.get("address", ""))
    total = order.get("total_price", "0")
    try:
        total_int = int(float(total))
    except (ValueError, TypeError):
        total_int = total
    payment = _format_payment(order.get("payment_status"))

    lines = [f"\U0001f354 <b>Замовлення №{num}</b>"]
    if address:
        lines.append(f"\U0001f4cd {address}")
    lines.append(f"{payment} — <b>{total_int}\u20b4</b>")
    lines.append("")

    products = order.get("products") or []
    if products:
        lines.append("<b>Склад:</b>")
        for item in products:
            prod = item.get("product") or {}
            name = escape(prod.get("name", "?"))
            price = item.get("price", "0")
            try:
                price_int = int(float(price))
            except (ValueError, TypeError):
                price_int = price
            qty = item.get("quantity", 1)
            prefix = f"{qty}x " if qty and qty > 1 else ""
            lines.append(f"- {prefix}{name} — {price_int}\u20b4")

    ts = order.get("timestamps") or {}
    complete_before = _parse_kyiv_time(ts.get("complete_before"))
    if complete_before:
        lines.append("")
        lines.append(
            f"\u23f1 Готовність до: <b>{complete_before.strftime('%H:%M')}</b>"
        )

    status = order.get("order_status", "")
    if status == "CookingStarted":
        lines.append("\U0001f525 Готується...")
    elif status == "Closed":
        lines.append("\u2714\ufe0f Закрито")
    elif status == "Cancelled":
        lines.append("\u274c Скасовано")
    else:
        lines.append(f"\U0001f4cb Статус: {escape(status)}")

    text = "\n".join(lines)

    best_product = _most_expensive_product(order)
    image_url = None
    if best_product:
        image_url = best_product.get("image_url") or None

    buttons = []
    phone = org.get("phone")
    if phone:
        buttons.append({"text": "\U0001f4de Зателефонувати", "url": f"tel:{phone}"})
    google_link = org.get("google_link")
    if google_link:
        buttons.append({"text": "\U0001f5fa На карті", "url": google_link})

    return text, image_url, buttons if buttons else None


def format_cooking_completed(order: dict) -> str:
    num = _short_number(order)
    org = order.get("organization") or {}
    address = escape(org.get("address", ""))
    lines = [f"\u2705 <b>Замовлення №{num} готове!</b>"]
    if address:
        lines.append(f"\U0001f4cd {address}")
    lines.append("\U0001f37d Можна забирати")
    return "\n".join(lines)


def format_sended(order: dict) -> str:
    num = _short_number(order)
    return f"\U0001f4e6 <b>Замовлення №{num} видано</b>\nСмачного! \U0001f355"


def format_delivered(order: dict) -> str:
    num = _short_number(order)
    return f"\U0001f4e6 <b>Замовлення №{num} видано</b>\nСмачного! \U0001f355"


def format_cancelled(order: dict) -> str:
    num = _short_number(order)
    comment = order.get("cancel_comment") or "не вказано"
    return f"\u274c <b>Замовлення №{num} скасовано</b>\nПричина: {escape(comment)}"


def format_closed(order: dict) -> str:
    num = _short_number(order)
    return f"\u2714\ufe0f Замовлення №{num} закрито"


def format_status_list(tracked_orders: list[dict]) -> str:
    if not tracked_orders:
        return "У тебе немає активних замовлень."
    lines = ["<b>Активні замовлення:</b>", ""]
    for t in tracked_orders:
        oid = t.get("bufet_order_id", "?")
        status = t.get("last_status", "невідомо")
        lines.append(f"• Замовлення #{oid} — {escape(status)}")
    return "\n".join(lines)
