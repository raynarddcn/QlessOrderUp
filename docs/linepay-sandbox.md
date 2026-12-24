# LINE Pay Sandbox reference

Everything the payment code needs, **verified against the live sandbox** on
2026-12-25 from this machine.

> **The secrets you need:** `LINE_PAY_CHANNEL_ID` and
> `LINE_PAY_CHANNEL_SECRET`, in the `.env` file at the root of the
> repository. `mise run check-linepay` tells you whether they work, and
> never prints the secret.

## Getting the credentials

1. Sign in at the [LINE Developers Console](https://developers.line.biz/console/).
2. Create a provider if you do not have one, then create a **channel**
   (the type does not matter for the sandbox).
3. In the channel, open **LINE Pay** and enable it. The sandbox is free and
   does not need a merchant application.
4. Go to **Developer tools → Manage Link Key**, press **View** and confirm
   the verification code that is emailed to you.
5. The page shows the **channel ID** and the **channel secret key**.

Put them in `.env`:

```
LINE_PAY_CHANNEL_ID=1234567890
LINE_PAY_CHANNEL_SECRET=xxxxxxxxxxxxxxxx
```

`.env` is gitignored, so the secret never enters the repository.

## What the sandbox actually serves

This was measured, not assumed — the two documented API generations do not
behave the same way.

| Request | Answer |
| --- | --- |
| `POST /v3/payments/requests` (classic, plural) | **404** — the path does not exist on the sandbox host |
| `POST /v3/payments/request` (new, singular) | **200** — this is the one to use |
| `POST /v2/payments/request` | 200, but it wants the old header set |

So the implementation uses the **new** generation.

### The headers

Every request carries three headers. The sandbox confirms each one in turn
when it is missing:

| Header | Value | Error when missing |
| --- | --- | --- |
| `X-LINE-ChannelId` | the channel id | `1106 channelId is required header` |
| `X-LINE-Authorization` | a Base64 HMAC-SHA256 signature | `1106 authorization is required header` |
| `X-LINE-Authorization-Nonce` | a fresh nonce per request | `1106 authorization-nonce is required header` |

With all three present and a dummy channel id, the sandbox answers
`1104 Merchant not found` — which is how we know the header set is right.

### The signature

```
message  = channel_secret + api_path + body_string + nonce
signature = base64(hmac_sha256(key = channel_secret, message))
```

The **channel secret is the key**, and it is also the first thing in the
message. For a GET the body is replaced by the query string. The nonce is
anything unique per request — a millisecond timestamp plus a random suffix
is enough.

Implemented in `backend/app/services/linepay.py::sign`.

### The answers

The sandbox answers with **HTTP 200 even when it refuses**, so the
`returnCode` in the body is what matters:

| `returnCode` | Meaning |
| --- | --- |
| `0000` | success |
| `1106` | a header is missing or wrong |
| `1104` | the channel is not known |

A successful payment request answers with:

```json
{ "returnCode": "0000",
  "info": { "transactionId": "...", "paymentAccessToken": "...",
            "paymentUrl": { "web": "https://...", "app": "..." } } }
```

The `paymentUrl.web` is where the customer goes to approve the payment.

## The flow OrderUp uses

1. The backend validates the cart and creates a **10-minute hold** on the
   items and the pickup slot.
2. The backend posts to `/v3/payments/request` with:
   - `orderId` = our order code (`OU-XXXXXXC`),
   - one `packages[]` entry per stall ticket, so the LINE receipt mirrors
     the split the customer sees,
   - `amount` = integer TWD, `currency` = `"TWD"`,
   - `redirectUrls.confirmUrl` / `cancelUrl` built from `PUBLIC_BASE_URL`.
3. The customer is sent to `info.paymentUrl.web`.
4. LINE sends the browser back to `/api/payments/linepay/confirm`. The
   backend **re-checks the hold**: if it has expired the payment is *not*
   confirmed, the hold is released and the customer is told to re-order.
5. Otherwise the backend confirms with
   `POST /v3/payments/{transactionId}/confirm` (`amount`, `currency`).
6. On success the order is final, the hold is committed, the pickup numbers
   are assigned and the vendor's queue updates over SSE.

A **webhook** (`POST /api/webhooks/linepay`) validates the signature over
the raw body and reconciles the payment status, covering the case where the
customer closes the browser before approving. A polling fallback re-checks
the payment when the webhook is missed.

## Still to verify

- [ ] The webhook's signature header name and algorithm (the request
      signature signs `secret + path + body + nonce`; the webhook probably
      signs the body alone — confirm it).
- [ ] Whether confirming twice is idempotent.
- [ ] The exact sandbox test card numbers, expiry dates and CVCs, and how
      the sandbox simulates a failure.
- [ ] Whether the `confirmUrl` receives `orderId` and a transaction id as
      query parameters, or whether the transaction id only comes back
      through the webhook.
- [ ] Maximum `orderId` length and allowed characters.

## Check it yourself

```bash
mise run check-linepay
```

It signs a request with your credentials and asks the sandbox for one
payment, then prints the payment URL. Open that URL to see the sandbox
payment page.
