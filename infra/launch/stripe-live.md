# Stripe: switching to live mode (owner guide)

What the code does (Phase 11 B1): the web server only starts when `STRIPE_MODE` matches the key:
`STRIPE_MODE=test` (or unset) needs an `sk_test_`/`rk_test_` key, `STRIPE_MODE=live` an
`sk_live_`/`rk_live_` key. A mismatch stops the new deployment with the log line
`refusing to start: Stripe mode and key don't match`, and Railway keeps the previous deployment
running. In live mode everyone may subscribe; in test mode only `BILLING_TEST_ALLOWLIST` emails.

Never paste a key into chat. Keys go into Railway variables, or into your own PowerShell window
for one command (step 4).

## 1. Activate the live account and Managed Payments

1. Sign in at <https://dashboard.stripe.com>. Top right, switch **Test mode** off.
2. Click **Activate payments** (or **Complete your profile**) and fill in every step:
   business type **Sole proprietorship**, Florida address, your SSN or EIN, the bank account for
   payouts, and the public details (step 3 below). Submit.
3. Go to **Settings → Managed Payments** (in live mode) and finish the Managed Payments
   application/review there. Wait for the approval email.
4. Tick **A3** in [CHECKLIST.md](CHECKLIST.md) with the approval date.

## 2. Refund handling: "Email me for approval"

1. Live mode: **Settings → Managed Payments**.
2. Find the refund requests setting (customers can ask Link for refunds) and choose
   **Email me for approval**. Save.
3. If the wording differs, pick the option where Stripe/Link asks you before refunding.

## 3. Public details and the support email

Stripe can refund on its own if a customer escalation goes unanswered for 48 hours, so this
must be an inbox you read every day.

1. Live mode: **Settings → Business → Public details**.
2. Set:
   - **Support email:** `support@getedgefront.com` (must be the inbox you check daily: gate A4)
   - **Support URL:** `https://getedgefront.com/refund`
   - **Website:** `https://getedgefront.com`
   - **Privacy policy:** `https://getedgefront.com/privacy`
   - **Terms of service:** `https://getedgefront.com/terms`
   - **Statement descriptor:** `GETEDGEFRONT.COM` (what appears on card statements)
3. Save. The setup script (step 4) prints these back as a check.

## 4. Run the setup script with the live key (this command only)

In **PowerShell** on your PC. The key is typed into your own window, kept only for these
commands, then removed.

```powershell
cd D:\LooserGang\GetEdgeFront\apps\web
$s = Read-Host "Live secret key (sk_live_...)" -AsSecureString
$env:STRIPE_SECRET_KEY = [Runtime.InteropServices.Marshal]::PtrToStringAuth([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
node scripts/stripe-setup.mjs --live --webhook-url https://getedgefront.com/api/stripe/webhook
Remove-Item Env:STRIPE_SECRET_KEY; Remove-Variable s
```

It creates or checks, and prints IDs only (never a secret):
- product **EdgeFront Premium** (tax code `txcd_10000000`) and the **$20.00 USD / month,
  tax-exclusive** price;
- the **Customer Portal**: cancel at period end, no proration, no cancellation-reason question,
  update card, invoice history, no plan switching;
- the **webhook** `https://getedgefront.com/api/stripe/webhook` with the same 7 events as test;
- the **3 Managed Payments payment-method configurations**: cards, Apple Pay, Google Pay and
  Link only. It prints `turned off now: …` for each, and lists any method Stripe doesn't let the
  API change (turn those off by hand: **Settings → Payment methods**);
- the public details from step 3 (✓ or ⚠).

Copy the printed `STRIPE_PRICE_ID` and `STRIPE_PORTAL_CONFIGURATION_ID`. Then get the webhook's
signing secret: **Developers → Webhooks → `https://getedgefront.com/api/stripe/webhook` →
Signing secret → Reveal**.

## 5. Railway variables (web)

Railway → project → **web** → **Variables**. Before changing anything, write down the current
test values somewhere private (or keep them in your `.env`), for the rollback in step 7.

| Variable | Value |
|---|---|
| `STRIPE_SECRET_KEY` | the live `sk_live_…` key |
| `STRIPE_WEBHOOK_SECRET` | the live webhook's signing secret (step 4) |
| `STRIPE_PRICE_ID` | printed by the script |
| `STRIPE_PORTAL_CONFIGURATION_ID` | printed by the script |
| `STRIPE_MODE` | `live` |

Set all five in one go (Railway's **Raw Editor** or before clicking **Deploy**), so the service
restarts once. Watch **Deployments**: the new one must turn green. If its logs show
`refusing to start`, a value doesn't match: the old deployment is still serving; fix the variable.

## 6. Live test purchases (your own real card)

1. In a private window, sign in to your own EdgeFront account → **Pricing** → **Start 7-day
   free trial** → pay with your real card. Nothing is charged (7-day trial).
2. Back on the site: the header badge shows **PREMIUM**, Account shows **FREE TRIAL** with the
   trial end date, a station page shows the 5-minute section.
3. Account → **Manage billing** → **Cancel subscription** → confirm.
4. Account shows **Premium until …**, and the email "Your Premium subscription is cancelled. You
   keep Premium until … You won't be charged again." arrives within a few minutes.
5. **No-trial purchase.** The trial is once per account, so the account from step 1 now sees
   **Subscribe** (no trial). If it still shows Premium (cancelled but not ended), use Stripe →
   **Subscriptions** → that subscription → **Cancel subscription → Immediately** first. Then
   **Pricing → Subscribe**: your card is charged $20 + tax now.
6. **Refund it:** Stripe → **Payments** → the $20 payment → **Refund** (full). Then
   **Subscriptions** → the new subscription → **Cancel subscription → Immediately**.
7. Within a minute, EdgeFront's Account page shows the **Free** plan again (the webhook mirrored
   the cancellation). Note: EdgeFront mirrors subscriptions, not individual refunds; the refund
   itself shows in Stripe and on your card statement in 5–10 business days.
8. Stripe → **Developers → Webhooks → the endpoint → Event deliveries**: every delivery 2xx.

## 7. Rollback (checkout broken, or anything wrong)

Railway → web → Variables: put the **test** values back (`STRIPE_SECRET_KEY` = `sk_test_…`,
`STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_ID`, `STRIPE_PORTAL_CONFIGURATION_ID` from test mode) and
`STRIPE_MODE=test`. Deploy. The allowlist is back: only `BILLING_TEST_ALLOWLIST` emails can start
checkout; everyone else sees "Subscriptions aren't available right now". The free site keeps
working throughout. Existing live subscribers keep their subscriptions in Stripe; fix forward and
switch back to live.
