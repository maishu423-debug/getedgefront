# EdgeFront v3: more Premium value (plan)

> Starts **after the v2 public launch (Phase 11)**. Research: `claude/RESEARCH_v3_premium_features.md`. Designs: canvas page **"v3 Premium+"**: StationV3 (new parts only), **StationV3Full** (whole station page), Climate, **MapV3** (map layers); Alerts is a bucket-list design.
> Rules unchanged:
> - data only, no trade advice;
> - never fabricate or interpolate data;
> - every value shows its source and time;
> - phase branches, merged only with owner approval and green Postgres CI (merges auto-deploy).
>
> Last updated: 2026-12-03.

## 1. Goal
Make Premium worth $20/month on its own merits. Traders should see:
- what's coming (nearby/upwind stations);
- the exact number each venue settles on;
- how today compares with history;
- what the forecasts say, as ranges;
- (later, bucket list) news the moment it happens (alerts).

## 2. Free vs Premium (v3 additions)
| Feature | Free | Premium |
|---|---|---|
| Venue view: which station each venue uses + our reading of it (no rule text) | ✅ | ✅ (incl. 5-minute peaks) |
| Today vs climate strip (normal high/low, record high/low for today) | ✅ | ✅ |
| Release schedule (next DSM / CLI expected) | ✅ | ✅ |
| Nearby stations panel + map layer (upwind first) | 🔒 teaser (names only) | ✅ live |
| Climate charts (year band, how-often, monthly, calendar, top-10) | 🔒 teaser | ✅ |
| NBM forecast ranges, model accuracy, rise-left-today, NWS forecast changes | 🔒 | ✅ |
| Rain/snow tracker, radar loop | 🔒 | ✅ |
| Metro index estimate, sea-breeze panel, satellite | 🔒 | ✅ |
| API access | — | Separate "Pro + API" plan (Phase 17) |

## 3. Data sources added in v3 (all public / commercial use OK)
- **Nearby ASOS/AWOS stations:** METAR (aviationweather.gov) plus MADIS 5-minute (already in our LDM feed; we just stop filtering to the 28). The station list and coordinates come from the NWS / IEM station metadata.
- **RCC-ACIS** (`data.rcc-acis.org`): daily history, records and normals per station. NCEI 1991–2020 normals.
- **NBM text bulletins:** NBP (percentiles of daily max/min), NBH (hourly), from NOMADS/AWS.
- **HRRR:** hourly temperature for the rest of today, from NODD AWS.
- **MRMS / NEXRAD:** radar and rain estimates, from NODD AWS. **NDBC / CO-OPS** buoys and coastal stations. **GOES** satellite.
- **Not allowed:** real-time aircraft data, restricted mesonets, Weather Underground personal stations (unless licensed later, e.g. Synoptic).

## 4. Phases
| Phase | Scope | Done when |
|---|---|---|
| **12. Nearby stations + venue view** | Neighbour registry (public ASOS/AWOS within 50 km of each settlement station, with distance and bearing; owner reviews the list); ingest their METAR + 5-minute data; **upwind-first sorting** from the settlement station's current wind; "change in the last 30 min" per neighbour; **Nearby panel** on the station page and a **neighbour layer on the map** (Premium) with a **layers panel** (settlement, nearby; later layers show as "coming") and a **30-min change** metric; **venue view** (decided 2026-12-05: per venue show only the station it uses and *our reading so far*, no rule text or settlement wording; venues: Kalshi, Polymarket US, Polymarket (intl), Robinhood. Robinhood settles on a NOAA RTMA grid point, so its station is the *nearest* one and is labelled as such); venue → station mapping in the registry (`docs/venues.md`) | All 28 stations have reviewed neighbour lists; the panel and map layer show live values; the venue toggle shows the right station and rule for each venue with tests; free users see the teaser only |
| **13. Climate + release schedule** | ACIS ingest (history since record start, records, normals), refreshed daily; the **free strip** (normal, record, today's departure); **Premium Climate section**: year-at-a-glance band chart, "how often" histogram (this date ±7 days), monthly summary, calendar heatmap, top-10 lists; **release schedule** learned from our own DSM/CLI arrival times (median per station), with the "next expected" time | Charts match ACIS spot checks; the schedule shows per-station medians; Lighthouse accessibility ≥ 95; every chart has a text summary/table alternative |
| **14. Forecast intelligence** | NBM NBP percentiles → chance for each 2 °F range (labelled "NBM model probability"); **model accuracy** per station/model/lead (bias, MAE, 30/90 days) from stored forecasts vs CLI; **rise left today** (high so far vs HRRR/NBM hourly max for the rest of the day, plus the typical time of the daily high for this station/month); **NWS forecast evolution** chart | The range chances sum to 100%; accuracy is verified on a hand-checked sample; no wording that recommends a trade |
| **15. Rain & snow** | Daily and month-to-date precipitation (METAR hourly, CLI), the trace = 0 rule spelled out, a Kalshi rain market view; an MRMS radar loop and rain estimate around each station; **radar layer on the live map**; snowfall month-to-date | Month-to-date matches CLI; the radar loop loads within 3 s and is accessible (pause, alt text); clearly labelled "radar estimate, not official" |
| **16. Extras** | Kalshi metro index **estimate** from our 5-minute data with Kalshi's published weights/offsets (clearly "estimate"); **sea-breeze panel** (nearest buoy/coastal station: sea temp, onshore wind) for coastal stations; **GOES** visible/cloud loop; **map layers: fronts (NOAA WPC surface analysis), clouds (GOES), buoys & coastal stations (NDBC/CO-OPS)** | Each extra labelled with its source and limits; owner approves each before launch |
| **17. Plans & API** | Annual plan ($200/yr); a "Pro + API" plan (~$49/mo): read-only REST API with keys, rate limits, docs; CSV export | Stripe plans live; API keys can be created and revoked; usage metered |

Each phase gets its own prompt file (`PROMPT_v3_phase12_*.md` …) when we start it.

## 5. Bucket list (later, not scheduled)
- **NOAA RTMA ingest:** Robinhood's markets settle on RTMA grid points (downtown point per city); ingest RTMA from NODD AWS to show that value.
- **New Orleans (KMSY):** a Kalshi city we don't cover; possible 29th station.
- **Climate page "Compare years" view:** the third range tab in design `Climate.dc.html`; dropped from Phase 13 until its content is defined (owner, 2026-12-05).
- **Alerts:** email + browser push (and maybe Telegram/SMS). Rule types: new high/low so far, crosses °F, CLI/DSM issued, 5-minute above the METAR high, upwind drop/wind shift, data delayed. Open: iPhone push needs "Add to Home Screen"; limits per user (suggested 25 rules / 50 notifications a day). Design exists: canvas `Alerts.dc.html`.

## 6. Decisions (owner, 2026-12-03)
- **Q40:** nearby radius **50 km, up to 8 neighbours** per station. Approved.
- **Q41/Q42:** alerts moved to the **bucket list**; decide channels and limits later.
- **Q43:** annual plan **$200/yr**. Approved (built in Phase 17).
