# Somara Fragrances — storefront

This React + Vite frontend is the customer-facing storefront for the existing Somara FastAPI and PostgreSQL application. It uses Tailwind CSS with custom styling for the editorial luxury design.

## Included now
- Responsive homepage with an automatic, manually navigable slideshow using approved Somara photography
- API-backed collection cards and product details with approved product and fragrance-note artwork
- Interactive five-question Aura Check quiz with recommendations based on the live product records
- Existing cart, checkout, payment, delivery, order tracking, admin and newsletter integrations
- Brand story and social links ready for the official handles

## Run locally
1. Install Node.js (LTS) if it is not already installed.
2. Open this folder in VS Code.
3. Open the VS Code terminal and run:

```bash
npm install
npm run dev
```

4. Open the local URL printed by Vite (usually http://localhost:5173).

## Important next steps
- Maintain approved product prices, sizes, stock and fragrance details in the existing admin portal.
- Replace social placeholders with Somara's official Instagram, TikTok and Snapchat URLs.
- Configure Paystack only in the backend. The test callback route is
  `/payment/callback`; configure the frontend host to serve the SPA fallback at
  that path so refreshes and Paystack returns load the storefront application.
- Configure separate test and live webhook URLs in the corresponding Paystack
  dashboards; the backend endpoints are `/api/payments/webhook/test` and
  `/api/payments/webhook/live`.

See the project-level `README.md` for backend setup, API configuration and production guidance.
