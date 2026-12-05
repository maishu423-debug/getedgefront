# Phase 13 plan: Climate + release schedule (draft for owner review)

Scope from `docs/CONTEXT_v3.md` §4 row 13. There is no `PROMPT_v3_phase13_*.md` yet; this file plays
that role until you approve or replace it. Designs: `design/v3/StationV3Full.dc.html` (free "today
vs climate" strip, release schedule). The Premium Climate section links to `Climate.dc.html`,
**which is not in the repo** (Q4).

## 1. What was checked (2026-12-05)

Source: RCC-ACIS (`data.rcc-acis.org`, public, no key), our EdgeFront User-Agent.

- **All 28 stations resolve** by ICAO id. History starts 1869 (KNYC) … 1994 (KDEN single station).
  1991–2020 daily normals for 27; **KBKF has no normals** and its ACIS data ends 2026-11-27.
- **Records: single station vs threaded.** The NWS CLI quotes *threaded* records (a city's record
  carried across station moves: Denver's record low −3 °F in 1873 predates the 1994 airport).
  ACIS publishes these as "ThreadEx" stations (`NYCthr`, `DENthr`, …). Checked against the latest
  CLI of every station (record high, record low, normal high, normal low for that date):

  | ACIS source | Record high/low = CLI | Normals = CLI |
  |---|---|---|
  | **Threaded** (24 stations that have one) | **24 / 24** | 23 / 24 (KDFW normal high 60 vs CLI 61) |
  | Single station | 10 / 24 (14 differ on a record, e.g. KMIA high 86 vs 88, KOKC low 16 vs 6) | same as threaded |

- **No thread:** KMDW (Midway; `ORDthr` "Chicago Area" is O'Hare's), KHOU (Hobby; `IAHthr` is
  Bush), KBKF. **No CLI:** KDAL (has `DALthr` "Dallas Area"), KBKF.
- **Ties:** ACIS returns the latest year of a tied record; the CLI shows one year (Denver 69 °F:
  CLI 1885, ACIS 2010). We keep every year it was reached ("69° in 1885, 2010").

## 2. Proposed design (defaults I'll build unless you say otherwise)

**Data**
- `climate_source` per station in `data/stations.yaml`: the ACIS threaded id where one exists
  (25 incl. `DALthr` for KDAL), otherwise the station itself (KMDW, KHOU, KBKF), shown as "station
  record since YYYY" so it is never presented as the official NWS record.
- Table `climate_daily` (station, date, max °F, min °F, precip in, snow in, source id): full history
  since record start, ~0.9 M rows, est. 100–150 MB with indexes (DB today 116 MB; 5 GB volume).
  Precipitation/snow are stored now because Phase 15 needs them; not shown in Phase 13.
- Table `climate_normals` (station, month-day, normal high/low/precip, 1991–2020).
- Worker job, daily 11:00 UTC: re-fetch the last 45 days per station (ACIS revises recent days);
  first run backfills the full history (28 requests, spaced). Health row `climate` on /status.
- Records are **computed from `climate_daily`** for each date (with all tie years), not stored, so
  they stay in step with the data. Today's value never counts toward a record until the CLI final.

**Free strip** (station page, design "Today vs climate"): normal high/low, record high/low with
year(s), today's departure (our high so far minus normal, labelled "so far"). Source line:
"Records and normals: NOAA RCC-ACIS, 1991–2020 normals · records since YYYY".

**Release schedule** (free): from our own arrival times of the CLI and DSM products (stored
`issued_at`/received time), median per station and product over the last 30 days, and "next
expected ~HH:MM" when the next one is due. Shown only with ≥ 7 observations, else "learning".

**Premium Climate section** (needs Q4): year-at-a-glance band (normal range, record range, this
year's highs/lows), "how often" histogram (this date ±7 days, all years), monthly summary,
calendar heatmap, top-10 warmest/coldest for this date. Each chart with a text summary + table.
Free users: teaser.

**Tests**: ACIS parser fixtures, thread/tie handling, records vs a hand-checked CLI sample for all
CLI stations, release-schedule medians, leak tests for the Premium section, axe + Lighthouse ≥ 95.

## 3. Questions for you

- **Q1. KMDW (and KHOU) records:** no threaded record exists. (a) show the single-station record,
  labelled "station record since 1928 (may differ from the NWS record)" — default; (b) show no
  record for them; (c) take the record from that day's CLI when it is published (only for dates the
  CLI covers, so mornings would show none).
- **Q2. KDFW normal high** is 60 in ACIS and 61 in the CLI (other normals match). Show ACIS's value
  with its source (default), or prefer the CLI's normal on days the CLI has one?
- **Q3. KBKF** has no normals and ACIS data stops on Nov 27: show its records only, with "no
  normals published for this station" (default)?
- **Q4. The Climate design** (`Climate.dc.html`) is not in the repo. Please add it (like
  `design/v3/StationV3Full.dc.html`), or tell me to follow CONTEXT_v3's description without it.
- **Q5. Storage:** full history (~100–150 MB) is needed for "how often", top-10 and the calendar.
  OK? (Alternative: fetch per request from ACIS with a cache, which makes our pages depend on
  ACIS being up.)
