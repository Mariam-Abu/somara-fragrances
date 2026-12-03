import csv
import io
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.config import settings
from app.models import (
    DeliveryZone,
    NewsletterSubscriber,
    Order,
    OrderStatusHistory,
    Product,
    StockMovement,
    User,
)
from app.notifications import order_notification_payload, send_order_notification
from app.schemas import (
    DeliveryZoneCreate,
    DeliveryZoneOut,
    DeliveryZoneUpdate,
    OrderAdminOut,
    OrderStatusUpdate,
    ProductCreate,
    ProductOut,
    ProductUpdate,
)
from app.security import get_current_admin
from app.routers.orders import _release_reservation

router = APIRouter(prefix="/admin", tags=["Admin"])


def _variant_inventory(product: Product) -> list[dict]:
    variants = []
    if product.price_10ml_ngn is not None:
        variants.append(
            (
                10,
                product.stock_10ml_quantity,
                product.reserved_10ml_quantity,
                settings.low_stock_threshold_10ml,
            )
        )
    variants.append(
        (
            product.size_ml,
            product.stock_quantity,
            product.reserved_quantity,
            settings.low_stock_threshold_10ml
            if product.size_ml == 10
            else settings.low_stock_threshold_50ml,
        )
    )
    return [
        {
            "size_ml": size_ml,
            "stock_quantity": stock,
            "reserved_quantity": reserved,
            "available_quantity": max(0, stock - reserved),
            "low_stock_threshold": threshold,
            "stock_status": (
                "out_of_stock"
                if stock - reserved <= 0
                else "low_stock"
                if stock - reserved <= threshold
                else "in_stock"
            ),
        }
        for size_ml, stock, reserved, threshold in variants
    ]


def _record_stock_movement(
    db: Session,
    product: Product,
    size_ml: int,
    previous_quantity: int,
    new_quantity: int,
    reason: str,
    changed_by_user_id: int | None,
) -> None:
    if previous_quantity == new_quantity:
        return
    db.add(
        StockMovement(
            product_id=product.id,
            size_ml=size_ml,
            previous_quantity=previous_quantity,
            new_quantity=new_quantity,
            change_quantity=new_quantity - previous_quantity,
            reason=reason,
            changed_by_user_id=changed_by_user_id,
        )
    )


@router.get("/products", response_model=list[ProductOut])
def admin_products(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    return db.query(Product).order_by(Product.created_at.desc()).all()

@router.post("/products", response_model=ProductOut, status_code=201)
def create_product(data: ProductCreate, db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    if db.query(Product).filter(Product.slug == data.slug).first():
        raise HTTPException(status_code=409, detail="A product with this slug already exists")
    product = Product(**data.model_dump())
    db.add(product)
    try:
        db.flush()
        _record_stock_movement(
            db, product, product.size_ml, 0, product.stock_quantity, "Initial stock", _.id
        )
        if product.price_10ml_ngn is not None:
            _record_stock_movement(
                db, product, 10, 0, product.stock_10ml_quantity, "Initial stock", _.id
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A product with this slug already exists") from exc
    db.refresh(product)
    return product

@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: int, data: ProductUpdate, db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    product = db.query(Product).filter(Product.id == product_id).with_for_update().first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    changes = data.model_dump(exclude_unset=True)
    reason = (changes.pop("stock_change_reason", None) or "").strip()
    stock_changed = (
        changes.get("stock_quantity", product.stock_quantity) != product.stock_quantity
        or changes.get("stock_10ml_quantity", product.stock_10ml_quantity)
        != product.stock_10ml_quantity
    )
    if stock_changed and not reason:
        raise HTTPException(status_code=422, detail="A reason is required for stock adjustments")
    if "slug" in changes and db.query(Product).filter(Product.slug == changes["slug"], Product.id != product_id).first():
        raise HTTPException(status_code=409, detail="A product with this slug already exists")
    if changes.get("stock_quantity") is not None and changes["stock_quantity"] < product.reserved_quantity:
        raise HTTPException(status_code=409, detail="Stock cannot be lower than stock already reserved for orders")
    if changes.get("stock_10ml_quantity") is not None and changes["stock_10ml_quantity"] < product.reserved_10ml_quantity:
        raise HTTPException(status_code=409, detail="10 ml stock cannot be lower than stock already reserved for orders")
    if "price_10ml_ngn" in changes and changes["price_10ml_ngn"] is None and product.reserved_10ml_quantity:
        raise HTTPException(status_code=409, detail="The 10 ml option cannot be removed while stock is reserved")
    if "size_ml" in changes and changes["size_ml"] != product.size_ml and product.reserved_quantity:
        raise HTTPException(status_code=409, detail="The primary size cannot change while stock is reserved")
    if "stock_quantity" in changes and changes["stock_quantity"] is not None:
        _record_stock_movement(
            db, product, product.size_ml, product.stock_quantity,
            changes["stock_quantity"], reason, _.id,
        )
    if "stock_10ml_quantity" in changes and changes["stock_10ml_quantity"] is not None:
        _record_stock_movement(
            db, product, 10, product.stock_10ml_quantity,
            changes["stock_10ml_quantity"], reason, _.id,
        )
    for key, value in changes.items():
        setattr(product, key, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A product with this slug already exists") from exc
    db.refresh(product)
    return product

@router.delete("/products/{product_id}", status_code=204)
def deactivate_product(product_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    product.is_active = False
    db.commit()

@router.get("/dashboard")
def admin_dashboard(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    order_counts = dict(
        db.query(Order.order_status, func.count(Order.id))
        .group_by(Order.order_status)
        .all()
    )
    paid_revenue = (
        db.query(func.coalesce(func.sum(Order.total_ngn), 0))
        .filter(Order.payment_status == "paid")
        .scalar()
    )
    active_products = db.query(Product).filter(Product.is_active.is_(True)).all()
    variants = [
        (product, variant)
        for product in active_products
        for variant in _variant_inventory(product)
    ]
    recent_orders = db.query(Order).order_by(Order.created_at.desc()).limit(5).all()
    return {
        "total_orders": sum(order_counts.values()),
        "total_revenue_ngn": paid_revenue,
        "paid_orders": db.query(Order).filter(Order.payment_status == "paid").count(),
        "pending_orders": order_counts.get("pending", 0),
        "processing_orders": order_counts.get("processing", 0),
        "shipped_orders": order_counts.get("dispatched", 0),
        "delivered_orders": order_counts.get("delivered", 0),
        "cancelled_orders": order_counts.get("cancelled", 0),
        "total_products": len(active_products),
        "active_products": len(active_products),
        "out_of_stock_variants": sum(variant["stock_status"] == "out_of_stock" for _, variant in variants),
        "low_stock_variants": sum(variant["stock_status"] == "low_stock" for _, variant in variants),
        "low_stock_products": sum(variant["stock_status"] == "low_stock" for _, variant in variants),
        "newsletter_subscribers": db.query(NewsletterSubscriber).filter(
            NewsletterSubscriber.is_active.is_(True)
        ).count(),
        "recent_orders": [
            {
                "id": order.id,
                "reference": order.reference,
                "total_ngn": order.total_ngn,
                "order_status": order.order_status,
                "payment_status": order.payment_status,
                "created_at": order.created_at,
            }
            for order in recent_orders
        ],
    }


@router.get("/inventory")
def admin_inventory(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    products = db.query(Product).order_by(Product.name.asc()).all()
    return [
        {
            "product_id": product.id,
            "product_name": product.name,
            "is_active": product.is_active,
            "variants": _variant_inventory(product),
        }
        for product in products
    ]


@router.get("/inventory/movements")
def admin_stock_movements(
    product_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    query = db.query(StockMovement, Product.name).join(
        Product, Product.id == StockMovement.product_id
    )
    if product_id is not None:
        query = query.filter(StockMovement.product_id == product_id)
    rows = query.order_by(StockMovement.created_at.desc(), StockMovement.id.desc()).limit(limit)
    return [
        {
            "id": movement.id,
            "product_id": movement.product_id,
            "product_name": product_name,
            "size_ml": movement.size_ml,
            "previous_quantity": movement.previous_quantity,
            "new_quantity": movement.new_quantity,
            "change_quantity": movement.change_quantity,
            "reason": movement.reason,
            "changed_by_user_id": movement.changed_by_user_id,
            "created_at": movement.created_at,
        }
        for movement, product_name in rows.all()
    ]


@router.get("/reports")
def admin_reports(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="Start date must not be after end date")
    query = db.query(Order)
    if start_date:
        query = query.filter(
            Order.created_at >= datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        )
    if end_date:
        query = query.filter(
            Order.created_at < datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
        )
    orders = query.order_by(Order.created_at.asc()).all()
    by_date: dict[str, dict] = {}
    by_status: dict[str, int] = {}
    paid_orders = [order for order in orders if order.payment_status == "paid"]
    for order in orders:
        day = order.created_at.date().isoformat()
        day_summary = by_date.setdefault(
            day, {"date": day, "orders": 0, "paid_orders": 0, "paid_revenue_ngn": Decimal("0.00")}
        )
        day_summary["orders"] += 1
        by_status[order.order_status] = by_status.get(order.order_status, 0) + 1
        if order.payment_status == "paid":
            day_summary["paid_orders"] += 1
            day_summary["paid_revenue_ngn"] += Decimal(str(order.total_ngn))

    product_sales: dict[int, dict] = {}
    size_sales: dict[int, dict] = {}
    for order in paid_orders:
        for item in order.items:
            product_sale = product_sales.setdefault(
                item.product_id,
                {"product_id": item.product_id, "product_name": item.product_name, "quantity_sold": 0, "sales_ngn": Decimal("0.00")},
            )
            product_sale["quantity_sold"] += item.quantity
            product_sale["sales_ngn"] += Decimal(str(item.line_total_ngn))
            size_ml = item.size_ml or 0
            size_sale = size_sales.setdefault(
                size_ml, {"size_ml": size_ml, "quantity_sold": 0, "sales_ngn": Decimal("0.00")}
            )
            size_sale["quantity_sold"] += item.quantity
            size_sale["sales_ngn"] += Decimal(str(item.line_total_ngn))

    active_products = db.query(Product).filter(Product.is_active.is_(True)).all()
    stock_summary = [
        {
            "product_id": product.id,
            "product_name": product.name,
            **variant,
        }
        for product in active_products
        for variant in _variant_inventory(product)
    ]
    return {
        "orders_by_date": list(by_date.values()),
        "orders_by_status": [
            {"status": status, "orders": count} for status, count in sorted(by_status.items())
        ],
        "paid_orders": len(paid_orders),
        "paid_revenue_ngn": sum(
            (Decimal(str(order.total_ngn)) for order in paid_orders), Decimal("0.00")
        ),
        "best_selling_fragrances": sorted(
            product_sales.values(), key=lambda item: (-item["quantity_sold"], item["product_name"])
        ),
        "sales_by_size": [size_sales[size] for size in sorted(size_sales)],
        "current_stock": stock_summary,
        "pending_payments": sum(order.payment_status == "unpaid" for order in orders),
        "cancelled_orders": sum(order.order_status == "cancelled" for order in orders),
    }


@router.get("/orders", response_model=list[OrderAdminOut])
def admin_orders(
    order_status: str | None = Query(
        default=None,
        pattern="^(pending|confirmed|processing|dispatched|delivered|cancelled)$",
    ),
    payment_status: str | None = Query(
        default=None,
        pattern="^(unpaid|paid|paid_review|failed|expired|cancelled)$",
    ),
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    query = _filtered_orders_query(db, order_status, payment_status, search)
    return query.order_by(Order.created_at.desc()).offset(offset).limit(limit).all()


@router.get("/orders/count")
def admin_order_count(
    order_status: str | None = Query(
        default=None,
        pattern="^(pending|confirmed|processing|dispatched|delivered|cancelled)$",
    ),
    payment_status: str | None = Query(
        default=None,
        pattern="^(unpaid|paid|paid_review|failed|expired|cancelled)$",
    ),
    search: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    return {"total": _filtered_orders_query(db, order_status, payment_status, search).count()}


def _filtered_orders_query(
    db: Session,
    order_status: str | None,
    payment_status: str | None,
    search: str | None,
):
    query = db.query(Order)
    if order_status:
        query = query.filter(Order.order_status == order_status)
    if payment_status:
        query = query.filter(Order.payment_status == payment_status)
    if search:
        query = query.filter(
            Order.reference.ilike(f"%{search}%")
        )
    return query


@router.get("/orders/{order_id}", response_model=OrderAdminOut)
def admin_order_detail(
    order_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@router.patch("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    data: OrderStatusUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.order_status == "cancelled" and data.order_status != "cancelled":
        raise HTTPException(status_code=409, detail="Cancelled orders cannot be reopened")
    if data.order_status == "cancelled" and order.payment_status == "paid":
        raise HTTPException(status_code=409, detail="Paid orders require a refund before cancellation")
    if data.order_status in {"processing", "dispatched", "delivered"} and order.payment_status != "paid":
        raise HTTPException(status_code=409, detail="Payment must be verified before fulfillment")
    previous_status = order.order_status
    if data.order_status == "cancelled":
        _release_reservation(db, order)
        if order.payment_status == "unpaid":
            order.payment_status = "cancelled"
    order.order_status = data.order_status
    order.history.append(
        OrderStatusHistory(
            from_status=previous_status,
            to_status=data.order_status,
            changed_by_user_id=_.id,
            note=data.note,
        )
    )
    db.commit()
    db.refresh(order)
    if previous_status != order.order_status and order.order_status in {
        "confirmed", "processing", "dispatched", "delivered", "cancelled"
    }:
        background_tasks.add_task(
            send_order_notification,
            order_notification_payload(order),
            order.order_status,
        )
    return {"reference": order.reference, "order_status": order.order_status}


@router.get("/delivery-zones", response_model=list[DeliveryZoneOut])
def admin_delivery_zones(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    return db.query(DeliveryZone).order_by(DeliveryZone.state, DeliveryZone.city).all()


@router.post("/delivery-zones", response_model=DeliveryZoneOut, status_code=201)
def create_delivery_zone(
    data: DeliveryZoneCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    _ensure_zone_location_available(db, data.state, data.city)
    zone = DeliveryZone(**data.model_dump())
    db.add(zone)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A delivery zone already exists for this location") from exc
    db.refresh(zone)
    return zone


@router.patch("/delivery-zones/{zone_id}", response_model=DeliveryZoneOut)
def update_delivery_zone(
    zone_id: int,
    data: DeliveryZoneUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    zone = db.query(DeliveryZone).filter(DeliveryZone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Delivery zone not found")
    changes = data.model_dump(exclude_unset=True)
    _ensure_zone_location_available(
        db,
        changes.get("state", zone.state),
        changes.get("city", zone.city),
        exclude_id=zone_id,
    )
    for key, value in changes.items():
        setattr(zone, key, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A delivery zone already exists for this location") from exc
    db.refresh(zone)
    return zone


def _ensure_zone_location_available(
    db: Session,
    state: str,
    city: str | None,
    exclude_id: int | None = None,
) -> None:
    zones = db.query(DeliveryZone).all()
    normalized_city = city.strip().casefold() if city else None
    for zone in zones:
        if zone.id == exclude_id:
            continue
        if (
            zone.state.strip().casefold() == state.strip().casefold()
            and (zone.city.strip().casefold() if zone.city else None) == normalized_city
        ):
            raise HTTPException(status_code=409, detail="A delivery zone already exists for this location")


@router.get("/newsletter-subscribers")
def admin_newsletter_subscribers(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    return db.query(NewsletterSubscriber).order_by(
        NewsletterSubscriber.subscribed_at.desc()
    ).limit(1000).all()


@router.get("/newsletter-subscribers/export.csv")
def export_newsletter_subscribers(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["email", "is_active", "subscribed_at"])
    for subscriber in db.query(NewsletterSubscriber).order_by(
        NewsletterSubscriber.subscribed_at.desc()
    ):
        writer.writerow(
            [
                subscriber.email,
                subscriber.is_active,
                subscriber.subscribed_at.isoformat(),
            ]
        )
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="somara-newsletter-subscribers.csv"'},
    )


@router.patch("/newsletter-subscribers/{subscriber_id}")
def update_newsletter_subscriber(
    subscriber_id: int,
    is_active: bool,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    subscriber = db.query(NewsletterSubscriber).filter(
        NewsletterSubscriber.id == subscriber_id
    ).first()
    if not subscriber:
        raise HTTPException(status_code=404, detail="Subscriber not found")
    subscriber.is_active = is_active
    db.commit()
    return {"id": subscriber.id, "is_active": subscriber.is_active}
