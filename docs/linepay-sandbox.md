# LINE Pay Sandbox reference

Everything the payment code needs to know, verified against the sandbox
before the M3 implementation starts.

> **Status: to be verified.** The two documented "v3" generations are listed
> below. `docs.line.biz` was unreachable from the development machine at the
> time of writing, so the classic column has to be confirmed live against the
> sandbox. The implementation is isolated in `backend/app/services/linepay.py`
> behind a `LinePayClient` with an `api_generation` switch, so either
> generation can be used without touching the rest of the app.

## Sandbox setup

1. In the LINE Developers Console, create a **Channel** and enable
   **LINE Pay** (sandbox).
2. Under **Developer tools → Manage Link Key**, reveal the **channel ID** and
   **channel secret**. The sandbox uses the same channel credentials as
   production.
3. Each email address may create only one online-payment sandbox account.

### Environment variables

```
LINE_PAY_CHANNEL_ID=...
LINE_PAY_CHANNEL_SECRET=...
LINE_PAY_API_BASE=https://sandbox-api-pay.line.me
LINE_PAY_API_GENERATION=classic   # or "new"
```

## The two API generations

| | Classic v3 (`docs.line.biz`) | New v3 (`developers-pay.line.me/online-api-v3`) |
| --- | --- | --- |
| Request | `POST /v3/payments/requests` | `POST /v3/payments/request` |
| Headers | `Content-Type`, `Authorization: <secret>` | `X-LINE-Authorization`, `X-LINE-Authorization-Nonce`, `X-LINE-ChannelId` |
| Body | `orderId`, `packages[]`, `amount`, `currency`, `confirmUrl`, `cancelUrl` | `orderId`, `packages[].id/amount/products[]`, `amount`, `currency`, `redirectUrls.confirmUrl/cancelUrl` |
| Response | `paymentId`, `redirectUrl` | `info.paymentUrl.web`, `info.transactionId`, `info.paymentAccessToken` |
| Confirm | `POST /v3/payments/confirm` (`paymentId`, `amount`, `checksum`) | `POST /v3/payments/{transactionId}/confirm` (`amount`, `currency`) |
| Base URL | `https://sandbox-api-pay.line.me` | `https://sandbox-api-pay.line.me` |
| Success code | — | `returnCode` `"0000"` |

## Payment flow used by OrderUp

1. The backend validates the cart and creates a **10-minute hold** on the
   items and the pickup slot.
2. The backend calls the request endpoint with:
   - `orderId` = our order code (`OU-XXXXXX`),
   - one `packages[]` entry per stall ticket, so the LINE receipt mirrors our
     per-stall split,
   - `amount` = integer TWD, `currency` = `"TWD"`,
   - `confirmUrl` / `cancelUrl` built from `PUBLIC_BASE_URL`.
3. The SPA redirects the customer to the returned payment URL.
4. LINE Pay returns the customer to `confirmUrl`. The backend **re-checks the
   hold**: if it has expired the payment is *not* confirmed, the hold is
   released and the customer is told to re-order.
5. Otherwise the backend calls the confirm endpoint with `amount` and
   `currency` (plus `checksum`/`paymentId` in the classic generation).
6. On success the order is final, the hold is committed, pickup numbers are
   assigned and the vendor's queue updates over SSE.

A **webhook** endpoint (`POST /api/webhooks/linepay`) validates the
signature and reconciles the payment status, covering the case where the
customer closes the browser before the redirect finishes. A polling fallback
re-checks the request-status endpoint when the webhook is missed.

## Test cards

To be filled in from the sandbox documentation during M3 — the sandbox
documents specific card numbers for success, failure, insufficient funds and
the 3-D Secure confirmation screen.

## Gotchas to confirm

- [ ] Which generation the sandbox actually accepts.
- [ ] The exact test card numbers, expiry dates and CVCs.
- [ ] Which query parameters LINE appends to `confirmUrl`.
- [ ] The signature algorithm and header name for the webhook.
- [ ] Whether confirming twice is idempotent.
- [ ] Maximum `orderId` length and allowed characters.
