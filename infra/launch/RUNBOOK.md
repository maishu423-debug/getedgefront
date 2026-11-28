# Launch day runbook

Start only when every gate in [CHECKLIST.md](CHECKLIST.md) (A1–A8) is ticked. Do the steps in
order; after each, do its check before going on. Each step says how to undo it. Allow about two
hours, in your daytime (US), not on a Friday.

Railway variables are set at Railway → project → service → **Variables**; changing one redeploys
that service (1–3 minutes). Watch **Deployments** until the new one is green.

## 1. Merge `v2-phase-11-launch` with Stripe still in test mode

1. GitHub: open the Phase 11 PR. All checks green (`python`, `web`, `auth`, `audit`, `docker`,
   `legal`) → **Merge pull request**.
2. Railway deploys api, worker and web automatically.
3. Railway → **web** → Variables: add `STRIPE_MODE=test` (explicit; it is the default).
4. Railway → **web**, **worker**, **backup** → `ALERT_EMAIL` etc. ([monitoring.md](monitoring.md) § 2).

**Check:** every Railway service green; <https://getedgefront.com/status> all OK;
<https://getedgefront.com/api/health/freshness> answers `"status":"ok"`; pricing shows the trial
button for your allow-listed account. Worker logs show no `alert emails off` line.
**Undo:** GitHub → the merged PR → **Revert** → merge the revert PR (redeploys the old version).

## 2. Stripe live (with the test purchases)

[stripe-live.md](stripe-live.md) steps 4–6: setup script with the live key, the five Railway
variables (`STRIPE_MODE=live`), the trial purchase + cancel, the no-trial purchase + refund.

**Check:** the new web deployment is green (not stuck on `refusing to start`); your trial showed
PREMIUM; the cancellation email arrived; Stripe → Webhooks → deliveries all 2xx.
**Undo:** [stripe-live.md](stripe-live.md) step 7 (test values + `STRIPE_MODE=test`).

## 3. Indexing on, sitemap submitted

1. Railway → **web** → `INDEXING_ENABLED=true`.
2. Search Console → **Sitemaps** → `sitemap.xml` → **Submit** ([google-publish.md](google-publish.md)).

**Check:** <https://getedgefront.com/robots.txt> shows `Allow: /` and the sitemap line, with
`/api/`, `/account`, `/signin` etc. disallowed; the homepage response has no
`X-Robots-Tag: noindex` header (PowerShell:
`(Invoke-WebRequest -UseBasicParsing https://getedgefront.com/).Headers['X-Robots-Tag']` prints
nothing).
**Undo:** `INDEXING_ENABLED=false` (pages go back to `noindex`; Google drops them over days).

## 4. HSTS (1 day) and the enforced CSP

1. Railway → **web** → `HSTS_ENABLED=true` (sends `max-age=86400`: 1 day, no subdomains, no
   preload) and `CSP_MODE=enforce`. One deploy.
2. In a **private window**, check that these still work:
   - sign in with email, and **Continue with Google**;
   - Pricing → **Start 7-day free trial** reaches Stripe Checkout (back out without paying);
   - Account → **Manage billing** opens the Stripe portal;
   - as Premium: `/map` shows the street map and markers; a station page shows the 5-minute table;
   - browser console (F12) on those pages shows no red "Content Security Policy" errors.

**Check:** `(Invoke-WebRequest -UseBasicParsing https://getedgefront.com/).Headers['Strict-Transport-Security']`
prints `max-age=86400`; Railway web logs show no `csp violation` lines.
**Undo:** `CSP_MODE` → delete it (back to report-only). HSTS: `HSTS_ENABLED=false`. Browsers that
already saw HSTS keep using HTTPS for at most 1 day, which is harmless (the site is HTTPS-only).
**In 7 days** (if nothing went wrong): `HSTS_MAX_AGE=31536000` and
`HSTS_INCLUDE_SUBDOMAINS=true` (CHECKLIST § B). Never submit to the preload list.

## 5. Final smoke test (private window, real accounts)

1. **Sign up with email** (a fresh address you own) → confirm the email → signed in.
2. Sign out → **Continue with Google** with another account → signed in on the first try.
3. With one of them: **Start 7-day free trial** (real card; nothing charged).
4. See Premium data: the 5-minute table on a station page, `/map` with markers, the header's
   unlocked PRO badge.
5. Account → **Manage billing** → **Cancel** → "Premium until …" and the cancellation email.

**Undo:** nothing to undo; if any step fails, stop and send me what you saw.

## 6. Announce (yours)

## If checkout breaks after launch

Symptoms: "Something went wrong reaching our payment page", webhook alert emails, Stripe showing
failed deliveries.
1. Switch Stripe back to test values + `STRIPE_MODE=test` ([stripe-live.md](stripe-live.md)
   step 7). New visitors see "Subscriptions aren't available right now"; the free site, sign-in and
   existing subscribers' Premium keep working (entitlements come from our mirror).
2. Send me the time it started and the alert email / Railway web log lines around it.
3. After the fix: back to the live values and `STRIPE_MODE=live`; in Stripe → Webhooks → the
   endpoint, **resend** any failed events so the mirror catches up.
