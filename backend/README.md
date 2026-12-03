# Somara Fragrances backend

FastAPI + PostgreSQL API for the Somara storefront.

Products support their configured primary size and an optional 10 ml option,
with separate prices and inventory for each. Orders save the selected size and
use the API's price and stock values rather than trusting the storefront.

## Requirements

- Python 3.11+
- PostgreSQL 14+

## Local setup

Run every backend command from this directory:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create `.env` only if you do not already have one. Never overwrite an existing
environment file:

```bash
test -f .env || cp .env.example .env
```

Configure a local PostgreSQL database, a strong unique `JWT_SECRET_KEY`, and
local admin credentials in `.env`. Run the additive migration before starting
the app:

```bash
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

The migration adds tables and nullable/defaulted columns; it does not delete or
reset products, users, or orders. It is intentionally forward-only. Back up the
database before applying migrations in any shared or production environment.

- Health check: <http://127.0.0.1:8000/api/health>
- API docs: <http://127.0.0.1:8000/docs>
- Newsletter subscription requires explicit consent at
  `POST /api/newsletter/subscribe`; subscribers can unsubscribe with
  `POST /api/newsletter/unsubscribe`. Admin subscriber listing and CSV export
  are protected by the existing admin authentication.

The first startup creates the configured admin only if that email is not
already present. Existing admin passwords are not changed.

## Configuration

Required: `DATABASE_URL`, `JWT_SECRET_KEY`, and `ADMIN_PASSWORD`.

Optional:

- `PAYSTACK_MODE`: active payment mode (`test` by default, or `live`).
- `PAYSTACK_TEST_SECRET_KEY`, `PAYSTACK_TEST_PUBLIC_KEY` and
  `PAYSTACK_TEST_CALLBACK_URL`: test credentials and the test return URL.
- `PAYSTACK_LIVE_SECRET_KEY`, `PAYSTACK_LIVE_PUBLIC_KEY` and
  `PAYSTACK_LIVE_CALLBACK_URL`: live credentials and return URL. Live
  initialization requires a configured HTTPS callback.
- `PAYSTACK_SECRET_KEY`, `PAYSTACK_PUBLIC_KEY` and `PAYSTACK_CALLBACK_URL`:
  optional active-mode compatibility settings; environment-specific settings
  take precedence. Keep every secret in the backend environment only.
- `ORDER_RESERVATION_MINUTES`: unpaid stock reservation lifetime (default 30).
- `UPLOAD_DIRECTORY`, `MAX_UPLOAD_SIZE_BYTES`: local product image storage.
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`,
  `SMTP_FROM_EMAIL`, `SMTP_USE_STARTTLS`: order and payment email notifications.
- `EMAIL_DELIVERY_MODE`: `preview` (default; logs only non-sensitive delivery
  metadata and never sends) or `smtp` (sends through the configured SMTP
  provider). Configure SMTP credentials only in the backend environment.
- `RATE_LIMIT_STORAGE_URI`: use a shared Redis URI in multi-worker deployments.
  Without it, rate limiting uses per-process memory and is suitable only for
  local/single-process use. Newsletter subscribe/unsubscribe endpoints are
  limited to five requests per minute per client.

Only placeholders belong in `.env.example`. Do not commit `.env` or provider
credentials.

## Delivery and payment setup

Delivery is unavailable until an admin creates an active state or city delivery
zone with an approved fee. The checkout uses the configured fee and stores it
on the order so later fee changes do not rewrite order history.

Payment initialization and verification are server-side. The storefront return
route is `/payment/callback`; set the backend `PAYSTACK_TEST_CALLBACK_URL` (or
active-mode `PAYSTACK_CALLBACK_URL`) to
`http://localhost:5173/payment/callback` for local test mode. The callback
reference is sent to the backend for verification; the redirect itself never
marks an order as paid.

Configure Paystack's test webhook to
`https://<public-api-host>/api/payments/webhook/test` and its live webhook to
`https://<public-api-host>/api/payments/webhook/live`. The existing
`/api/payments/webhook` endpoint remains an alias for the active
`PAYSTACK_MODE`. Test and live webhook signatures use their corresponding
environment secret, and transactions are independently verified with Paystack
before an order is marked paid. Each order records its payment environment so
callbacks and webhooks continue to verify against the same key set.

Local Paystack callbacks can return to localhost, but Paystack cannot deliver
webhooks to localhost without a secure public tunnel. Do not configure live
keys or URLs until the production frontend and API domains are known and the
credentials have been rotated and stored securely. If the selected mode or its
callback is not configured, checkout cannot begin payment. Payment method,
provider transaction ID, and payment time are stored separately from
fulfillment status. Signed webhook events are deduplicated by environment,
event type, and payment reference.

Stock is reserved while payment is pending and decremented only after verified
payment. Expired reservations are released on subsequent order activity. A
late payment after its reservation was released is marked `paid_review` and
must be manually reconciled or refunded; it is not fulfilled automatically.

Uploads are validated and saved to local disk. For production on ephemeral or
multi-instance hosts, replace local storage with durable object storage before
relying on uploaded images.

## Tests

Run isolated backend tests with:

```bash
python -m unittest discover -s tests -v
```

The tests use a temporary SQLite database and mocked Paystack responses; they
do not connect to the configured PostgreSQL database or Paystack.

## Current limitations

- No email outbox/retry queue is present. SMTP sends run as background tasks;
  configure a reliable SMTP service and monitor application logs.
- Newsletter signup is stored and deduplicated, but no campaign delivery tool
  is connected.
- Uploaded images use local disk storage.
- Rate limiting needs shared Redis storage for multiple workers.
- Delivery zone configuration and product fragrance metadata must be entered
  from approved business information; no prices, notes, fees, or social URLs
  are supplied by defaults.
