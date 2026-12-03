import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)

NOTIFICATION_COPY = {
    "order_received": ("Your Somara order was received", "We have received your order."),
    "payment_confirmed": ("Your Somara payment is confirmed", "Your payment has been verified successfully."),
    "payment_review": ("Your Somara payment is under review", "Your payment was verified and requires a fulfillment review."),
    "payment_failed": ("Your Somara payment was unsuccessful", "The payment could not be verified."),
    "confirmed": ("Your Somara order is confirmed", "Your order has been confirmed."),
    "processing": ("Your Somara order is being prepared", "Your order is now being prepared."),
    "dispatched": ("Your Somara order has been dispatched", "Your order has been dispatched."),
    "delivered": ("Your Somara order was delivered", "Your order has been marked as delivered."),
    "cancelled": ("Your Somara order was cancelled", "Your order has been cancelled."),
}


def order_notification_payload(order: Any) -> dict[str, Any]:
    return {
        "customer_name": order.customer_name,
        "customer_email": order.customer_email,
        "reference": order.reference,
        "items": [
            {
                "name": item.product_name,
                "size_ml": item.size_ml,
                "quantity": item.quantity,
                "unit_price_ngn": str(item.unit_price_ngn),
                "line_total_ngn": str(item.line_total_ngn),
            }
            for item in order.items
        ],
        "subtotal_ngn": str(order.subtotal_ngn),
        "delivery_fee_ngn": str(order.delivery_fee_ngn),
        "total_ngn": str(order.total_ngn),
        "delivery_state": order.delivery_state,
        "delivery_city": order.delivery_city,
        "delivery_address": order.delivery_address,
        "payment_status": order.payment_status,
        "order_status": order.order_status,
    }


def _email_content(notification: dict[str, Any], description: str) -> str:
    lines = [
        "SOMARA FRAGRANCES",
        "",
        f"Hello {notification['customer_name']},",
        description,
        "",
        f"Order number: {notification['reference']}",
        "",
        "ITEMS",
    ]
    for item in notification["items"]:
        size = f" · {item['size_ml']} ml" if item["size_ml"] else ""
        lines.append(
            f"- {item['name']}{size} · Qty {item['quantity']} · "
            f"NGN {item['unit_price_ngn']} each · NGN {item['line_total_ngn']}"
        )
    location = ", ".join(
        value for value in (notification["delivery_city"], notification["delivery_state"]) if value
    )
    lines.extend(
        [
            "",
            f"Subtotal: NGN {notification['subtotal_ngn']}",
            f"Delivery: NGN {notification['delivery_fee_ngn']}",
            f"Order total: NGN {notification['total_ngn']}",
            "",
            "DELIVERY",
            location or "Delivery location on file",
            notification["delivery_address"],
            "",
            f"Payment status: {notification['payment_status']}",
            f"Order status: {notification['order_status']}",
            "",
            "Thank you for choosing Somara Fragrances.",
        ]
    )
    return "\n".join(lines)


def send_order_notification(notification: dict[str, Any], event: str) -> None:
    copy = NOTIFICATION_COPY.get(event)
    if not copy:
        logger.error("Email notification skipped: unknown event %s", event)
        return

    subject, description = copy
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from_email or "Somara Fragrances"
    message["To"] = notification["customer_email"]
    message.set_content(_email_content(notification, description))

    reference = notification["reference"]
    if settings.email_delivery_mode == "preview":
        logger.info(
            "Email preview generated (not sent): event=%s, reference=%s, item_count=%s, total_ngn=%s",
            event,
            reference,
            len(notification["items"]),
            notification["total_ngn"],
        )
        return
    if settings.email_delivery_mode != "smtp":
        logger.error("Email notification skipped: invalid EMAIL_DELIVERY_MODE")
        return
    if not settings.smtp_host or not settings.smtp_from_email:
        logger.warning(
            "Email notification skipped: SMTP is not configured (event=%s, reference=%s)",
            event,
            reference,
        )
        return

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            server.ehlo()
            if settings.smtp_use_starttls:
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password or "")
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        logger.error(
            "Email notification failed (event=%s, reference=%s, error=%s)",
            event,
            reference,
            type(exc).__name__,
        )
