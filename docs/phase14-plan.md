# Phase 14 plan: Forecast intelligence (draft for owner review)

Scope from `docs/CONTEXT_v3.md` §4 row 14 (owner, 2026-12-05: start from the CONTEXT_v3
description). No prompt file and **no design** covers these parts (searched `design/v3/*`).
Done when (CONTEXT_v3): the range chances sum to 100 %; accuracy is verified on a hand-checked
sample; no wording that recommends a trade.

## 1. What was checked (2026-12-05)

- **We keep too little forecast history today.** Retention keeps the latest 4 runs per model and the
  latest 3 NWS forecasts per station (CONTEXT §9). Accuracy over 30/90 days and a forecast-evolution
  chart both need each run's daily high/low kept for months. **They can only start counting once we
  store them**, so that storage is built first (part 1 below).
- **Stored model data is a temperature series**, not native daily max/min: hourly for NBM and GFS
  (to f054), 3-hourly IFS, 6-hourly AIFS, 3-hourly MOS/LAMP/PFM. A model's "daily high" is the
  highest value in its series within the climate day, so coarse steps under-read the peak (AIFS
  6-hourly most). Accuracy stats will show this; the page will say so.
- **NBM NBP bulletin** (`blend_nbptx.tHHz`, NOMADS/AWS, ~27.5 MB, all stations): per station, for
  each 12-hour max/min period, `TXNMN` (mean), `TXNSD` (sd) and five percentiles `TXNP1/P2/P5/P7/P9`
  = 10th/25th/50th/75th/90th, whole °F. Checked for KDFW (12/05 12Z). **Its max is NBM's 12-hour
  daytime maximum, not the midnight-to-midnight climate-day high** the CLI (and so the markets)
  use: usually close, not identical (a warm night or a front can differ).
- **"Typical time of the daily high"**: our CLI reports carry the time of the max (kept 400 days),
  so a per-station, per-month typical time is available from up to ~1 year of reports; no new
  source needed.
- **HRRR** is not ingested; NBM hourly (NBH) is, at 1-hour steps to ~25 h.

## 2. Proposed design (defaults unless you say otherwise)

**Part 1, now (data only, no UI):** table `forecast_dailies`: per station, source (nbm, gfs, ifs,
aifs, mav, lav, pfm, nws), issue time (run cycle / NWS update time), target climate date, high/low,
value °F, number of time steps used, lead in days. Written by each model ingest and each NWS
forecast ingest; only climate days the run covers completely; kept 120 days. Verification against
the CLI final (high/low) is computed, not stored.

**NBM range chances (Premium):** for today and tomorrow, the chance of each 2 °F range (the market
brackets), computed from NBP: a smooth distribution through the five percentiles (piecewise-linear
CDF between them, normal tails using the mean/sd beyond the 10th/90th), integrated over each whole-°F
range ([65.5, 67.5) for "66–67"). Shown as "NBM model probability, computed by EdgeFront from NBM
percentiles", sums to 100 %, with the NBM daytime-max caveat. Ingest: the NBP of the 00, 06, 12 and 18 UTC
cycles, keeping only our 28 stations' blocks.

**Model accuracy (Premium):** per station, model and lead (day 1, 2, 3): bias and mean absolute error
of the daily high (and low) vs the CLI final, last 30 and 90 days, with the number of days behind each
figure. Shown only from 10 verified days; until then "collecting (N of 10 days)".

**Rise left today (Premium):** high so far (METAR, and 5-minute where available) vs the highest
value still to come today in the latest NBM hourly run (and HRRR if Q2 = yes), plus "the high usually
comes at about 3:40 PM (CLI, last N days this month)". Worded as model guidance, never a prediction
from us.

**NWS forecast evolution (Premium):** how the NWS forecast high/low for today and tomorrow changed
with each forecast update (from part 1's stored values; starts empty).

## 3. Questions for you

- **Q1. Design.** None of the v3 designs show these four parts. Add a design (e.g.
  `design/v3/Forecast.dc.html`), or build from this plan without one?
- **Q2. HRRR** for "rise left today": a new GRIB ingest from NODD AWS (hourly runs to 18 h, a few MB
  per run with byte ranges, like GFS). Add it, or use NBM hourly only for now?
- **Q3. Accuracy backfill.** Accuracy starts empty (10 days before the first figure, 30/90 days to
  fill the windows). The NBM text archive on AWS goes back years, so NBM accuracy could be backfilled
  (~2.6 GB of downloads for 90 days at one cycle a day). Backfill NBM, or start all models from zero?
- **Q4. The NBM daytime max vs climate-day high**: show NBM range chances with the caveat (default),
  or hold them back until we can verify how often the two differ at each station (part 1 collects
  what is needed for that)?

## 4. Decisions (owner, 2026-12-05) and what was built

- **Q1:** designs will come from the owner's designer; until then data + API only (no page UI).
- **Q2 HRRR: yes.** 2 m temperature only, hourly runs, to the end of the local climate day; same
  rules as GFS. Live check: 14Z run, 18 steps, 21.4 MB, 76 s.
- **Q3 NBM backfill: 90 days**, one time, dailies only. It uses NBH + NBS like the live runs
  (~57 MB a day, ~5.2 GB in all: the first estimate of 2.6 GB counted NBS only). Accuracy is
  verified against the CLI final, or the RCC-ACIS daily value where we have no CLI (we keep CLI
  reports only since ingestion began).
- **Q4:** NBM range chances shown now with the caveat "NBM daytime 12-hour max, not the
  midnight-to-midnight climate-day high". After 30 days: per station, how often NBM's daytime max
  matched the CLI high (to be defined with the design).
- Internal + Premium routes (`/api/premium/stations/{id}/forecast/{ranges|accuracy|rise|evolution}`)
  are in the 403 leak list; no page uses them yet.
- Found while testing: model runs that change step (NBM hourly then 3-hourly, LAMP) lost their
  3-hourly days in the archive (fixed); NBP starts 24 h after its cycle, so today's chances come
  from the newest run that still has today (usually 00Z).
