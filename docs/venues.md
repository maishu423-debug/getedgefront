# Venue rules: which station and which number each venue settles on (v3 Phase 12 D)

Checked **2026-12-04** from each venue's own published material (sources at the end). Nothing
here is a guess: where a rule could not be read, it is listed under **Open questions** and the
venue view does not use it until you answer.

## Summary

| Venue | Source agency named in the rules | Station | Rule (as published) |
|---|---|---|---|
| **Kalshi** | **The Weather Company** (weather.com/kalshi) first, then the NWS | the NWS Climate Report location named in each market (e.g. CLINYC = Central Park) | "the maximum [minimum] temperature recorded at New York City (CLINYC) … according to The Weather Company" |
| **Polymarket US** (CFTC-regulated, polymarket.us) | NWS Daily Climate Report (CLI) | 6 cities: KNYC, KSFO, KMIA, KMDW, KLAX, KPHL | "Settlement is determined by the official NWS Daily Climate Report (CLI) published by the local Weather Forecast Office." |
| **Polymarket.com** (international) | aviationweather.gov METAR (raw) | KLGA (NYC), KORD (Chicago), KDAL (Dallas), KATL, KMIA, … | only the "Resolution Source" METAR link could be read; the rule text was not readable (see Q2) |
| **Robinhood** (current markets) | **NOAA Real-Time Mesoscale Analysis (RTMA)**, at a grid point, "not Weather Underground" | **no station**: a grid point per city (e.g. NYC 40.7141°N, 74.0129°W) | "This Contract uses temperature data published by the National Oceanic and Atmospheric Administration … not Weather Underground, for resolution." |

The plan assumed Robinhood = the Weather Underground station (NYC → KLGA). That was true for
Robinhood's June 2026 markets ("…as reported by the Weather Underground for the Laguardia Airport
Station (KLGA)"), but **every current Robinhood temperature market (24 pages checked) uses NOAA
RTMA grid points instead**. See Q3.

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

## Open questions (the venue view waits for these)

- **Q1. Which Polymarket?** Polymarket US (CFTC, CLI-based, KNYC/KMDW/…, 6 cities) or
  Polymarket.com (METAR-based, KLGA/KORD/KDAL/…)? Your prompt describes the METAR rule with KLGA,
  i.e. Polymarket.com. If you have the "TEMPWU/METAR" filing you mentioned, please send its link.
- **Q2. Polymarket.com reading rule.** Please paste the "Rules" text of one current US market
  (e.g. NYC highest temperature): does it count only routine METARs or SPECIs too? Whole °F from
  the METAR body, or the T-group converted? How is °C→°F rounded? I won't implement "highest
  routine METAR" until I have the exact text.
- **Q3. Robinhood.** Its markets now settle on a NOAA RTMA grid point, not a station, and we don't
  ingest RTMA. Options: (a) show Robinhood as "settles on NOAA RTMA at <point>; we don't have that
  data" with no number; (b) show our nearest station's reading clearly labelled "not Robinhood's
  source"; (c) add RTMA ingest later (a v3 data source on NODD AWS) and show the grid value then;
  (d) leave Robinhood out of the toggle for now. I suggest (a) now and (c) as a later phase.
- **Q4. Kalshi.** Its rules now name The Weather Company (weather.com/kalshi) as the first source
  for the CLI location's max/min, NWS second. OK to describe Kalshi as "the high at <CLI
  location> as reported by The Weather Company (NWS climate report location)" and to compute "our
  reading so far" from that station? Also: remove Kalshi from KDTW (no market) and add it to KOKC?

## Sources (checked 2026-12-04)

- Kalshi public API, series and open markets (`api.elections.kalshi.com/trade-api/v2/series?category=Climate and Weather`, `/markets?series_ticker=…&status=open`): `rules_primary` / `rules_secondary` of each market.
- Kalshi contract terms: https://assets.kalshi.com/contract_terms/GLOBALTEMPERATURE.pdf ,
  https://kalshi-public-docs.s3.amazonaws.com/contract_terms/NHIGH.pdf (and CHIHIGH, LAXHIGH, DENHIGH).
- Kalshi help: https://help.kalshi.com/markets/popular-markets/weather-markets (dated July 22, 2026).
- Polymarket US weather FAQ: https://docs.polymarket.us/faqs/weather-faqs ; rulebook
  https://polymarketexchange.com/files/legal/Polymarket%20US%20Rulebook%20(2026.08.05).pdf (no weather terms).
- Polymarket.com events: https://polymarket.com/event/highest-temperature-in-nyc-on-december-5-2026
  (and Chicago, Dallas, Atlanta, Miami) — Resolution Source only.
- Robinhood event pages (current): https://robinhood.com/us/en/prediction-markets/climate/events/daily-high-temperature-in-new-york-december-4-2026-dec-04-2026/
  and the same pattern for the 23 other city/low pages; hub https://robinhood.com/us/en/prediction-markets/climate/ .
  June 2026 Weather Underground pages, e.g. …/new-york-city-daily-temperature-high-june-25-2026-jun-25-2026/.
