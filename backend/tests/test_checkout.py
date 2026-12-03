import hashlib
import hmac
import json
import os
import smtplib
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import Mock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

TEST_DIRECTORY = tempfile.TemporaryDirectory(prefix="somara-test-")
TEST_ROOT = TEST_DIRECTORY.name
os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{TEST_ROOT}/test.db",
        "JWT_SECRET_KEY": "test-only-signing-secret",
        "ADMIN_EMAIL": "admin@example.test",
        "ADMIN_PASSWORD": "test-only-password",
        "PAYSTACK_SECRET_KEY": "sk_test_test-only",
        "PAYSTACK_PUBLIC_KEY": "pk_test_test-only",
        "PAYSTACK_CALLBACK_URL": "http://localhost:5173/payment/callback",
        "PAYSTACK_TEST_SECRET_KEY": "sk_test_test-only",
        "PAYSTACK_TEST_PUBLIC_KEY": "pk_test_test-only",
        "PAYSTACK_TEST_CALLBACK_URL": "http://localhost:5173/payment/callback",
        "PAYSTACK_MODE": "test",
        "ORDER_RESERVATION_MINUTES": "30",
        "UPLOAD_DIRECTORY": f"{TEST_ROOT}/uploads",
        "EMAIL_DELIVERY_MODE": "preview",
    }
)

from app.config import Settings, settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import (
    DeliveryZone,
    NewsletterSubscriber,
    Order,
    OrderStatusHistory,
    PaymentWebhookEvent,
    Product,
    StockMovement,
)
import app.routers.orders as order_routes
import app.routers.admin as admin_routes
from app.notifications import _email_content, order_notification_payload, send_order_notification
from app.rate_limit import limiter


class CheckoutTests(unittest.TestCase):
    def setUp(self):
        limiter.reset()
        Base.metadata.drop_all(bind=engine)
        self.client_context = TestClient(app)
        self.client = self.client_context.__enter__()
        self.db = SessionLocal()
        self.product = Product(
            name="Test fragrance",
            slug="test-fragrance",
            price_ngn=Decimal("12500.00"),
            stock_quantity=8,
            is_active=True,
        )
        self.zone = DeliveryZone(
            state="Lagos",
            city=None,
            fee_ngn=Decimal("1800.00"),
            is_active=True,
        )
        self.db.add_all([self.product, self.zone])
        self.db.commit()
        self.db.refresh(self.product)

    def tearDown(self):
        self.db.close()
        self.client_context.__exit__(None, None, None)

    def order_payload(self, quantity=2):
        return {
            "customer_name": "Test Customer",
            "customer_email": "customer@example.com",
            "customer_phone": "+2348012345678",
            "delivery_state": "Lagos",
            "delivery_address": "1 Test Street",
            "items": [
                {
                    "product_id": self.product.id,
                    "quantity": quantity,
                    "price_ngn": 1,
                }
            ],
        }

    def admin_headers(self):
        login = self.client.post(
            "/api/auth/login",
            data={"username": "admin@example.test", "password": "test-only-password"},
        )
        self.assertEqual(login.status_code, 200, login.text)
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    def create_order_and_initialize_payment(self, quantity=2):
        created = self.client.post("/api/orders", json=self.order_payload(quantity=quantity))
        self.assertEqual(created.status_code, 201, created.text)
        with patch.object(
            order_routes,
            "_paystack_request",
            return_value={
                "authorization_url": "https://checkout.paystack.com/example",
                "access_code": "test-access-code",
            },
        ) as paystack_request:
            initialized = self.client.post(
                f"/api/orders/{created.json()['reference']}/payment"
            )
        self.assertEqual(initialized.status_code, 200, initialized.text)
        return created.json(), initialized.json(), paystack_request

    def test_order_uses_database_price_and_reserves_stock(self):
        with patch.object(order_routes, "send_order_notification") as notify:
            response = self.client.post("/api/orders", json=self.order_payload())

        self.assertEqual(response.status_code, 201, response.text)
        notify.assert_called_once()
        payload, event = notify.call_args.args
        self.assertEqual(event, "order_received")
        self.assertEqual(payload["payment_status"], "unpaid")
        self.assertEqual(payload["items"][0]["name"], "Test fragrance")
        self.assertEqual(payload["items"][0]["quantity"], 2)
        result = response.json()
        self.assertEqual(Decimal(result["subtotal_ngn"]), Decimal("25000.00"))
        self.assertEqual(Decimal(result["delivery_fee_ngn"]), Decimal("1800.00"))
        self.assertEqual(Decimal(result["total_ngn"]), Decimal("26800.00"))

        self.db.refresh(self.product)
        self.assertEqual(self.product.stock_quantity, 8)
        self.assertEqual(self.product.reserved_quantity, 2)

    def test_order_email_contains_customer_items_totals_and_delivery(self):
        response = self.client.post("/api/orders", json=self.order_payload())
        order = self.db.query(Order).filter_by(reference=response.json()["reference"]).one()
        content = _email_content(order_notification_payload(order), "We received your order.")

        self.assertIn("Hello Test Customer", content)
        self.assertIn(order.reference, content)
        self.assertIn("Test fragrance · 50 ml · Qty 2 · NGN 12500.00 each · NGN 25000.00", content)
        self.assertIn("Order total: NGN 26800.00", content)
        self.assertIn("1 Test Street", content)
        self.assertIn("Payment status: unpaid", content)
        self.assertIn("Order status: pending", content)

    def test_email_preview_never_connects_to_smtp(self):
        notification = {
            "customer_name": "Test Customer",
            "customer_email": "customer@example.com",
            "reference": "SOM-TEST",
            "items": [],
            "subtotal_ngn": "0.00",
            "delivery_fee_ngn": "0.00",
            "total_ngn": "0.00",
            "delivery_state": "Lagos",
            "delivery_city": None,
            "delivery_address": "Test address",
            "payment_status": "unpaid",
            "order_status": "pending",
        }
        with patch.object(settings, "email_delivery_mode", "preview"), patch(
            "app.notifications.smtplib.SMTP"
        ) as smtp:
            send_order_notification(notification, "order_received")

        smtp.assert_not_called()

    def test_smtp_failure_does_not_raise_to_order_workflow(self):
        notification = {
            "customer_name": "Test Customer",
            "customer_email": "customer@example.com",
            "reference": "SOM-TEST",
            "items": [],
            "subtotal_ngn": "0.00",
            "delivery_fee_ngn": "0.00",
            "total_ngn": "0.00",
            "delivery_state": "Lagos",
            "delivery_city": None,
            "delivery_address": "Test address",
            "payment_status": "unpaid",
            "order_status": "pending",
        }
        server = Mock()
        server.send_message.side_effect = smtplib.SMTPException("test failure")
        smtp_context = Mock()
        smtp_context.__enter__ = Mock(return_value=server)
        smtp_context.__exit__ = Mock(return_value=False)
        with patch.object(settings, "email_delivery_mode", "smtp"), patch.object(
            settings, "smtp_host", "mail.example.test"
        ), patch.object(settings, "smtp_from_email", "Somara <noreply@example.test>"), patch(
            "app.notifications.smtplib.SMTP", return_value=smtp_context
        ):
            send_order_notification(notification, "order_received")

        server.send_message.assert_called_once()

    def test_quote_returns_authoritative_total_and_delivery_fee(self):
        response = self.client.post(
            "/api/orders/quote",
            json={
                "delivery_state": "Lagos",
                "items": [{"product_id": self.product.id, "quantity": 2}],
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        quote = response.json()
        self.assertEqual(Decimal(quote["subtotal_ngn"]), Decimal("25000.00"))
        self.assertEqual(Decimal(quote["delivery_fee_ngn"]), Decimal("1800.00"))
        self.assertEqual(Decimal(quote["total_ngn"]), Decimal("26800.00"))

    def test_payment_initialization_uses_backend_total_and_configured_return_url(self):
        created = self.client.post("/api/orders", json=self.order_payload()).json()
        with patch.object(
            order_routes,
            "_paystack_request",
            return_value={
                "authorization_url": "https://checkout.paystack.com/example",
                "access_code": "test-access-code",
            },
        ) as paystack_request:
            initialized = self.client.post(f"/api/orders/{created['reference']}/payment")
            repeated = self.client.post(f"/api/orders/{created['reference']}/payment")

        self.assertEqual(initialized.status_code, 200, initialized.text)
        self.assertEqual(initialized.json()["authorization_url"], "https://checkout.paystack.com/example")
        request_payload = paystack_request.call_args.kwargs["json"]
        self.assertEqual(request_payload["amount"], 2680000)
        self.assertEqual(request_payload["currency"], "NGN")
        self.assertEqual(request_payload["callback_url"], "http://localhost:5173/payment/callback")
        self.assertEqual(initialized.json()["reference"], request_payload["reference"])
        self.assertNotIn("secret", initialized.text.lower())
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()
        self.assertEqual(order.payment_environment, "test")

        self.assertEqual(repeated.status_code, 200, repeated.text)
        self.assertEqual(repeated.json()["reference"], initialized.json()["reference"])
        self.assertEqual(self.db.query(Order).count(), 1)

    def test_test_and_live_paystack_configurations_are_separate(self):
        test_config = order_routes._validate_paystack_configuration("test")
        self.assertEqual(test_config[2], "http://localhost:5173/payment/callback")
        isolated_settings = Settings(
            _env_file=None,
            database_url="sqlite://",
            jwt_secret_key="test-only-signing-secret",
            admin_password="test-only-password",
            paystack_mode="test",
            paystack_test_secret_key="sk_test_test-only",
            paystack_test_public_key="pk_test_test-only",
            paystack_test_callback_url="http://localhost:5173/payment/callback",
        )
        self.assertEqual(isolated_settings.paystack_configuration("test")[0], "sk_test_test-only")
        self.assertIsNone(isolated_settings.paystack_configuration("live")[0])

        with patch.object(settings, "paystack_live_secret_key", "sk_live_test-placeholder"), patch.object(
            settings, "paystack_live_public_key", "pk_live_test-placeholder"
        ), patch.object(
            settings, "paystack_live_callback_url", "https://shop.example.test/payment/callback"
        ):
            live_config = order_routes._validate_paystack_configuration("live")

        self.assertEqual(live_config[2], "https://shop.example.test/payment/callback")

    def test_paystack_api_request_uses_selected_environment_secret(self):
        response = Mock()
        response.is_success = True
        response.json.return_value = {"status": True, "data": {"accepted": True}}

        with patch.object(order_routes.httpx, "request", return_value=response) as request:
            result = order_routes._paystack_request("GET", "/transaction/verify/test", mode="test")

        authorization = request.call_args.kwargs["headers"]["Authorization"]
        self.assertTrue(authorization.endswith(settings.paystack_test_secret_key))
        self.assertEqual(result, {"accepted": True})

    def test_live_payment_configuration_requires_https_callback(self):
        with patch.object(settings, "paystack_live_secret_key", "sk_live_test-placeholder"), patch.object(
            settings, "paystack_live_public_key", "pk_live_test-placeholder"
        ), patch.object(
            settings, "paystack_live_callback_url", "http://localhost:5173/payment/callback"
        ):
            with self.assertRaises(HTTPException) as raised:
                order_routes._validate_paystack_configuration("live")

        self.assertEqual(getattr(raised.exception, "status_code", None), 503)

    def test_order_keeps_charged_delivery_fee_after_zone_fee_changes(self):
        payload = self.order_payload()
        payload["delivery_fee_ngn"] = 0
        created = self.client.post("/api/orders", json=payload)

        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(Decimal(created.json()["delivery_fee_ngn"]), Decimal("1800.00"))
        order = self.db.query(Order).filter_by(reference=created.json()["reference"]).one()

        self.zone.fee_ngn = Decimal("3200.00")
        self.db.commit()
        self.db.refresh(order)

        quote = self.client.post(
            "/api/orders/quote",
            json={
                "delivery_state": "Lagos",
                "items": [{"product_id": self.product.id, "quantity": 1}],
            },
        )
        self.assertEqual(quote.status_code, 200, quote.text)
        self.assertEqual(Decimal(quote.json()["delivery_fee_ngn"]), Decimal("3200.00"))
        self.assertEqual(Decimal(order.delivery_fee_ngn), Decimal("1800.00"))
        self.assertEqual(Decimal(order.total_ngn), Decimal("26800.00"))

    def test_admin_can_create_and_update_product_fields(self):
        headers = self.admin_headers()
        created = self.client.post(
            "/api/admin/products",
            headers=headers,
            json={
                "name": "Admin managed fragrance",
                "slug": "admin-managed-fragrance",
                "description": "Test description",
                "fragrance_family": "Test family",
                "top_notes": "Test opening",
                "heart_notes": "Test heart",
                "base_notes": "Test base",
                "image_url": "/images/test-product.jpeg",
                "size_ml": 50,
                "price_ngn": "12000.00",
                "stock_quantity": 6,
                "price_10ml_ngn": "4000.00",
                "stock_10ml_quantity": 3,
                "is_active": True,
            },
        )

        self.assertEqual(created.status_code, 201, created.text)
        product_id = created.json()["id"]
        updated = self.client.patch(
            f"/api/admin/products/{product_id}",
            headers=headers,
            json={
                "description": "Updated test description",
                "top_notes": "Updated opening",
                "image_url": "/images/updated-product.jpeg",
                "price_ngn": "14500.00",
                "stock_quantity": 4,
                "stock_change_reason": "Test restock correction",
                "is_active": False,
            },
        )

        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["description"], "Updated test description")
        self.assertEqual(updated.json()["top_notes"], "Updated opening")
        self.assertEqual(updated.json()["image_url"], "/images/updated-product.jpeg")
        self.assertEqual(Decimal(updated.json()["price_ngn"]), Decimal("14500.00"))
        self.assertEqual(updated.json()["stock_quantity"], 4)
        self.assertFalse(updated.json()["is_active"])
        public_ids = {product["id"] for product in self.client.get("/api/products").json()}
        self.assertNotIn(product_id, public_ids)

        reactivated = self.client.patch(
            f"/api/admin/products/{product_id}",
            headers=headers,
            json={"is_active": True},
        )
        self.assertEqual(reactivated.status_code, 200, reactivated.text)
        public_ids = {product["id"] for product in self.client.get("/api/products").json()}
        self.assertIn(product_id, public_ids)

    def test_admin_can_manage_delivery_zones_and_city_fee_is_authoritative(self):
        headers = self.admin_headers()
        created = self.client.post(
            "/api/admin/delivery-zones",
            headers=headers,
            json={
                "state": "Test State",
                "city": "Test City",
                "fee_ngn": "2300.00",
                "is_active": True,
            },
        )

        self.assertEqual(created.status_code, 201, created.text)
        zone_id = created.json()["id"]
        quote = self.client.post(
            "/api/orders/quote",
            json={
                "delivery_state": "Test State",
                "delivery_city": "Test City",
                "items": [{"product_id": self.product.id, "quantity": 1}],
            },
        )
        self.assertEqual(quote.status_code, 200, quote.text)
        self.assertEqual(Decimal(quote.json()["delivery_fee_ngn"]), Decimal("2300.00"))

        updated = self.client.patch(
            f"/api/admin/delivery-zones/{zone_id}",
            headers=headers,
            json={"fee_ngn": "2500.00", "is_active": False},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(Decimal(updated.json()["fee_ngn"]), Decimal("2500.00"))
        self.assertFalse(updated.json()["is_active"])
        active_zones = self.client.get("/api/orders/delivery-zones").json()
        self.assertNotIn(zone_id, {zone["id"] for zone in active_zones})
        unavailable_quote = self.client.post(
            "/api/orders/quote",
            json={
                "delivery_state": "Test State",
                "delivery_city": "Test City",
                "items": [{"product_id": self.product.id, "quantity": 1}],
            },
        )
        self.assertEqual(unavailable_quote.status_code, 422)

    def test_10ml_quote_and_order_use_their_own_price_and_stock(self):
        self.product.price_10ml_ngn = Decimal("10000.00")
        self.product.stock_10ml_quantity = 5
        self.db.commit()
        payload = self.order_payload(quantity=2)
        payload["items"][0]["size_ml"] = 10

        quote = self.client.post(
            "/api/orders/quote",
            json={
                "delivery_state": "Lagos",
                "items": [{"product_id": self.product.id, "size_ml": 10, "quantity": 2}],
            },
        )
        order = self.client.post("/api/orders", json=payload)

        self.assertEqual(quote.status_code, 200, quote.text)
        self.assertEqual(Decimal(quote.json()["subtotal_ngn"]), Decimal("20000.00"))
        self.assertEqual(quote.json()["items"][0]["size_ml"], 10)
        self.assertEqual(order.status_code, 201, order.text)
        self.assertEqual(Decimal(order.json()["subtotal_ngn"]), Decimal("20000.00"))
        self.db.refresh(self.product)
        self.assertEqual(self.product.reserved_10ml_quantity, 2)
        self.assertEqual(self.product.reserved_quantity, 0)

    def test_unconfigured_size_is_rejected(self):
        payload = self.order_payload()
        payload["items"][0]["size_ml"] = 10

        response = self.client.post("/api/orders", json=payload)

        self.assertEqual(response.status_code, 422)

    def test_out_of_stock_sizes_cannot_be_quoted_or_ordered(self):
        self.product.price_10ml_ngn = Decimal("10000.00")
        self.product.stock_quantity = 0
        self.product.stock_10ml_quantity = 0
        self.db.commit()

        for size_ml in (10, 50):
            with self.subTest(size_ml=size_ml):
                item = {"product_id": self.product.id, "size_ml": size_ml, "quantity": 1}
                quote = self.client.post(
                    "/api/orders/quote",
                    json={"delivery_state": "Lagos", "items": [item]},
                )
                payload = self.order_payload(quantity=1)
                payload["items"][0]["size_ml"] = size_ml
                order = self.client.post("/api/orders", json=payload)

                self.assertEqual(quote.status_code, 409)
                self.assertEqual(order.status_code, 409)

        self.db.refresh(self.product)
        self.assertEqual(self.product.stock_quantity, 0)
        self.assertEqual(self.product.stock_10ml_quantity, 0)
        self.assertEqual(self.product.reserved_quantity, 0)
        self.assertEqual(self.product.reserved_10ml_quantity, 0)

    def test_verified_10ml_payment_deducts_only_10ml_stock(self):
        self.product.price_10ml_ngn = Decimal("10000.00")
        self.product.stock_10ml_quantity = 8
        self.db.commit()
        payload = self.order_payload(quantity=2)
        payload["items"][0]["size_ml"] = 10
        created = self.client.post("/api/orders", json=payload).json()
        with patch.object(
            order_routes,
            "_paystack_request",
            return_value={
                "authorization_url": "https://checkout.paystack.com/example",
                "access_code": "test-access-code",
            },
        ):
            initialized = self.client.post(f"/api/orders/{created['reference']}/payment")
        self.assertEqual(initialized.status_code, 200, initialized.text)
        payment_reference = initialized.json()["reference"]
        verified_result = {
            "status": "success",
            "currency": "NGN",
            "amount": 2180000,
            "reference": payment_reference,
            "id": 725001,
            "channel": "card",
            "paid_at": "2025-06-07T08:09:10Z",
        }
        with patch.object(order_routes, "_paystack_request", return_value=verified_result):
            verified = self.client.get(f"/api/payments/verify/{payment_reference}")

        self.assertEqual(verified.status_code, 200, verified.text)
        self.assertEqual(verified.json()["payment_status"], "paid")
        self.db.refresh(self.product)
        self.assertEqual(self.product.stock_10ml_quantity, 6)
        self.assertEqual(self.product.reserved_10ml_quantity, 0)
        self.assertEqual(self.product.stock_quantity, 8)
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()
        self.assertEqual(order.payment_transaction_id, "725001")
        self.assertEqual(order.payment_method, "card")
        self.assertEqual(
            order.paid_at.replace(tzinfo=timezone.utc),
            datetime(2025, 6, 7, 8, 9, 10, tzinfo=timezone.utc),
        )

    def test_order_rejects_insufficient_unreserved_stock(self):
        self.product.reserved_quantity = 7
        self.db.commit()

        response = self.client.post("/api/orders", json=self.order_payload(quantity=2))

        self.assertEqual(response.status_code, 409)
        self.db.refresh(self.product)
        self.assertEqual(self.product.stock_quantity, 8)
        self.assertEqual(self.product.reserved_quantity, 7)

    def test_verified_payment_deducts_stock_once(self):
        created = self.client.post("/api/orders", json=self.order_payload()).json()
        with patch.object(
            order_routes,
            "_paystack_request",
            return_value={
                "authorization_url": "https://checkout.paystack.com/example",
                "access_code": "test-access-code",
            },
        ):
            initialized = self.client.post(f"/api/orders/{created['reference']}/payment")
        self.assertEqual(initialized.status_code, 200, initialized.text)
        payment_reference = initialized.json()["reference"]
        verified_result = {
            "status": "success",
            "currency": "NGN",
            "amount": 2680000,
            "reference": payment_reference,
            "id": 725002,
            "channel": "bank",
        }
        with patch.object(order_routes, "_paystack_request", return_value=verified_result):
            first = self.client.get(f"/api/payments/verify/{payment_reference}")
            second = self.client.get(f"/api/payments/verify/{payment_reference}")

        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json()["payment_status"], "paid")
        self.assertEqual(second.status_code, 200, second.text)
        self.db.refresh(self.product)
        self.assertEqual(self.product.stock_quantity, 6)
        self.assertEqual(self.product.reserved_quantity, 0)
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()
        self.assertEqual(order.payment_transaction_id, "725002")
        self.assertEqual(order.payment_method, "bank")
        self.assertIsNotNone(order.paid_at)
        self.assertEqual(self.db.query(Order).count(), 1)
        movements = self.db.query(StockMovement).filter_by(
            product_id=self.product.id, size_ml=50
        ).all()
        self.assertEqual(len(movements), 1)
        self.assertEqual(movements[0].previous_quantity, 8)
        self.assertEqual(movements[0].new_quantity, 6)
        tracking = self.client.post(
            "/api/orders/track",
            json={
                "reference": created["reference"],
                "email": "customer@example.com",
            },
        )
        self.assertEqual(tracking.status_code, 200, tracking.text)
        self.assertEqual(tracking.json()["payment_status"], "paid")
        admin_orders = self.client.get(
            "/api/admin/orders",
            headers=self.admin_headers(),
        )
        self.assertEqual(admin_orders.status_code, 200, admin_orders.text)
        admin_order = admin_orders.json()[0]
        self.assertEqual(admin_order["payment_status"], "paid")
        self.assertEqual(admin_order["payment_method"], "bank")
        self.assertEqual(admin_order["payment_transaction_id"], "725002")
        self.assertIsNotNone(admin_order["paid_at"])
        self.assertEqual(admin_order["order_status"], "pending")

    def test_failed_payment_releases_reserved_stock_without_deducting_inventory(self):
        created, initialized, _ = self.create_order_and_initialize_payment()
        result = {
            "status": "failed",
            "currency": "NGN",
            "amount": 2680000,
            "reference": initialized["reference"],
            "id": 725003,
            "channel": "card",
        }
        with patch.object(order_routes, "_paystack_request", return_value=result):
            response = self.client.get(f"/api/payments/verify/{initialized['reference']}")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["payment_status"], "failed")
        self.db.refresh(self.product)
        self.assertEqual(self.product.stock_quantity, 8)
        self.assertEqual(self.product.reserved_quantity, 0)
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()
        self.assertEqual(order.payment_method, "card")
        self.assertEqual(order.payment_transaction_id, "725003")
        self.assertIsNone(order.paid_at)

    def test_abandoned_payment_releases_reserved_stock(self):
        created, initialized, _ = self.create_order_and_initialize_payment()
        result = {
            "status": "abandoned",
            "currency": "NGN",
            "amount": 2680000,
            "reference": initialized["reference"],
        }
        with patch.object(order_routes, "_paystack_request", return_value=result):
            response = self.client.get(f"/api/payments/verify/{initialized['reference']}")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["payment_status"], "failed")
        self.db.refresh(self.product)
        self.assertEqual(self.product.stock_quantity, 8)
        self.assertEqual(self.product.reserved_quantity, 0)
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()
        self.assertEqual(order.payment_status, "failed")

    def test_invalid_payment_reference_is_rejected_without_provider_request(self):
        with patch.object(order_routes, "_paystack_request") as paystack_request:
            response = self.client.get("/api/payments/verify/not-a-paystack-reference")

        self.assertEqual(response.status_code, 404)
        paystack_request.assert_not_called()

    def test_wrong_payment_amount_and_currency_are_rejected(self):
        _, initialized, _ = self.create_order_and_initialize_payment()
        results = [
            {
                "status": "success",
                "currency": "NGN",
                "amount": 2680000 - 1,
                "reference": initialized["reference"],
                "id": 725004,
            },
            {
                "status": "success",
                "currency": "USD",
                "amount": 2680000,
                "reference": initialized["reference"],
                "id": 725005,
            },
        ]

        for result in results:
            with self.subTest(currency=result["currency"], amount=result["amount"]):
                with patch.object(order_routes, "_paystack_request", return_value=result):
                    response = self.client.get(
                        f"/api/payments/verify/{initialized['reference']}"
                    )
                self.assertEqual(response.status_code, 409)
                self.db.refresh(self.product)
                self.assertEqual(self.product.stock_quantity, 8)
                self.assertEqual(self.product.reserved_quantity, 2)

        order = self.db.query(Order).one()
        self.assertEqual(order.payment_status, "unpaid")
        self.assertIsNone(order.paid_at)

    def test_provider_reference_must_match_payment_reference(self):
        _, initialized, _ = self.create_order_and_initialize_payment()
        result = {
            "status": "success",
            "currency": "NGN",
            "amount": 2680000,
            "reference": "SOM-P-AAAAAAAAAAAAAAAAAAAAAAAA",
            "id": 725007,
        }

        with patch.object(order_routes, "_paystack_request", return_value=result):
            response = self.client.get(
                f"/api/payments/verify/{initialized['reference']}"
            )

        self.assertEqual(response.status_code, 409)
        order = self.db.query(Order).one()
        self.assertEqual(order.payment_status, "unpaid")
        self.db.refresh(self.product)
        self.assertEqual(self.product.stock_quantity, 8)
        self.assertEqual(self.product.reserved_quantity, 2)

    def test_expired_payment_reservation_is_released_and_marked_expired(self):
        created = self.client.post("/api/orders", json=self.order_payload()).json()
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()
        order.reservation_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.db.commit()

        response = self.client.post(f"/api/orders/{created['reference']}/payment")

        self.assertEqual(response.status_code, 409)
        self.db.refresh(order)
        self.db.refresh(self.product)
        self.assertEqual(order.payment_status, "expired")
        self.assertIsNone(order.reservation_expires_at)
        self.assertEqual(self.product.reserved_quantity, 0)
        self.assertEqual(self.product.stock_quantity, 8)

    def test_late_success_after_expiry_requires_review_and_does_not_fulfill(self):
        created, initialized, _ = self.create_order_and_initialize_payment()
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()
        order.reservation_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.db.commit()
        result = {
            "status": "success",
            "currency": "NGN",
            "amount": 2680000,
            "reference": initialized["reference"],
            "id": 725008,
            "channel": "card",
        }

        with patch.object(order_routes, "_paystack_request", return_value=result):
            response = self.client.get(
                f"/api/payments/verify/{initialized['reference']}"
            )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["payment_status"], "paid_review")
        self.db.refresh(order)
        self.db.refresh(self.product)
        self.assertEqual(order.payment_status, "paid_review")
        self.assertIsNotNone(order.paid_at)
        self.assertEqual(self.product.stock_quantity, 8)
        self.assertEqual(self.product.reserved_quantity, 0)

    def test_tracking_requires_matching_checkout_email_and_returns_customer_summary(self):
        created = self.client.post("/api/orders", json=self.order_payload()).json()
        payload = {"reference": created["reference"], "email": "customer@example.com"}

        response = self.client.post("/api/orders/track", json=payload)

        self.assertEqual(response.status_code, 200, response.text)
        tracking = response.json()
        self.assertEqual(tracking["reference"], created["reference"])
        self.assertEqual(tracking["subtotal_ngn"], "25000.00")
        self.assertEqual(tracking["delivery_fee_ngn"], "1800.00")
        self.assertEqual(tracking["total_ngn"], "26800.00")
        self.assertEqual(tracking["delivery_state"], "Lagos")
        self.assertEqual(tracking["delivery_address"], "1 Test Street")
        self.assertEqual(tracking["items"][0]["product_name"], "Test fragrance")
        self.assertEqual(tracking["items"][0]["size_ml"], 50)
        self.assertEqual(tracking["items"][0]["quantity"], 2)
        self.assertNotIn("customer_name", tracking)
        self.assertNotIn("customer_email", tracking)
        self.assertNotIn("customer_phone", tracking)
        self.assertNotIn("history", tracking)
        self.assertEqual([step["completed"] for step in tracking["timeline"]], [
            True, False, False, False, False, False
        ])

    def test_tracking_mismatch_and_unknown_reference_are_indistinguishable(self):
        created = self.client.post("/api/orders", json=self.order_payload()).json()
        mismatch = self.client.post(
            "/api/orders/track",
            json={"reference": created["reference"], "email": "other@example.com"},
        )
        unknown = self.client.post(
            "/api/orders/track",
            json={"reference": "SOM-000000000000000000000000", "email": "other@example.com"},
        )

        self.assertEqual(mismatch.status_code, 404)
        self.assertEqual(mismatch.json(), unknown.json())

    def test_tracking_timeline_uses_confirmed_payment_and_fulfillment_status(self):
        created = self.client.post("/api/orders", json=self.order_payload()).json()
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()
        order.payment_status = "paid"
        order.paid_at = datetime.now(timezone.utc)
        order.order_status = "processing"
        order.history.append(
            OrderStatusHistory(
                from_status="confirmed",
                to_status="processing",
                note="internal note must not be exposed",
            )
        )
        self.db.commit()

        response = self.client.post(
            "/api/orders/track",
            json={"reference": created["reference"], "email": "customer@example.com"},
        )

        self.assertEqual(response.status_code, 200, response.text)
        timeline = response.json()["timeline"]
        self.assertTrue(timeline[1]["completed"])
        self.assertTrue(timeline[3]["completed"])
        self.assertFalse(timeline[4]["completed"])
        self.assertIsNotNone(timeline[1]["occurred_at"])
        self.assertIsNotNone(timeline[3]["occurred_at"])
        self.assertNotIn("internal note must not be exposed", response.text)

    def test_admin_routes_require_authentication(self):
        response = self.client.get("/api/admin/orders")
        self.assertEqual(response.status_code, 401)

    def test_admin_cannot_mark_payment_as_paid_manually(self):
        created = self.client.post("/api/orders", json=self.order_payload()).json()
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()

        response = self.client.patch(
            f"/api/admin/orders/{order.id}/status",
            headers=self.admin_headers(),
            json={"order_status": "paid", "payment_status": "paid"},
        )

        self.assertEqual(response.status_code, 422)
        self.db.refresh(order)
        self.assertEqual(order.payment_status, "unpaid")
        self.assertEqual(order.order_status, "pending")

    def test_admin_login_returns_token_and_dashboard(self):
        login = self.client.post(
            "/api/auth/login",
            data={"username": "admin@example.test", "password": "test-only-password"},
        )
        self.assertEqual(login.status_code, 200, login.text)
        token = login.json()["access_token"]

        dashboard = self.client.get(
            "/api/admin/dashboard",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(dashboard.status_code, 200, dashboard.text)
        self.assertEqual(dashboard.json()["total_orders"], 0)

    def test_admin_dashboard_reports_paid_and_variant_inventory_metrics(self):
        self.product.price_10ml_ngn = Decimal("10000.00")
        self.product.stock_10ml_quantity = 5
        self.product.reserved_10ml_quantity = 2
        self.product.stock_quantity = 8
        self.product.reserved_quantity = 4
        self.db.add(NewsletterSubscriber(email="active@example.com", is_active=True))
        self.db.add(NewsletterSubscriber(email="inactive@example.com", is_active=False))
        self.db.commit()
        order_payload = self.order_payload(quantity=1)
        unpaid = self.client.post("/api/orders", json=order_payload).json()
        paid = self.client.post("/api/orders", json=order_payload).json()
        self.db.query(Order).filter_by(reference=paid["reference"]).update(
            {Order.payment_status: "paid"}
        )
        self.db.commit()
        headers = self.admin_headers()

        response = self.client.get("/api/admin/dashboard", headers=headers)

        self.assertEqual(response.status_code, 200, response.text)
        summary = response.json()
        self.assertEqual(summary["total_orders"], 2)
        self.assertEqual(summary["paid_orders"], 1)
        self.assertEqual(Decimal(summary["total_revenue_ngn"]), Decimal("14300.00"))
        self.assertEqual(summary["newsletter_subscribers"], 1)
        self.assertEqual(summary["out_of_stock_variants"], 0)
        self.assertEqual(summary["low_stock_variants"], 2)

    def test_admin_inventory_exposes_separate_variant_stock_and_threshold_status(self):
        self.product.price_10ml_ngn = Decimal("10000.00")
        self.product.stock_10ml_quantity = 5
        self.product.reserved_10ml_quantity = 2
        self.product.stock_quantity = 8
        self.product.reserved_quantity = 4
        self.db.commit()

        response = self.client.get(
            "/api/admin/inventory", headers=self.admin_headers()
        )

        self.assertEqual(response.status_code, 200, response.text)
        variants = response.json()[0]["variants"]
        self.assertEqual([item["size_ml"] for item in variants], [10, 50])
        self.assertEqual([item["available_quantity"] for item in variants], [3, 4])
        self.assertEqual([item["stock_status"] for item in variants], ["low_stock", "low_stock"])

    def test_inventory_adjustments_are_authorized_and_audited(self):
        unauthorized = self.client.patch(
            f"/api/admin/products/{self.product.id}",
            json={"stock_quantity": 11},
        )
        self.assertEqual(unauthorized.status_code, 401)

        missing_reason = self.client.patch(
            f"/api/admin/products/{self.product.id}",
            headers=self.admin_headers(),
            json={"stock_quantity": 11},
        )
        self.assertEqual(missing_reason.status_code, 422)

        response = self.client.patch(
            f"/api/admin/products/{self.product.id}",
            headers=self.admin_headers(),
            json={
                "stock_quantity": 11,
                "stock_10ml_quantity": 7,
                "stock_change_reason": "Restock received",
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.db.query(StockMovement).count(), 2)
        ten_ml, fifty_ml = sorted(
            self.db.query(StockMovement).all(), key=lambda movement: movement.size_ml
        )
        self.assertEqual((ten_ml.previous_quantity, ten_ml.new_quantity), (0, 7))
        self.assertEqual((fifty_ml.previous_quantity, fifty_ml.new_quantity), (8, 11))
        self.assertEqual(ten_ml.reason, "Restock received")
        self.assertIsNotNone(ten_ml.changed_by_user_id)

    def test_inventory_and_report_endpoints_require_admin_authentication(self):
        for path in (
            "/api/admin/inventory",
            "/api/admin/inventory/movements",
            "/api/admin/reports",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)

    def test_admin_reports_include_only_paid_revenue_and_sales(self):
        unpaid = self.client.post("/api/orders", json=self.order_payload(quantity=1)).json()
        paid = self.client.post("/api/orders", json=self.order_payload(quantity=2)).json()
        self.db.query(Order).filter_by(reference=paid["reference"]).update(
            {Order.payment_status: "paid"}
        )
        self.db.commit()

        response = self.client.get(
            "/api/admin/reports", headers=self.admin_headers()
        )

        self.assertEqual(response.status_code, 200, response.text)
        report = response.json()
        self.assertEqual(report["paid_orders"], 1)
        self.assertEqual(Decimal(report["paid_revenue_ngn"]), Decimal("26800.00"))
        self.assertEqual(report["best_selling_fragrances"][0]["quantity_sold"], 2)
        self.assertEqual(report["sales_by_size"][0]["size_ml"], 50)
        self.assertEqual(report["sales_by_size"][0]["quantity_sold"], 2)
        self.assertEqual(report["pending_payments"], 1)
        self.assertEqual(
            self.client.get(
                "/api/admin/reports?start_date=2026-12-03&end_date=2026-12-01",
                headers=self.admin_headers(),
            ).status_code,
            422,
        )

    def test_admin_orders_can_filter_payment_status_and_search_reference(self):
        pending = self.client.post("/api/orders", json=self.order_payload(quantity=1)).json()
        paid = self.client.post("/api/orders", json=self.order_payload(quantity=1)).json()
        self.db.query(Order).filter_by(reference=paid["reference"]).update(
            {Order.payment_status: "paid"}
        )
        self.db.commit()

        filtered = self.client.get(
            f"/api/admin/orders?payment_status=paid&search={paid['reference']}",
            headers=self.admin_headers(),
        )
        self.assertEqual(filtered.status_code, 200, filtered.text)
        self.assertEqual([order["reference"] for order in filtered.json()], [paid["reference"]])
        self.assertNotEqual(pending["reference"], paid["reference"])

    def test_admin_orders_are_paginated_and_counted(self):
        for _ in range(3):
            self.client.post("/api/orders", json=self.order_payload(quantity=1))
        headers = self.admin_headers()

        page = self.client.get("/api/admin/orders?limit=2&offset=1", headers=headers)
        count = self.client.get("/api/admin/orders/count", headers=headers)

        self.assertEqual(page.status_code, 200, page.text)
        self.assertEqual(len(page.json()), 2)
        self.assertEqual(count.status_code, 200, count.text)
        self.assertEqual(count.json()["total"], 3)

    def test_newsletter_subscription_is_deduplicated_and_unsubscribable(self):
        payload = {"email": "subscriber@example.com", "consent": True}
        first = self.client.post("/api/newsletter/subscribe", json=payload)
        second = self.client.post("/api/newsletter/subscribe", json=payload)
        unsubscribed = self.client.post("/api/newsletter/unsubscribe", json=payload)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertIn("already subscribed", second.json()["message"])
        self.assertEqual(unsubscribed.status_code, 200)
        self.assertEqual(self.db.query(NewsletterSubscriber).count(), 1)
        self.assertFalse(self.db.query(NewsletterSubscriber).first().is_active)

    def test_newsletter_rejects_invalid_email_missing_consent_and_honeypot(self):
        invalid_email = self.client.post(
            "/api/newsletter/subscribe",
            json={"email": "not-an-email", "consent": True},
        )
        missing_consent = self.client.post(
            "/api/newsletter/subscribe",
            json={"email": "subscriber@example.com", "consent": False},
        )
        spam = self.client.post(
            "/api/newsletter/subscribe",
            json={"email": "bot@example.com", "consent": True, "website": "filled"},
        )

        self.assertEqual(invalid_email.status_code, 422)
        self.assertEqual(missing_consent.status_code, 422)
        self.assertEqual(spam.status_code, 400)
        self.assertEqual(self.db.query(NewsletterSubscriber).count(), 0)

    def test_newsletter_subscription_is_rate_limited(self):
        responses = [
            self.client.post(
                "/api/newsletter/subscribe",
                json={"email": f"subscriber{index}@example.com", "consent": True},
            )
            for index in range(6)
        ]
        self.assertTrue(all(response.status_code == 200 for response in responses[:5]))
        self.assertEqual(responses[5].status_code, 429)

    def test_newsletter_admin_list_and_export_require_admin(self):
        self.db.add(NewsletterSubscriber(email="subscriber@example.com"))
        self.db.commit()

        denied_list = self.client.get("/api/admin/newsletter-subscribers")
        denied_export = self.client.get("/api/admin/newsletter-subscribers/export.csv")
        headers = self.admin_headers()
        allowed_list = self.client.get("/api/admin/newsletter-subscribers", headers=headers)
        allowed_export = self.client.get(
            "/api/admin/newsletter-subscribers/export.csv",
            headers=headers,
        )

        self.assertEqual(denied_list.status_code, 401)
        self.assertEqual(denied_export.status_code, 401)
        self.assertEqual(allowed_list.status_code, 200)
        self.assertEqual(allowed_export.status_code, 200)
        self.assertIn("subscriber@example.com", allowed_export.text)
        self.assertIn("subscribed_at", allowed_export.text)

    def test_order_status_update_sends_notification_once_on_change(self):
        headers = self.admin_headers()
        created = self.client.post("/api/orders", json=self.order_payload()).json()
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()

        with patch.object(admin_routes, "send_order_notification") as notify:
            response = self.client.patch(
                f"/api/admin/orders/{order.id}/status",
                headers=headers,
                json={"order_status": "confirmed"},
            )
            repeated = self.client.patch(
                f"/api/admin/orders/{order.id}/status",
                headers=headers,
                json={"order_status": "confirmed"},
            )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(repeated.status_code, 200, repeated.text)
        notify.assert_called_once()
        notification, event = notify.call_args.args
        self.assertEqual(event, "confirmed")
        self.assertEqual(notification["order_status"], "confirmed")

        with patch.object(admin_routes, "send_order_notification") as cancel_notify:
            cancelled = self.client.patch(
                f"/api/admin/orders/{order.id}/status",
                headers=headers,
                json={"order_status": "cancelled"},
            )
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        cancel_notify.assert_called_once()
        self.assertEqual(cancel_notify.call_args.args[1], "cancelled")

    def test_recommendations_only_return_available_products(self):
        self.product.fragrance_family = "Floral"
        self.product.top_notes = "Rose and citrus"
        self.db.add(Product(
            name="Unavailable fragrance",
            slug="unavailable-fragrance",
            price_ngn=Decimal("10000.00"),
            stock_quantity=0,
            is_active=True,
            fragrance_family="Floral",
            top_notes="Rose",
        ))
        self.db.commit()

        response = self.client.post(
            "/api/orders/recommendations",
            json={"family": "floral", "notes": ["rose"]},
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual([item["name"] for item in response.json()], ["Test fragrance"])

    def test_webhook_rejects_an_invalid_signature(self):
        response = self.client.post(
            "/api/payments/webhook/test",
            content=b'{"event":"charge.success"}',
            headers={"x-paystack-signature": "invalid"},
        )

        self.assertEqual(response.status_code, 401)

    def test_signed_webhook_verifies_and_deduplicates_payment_event(self):
        created, initialized, _ = self.create_order_and_initialize_payment()
        event = {
            "event": "charge.success",
            "data": {"reference": initialized["reference"]},
        }
        body = json.dumps(event, separators=(",", ":")).encode()
        signature = hmac.new(
            b"sk_test_test-only",
            body,
            hashlib.sha512,
        ).hexdigest()
        headers = {"x-paystack-signature": signature}
        verified = {
            "status": "success",
            "currency": "NGN",
            "amount": 2680000,
            "reference": initialized["reference"],
            "id": 725006,
            "channel": "card",
        }

        with patch.object(order_routes, "send_order_notification") as notify, patch.object(
            order_routes,
            "_paystack_request",
            return_value=verified,
        ) as paystack_request:
            first = self.client.post(
                "/api/payments/webhook/test",
                content=body,
                headers=headers,
            )
            duplicate = self.client.post(
                "/api/payments/webhook",
                content=body,
                headers=headers,
            )

        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json()["payment_status"], "paid")
        self.assertFalse(first.json()["duplicate"])
        self.assertEqual(duplicate.status_code, 200, duplicate.text)
        self.assertTrue(duplicate.json()["duplicate"])
        paystack_request.assert_called_once()
        notify.assert_called_once()
        self.assertEqual(notify.call_args.args[1], "payment_confirmed")
        self.assertEqual(self.db.query(PaymentWebhookEvent).count(), 1)
        self.db.refresh(self.product)
        self.assertEqual(self.product.stock_quantity, 6)
        self.assertEqual(self.product.reserved_quantity, 0)
        self.assertEqual(self.db.query(Order).count(), 1)
        order = self.db.query(Order).filter_by(reference=created["reference"]).one()
        self.assertEqual(order.payment_status, "paid")

    def test_unknown_delivery_location_is_rejected(self):
        payload = self.order_payload()
        payload["delivery_state"] = "Unconfigured State"

        response = self.client.post("/api/orders", json=payload)

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
