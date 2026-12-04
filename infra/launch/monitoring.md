# Monitoring and alerts (owner guide)

Two layers:
1. **UptimeRobot** watches from outside: is the site up, is the data fresh? It still works when
   our own services are down.
2. **EdgeFront's own alert emails** (Resend → `ALERT_EMAIL`) report problems only the app can
   see: Stripe webhook failures, a failed backup, 5-minute data stalled, a source failing 3 runs
   in a row. At most one email per issue per hour, plus one "resolved" email.

## Why UptimeRobot (terms checked 2026-11-29)

The free plan allows commercial use: the terms say "UptimeRobot is available for any use,
including commercial and business use" (changelog entry 2026-05-26, which reversed the late-2024
"non-commercial only" rule). Free: 50 monitors, 5-minute interval, keyword monitors included.
Not allowed: reselling UptimeRobot's alerts or status pages as your own monitoring service (we
don't). Sources: <https://uptimerobot.com/terms>, <https://uptimerobot.com/terms-fair-use/>,
<https://uptimerobot.com/pricing/>.

## 1. UptimeRobot monitors

1. Sign up at <https://uptimerobot.com> (Free plan) and turn on two-factor sign-in
   ([accounts-2fa.md](accounts-2fa.md)).
2. **My Settings → Alert contacts**: your email is there by default. Install the UptimeRobot
   mobile app and sign in to add push alerts (if the app says push needs a paid plan, email alone
   is fine).
3. **+ New monitor**, four times (interval 5 minutes, alert contacts: email and app):

| Type | Friendly name | URL | Setting |
|---|---|---|---|
| Keyword | EdgeFront homepage | `https://getedgefront.com/` | Keyword `Observed weather at the U.S. stations`, alert when **not exists** |
| HTTP(s) | EdgeFront web health | `https://getedgefront.com/api/health` | — |
| HTTP(s) | LDM server | `https://ldm.getedgefront.com/health` | — |
| HTTP(s) | EdgeFront data freshness | `https://getedgefront.com/api/health/freshness` | — (503 = down) |

The freshness check answers **200** only when hourly METARs (checked recently, newest report under
90 min), 5-minute data (newest reading under 30 min) and the NWS forecast are all fresh, and **503**
with the stale feed's name otherwise. It shows states and ages only, never data.

4. **Test:** on the "EdgeFront web health" monitor → **Pause**, then **Start**; or wait for the
   first check. To test an alert for real: temporarily change the keyword monitor's keyword to
   `xyz-not-on-page` → within 5 minutes you get a "down" alert → change it back → "up" alert.
   Note the date in [CHECKLIST.md](CHECKLIST.md) (A7).

## 2. EdgeFront alert emails (Railway variables)

Railway → each service → **Variables**:

| Service | Add |
|---|---|
| web | `ALERT_EMAIL` = the inbox you read daily (Resend and `EMAIL_FROM` are already set) |
| worker | `ALERT_EMAIL`, `RESEND_API_KEY` (same as web), `EMAIL_FROM` (same as web) |
| backup | `ALERT_EMAIL`, `RESEND_API_KEY`, `EMAIL_FROM` (same values) |

What each sends:
- **web:** "Stripe webhook: signature check failed" / "Stripe webhook: an event failed".
- **worker:** "No new 5-minute readings for 30+ minutes" (only while the LDM server answers
  `/health`: otherwise UptimeRobot's LDM monitor tells you); "<source> is failing" when a source
  (METAR, CLI, DSM, forecast, a model) has had no successful run for 3× its schedule. The worker
  logs `alert emails off` at start if a variable is missing.
- **backup:** "Nightly database backup failed".

**Test the web alert** (PowerShell, sends a request Stripe would never send):

```powershell
try { Invoke-WebRequest -UseBasicParsing -Method POST -Uri https://getedgefront.com/api/stripe/webhook -Body '{}' -ContentType 'application/json' -Headers @{ 'stripe-signature' = 't=1,v1=00' } } catch { "status: " + [int]$_.Exception.Response.StatusCode }
```

It prints `status: 400` (refused, as it should be). Within a minute the "signature check failed"
email arrives. A second test within the hour sends nothing
(one per issue per hour).

## 3. Stripe's own webhook failure emails

Stripe emails the account owner when a webhook endpoint keeps failing. Check it's on, in live
mode: **Settings → Personal details → Communication preferences** (or **Notifications**) →
make sure **Webhooks / failing endpoints** emails are enabled for your user.

## 4. /status

<https://getedgefront.com/status> lists every feed honestly: METAR, CLI, DSM (NWS and IEM),
forecast, each model, and the 5-minute feed with stations reporting and the typical delay. A
source is "Delayed" when its last success is older than 3× its schedule; the 5-minute feed when
its newest reading is over 30 minutes old.
