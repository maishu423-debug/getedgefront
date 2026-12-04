# After launch: the 48-hour health check

Check at **+1 hour**, **+24 hours** and **+48 hours** after RUNBOOK step 5. Each takes about 10
minutes. Anything red: note the time and send it to me.

| What | Where | Healthy |
|---|---|---|
| Uptime alerts | UptimeRobot dashboard (and your email/app) | all 4 monitors up; no "down" alerts, or only short ones you understand |
| Data freshness | <https://getedgefront.com/api/health/freshness> and <https://getedgefront.com/status> | `"status":"ok"`; every row OK (a model can lag a run; the 5-minute row OK) |
| Stripe webhooks | Stripe (live) → **Developers → Webhooks** → the endpoint → **Event deliveries** | every delivery 2xx; no "failing endpoint" email |
| Sign-ups and trials | Stripe → **Subscriptions** (trials) and **Customers**; Railway → web logs, search `account deleted` / errors | numbers look plausible; no checkout errors (`checkout session failed`) |
| Error logs | Railway → **web**, **api**, **worker** → Logs, filter `"level":"ERROR"` | none, or only known upstream blips (e.g. an NWS 503 that recovered) |
| Our alert emails | your `ALERT_EMAIL` inbox | none, or each followed by a "resolved" email |
| CSP violations | Railway → **web** → Logs, search `csp violation` | none. A violation line shows only the directive, the blocked origin and the page path: send it to me |
| Email delivery | Resend → **Emails** (bounces/complaints) and **Logs** | bounce rate under ~2 %, no complaints; verification and reset emails "delivered" |
| Backups | Railway → **backup** → latest run (after 07:30 UTC) | ends with `backup complete`; no "backup failed" email |

At +48 h also: the 5-minute coverage for the launch window,
<https://getedgefront.com/api/status/hf-coverage?hours=48> (per station: readings, gaps, delay).

## Who to contact when a provider breaks

| Provider | What it runs | Status page | Support |
|---|---|---|---|
| Railway | web, api, worker, backup, Postgres | <https://status.railway.com> | <https://station.railway.com> (help station), or Discord |
| Stripe | payments, Managed Payments (Link) | <https://status.stripe.com> | Dashboard → **?** → Contact support (chat, 24/7) |
| Google Cloud (sign-in) | OAuth | <https://status.cloud.google.com> | <https://support.google.com/cloud> |
| Resend | all emails | <https://resend-status.com> | <https://resend.com/help> |
| Namecheap | DNS, domain | <https://www.namecheap.com/status-updates/> | live chat on namecheap.com |
| AWS | backup bucket | <https://health.aws.amazon.com/health/status> | console → Support Center (basic plan: account/billing only) |
| NOAA AWC (METAR) | hourly METARs | <https://aviationweather.gov> (banner) | <https://aviationweather.gov/help/contact> |
| NWS API (CLI, DSM, forecasts) | api.weather.gov | <https://www.weather.gov/documentation/services-web-api> | NWS API GitHub discussions |
| NOAA MADIS (5-minute data) | via your LDM server | <https://madis.ncep.noaa.gov> | MADIS support email on that site |
| LDM server | DigitalOcean droplet `143.110.213.207` | <https://status.digitalocean.com> | DigitalOcean support ticket |
| OpenFreeMap | map tiles (Premium map) | <https://openfreemap.org> | no SLA; the map falls back to the outline by itself |
