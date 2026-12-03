import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from urllib.parse import quote, urlparse

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import (
    DeliveryZone,
    Order,
    OrderItem,
    OrderStatusHistory,
    PaymentWebhookEvent,
    Product,
    StockMovement,
)
from app.notifications import order_notification_payload, send_order_notification
from app.schemas import (
    OrderCreate,
    OrderOut,
    OrderQuoteOut,
    OrderQuoteRequest,
    PaymentInitOut,
    QuizAnswers,
    TrackingRequest,
    TrackingOut,
)

router = APIRouter(prefix="/orders", tags=["Orders"])
paystack_router = APIRouter(prefix="/payments", tags=["Payments"])
logger = logging.getLogger(__name__)
PAYSTACK_REFERENCE_PATTERN = re.compile(r"SOM-P-[A-F0-9]{24}")


def _reservation_expired(order: Order) -> bool:
    expires_at = order.reservation_expires_at
    if not expires_at:
        return False
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= datetime.now(timezone.utc)


def _release_reservation(db: Session, order: Order) -> None:
    if order.payment_status == "paid" or not order.reservation_expires_at:
        return
    for item in sorted(order.items, key=lambda order_item: order_item.product_id):
        product = db.query(Product).filter(Product.id == item.product_id).with_for_update().first()
        if product:
            _, _, reserved_field = _size_fields(product, item.size_ml or product.size_ml)
            setattr(product, reserved_field, max(0, getattr(product, reserved_field) - item.quantity))
    order.reservation_expires_at = None


def _size_fields(product: Product, size_ml: int) -> tuple[str, str, str]:
    if size_ml == 10 and product.price_10ml_ngn is not None:
        return "price_10ml_ngn", "stock_10ml_quantity", "reserved_10ml_quantity"
    if size_ml == product.size_ml:
        return "price_ngn", "stock_quantity", "reserved_quantity"
    raise HTTPException(status_code=422, detail=f"{size_ml} ml size is unavailable for {product.name}")


def _product_size(item, product: Product) -> int:
    size_ml = item.size_ml or product.size_ml
    _size_fields(product, size_ml)
    return size_ml


def _expire_reservations(db: Session) -> None:
    now = datetime.now(timezone.utc)
    expired = (
        db.query(Order)
        .filter(
            Order.payment_status == "unpaid",
            Order.reservation_expires_at.is_not(None),
            Order.reservation_expires_at <= now,
        )
        .with_for_update()
        .all()
    )
    for order in expired:
        _release_reservation(db, order)
        order.payment_status = "expired"


def _matching_zone(db: Session, state: str, city: str | None) -> DeliveryZone:
    normalized_state = state.strip().casefold()
    normalized_city = city.strip().casefold() if city else None
    zones = (
        db.query(DeliveryZone)
        .filter(DeliveryZone.is_active.is_(True))
        .all()
    )
    matches = [
        zone for zone in zones
        if zone.state.casefold() == normalized_state
        and (zone.city is None or zone.city.casefold() == normalized_city)
    ]
    if not matches:
        raise HTTPException(status_code=422, detail="Delivery is not configured for this location")
    return max(matches, key=lambda zone: int(zone.city is not None))


def _paystack_request(method: str, path: str, *, mode: str | None = None, **kwargs):
    secret_key, _, _ = settings.paystack_configuration(mode)
    if not secret_key:
        raise HTTPException(status_code=503, detail="Online payments are not configured")
    try:
        response = httpx.request(
            method,
            f"https://api.paystack.co{path}",
            headers={"Authorization": f"Bearer {secret_key}"},
            timeout=15,
            **kwargs,
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Payment provider is temporarily unavailable") from exc
    try:
        payload = response.json()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Payment provider returned an invalid response") from exc
    if not isinstance(payload, dict) or not response.is_success or not payload.get("status"):
        raise HTTPException(status_code=502, detail="Payment provider could not process the request")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise HTTPException(status_code=502, detail="Payment provider returned an invalid response")
    return data


def _validate_payment_reference(reference: str) -> None:
    if not PAYSTACK_REFERENCE_PATTERN.fullmatch(reference):
        raise HTTPException(status_code=404, detail="Payment reference not found")


def _validate_paystack_configuration(mode: str | None = None) -> tuple[str, str, str]:
    selected_mode = mode or settings.paystack_mode
    secret_key, public_key, callback_url = settings.paystack_configuration(selected_mode)
    expected_prefix = "test" if selected_mode == "test" else "live" if selected_mode == "live" else None
    if not expected_prefix:
        raise HTTPException(status_code=503, detail="Online payments are not configured")
    if not secret_key or not public_key or not callback_url:
        raise HTTPException(status_code=503, detail="Paystack configuration is incomplete for this environment")
    if not secret_key.startswith(f"sk_{expected_prefix}_") or not public_key.startswith(f"pk_{expected_prefix}_"):
        raise HTTPException(status_code=503, detail="Paystack keys must use the same environment")
    callback = urlparse(callback_url)
    if callback.scheme not in {"http", "https"} or not callback.netloc:
        raise HTTPException(status_code=503, detail="Payment return URL is not configured")
    if selected_mode == "live" and callback.scheme != "https":
        raise HTTPException(status_code=503, detail="Payment return URL must use HTTPS")
    return secret_key, public_key, callback_url


def _apply_payment_result(db: Session, reference: str, payload: dict) -> tuple[Order, bool]:
    order = (
        db.query(Order)
        .filter(Order.payment_reference == reference)
        .with_for_update()
        .first()
    )
    if not order:
        raise HTTPException(status_code=404, detail="Payment reference not found")
    if payload.get("reference") != reference:
        raise HTTPException(status_code=409, detail="Verified payment reference does not match the order")
    if order.payment_status in {"paid", "paid_review"}:
        return order, False

    transaction_id = payload.get("id")
    if isinstance(transaction_id, (int, str)) and not isinstance(transaction_id, bool):
        order.payment_transaction_id = str(transaction_id)
    channel = payload.get("channel")
    if isinstance(channel, str):
        order.payment_method = channel[:60]

    if payload.get("status") != "success":
        if payload.get("status") not in {"failed", "abandoned", "reversed"}:
            return order, False
        if order.payment_status != "unpaid":
            return order, False
        _release_reservation(db, order)
        order.payment_status = "failed"
        logger.info(
            "Paystack payment status updated",
            extra={"payment_reference": reference, "payment_status": "failed"},
        )
        return order, True

    expected_kobo = int(Decimal(str(order.total_ngn)) * 100)
    amount = payload.get("amount")
    if (
        payload.get("currency") != "NGN"
        or not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount != expected_kobo
    ):
        raise HTTPException(status_code=409, detail="Verified payment does not match the order total")

    provider_paid_at = payload.get("paid_at")
    if provider_paid_at is None:
        paid_at = datetime.now(timezone.utc)
    elif isinstance(provider_paid_at, str):
        try:
            paid_at = datetime.fromisoformat(provider_paid_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise HTTPException(status_code=502, detail="Payment provider returned an invalid payment date") from exc
        if paid_at.tzinfo is None:
            paid_at = paid_at.replace(tzinfo=timezone.utc)
        else:
            paid_at = paid_at.astimezone(timezone.utc)
    else:
        raise HTTPException(status_code=502, detail="Payment provider returned an invalid payment date")

    order.paid_at = paid_at
    if (
        order.payment_status != "unpaid"
        or not order.reservation_expires_at
        or _reservation_expired(order)
    ):
        _release_reservation(db, order)
        order.payment_status = "paid_review"
        order.history.append(
            OrderStatusHistory(
                from_status=order.order_status,
                to_status=order.order_status,
                note="Verified late payment requires manual fulfillment or refund review",
            )
        )
        logger.warning(
            "Verified Paystack payment requires manual review",
            extra={"payment_reference": reference, "payment_status": "paid_review"},
        )
        return order, True

    for item in sorted(order.items, key=lambda order_item: (order_item.product_id, order_item.size_ml or 0)):
        product = db.query(Product).filter(Product.id == item.product_id).with_for_update().first()
        if not product:
            raise HTTPException(status_code=409, detail="Reserved stock is no longer available")
        _, stock_field, reserved_field = _size_fields(product, item.size_ml or product.size_ml)
        if getattr(product, reserved_field) < item.quantity or getattr(product, stock_field) < item.quantity:
            raise HTTPException(status_code=409, detail="Reserved stock is no longer available")
        previous_quantity = getattr(product, stock_field)
        setattr(product, reserved_field, getattr(product, reserved_field) - item.quantity)
        new_quantity = previous_quantity - item.quantity
        setattr(product, stock_field, new_quantity)
        db.add(
            StockMovement(
                product_id=product.id,
                size_ml=item.size_ml or product.size_ml,
                previous_quantity=previous_quantity,
                new_quantity=new_quantity,
                change_quantity=-item.quantity,
                reason=f"Verified payment for order {order.reference}",
            )
        )
    order.payment_status = "paid"
    order.reservation_expires_at = None
    logger.info(
        "Paystack payment verified",
        extra={"payment_reference": reference, "payment_status": "paid"},
    )
    return order, True


@router.get("/delivery-zones")
def delivery_zones(db: Session = Depends(get_db)):
    zones = db.query(DeliveryZone).filter(DeliveryZone.is_active.is_(True)).order_by(
        DeliveryZone.state, DeliveryZone.city
    )
    return zones.all()


@router.post("/quote", response_model=OrderQuoteOut)
def quote_order(data: OrderQuoteRequest, db: Session = Depends(get_db)):
    zone = _matching_zone(db, data.delivery_state, data.delivery_city)
    subtotal = Decimal("0.00")
    quote_items = []
    seen_sizes = set()
    for item in data.items:
        product = db.query(Product).filter(
            Product.id == item.product_id,
            Product.is_active.is_(True),
        ).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item.product_id} is unavailable")
        size_ml = _product_size(item, product)
        product_size = (product.id, size_ml)
        if product_size in seen_sizes:
            raise HTTPException(status_code=422, detail="Each product size may only appear once in an order")
        seen_sizes.add(product_size)
        price_field, stock_field, reserved_field = _size_fields(product, size_ml)
        if getattr(product, stock_field) - getattr(product, reserved_field) < item.quantity:
            raise HTTPException(status_code=409, detail=f"Insufficient stock for {product.name}")
        unit_price = Decimal(str(getattr(product, price_field)))
        line_total = unit_price * item.quantity
        subtotal += line_total
        quote_items.append(
            {
                "product_id": product.id,
                "product_name": product.name,
                "size_ml": size_ml,
                "quantity": item.quantity,
                "unit_price_ngn": unit_price,
                "line_total_ngn": line_total,
            }
        )
    fee = Decimal(str(zone.fee_ngn))
    return {
        "subtotal_ngn": subtotal,
        "delivery_fee_ngn": fee,
        "total_ngn": subtotal + fee,
        "items": quote_items,
    }


@router.post("", response_model=OrderOut, status_code=201)
def create_order(
    data: OrderCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    with db.begin():
        _expire_reservations(db)
        zone = _matching_zone(db, data.delivery_state, data.delivery_city)
        subtotal = Decimal("0.00")
        prepared = []
        seen_sizes = set()
        for item in sorted(data.items, key=lambda order_item: (order_item.product_id, order_item.size_ml or 0)):
            product = (
                db.query(Product)
                .filter(Product.id == item.product_id, Product.is_active.is_(True))
                .with_for_update()
                .first()
            )
            if not product:
                raise HTTPException(status_code=404, detail=f"Product {item.product_id} is unavailable")
            size_ml = _product_size(item, product)
            product_size = (product.id, size_ml)
            if product_size in seen_sizes:
                raise HTTPException(status_code=422, detail="Each product size may only appear once in an order")
            seen_sizes.add(product_size)
            price_field, stock_field, reserved_field = _size_fields(product, size_ml)
            available = getattr(product, stock_field) - getattr(product, reserved_field)
            if available < item.quantity:
                raise HTTPException(status_code=409, detail=f"Insufficient stock for {product.name} ({size_ml} ml)")
            price = Decimal(str(getattr(product, price_field)))
            line_total = price * item.quantity
            subtotal += line_total
            prepared.append((product, item.quantity, size_ml, price_field, stock_field, reserved_field, price, line_total))

        reference = "SOM-" + secrets.token_hex(12).upper()
        delivery_fee = Decimal(str(zone.fee_ngn))
        order = Order(
            reference=reference,
            customer_name=data.customer_name.strip(),
            customer_email=str(data.customer_email).lower(),
            customer_phone=data.customer_phone.strip(),
            delivery_state=zone.state,
            delivery_city=data.delivery_city.strip() if data.delivery_city else None,
            delivery_zone_id=zone.id,
            delivery_address=data.delivery_address.strip(),
            subtotal_ngn=subtotal,
            delivery_fee_ngn=delivery_fee,
            total_ngn=subtotal + delivery_fee,
            payment_status="unpaid",
            order_status="pending",
            reservation_expires_at=datetime.now(timezone.utc)
            + timedelta(minutes=settings.order_reservation_minutes),
        )
        for product, quantity, size_ml, _, _, reserved_field, price, line_total in prepared:
            setattr(product, reserved_field, getattr(product, reserved_field) + quantity)
            order.items.append(
                OrderItem(
                    product_id=product.id,
                    product_name=product.name,
                    size_ml=size_ml,
                    quantity=quantity,
                    unit_price_ngn=price,
                    line_total_ngn=line_total,
                )
            )
        db.add(order)
        db.flush()
        order.history.append(
            OrderStatusHistory(from_status=None, to_status="pending", note="Order created")
        )
    db.refresh(order)
    background_tasks.add_task(
        send_order_notification,
        order_notification_payload(order),
        "order_received",
    )
    return order


@router.post("/{reference}/payment", response_model=PaymentInitOut)
def initialize_payment(reference: str, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.reference == reference).with_for_update().first()
    if not order:
        raise HTTPException(status_code=404, detail="Order reference not found")
    mode = order.payment_environment or settings.paystack_mode
    _, _, callback_url = _validate_paystack_configuration(mode)
    if order.payment_status == "paid":
        raise HTTPException(status_code=409, detail="This order has already been paid")
    if order.payment_status != "unpaid" or not order.reservation_expires_at:
        if order.payment_status == "expired":
            raise HTTPException(status_code=409, detail="This order's stock reservation expired")
        raise HTTPException(status_code=409, detail="This order is no longer payable")
    if _reservation_expired(order):
        _release_reservation(db, order)
        order.payment_status = "expired"
        db.commit()
        raise HTTPException(status_code=409, detail="The stock reservation expired")

    if not order.payment_reference:
        order.payment_environment = mode
        order.payment_reference = "SOM-P-" + secrets.token_hex(12).upper()
        db.commit()
    elif not order.payment_environment:
        order.payment_environment = mode
        db.commit()
    result = _paystack_request(
        "POST",
        "/transaction/initialize",
        mode=mode,
        json={
            "email": order.customer_email,
            "amount": int(Decimal(str(order.total_ngn)) * 100),
            "currency": "NGN",
            "reference": order.payment_reference,
            "metadata": {"order_reference": order.reference},
            "callback_url": callback_url,
        },
    )
    authorization_url = result.get("authorization_url")
    parsed_url = urlparse(authorization_url or "")
    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != "checkout.paystack.com"
        or not result.get("access_code")
    ):
        raise HTTPException(status_code=502, detail="Payment provider returned an invalid checkout URL")
    logger.info(
        "Paystack payment initialized",
        extra={
            "order_reference": order.reference,
            "payment_reference": order.payment_reference,
        },
    )
    return {
        "authorization_url": authorization_url,
        "access_code": result.get("access_code"),
        "reference": order.payment_reference,
    }


@paystack_router.get("/verify/{reference}")
def verify_payment(
    reference: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    _validate_payment_reference(reference)
    order = db.query(Order).filter(Order.payment_reference == reference).first()
    if not order:
        raise HTTPException(status_code=404, detail="Payment reference not found")
    mode = order.payment_environment or settings.paystack_mode
    result = _paystack_request(
        "GET",
        f"/transaction/verify/{quote(reference, safe='')}",
        mode=mode,
    )
    try:
        order, changed = _apply_payment_result(db, reference, result)
        db.commit()
        db.refresh(order)
    except HTTPException:
        db.rollback()
        raise
    if changed and order.payment_status in {"paid", "paid_review", "failed"}:
        event = {
            "paid": "payment_confirmed",
            "paid_review": "payment_review",
            "failed": "payment_failed",
        }[order.payment_status]
        background_tasks.add_task(
            send_order_notification,
            order_notification_payload(order),
            event,
        )
    return {
        "reference": order.reference,
        "payment_status": order.payment_status,
        "payment_method": order.payment_method,
        "paid_at": order.paid_at,
    }


@paystack_router.post("/webhook")
async def paystack_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    signature: str | None = Header(default=None, alias="x-paystack-signature"),
):
    return await _process_paystack_webhook(
        settings.paystack_mode,
        request,
        background_tasks,
        db,
        signature,
    )


@paystack_router.post("/webhook/{mode}")
async def paystack_webhook_by_mode(
    mode: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    signature: str | None = Header(default=None, alias="x-paystack-signature"),
):
    return await _process_paystack_webhook(mode, request, background_tasks, db, signature)


async def _process_paystack_webhook(
    mode: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session,
    signature: str | None,
):
    secret_key, _, _ = _validate_paystack_configuration(mode)
    body = await request.body()
    expected = hmac.new(
        secret_key.encode(),
        body,
        hashlib.sha512,
    ).hexdigest()
    if not signature or not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")
    try:
        event = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook payload") from exc
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Invalid webhook payload")
    event_type = event.get("event")
    if event_type not in {"charge.success", "charge.failed"}:
        return {"received": True}
    event_data = event.get("data")
    if not isinstance(event_data, dict):
        raise HTTPException(status_code=400, detail="Invalid webhook payload")
    reference = event_data.get("reference")
    if not isinstance(reference, str):
        raise HTTPException(status_code=400, detail="Webhook payment reference is missing")
    _validate_payment_reference(reference)
    order = db.query(Order).filter(Order.payment_reference == reference).first()
    if not order:
        raise HTTPException(status_code=404, detail="Payment reference not found")
    order_mode = order.payment_environment or settings.paystack_mode
    if order_mode != mode:
        raise HTTPException(status_code=409, detail="Webhook environment does not match the order")
    event_key = hashlib.sha256(f"{mode}:{event_type}:{reference}".encode()).hexdigest()
    if db.get(PaymentWebhookEvent, event_key):
        db.rollback()
        return {"received": True, "duplicate": True}
    db.rollback()

    result = _paystack_request(
        "GET",
        f"/transaction/verify/{quote(reference, safe='')}",
        mode=mode,
    )
    try:
        db.add(
            PaymentWebhookEvent(
                event_key=event_key,
                event_type=event_type,
                payment_reference=reference,
            )
        )
        db.flush()
        order, changed = _apply_payment_result(db, reference, result)
        db.commit()
        db.refresh(order)
    except IntegrityError:
        db.rollback()
        if db.get(PaymentWebhookEvent, event_key):
            db.rollback()
            return {"received": True, "duplicate": True}
        raise
    except HTTPException:
        db.rollback()
        raise
    if changed and order.payment_status in {"paid", "paid_review", "failed"}:
        event_name = {
            "paid": "payment_confirmed",
            "paid_review": "payment_review",
            "failed": "payment_failed",
        }[order.payment_status]
        background_tasks.add_task(
            send_order_notification,
            order_notification_payload(order),
            event_name,
        )
    return {"received": True, "payment_status": order.payment_status, "duplicate": False}


@router.post("/track", response_model=TrackingOut)
def track_order(data: TrackingRequest, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.reference == data.reference.strip()).first()
    if not order or order.customer_email.casefold() != str(data.email).casefold():
        raise HTTPException(status_code=404, detail="Order could not be found with those details")

    history_by_status = {}
    for entry in sorted(order.history, key=lambda item: item.created_at):
        history_by_status[entry.to_status] = entry.created_at

    status_order = ["pending", "confirmed", "processing", "dispatched", "delivered"]
    current_rank = status_order.index(order.order_status) if order.order_status in status_order else -1
    steps = [
        {
            "key": "placed",
            "label": "Order placed",
            "completed": True,
            "occurred_at": order.created_at,
        },
        {
            "key": "payment_confirmed",
            "label": "Payment confirmed",
            "completed": order.payment_status in {"paid", "paid_review"},
            "occurred_at": order.paid_at,
        },
    ]
    for rank, (status, label) in enumerate(
        [
            ("confirmed", "Order confirmed"),
            ("processing", "Processing"),
            ("dispatched", "Shipped / Dispatched"),
            ("delivered", "Delivered"),
        ],
        start=1,
    ):
        steps.append(
            {
                "key": status,
                "label": label,
                "completed": current_rank >= rank,
                "occurred_at": history_by_status.get(status),
            }
        )

    exception_status = None
    if order.order_status == "cancelled":
        exception_status = "cancelled"
    elif order.payment_status in {"failed", "expired", "refunded"}:
        exception_status = order.payment_status

    return {
        "reference": order.reference,
        "order_status": order.order_status,
        "payment_status": order.payment_status,
        "created_at": order.created_at,
        "subtotal_ngn": order.subtotal_ngn,
        "delivery_fee_ngn": order.delivery_fee_ngn,
        "total_ngn": order.total_ngn,
        "delivery_state": order.delivery_state,
        "delivery_city": order.delivery_city,
        "delivery_address": order.delivery_address,
        "items": order.items,
        "timeline": steps,
        "exception_status": exception_status,
    }


@router.post("/recommendations")
def recommend_products(answers: QuizAnswers, db: Session = Depends(get_db)):
    products = (
        db.query(Product)
        .filter(
            Product.is_active.is_(True),
            or_(
                Product.stock_quantity > Product.reserved_quantity,
                (Product.price_10ml_ngn.is_not(None))
                & (Product.stock_10ml_quantity > Product.reserved_10ml_quantity),
            ),
        )
        .all()
    )
    wanted_notes = {note.strip().casefold() for note in answers.notes if note.strip()}
    wanted_family = answers.family.strip().casefold() if answers.family else None
    wanted_intensity = answers.intensity.strip().casefold() if answers.intensity else None
    wanted_occasion = answers.occasion.strip().casefold() if answers.occasion else None

    def score(product: Product) -> int:
        product_notes = " ".join(
            value or "" for value in (product.top_notes, product.heart_notes, product.base_notes)
        ).casefold()
        return (
            int(bool(wanted_family and product.fragrance_family and product.fragrance_family.casefold() == wanted_family))
            + int(bool(wanted_intensity and product.intensity and product.intensity.casefold() == wanted_intensity))
            + int(bool(wanted_occasion and product.occasions and wanted_occasion in {
                value.strip().casefold() for value in product.occasions.split(",")
            }))
            + sum(1 for note in wanted_notes if note in product_notes)
        )

    return sorted(products, key=lambda product: (-score(product), product.name))[:3]
