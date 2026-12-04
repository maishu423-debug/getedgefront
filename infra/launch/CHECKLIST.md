# Launch checklist (Phase 11)

Nothing goes live until every **gate** (A1–A8) is ticked. Tick a box only with the evidence
filled in. "Owner" is who does it: **you** (the owner) or **Claude** (code, checks, guides).
The order to work through the guides is in [README.md](README.md).

## A. Gates

| # | Gate | Owner | Status | Evidence |
|---|---|---|---|---|
| A1 | [x] Legal pages merged, email and effective date filled, CI placeholder check passing | you + Claude | done | PR #8 merged 2026-11-28 (`c2dacc1`); `/terms`, `/privacy`, `/refund` live; effective date December 2, 2026; CI `legal` + `docker` green |
| A2 | [ ] Part 3 (current temperature from the NWS API) **decided**: built and live, or dropped | you | waiting for the 24 h report | 24 h collection ends 2026-11-29 ~13:20Z; early data (4 h): NWS "latest" is the same 5-minute data, typically 32 min old vs 13–18 min for MADIS. Decision: ______ |
| A3 | [ ] Stripe live account activated and Managed Payments approved in live mode | you | open | [stripe-live.md](stripe-live.md) steps 1–3. Approval email/screenshot date: ______ |
| A4 | [ ] The support email receives mail | you | open | Test sent from an outside address on ______, arrived ______ ([accounts-2fa.md](accounts-2fa.md) § Support inbox) |
| A5 | [ ] Google sign-in app published ("In production") | you | open | [google-publish.md](google-publish.md). Branding verified on ______, published on ______ |
| A6 | [ ] Backup restore drill passed | you (run) + Claude (check) | open | [../restore.md](../restore.md): run link ______, duration ______, counts match ±1 day |
| A7 | [ ] Monitoring on and alerts reach you | you | open | [monitoring.md](monitoring.md): UptimeRobot monitors up; test alert received on ______; `ALERT_EMAIL` test received on ______ |
| A8 | [x] 48 h continuous 5-minute data, no unexplained gaps | Claude | done | `/api/status/hf-coverage?hours=48` at 2026-12-04 10:55Z: 26/26 feed stations, **0 gaps over 15 min**, 98.5 % of 5-minute slots overall (the newest ~25 min not arrived yet); lowest KSEA 92.9 %, KBOS 93.9 %, KMSP 96.4 %, all single missing slots; delay P50 12–13 min, P95 18–19 min |

## B. Other launch items

| Item | Owner | When | Status |
|---|---|---|---|
| Stripe live: payment methods (cards, Apple Pay, Google Pay, Link only) | Claude (script) + you (run) | launch day | `stripe-setup.mjs --live` prints what it turned off |
| Stripe: "Email me for approval" refund handling; support email checked daily | you | before A3 | [stripe-live.md](stripe-live.md) |
| Stripe: emails about failing webhook endpoints are on | you | before launch | [monitoring.md](monitoring.md) § Stripe |
| Two-factor sign-in on every account, recovery codes offline | you | before launch | [accounts-2fa.md](accounts-2fa.md) |
| Production secrets long, random, not reused | you (check) | before launch | [secrets.md](secrets.md) |
| CSP enforced (`CSP_MODE=enforce`) | you (Railway variable) | launch day, RUNBOOK step 4 | 0 violations found in report-only (Phase 11 report) |
| HSTS on, 1 day (`HSTS_ENABLED=true`) | you | launch day, RUNBOOK step 4 | — |
| **HSTS raised to 1 year + includeSubDomains** (`HSTS_MAX_AGE=31536000`, `HSTS_INCLUDE_SUBDOMAINS=true`) | you | **7 days after HSTS went on without problems** (launch day + 7 = ______) | — never preload |
| Indexing on (`INDEXING_ENABLED=true`) + sitemap submitted | you | launch day, RUNBOOK step 3 | [google-publish.md](google-publish.md) § Sitemap |
| **DMARC to `p=quarantine`** | you | **after 2026-12-11**, if the reports are clean | [dmarc.md](dmarc.md) |
| IEM courtesy email sent | you | before launch | [iem-email.md](iem-email.md) |
| MADIS data application status | you | update here | Status: ______ (date ______) |
| Branding logo for Google (optional) | you | any time | `infra/launch/google-logo-120.png` |
| Slim the map bundle (Lighthouse performance ~60 on /map) | Claude | after launch | listed for later (not quick and safe enough for launch) |
