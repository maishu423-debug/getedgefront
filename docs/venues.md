# Venue rules: which station and which number each venue settles on (v3 Phase 12 D)

Checked **2026-12-04** from each venue's own published material (sources at the end). Nothing
here is a guess: where a rule could not be read, it is listed under **Open questions** and the
venue view does not use it until you answer.

## Decisions (owner, 2026-12-04)

- **Kalshi:** described as "the high/low at <CLI location> as reported by The Weather Company (NWS
  climate report location)". Kalshi removed from KDTW, added to KOKC.
- **Polymarket:** two toggle options. **Polymarket US** (polymarket.us, CFTC: NWS CLI, 6 cities)
  and **Polymarket (intl)** (polymarket.com: Aviation Weather Center METAR stations). Polymarket
  (intl) shows its station and source but **no number** until the rule text is confirmed.
- **Robinhood:** "Robinhood settles on NOAA RTMA at <lat, lon> (<city>); we don't have that data
  yet." No number. Our nearest station to that point is shown with its distance, labelled "not
  Robinhood's source". KCLT, KBNA, KJAX and KDTW stay on the site as "nearest station to
  Robinhood's <city> point". RTMA ingest is a future phase (CONTEXT).
- **New Orleans (KMSY)** is a Kalshi city: noted in CONTEXT as a possible 29th station, not added.

## Decisions (owner, 2026-12-05)

- **No venue rules on the site.** We are data providers: venue names stay as plain labels (which
  station a market uses), no logos, the "not affiliated" footer stays. The venue box shows only
  "Station: X" and "Our reading so far today". The rule wording in this file is internal reference.
- **Polymarket (intl)** shows our reading too. Its station is the `ids=` in each market's
  Resolution Source link (not its rules text, which is no longer needed). A monthly worker job
  (`venue_check`, 1st of the month 10:30 UTC) re-reads those links from Polymarket's public Gamma
  API and logs a warning if a station changes or a market appears for one of our cities; the
  mapping is changed by hand only.
- **Robinhood ≈** shows our reading of the station nearest its RTMA point, with the line
  "Nearest station to Robinhood's point · not its data source".

## Summary (as implemented: `data/venues.yaml`, `data/stations.yaml`)

| Venue | Source named in the rules | Stations | On the site |
|---|---|---|---|
| **Kalshi** | The Weather Company first, then the NWS (GLOBALTEMPERATURE terms) | the CLI location of each market (20 of our cities) | station + "our reading so far" |
| **Polymarket US** | NWS Daily Climate Report (CLI) | KNYC, KSFO, KMIA, KMDW, KLAX, KPHL | station + "our reading so far" |
| **Polymarket (intl)** | Aviation Weather Center METAR (Resolution Source) | KLGA, KORD, KDAL, KATL, KMIA, KSEA, KDEN, KHOU, KSFO, KAUS, KLAX; lows also at KLGA, KMIA, KSEA, KDEN, KHOU, KAUS, KLAX (open markets, 2026-12-05) | station + "our reading so far" |
| **Robinhood ≈** | NOAA RTMA grid point, "not Weather Underground" | none (22 grid points) | our nearest station + "our reading so far" + "Nearest station to Robinhood's point · not its data source" |

## Polymarket US: the CFTC filing of 2026-11-18 (TEMPMETARD)

Source: https://www.cftc.gov/filings/orgrules/rules11182655567.pdf, "QCX LLC – CFTC Regulation 40.6
Notification of Amendment to Product Self-Certification for Temperature Contracts: METAR
(TEMPMETARD)", signed November 18, 2026. "The Exchange intends to list the Products no earlier than
December 3, 2026." Summary of amendments: "Clarifying the Terms and Conditions of the Contracts as
well as the Explanation and Analysis, including clarification on source agencies, payout criterion,
settlement procedures, eligibility, and contract specifications."

**What it is:** an amendment to an existing Polymarket US product, **TEMPMETARD**, "TEMPERATURE
CONTRACTS: METAR", with product name "Will the {type} temperature in {geography} during {period} be
{condition} {value}?". It is a **separate product from the CLI-based temperature contracts** described
in the Polymarket US weather FAQ; it does not change the CLI rule. Which cities/stations it lists is
not in the filing ("{geography}… identified by its four-character METAR station identifier"; "The
designated station must publish routine METAR observations through the Aviation Weather Center").

Rule text (verbatim):
- Sources: "Primary Source: The NOAA National Weather Service Aviation Weather Center. Secondary Source:
  The NOAA National Centers for Environmental Information (NCEI). Tertiary Source: Weather Underground."
- "An observation designated SPECI is disregarded; every observation designated METAR, including a
  corrected observation (COR), is routine."
- "Temperature is read in tenths of a degree Celsius from the hourly temperature and dew point group
  (T group) in the remarks of an observation where that group is reported, and in whole degrees
  Celsius from the temperature group in the body of that observation where it is not"
- "the Source value is converted at °F = (°C × 1.8) + 32 … and the converted value … is rounded to the
  precision in which {value} is stated, with a value ending in exactly one half rounded up to the next
  higher increment, before comparison."
- Day: "each calendar day in the period runs from 12:00:00 AM to 11:59:59 PM local standard time at
  that station."
- NCEI fallback: used only "where no routine METAR observation reporting a temperature with an
  observation time within {period} is available", applying the same method to the METAR text in the
  GHCNh REM field. Weather Underground only under "No Data by Expiration" (neither source published
  within 72 hours), using "hourly observation history … its daily summary values are not used."

**Open:** which Polymarket US markets currently use TEMPMETARD instead of the CLI (the FAQ still lists
the CLI for its 6 cities). If you know a TEMPMETARD market's city, I can show "highest routine METAR so
far" for it exactly by this rule (we already store the T-group and SPECI/COR flags).

## Kalshi: city → station (live markets, 2026-12-04)

From each open market's `rules_primary` text (Kalshi public API) and the series' settlement
source. All cities have **daily high and daily low** markets unless noted.

| City | CLI location in the rule | Our station | High | Low | Series |
|---|---|---|---|---|---|
| New York | CLINYC (Central Park) | KNYC | ✓ | ✓ | KXHIGHNY, KXLOWTNYC |
| Chicago | CLIMDW (Midway) | KMDW | ✓ | ✓ | KXHIGHCHI, KXLOWTCHI |
| Los Angeles | CLILAX | KLAX | ✓ | ✓ | KXHIGHLAX, KXLOWTLAX |
| Miami | CLIMIA | KMIA | ✓ | ✓ | KXHIGHMIA, KXLOWTMIA |
| Austin | CLIAUS | KAUS | ✓ | ✓ | KXHIGHAUS, KXLOWTAUS |
| Denver | CLIDEN | KDEN | ✓ | ✓ | KXHIGHDEN, KXLOWTDEN |
| Philadelphia | CLIPHL | KPHL | ✓ | ✓ | KXHIGHPHIL, KXLOWTPHIL |
| Atlanta | CLIATL | KATL | ✓ | ✓ | KXHIGHTATL, KXLOWTATL |
| Boston | CLIBOS | KBOS | ✓ | ✓ | KXHIGHTBOS, KXLOWTBOS |
| Dallas | CLIDFW | KDFW | ✓ | ✓ | KXHIGHTDAL, KXLOWTDAL |
| Washington DC | CLIDCA | KDCA | ✓ | ✓ | KXHIGHTDC, KXLOWTDC |
| Houston | CLIHOU (Hobby) | KHOU | ✓ | ✓ | KXHIGHTHOU, KXLOWTHOU |
| Las Vegas | CLILAS | KLAS | ✓ | ✓ | KXHIGHTLV, KXLOWTLV |
| Minneapolis | CLIMSP | KMSP | ✓ | ✓ | KXHIGHTMIN, KXLOWTMIN |
| Oklahoma City | CLIOKC | KOKC | ✓ | ✓ | KXHIGHTOKC, KXLOWTOKC |
| Phoenix | CLIPHX | KPHX | ✓ | ✓ | KXHIGHTPHX, KXLOWTPHX |
| San Antonio | CLISAT | KSAT | ✓ | ✓ | KXHIGHTSATX, KXLOWTSATX |
| Louisville | CLISDF | KSDF | ✓ | ✓ | KXHIGHTSDF, KXLOWTSDF |
| Seattle | CLISEA | KSEA | ✓ | ✓ | KXHIGHTSEA, KXLOWTSEA |
| San Francisco | CLISFO | KSFO | ✓ | ✓ | KXHIGHTSFO, KXLOWTSFO |
| New Orleans | CLIMSY | — (not one of our 28) | ✓ | ✓ | KXHIGHTNOLA, KXLOWTNOLA |

**Changes against our registry:** add Kalshi to **KOKC** (missing); **KDTW** is listed as Kalshi
in the registry but no Kalshi Detroit market is open (I'd remove it, Q4); Kalshi **KDAL** is not
used (Dallas = CLIDFW = KDFW, already right).

Rule text (verbatim, KXHIGHNY, 2026-12-04): "If the maximum temperature recorded at New York City
(CLINYC) for Dec 4, 2026, is greater than 63° fahrenheit according to The Weather Company, then
the market resolves to Yes." Secondary rules: "the official and final value used to determine
this market is the maximum/minimum temperature as reported by the Weather Company." and
"Preliminary Weather Company data may be subject to rounding and conversion differences from the
final reported value." Contract terms (GLOBALTEMPERATURE): "The Source Agencies are, in
hierarchical order, The Weather Company (TWC), National Weather Service, …" and "Only the first
official non-preliminary report published by the Source Agencies that includes the relevant data
will be used for resolution".

The older Kalshi NWS-only contracts (NHIGH, CHIHIGH, LAHIGH, DENHIGH…: "…published in the National
Weather Service's ("NWS") Daily Climate Report for Central Park, New York") have **no open
markets** today.

## Polymarket US (polymarket.us)

From the Polymarket US weather FAQ (no date on the page): settlement "is determined by the official
NWS Daily Climate Report (CLI) published by the local Weather Forecast Office."; "If the CLI
reading is inconsistent with the 24-hour METAR observation for the same location, settlement may
be delayed until 11:00 AM ET for review."; "settlement occurs at 8:00 AM ET on the day following
the Contract's specified date." Cities: **New York KNYC (Central Park), San Francisco KSFO, Miami
KMIA, Chicago KMDW, Los Angeles KLAX, Philadelphia KPHL.** High vs low markets are not split out on
the page. The Polymarket US rulebook (2026-08-05) contains no weather contract terms, and I found
no CFTC filing with "TEMPWU" or METAR temperature terms (Q1).

## Polymarket.com (international)

Current event pages (e.g. "Highest temperature in NYC on December 5, 2026") show only a
**Resolution Source**: `https://aviationweather.gov/api/data/metar?ids=KLGA&format=raw&…&hours=30`
(Chicago `KORD`, Dallas `KDAL`, Atlanta `KATL`, Miami `KMIA`). US markets use 2 °F buckets
("66-67°F"); lowest-temperature markets exist too. The rules body (which reading counts, SPECI or
not, rounding/conversion) did not render for automated reading (Q2).

## Robinhood (current markets)

All 24 current Robinhood temperature event pages checked (22 high, 2 low) use NOAA RTMA, not a
station. Grid point centres as published:

| City | Grid point centre | City | Grid point centre |
|---|---|---|---|
| New York | 40.7141°N, 74.0129°W | Houston | 29.7704°N, 95.3672°W |
| Chicago | 41.8776°N, 87.6460°W | Minneapolis | 44.9757°N, 93.2775°W |
| Los Angeles | 34.0532°N, 118.2459°W | San Francisco | 37.7723°N, 122.4095°W |
| Miami | 25.7619°N, 80.2126°W | Washington DC | 38.8880°N, 77.0246°W |
| Atlanta | 33.7538°N, 84.3768°W | Philadelphia | 39.9567°N, 75.1557°W |
| Las Vegas | 36.1686°N, 115.1568°W | Boston | 42.3616°N, 71.0703°W |
| Dallas | 32.7795°N, 96.8031°W | Seattle | 47.6032°N, 122.3184°W |
| Phoenix | 33.4529°N, 112.0720°W | Oklahoma City | 35.4754°N, 97.5086°W |
| Austin | 30.2702°N, 97.7388°W | San Antonio | 29.4355°N, 98.5040°W |
| Nashville | 36.1675°N, 86.7846°W | Charlotte | 35.2277°N, 80.8382°W |
| Detroit | 42.3325°N, 83.0411°W | Jacksonville | 30.3183°N, 81.6493°W |

These are downtown points, not airports: e.g. the NYC point is Lower Manhattan, ~14 km from KLGA
and ~8 km from Central Park.

## Open questions

- ~~Q2: the polymarket.com Rules text~~: dropped (owner, 2026-12-05); the station comes from the
  Resolution Source link, re-checked monthly.
- Which current Polymarket US markets are TEMPMETARD (METAR) rather than CLI (see above).
- Lows: Polymarket (intl) low markets open on 2026-12-05 for NYC, Miami, Seattle, Denver, Houston,
  Austin and Los Angeles (Gamma API, tag `daily-temperature`); Robinhood lows confirmed for New York
  and Chicago only. Other lows are listed only after they are seen.

## Sources (checked 2026-12-04)

- Kalshi public API, series and open markets (`api.elections.kalshi.com/trade-api/v2/series?category=Climate and Weather`, `/markets?series_ticker=…&status=open`): `rules_primary` / `rules_secondary` of each market.
- Kalshi contract terms: https://assets.kalshi.com/contract_terms/GLOBALTEMPERATURE.pdf ,
  https://kalshi-public-docs.s3.amazonaws.com/contract_terms/NHIGH.pdf (and CHIHIGH, LAXHIGH, DENHIGH).
- Kalshi help: https://help.kalshi.com/markets/popular-markets/weather-markets (dated July 22, 2026).
- Polymarket US weather FAQ: https://docs.polymarket.us/faqs/weather-faqs ; rulebook
  https://polymarketexchange.com/files/legal/Polymarket%20US%20Rulebook%20(2026.08.05).pdf (no weather terms).
- Polymarket Gamma API (2026-12-05, monthly job): `https://gamma-api.polymarket.com/events?tag_slug=daily-temperature&closed=false&limit=50&offset=…` → `resolutionSource`.
- Polymarket.com events (Resolution Source ids=): https://polymarket.com/event/highest-temperature-in-nyc-on-december-5-2026
  and the same slug for chicago, dallas, atlanta, miami, seattle, denver, houston, san-francisco,
  austin, los-angeles; lowest-temperature-in-nyc-on-december-5-2026.
- QCX LLC (Polymarket US) CFTC filing, 2026-11-18: https://www.cftc.gov/filings/orgrules/rules11182655567.pdf
- Robinhood event pages (current): https://robinhood.com/us/en/prediction-markets/climate/events/daily-high-temperature-in-new-york-december-4-2026-dec-04-2026/
  and the same pattern for the 23 other city/low pages; hub https://robinhood.com/us/en/prediction-markets/climate/ .
  June 2026 Weather Underground pages, e.g. …/new-york-city-daily-temperature-high-june-25-2026-jun-25-2026/.
