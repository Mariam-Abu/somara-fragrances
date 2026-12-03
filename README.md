# Somara Fragrances — integrated development project

This package contains the existing Somara React storefront and the FastAPI backend, connected through the `/api` endpoints.

## Project structure

- `frontend/` — React + Vite storefront, campaign images, cart, order form, order tracking and admin portal.
- `backend/` — FastAPI API, SQLAlchemy models, PostgreSQL connection, additive Alembic migration, JWT admin authentication, orders, payments, delivery, newsletter, image upload and tests.

## Before running

For security, this package intentionally does **not** include:
- `.env` files
- Python `.venv`
- `node_modules`
- local database files or credentials

Use your own local environment files. Never upload real passwords, JWT secrets or database URLs into a shared ZIP.

## 1. Backend

Open a terminal:

```bash
cd backend
```

Activate your existing virtual environment if you have one, or create a fresh one:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create `.env` only if you do not already have a local one. Do not overwrite
existing credentials:

```bash
test -f .env || cp .env.example .env
```

Make sure `DATABASE_URL` points to your local `somara_db`, and set a strong `JWT_SECRET_KEY`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD`.

The CORS setting should include the local Vite origins:

```env
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Apply the additive migration, then start the API:

```bash
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

API health check: `http://127.0.0.1:8000/api/health`

Swagger docs: `http://127.0.0.1:8000/docs`

The backend creates missing tables and bootstraps the configured admin account on startup. It does not overwrite the password of an existing admin account.

## 2. Frontend

Open a second terminal:

```bash
cd frontend
npm install
```

Create the frontend environment file:

```bash
test -f .env || cp .env.example .env
```

It should contain:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Start the storefront:

```bash
npm run dev
```

Open the local URL printed by Vite (normally `http://localhost:5173`).

## 3. What is connected

### Storefront
- Product collection loads from `GET /api/products`.
- Product details, prices, stock and fragrance notes are read from the API.
- Fragrances can offer independently priced 10 ml and 50 ml sizes; each size has its own inventory, and checkout validates the chosen size and price server-side.
- Cart uses the live product IDs and prices.
- Checkout sends customer details and cart items to `POST /api/orders`.
- Checkout quotes authoritative database prices and configured delivery fees before creating an order.
- Paystack checkout is initialized and verified by the backend; signed webhooks are independently verified.
- Stock is reserved for unpaid orders and deducted only after a verified payment.
- Order tracking uses `GET /api/orders/track/{reference}`.
- Product search, family filtering, sorting, newsletter signup and the product-backed fragrance quiz are connected.

### Admin portal
Open the storefront footer and select **Admin portal**.
- Admin login uses `POST /api/auth/login`.
- Product list uses `GET /api/admin/products`.
- Create products uses `POST /api/admin/products`.
- Edit products uses `PATCH /api/admin/products/{product_id}`.
- Deactivate products uses `DELETE /api/admin/products/{product_id}`.
- Order list uses `GET /api/admin/orders`.
- Order status changes use `PATCH /api/admin/orders/{order_id}/status`.
- The overview reports paid revenue and order/product counts.
- Delivery zones, subscriber status and product-image uploads are manageable by admins.

The admin token is held in browser `sessionStorage` and cleared when the admin logs out or the browser session ends.

## Launch prerequisites and limitations

- Add approved delivery zones and fees through the admin portal before checkout is available.
- Configure Paystack test credentials and the webhook URL before testing payments. No payment credentials are included.
- Configure SMTP to send order/payment/status emails. Sends are background tasks without a durable retry/outbox.
- Product image uploads currently use local disk; configure durable object storage before production on ephemeral or multi-instance hosts.
- Configure Redis through `RATE_LIMIT_STORAGE_URI` for shared login rate limiting in multi-worker deployments.
- Enter product family, intensity, occasion and fragrance-note metadata only from approved product information.
- Test the full payment, fulfillment, cancellation and refund process in Paystack test mode before accepting live orders. A late successful payment after a stock reservation expires is held for manual review.

Run backend tests from `backend/` with `python -m unittest discover -s tests -v`. Run the storefront production build from `frontend/` with `npm run build`.

## Production deployment checklist

1. Provision PostgreSQL and take a verified backup before applying
   `python -m alembic upgrade head`.
2. Set production-only `DATABASE_URL`, a unique high-entropy `JWT_SECRET_KEY`,
   admin credentials, rotated `PAYSTACK_LIVE_SECRET_KEY`,
   `PAYSTACK_LIVE_PUBLIC_KEY`, `PAYSTACK_LIVE_CALLBACK_URL`, `PAYSTACK_MODE`,
   SMTP settings, and `RATE_LIMIT_STORAGE_URI` in the hosting provider's secret
   manager. Never bake them into frontend assets or commit them.
3. Configure Paystack's live webhook to
   `https://<api-host>/api/payments/webhook/live`, and allow only the deployed
   storefront origin in `CORS_ORIGINS`.
4. Configure durable image storage before using product uploads on ephemeral
   hosting. The current implementation stores uploaded images on local disk.
5. Build the frontend with its production `VITE_API_URL`:

   ```bash
   cd frontend
   npm run build
   ```

6. Run the backend behind HTTPS with a production ASGI server, for example:

   ```bash
   cd backend
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
   ```

   Use Redis for shared login limits when running multiple workers. Back up
   PostgreSQL regularly and test restore and migration procedures before
   releases.

## Security reminder

If credentials from an earlier local `.env` were ever shared in a ZIP, rotate the PostgreSQL password, admin password and JWT secret before deployment. Do not commit `.env` to Git.

## Approved Somara brand assets (2 December 2026)
The approved product photography and fragrance-note artwork are stored in `frontend/public/images/`. The homepage slideshow and fragrance sections use the approved group, product and lifestyle photographs with image sizing that preserves the full subject. Product detail views and Aura Check recommendations show each fragrance's approved notes artwork. `aura-check-card.jpeg` is a design reference only; the website renders the Aura Check as an interactive quiz and does not display the card image.

## Environment files
For safety, real `.env` files are not included in this archive. Copy `backend/.env.example` to `backend/.env` and `frontend/.env.example` to `frontend/.env`, then enter your own local configuration. Never share the real `.env` files.
# somara-fragrances
