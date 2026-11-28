# Launch guides (Phase 11)

Work through them in this order. The gates and their evidence live in
[CHECKLIST.md](CHECKLIST.md).

| # | Guide | What it is for | When |
|---|---|---|---|
| 1 | [accounts-2fa.md](accounts-2fa.md) | Two-factor sign-in on every account, recovery codes offline, and the support inbox test (gate A4) | first, before anything else |
| 2 | [secrets.md](secrets.md) | Check the production secrets are long, random and not reused; how to rotate (and who gets signed out) | before launch |
| 3 | [stripe-live.md](stripe-live.md) | Activate Stripe live + Managed Payments, refund approval, public details (steps 1–3, gate A3); live setup, variables and test purchases (steps 4–7, launch day) | start now: Stripe's review takes days |
| 4 | [google-publish.md](google-publish.md) | Search Console domain verification, Branding, publish the sign-in app (gate A5); sitemap on launch day | start now: Google's check can take days |
| 5 | [monitoring.md](monitoring.md) | UptimeRobot monitors, our alert emails (`ALERT_EMAIL`), Stripe's failing-webhook emails (gate A7) | after the Phase 11 merge |
| 6 | [../restore.md](../restore.md) | Run the backup restore drill in GitHub Actions and compare with production (gate A6); disaster recovery steps | after the first nightly backup |
| 7 | [iem-email.md](iem-email.md) | Courtesy email to the Iowa Environmental Mesonet (draft) | any time before launch |
| 8 | [RUNBOOK.md](RUNBOOK.md) | Launch day, step by step, with checks and undo for each | launch day |
| 9 | [48h-check.md](48h-check.md) | What to look at +1 h, +24 h, +48 h after launch; who to call per provider | after launch |
| 10 | [dmarc.md](dmarc.md) | DMARC from `p=none` to `p=quarantine` | after 2026-12-11 |

Also here: `google-logo-120.png`, the EdgeFront mark for the Google Branding page (optional).
