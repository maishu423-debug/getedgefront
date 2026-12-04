# Nearby stations: candidate list for review (v3 Phase 12)

> **Approved by the owner on 2026-12-04**, with changes now in `data/nearby.yaml` (`approved: true`):
> KPAO dropped and **KCCR** (Concord, Buchanan Field, 49.7 km NE, ASOS, 5-minute) added for KSFO;
> **KRYW** dropped (KAUS keeps 4); **KNEN** named "Whitehouse Naval Outlying Field"; **KFHM** kept
> with "elevation unknown". The tables below are the original candidate list.

Generated 2026-12-04T10:14Z by `tools/build_nearby.py` (data: `data/nearby_candidates.json`). **Not live until you approve it**; then it is stored in `data/nearby.yaml` and seeded into the `nearby_stations` table.

## How the list was built
- **Radius 50 km, up to 8 per station, closest first** (Q40).
- **Candidates:** every U.S. station in the aviationweather.gov station list (`/api/data/stationinfo`) inside a box around the settlement station, then cut to the great-circle radius.
- **Coordinates and elevation:** NWS station metadata (`api.weather.gov/stations/{id}`); the aviationweather.gov position where NWS has no record (flagged below).
- **Kept only if it reported a METAR to aviationweather.gov in the last 7 days** (METAR API, last 24 h; the last 168 h for stations silent in the last day).
- **Network:** `ASOS` = on NCEI's official ASOS station list (HOMR `asos-stations.txt`); anything else that reports METARs is `AWOS/other`.
- **5-min:** the station appears (data provider HF-METAR) in the 6 newest real MADIS 5-minute files from our LDM server.
- **Cadence:** routine METARs in the last 24 h (hourly at a fixed minute, every 20 min, or irregular).
- Distance and bearing are from the settlement station (great circle; bearing = direction you travel from the settlement station to reach the neighbour).

**Totals:** 185 neighbour slots, 167 distinct stations, 78 of them in the 5-minute feed. ★ = also a settlement station.

## KNYC · New York · Central Park

8 kept of 10 reporting within 50 km. Settlement station elevation 47 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KLGA ★ | New York, La Guardia Airport | 7.3 | 94° E | 6 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 2 | KJRB | New York Downtown Manhattan | 9.8 | 201° SSW | 2 | AWOS/other | yes | hourly at :56 (24 routine/24 h) |
| 3 | KTEB | Teterboro, Teterboro Airport | 11.3 | 318° NW | 2 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 4 | KEWR | Newark, Newark International Airport | 20.4 | 237° WSW | 5 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 5 | KJFK | New York, Kennedy International Airport | 23.4 | 133° SE | 3 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 6 | KCDW | Caldwell, Essex County Airport | 28.6 | 291° WNW | 52 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 7 | KLDJ | Linden Airport | 29.8 | 232° SW | 7 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 8 | KMMU | Morristown Airport | 37.9 | 273° W | 57 | AWOS/other | no | hourly (41 routine/24 h) |

Beyond the cap of 8 (not kept): KHPN (38.0 km), KFRG (46.7 km)

## KLGA · New York · LaGuardia

8 kept of 10 reporting within 50 km. Settlement station elevation 6 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KNYC ★ | New York City, Central Park | 7.3 | 274° W | 47 | ASOS | no | hourly at :51 (24 routine/24 h) |
| 2 | KJRB | New York Downtown Manhattan | 13.9 | 231° SW | 2 | AWOS/other | yes | hourly at :56 (24 routine/24 h) |
| 3 | KTEB | Teterboro, Teterboro Airport | 17.3 | 301° WNW | 2 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 4 | KJFK | New York, Kennedy International Airport | 18.4 | 148° SSE | 3 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 5 | KEWR | Newark, Newark International Airport | 26.7 | 246° WSW | 5 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 6 | KHPN | White Plains - Westchester County Airport | 34.8 | 25° NNE | 112 | ASOS | yes | hourly at :56 (24 routine/24 h) |
| 7 | KCDW | Caldwell, Essex County Airport | 35.6 | 288° WNW | 52 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 8 | KLDJ | Linden Airport | 35.6 | 240° WSW | 7 | AWOS/other | no | every 20 min (72 routine/24 h) |

Beyond the cap of 8 (not kept): KFRG (39.4 km), KMMU (45.2 km)

## KBOS · Boston · Logan

6 kept of 6 reporting within 50 km. Settlement station elevation 6 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KOWD | Norwood, Norwood Memorial Airport | 23.2 | 216° SW | 15 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KBVY | Beverly, Beverly Municipal Airport | 26.0 | 17° NNE | 33 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 3 | KBED | Laurence G Hanscom Field Airport | 26.2 | 297° WNW | 40 | ASOS | yes | hourly at :51 (23 routine/24 h) |
| 4 | KGHG | Marshfield Airport | 40.3 | 136° SE | 3 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 5 | KLWM | Lawrence Municipal Airport | 40.3 | 347° NNW | 41 | ASOS | yes | hourly at :54 (24 routine/24 h) |
| 6 | K1B9 | Mansfield Municipal Airport | 42.9 | 201° SSW | 37 | AWOS/other | no | every 20 min (72 routine/24 h) |

## KPHL · Philadelphia Intl

6 kept of 6 reporting within 50 km. Settlement station elevation 2 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KPNE | Philadelphia, Northeast Philadelphia Airport | 29.2 | 38° NE | 36 | ASOS | no | hourly at :54 (24 routine/24 h) |
| 2 | KLOM | Philadelphia - Wings Field Airport | 29.6 | 353° N | 86 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 3 | KOQN | Brandywine Regional Airport | 32.9 | 293° WNW | 142 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 4 | KVAY | Mount Holly, South Jersey Regional Airport | 33.8 | 77° ENE | 15 | ASOS | yes | hourly at :54 (24 routine/24 h) |
| 5 | KILG | Wilmington Airport | 39.2 | 236° SW | 22 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 6 | KPTW | Pottstown, Pottstown Limerick Airport | 49.2 | 326° NW | 88 | ASOS | yes | hourly at :54 (24 routine/24 h) |

## KDCA · Washington DC · Reagan National

8 kept of 10 reporting within 50 km. Settlement station elevation 4 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KADW | Camp Springs / Andrews Air Force Base | 16.3 | 102° ESE | 86 | AWOS/other | no | hourly at :55 (24 routine/24 h) |
| 2 | KCGS | College Park Airport | 17.6 | 33° NNE | 15 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 3 | KDAA | Fort Belvoir | 19.5 | 221° SW | 21 | AWOS/other | no | hourly at :55 (24 routine/24 h) |
| 4 | KFME | Fort Meade / Tipton | 34.9 | 41° NE | 46 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 5 | KIAD | Washington/Dulles International Airport, DC | 37.0 | 285° WNW | 95 | ASOS | yes | hourly at :52 (24 routine/24 h) |
| 6 | KGAI | Gaithersburg - Montgomery County Airport | 37.5 | 342° NNW | 151 | AWOS/other | yes | hourly at :56 (24 routine/24 h) |
| 7 | KHEF | Washington Manassas Airport | 44.3 | 251° WSW | 59 | AWOS/other | yes | hourly at :56 (24 routine/24 h) |
| 8 | KNYG | Quantico Marine Corps Airfield - Turner Field | 44.8 | 211° SSW | 2 | ASOS | no | hourly at :56 (20 routine/24 h) |

Beyond the cap of 8 (not kept): KBWI (47.1 km), KNAK (49.8 km)

## KATL · Atlanta · Hartsfield-Jackson

8 kept of 8 reporting within 50 km. Settlement station elevation 313 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KFTY | Fulton County Airport-Brown Field | 17.7 | 329° NNW | 245 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KPDK | Atlanta, De Kalb-Peachtree Airport | 29.0 | 24° NNE | 305 | ASOS | yes | irregular (18 routine/24 h) |
| 3 | KHMP | Henry County Airport | 29.2 | 162° SSE | 269 | AWOS/other | no | hourly (36 routine/24 h) |
| 4 | KMGE | Marietta / Dobbins Air Force Base | 31.8 | 345° NNW | 326 | AWOS/other | no | hourly at :55 (24 routine/24 h) |
| 5 | KFFC | Atlanta Regional Airport-Falcon Field | 34.4 | 203° SSW | 241 | ASOS | yes | hourly at :53 (23 routine/24 h) |
| 6 | KRYY | Cobb County International Airport - McCollum Field | 44.5 | 339° NNW | 304 | AWOS/other | yes | hourly at :50 (24 routine/24 h) |
| 7 | K6A2 | Griffin Spalding County Airport | 48.1 | 163° SSE | 292 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 8 | KCCO | Newnan, Newnan Coweta County Airport | 48.4 | 221° SW | 296 | AWOS/other | no | every 20 min (72 routine/24 h) |

## KCLT · Charlotte Douglas

5 kept of 5 reporting within 50 km. Settlement station elevation 221 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KAKH | Gastonia Municipal Airport | 17.7 | 266° W | 241 | ASOS | yes | hourly at :54 (24 routine/24 h) |
| 2 | KUZA | Rock Hill, Rock Hill - York County Airport | 26.4 | 199° SSW | 204 | ASOS | yes | hourly at :54 (24 routine/24 h) |
| 3 | KJQF | Concord Regional Airport | 30.6 | 49° NE | 203 | AWOS/other | no | hourly (38 routine/24 h) |
| 4 | KIPJ | Lincolnton, Lincolnton-Lincoln County Regional Airport | 35.5 | 329° NNW | 267 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 5 | KEQY | Monroe, Monroe Airport | 37.6 | 124° SE | 207 | ASOS | yes | hourly at :53 (24 routine/24 h) |

## KMIA · Miami Intl

5 kept of 5 reporting within 50 km. Settlement station elevation 3 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KOPF | Miami, Opa Locka Airport | 13.7 | 14° NNE | 3 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KHWO | Hollywood, North Perry Airport | 24.4 | 18° NNE | 2 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 3 | KHST | Homestead Air Reserve Base | 33.4 | 190° S | 5 | AWOS/other | no | hourly at :55 (24 routine/24 h) |
| 4 | KFLL | Fort Lauderdale/Hollywood International Airport | 35.6 | 26° NNE | 4 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 5 | KFXE | Fort Lauderdale, Fort Lauderdale Executive Airport | 47.4 | 16° NNE | 4 | ASOS | yes | hourly at :53 (24 routine/24 h) |

## KJAX · Jacksonville Intl

7 kept of 7 reporting within 50 km. Settlement station elevation 7 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KNEN | WHITEHOUSE NOF: JACKSON     US         TG | 24.1 | 228° SW | 30 | ASOS | no | hourly at :53 (23 routine/24 h) |
| 2 | KCRG | Jacksonville Craig Municipal Airport | 24.7 | 135° SE | 11 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 3 | KFHB | Fernandina Beach Municipal Airport | 25.8 | 60° ENE | 5 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 4 | KHEG | Herlong Recreational Airport | 26.5 | 204° SSW | 26 | AWOS/other | no | every 20 min (70 routine/24 h) |
| 5 | KNRB | Mayport Naval Station - Adm David L. McDonald Field | 28.2 | 113° ESE | 4 | ASOS | no | hourly at :52 (21 routine/24 h) |
| 6 | KNIP | Jacksonville Naval Air Station | 29.0 | 176° S | 3 | ASOS | no | hourly at :53 (24 routine/24 h) |
| 7 | KVQQ | Cecil Airport | 35.7 | 208° SSW | 19 | AWOS/other | no | hourly (40 routine/24 h) |

## KDTW · Detroit Metro

7 kept of 7 reporting within 50 km. Settlement station elevation 194 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KYIP | Detroit, Willow Run Airport | 16.1 | 272° W | 218 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KONZ | Detroit/Grosse Ile, Grosse Ile Airport | 20.3 | 136° SE | 180 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 3 | KDET | Coleman A Young Municipal Airport | 32.9 | 53° NE | 189 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 4 | KTTF | Monroe, Custer Airport | 33.5 | 195° SSW | 188 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 5 | KARB | Ann Arbor, Ann Arbor Municipal Airport | 33.7 | 269° W | 255 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 6 | KVLL | Troy, Oakland/Troy Airport | 36.8 | 20° NNE | 222 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 7 | KPTK | Pontiac, Oakland County International Airport | 48.4 | 352° N | 299 | ASOS | yes | hourly at :53 (24 routine/24 h) |

## KMDW · Chicago · Midway

8 kept of 8 reporting within 50 km. Settlement station elevation 188 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KORD ★ | Chicago, Chicago-O'Hare International Airport | 25.0 | 330° NNW | 203 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 2 | KIGQ | Lansing Municipal Airport | 32.9 | 145° SE | 185 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 3 | KGYY | Gary Regional Airport | 34.5 | 124° ESE | 178 | AWOS/other | no | hourly (37 routine/24 h) |
| 4 | KLOT | Lewis University Airport | 35.1 | 235° SW | 204 | AWOS/other | no | hourly (44 routine/24 h) |
| 5 | K06C | Schaumburg Regional Airport | 36.6 | 309° NW | 244 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 6 | KPWK | Chicago / Wheeling, Pal-Waukee Airport | 39.4 | 342° NNW | 197 | ASOS | yes | hourly at :52 (24 routine/24 h) |
| 7 | KDPA | Chicago / West Chicago, Dupage Airport | 42.9 | 287° WNW | 231 | ASOS | yes | hourly at :52 (24 routine/24 h) |
| 8 | KJOT | Joliet Regional Airport | 46.0 | 230° SW | 174 | AWOS/other | no | every 20 min (72 routine/24 h) |

## KORD · Chicago · O'Hare

6 kept of 6 reporting within 50 km. Settlement station elevation 203 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KPWK | Chicago / Wheeling, Pal-Waukee Airport | 15.7 | 360° N | 197 | ASOS | yes | hourly at :52 (24 routine/24 h) |
| 2 | K06C | Schaumburg Regional Airport | 16.3 | 274° W | 244 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 3 | KMDW ★ | Chicago, Chicago Midway Airport | 25.0 | 150° SSE | 188 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 4 | KDPA | Chicago / West Chicago, Dupage Airport | 30.1 | 252° WSW | 231 | ASOS | yes | hourly at :52 (24 routine/24 h) |
| 5 | KLOT | Lewis University Airport | 45.0 | 201° SSW | 204 | AWOS/other | no | hourly (44 routine/24 h) |
| 6 | KUGN | Chicago/Waukegan Regional Airport | 49.7 | 4° N | 216 | ASOS | yes | hourly at :51 (23 routine/24 h) |

## KMSP · Minneapolis–St Paul

8 kept of 8 reporting within 50 km. Settlement station elevation 256 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KSTP | Downtown Holman Field | 14.7 | 68° ENE | 213 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KSGS | South St. Paul Municipal-Richard E. Flemi | 15.7 | 99° E | 249 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 3 | KFCM | Minneapolis - Flying Cloud Airport | 19.9 | 254° WSW | 276 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 4 | KMIC | Minneapolis, Crystal Airport | 22.1 | 334° NNW | 264 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 5 | KLVN | Minneapolis, Airlake Airport | 28.4 | 180° S | 293 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 6 | KANE | Minneapolis / Blaine | 28.9 | 3° N | 276 | AWOS/other | no | hourly (45 routine/24 h) |
| 7 | K21D | Lake Elmo Airport | 32.2 | 66° ENE | 282 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 8 | KSYN | Stanton Airfield | 48.6 | 160° SSE | 279 | AWOS/other | no | every 20 min (72 routine/24 h) |

## KBNA · Nashville Intl

5 kept of 5 reporting within 50 km. Settlement station elevation 182 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KJWN | John C Tune Airport | 18.9 | 293° WNW | 150 | AWOS/other | no | hourly (44 routine/24 h) |
| 2 | KMQY | Smyrna, Smyrna Airport | 19.5 | 129° SE | 166 | ASOS | yes | hourly at :56 (24 routine/24 h) |
| 3 | KM54 | Lebanon Municipal Airport | 34.5 | 77° ENE | 179 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 4 | KXNX | Music City Executive Airport | 38.0 | 41° NE | 178 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 5 | KMBT | Murfreesboro Municipal Airport | 38.7 | 134° SE | 187 | AWOS/other | no | every 20 min (71 routine/24 h) |

## KOKC · Oklahoma City · Will Rogers

7 kept of 7 reporting within 50 km. Settlement station elevation 394 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KPWA | Oklahoma City, Wiley Post Airport | 17.5 | 346° NNW | 396 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KTIK | Tinker Air Force Base | 19.9 | 81° E | 394 | AWOS/other | no | hourly at :55 (24 routine/24 h) |
| 3 | KOUN | Norman / Max Westheimer | 20.0 | 144° SE | 360 | AWOS/other | no | hourly (44 routine/24 h) |
| 4 | KRCE | Clarence E Page Municipal Airport | 23.1 | 299° WNW | 413 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 5 | KHSD | Sundance Airport | 25.6 | 338° NNW | 364 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 6 | KRQO | El Reno, El Reno Regional Airport | 37.9 | 284° WNW | 432 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 7 | KCHK | Chickasha, Chickasha Municipal Airport | 46.5 | 226° SW | 351 | AWOS/other | no | every 20 min (72 routine/24 h) |

## KDFW · Dallas/Fort Worth Intl

8 kept of 11 reporting within 50 km. Settlement station elevation 165 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KDAL ★ | Dallas Love Field | 16.3 | 107° ESE | 145 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KADS | Dallas / Addison Airport | 19.2 | 66° ENE | 196 | AWOS/other | no | hourly (40 routine/24 h) |
| 3 | KGPM | Grand Prairie, Grand Prairie Municipal Airport | 22.2 | 186° S | 180 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 4 | KGKY | Arlington Municipal Airport | 27.5 | 194° SSW | 179 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 5 | KRBD | Dallas, Redbird Airport | 28.7 | 149° SSE | 201 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 6 | KAFW | Fort Worth, Fort Worth Alliance Airport | 28.9 | 287° WNW | 220 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 7 | KFTW | Fort Worth, Meacham International Airport | 33.0 | 256° WSW | 216 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 8 | KDTO | Denton Enterprise Airport | 38.0 | 334° NNW | 198 | ASOS | yes | hourly at :53 (24 routine/24 h) |

Beyond the cap of 8 (not kept): KNFW (41.1 km), KFWS (45.6 km), KHQZ (48.9 km)

## KDAL · Dallas · Love Field

8 kept of 11 reporting within 50 km. Settlement station elevation 145 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KADS | Dallas / Addison Airport | 12.7 | 9° N | 196 | AWOS/other | no | hourly (40 routine/24 h) |
| 2 | KDFW ★ | Dallas/Fort Worth International Airport | 16.3 | 287° WNW | 165 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 3 | KRBD | Dallas, Redbird Airport | 19.8 | 182° S | 201 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 4 | KGPM | Grand Prairie, Grand Prairie Municipal Airport | 24.9 | 226° SW | 180 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 5 | KGKY | Arlington Municipal Airport | 31.3 | 226° SW | 179 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 6 | KHQZ | Mesquite, Mesquite Metro Airport | 32.6 | 111° ESE | 136 | AWOS/other | no | hourly (44 routine/24 h) |
| 7 | KF46 | Rockwall Municipal Airport | 40.2 | 77° ENE | 172 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 8 | KTKI | McKinney - McKinney National Airport | 43.6 | 34° NE | 178 | ASOS | yes | hourly at :53 (23 routine/24 h) |

Beyond the cap of 8 (not kept): KJWY (44.6 km), KAFW (45.2 km), KFTW (47.7 km)

## KAUS · Austin-Bergstrom

5 kept of 5 reporting within 50 km. Settlement station elevation 148 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KATT | Austin City Austin Camp Mabry | 17.2 | 333° NNW | 200 | ASOS | no | hourly at :51 (24 routine/24 h) |
| 2 | KEDC | Austin Executive Airport | 25.9 | 26° NNE | 188 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 3 | KHYI | San Marcos, San Marcos Municipal Airport | 36.8 | 209° SSW | 182 | AWOS/other | yes | hourly at :56 (24 routine/24 h) |
| 4 | KRYW | Lago Vista TX, Rusty Allen Airport | 44.4 | 322° NW | 375 | AWOS/other | no | irregular (9 routine/24 h) |
| 5 | KT74 | Taylor Municipal Airport | 48.9 | 28° NNE | 183 | AWOS/other | no | every 20 min (72 routine/24 h) |

## KSAT · San Antonio Intl

6 kept of 6 reporting within 50 km. Settlement station elevation 246 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KRND | Randolph Air Force Base | 17.4 | 90° E | 232 | AWOS/other | no | hourly at :55 (23 routine/24 h) |
| 2 | KSKF | San Antonio - Kelly Field | 20.3 | 215° SW | 210 | AWOS/other | no | hourly at :55 (24 routine/24 h) |
| 3 | KSSF | San Antonio, Stinson Municipal Airport | 21.6 | 182° S | 175 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 4 | K5C1 | San Antonio Boerne Stage Field | 30.8 | 314° NW | 422 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 5 | KCVB | Castroville Municipal Airport | 43.1 | 241° WSW | 235 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 6 | KBAZ | New Braunfels National Airport | 45.0 | 65° ENE | 201 | ASOS | yes | hourly at :51 (24 routine/24 h) |

## KHOU · Houston · Hobby

7 kept of 7 reporting within 50 km. Settlement station elevation 14 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KEFD | Houston / Ellington | 11.9 | 110° ESE | 10 | AWOS/other | no | irregular (18 routine/24 h) |
| 2 | KLVJ | Houston, Pearland Regional Airport | 13.5 | 163° SSE | 13 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 3 | KMCJ | John Dunn Helistop | 13.8 | 308° NW | 69 | AWOS/other | no | every 20 min (71 routine/24 h) |
| 4 | KT41 | La Porte Municipal Airport | 21.4 | 80° E | 8 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 5 | KAXH | Houston Southwest Airport | 23.8 | 232° SW | 21 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 6 | KSGR | Houston, Sugar Land Municipal / Hull Field Airport | 36.2 | 267° W | 25 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 7 | KIAH | Houston Intercontinental Airport | 39.3 | 349° N | 27 | ASOS | yes | hourly at :53 (24 routine/24 h) |

## KSDF · Louisville · Muhammad Ali Intl

4 kept of 4 reporting within 50 km. Settlement station elevation 152 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KLOU | Louisville, Bowman Field Airport | 8.7 | 47° NE | 166 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KJVY | Clark Regional Airport | 21.4 | 360° N | 145 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 3 | KFTK | Fort Knox | 36.5 | 214° SSW | 230 | AWOS/other | no | hourly at :55 (24 routine/24 h) |
| 4 | KBRY | Samuels Field Airport | 45.1 | 153° SSE | 204 | AWOS/other | no | every 20 min (72 routine/24 h) |

## KDEN · Denver Intl

5 kept of 5 reporting within 50 km. Settlement station elevation 1647 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KCFO | Colorado Air and Space Port Airport | 12.3 | 124° SE | 1681 | AWOS/other | no | hourly (47 routine/24 h) |
| 2 | KBKF ★ | Buckley Space Force Base | 17.2 | 210° SSW | 1700 | AWOS/other | no | hourly at :58 (23 routine/24 h) |
| 3 | KAPA | Denver - Centennial Airport | 35.9 | 207° SSW | 1789 | ASOS | yes | hourly at :53 (21 routine/24 h) |
| 4 | KEIK | Erie Municipal Airport | 38.3 | 299° WNW | 1550 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 5 | KBJC | Broomfield / Jeffco | 38.7 | 279° W | 1692 | AWOS/other | no | hourly (37 routine/24 h) |

## KBKF · Denver · Buckley

5 kept of 5 reporting within 50 km. Settlement station elevation 1700 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KDEN ★ | Denver, Denver International Airport | 17.2 | 30° NNE | 1647 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KAPA | Denver - Centennial Airport | 18.7 | 204° SSW | 1789 | ASOS | yes | hourly at :53 (21 routine/24 h) |
| 3 | KCFO | Colorado Air and Space Port Airport | 20.4 | 67° ENE | 1681 | AWOS/other | no | hourly (47 routine/24 h) |
| 4 | KBJC | Broomfield / Jeffco | 36.2 | 305° NW | 1692 | AWOS/other | no | hourly (37 routine/24 h) |
| 5 | KEIK | Erie Municipal Airport | 41.5 | 323° NW | 1550 | AWOS/other | no | every 20 min (72 routine/24 h) |

## KPHX · Phoenix · Sky Harbor

8 kept of 9 reporting within 50 km. Settlement station elevation 340 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KSDL | Scottsdale Airport | 21.8 | 20° NNE | 436 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KCHD | Chandler, Chandler Municipal Airport | 25.1 | 135° SE | 379 | AWOS/other | no | hourly (43 routine/24 h) |
| 3 | KFFZ | Mesa / Falcon Field | 25.4 | 80° E | 424 | ASOS | yes | hourly at :54 (24 routine/24 h) |
| 4 | KGEU | Glendale, Glendale Municipal Airport | 29.2 | 292° WNW | 325 | AWOS/other | no | irregular (15 routine/24 h) |
| 5 | KDVT | Phoenix, Phoenix-Deer Valley Municipal Airport | 29.8 | 349° N | 453 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 6 | KIWA | Phoenix-Mesa Gateway Airport | 35.1 | 111° ESE | 421 | AWOS/other | no | hourly (33 routine/24 h) |
| 7 | KGYR | Goodyear Municipal | 35.3 | 268° W | 295 | AWOS/other | no | irregular (15 routine/24 h) |
| 8 | KLUF | Luke Air Force Base / Phoenix | 37.1 | 289° WNW | 332 | AWOS/other | no | hourly at :55 (23 routine/24 h) |

Beyond the cap of 8 (not kept): KA39 (49.3 km)

## KLAX · Los Angeles Intl

8 kept of 12 reporting within 50 km. Settlement station elevation 38 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KHHR | Hawthorne, Hawthorne Municipal Airport | 5.5 | 107° ESE | 19 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KSMO | Santa Monica, Santa Monica Municipal Airport | 10.4 | 326° NNW | 53 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 3 | KTOA | Torrance, Zamperini Field Airport | 16.2 | 162° SSE | 31 | AWOS/other | no | hourly (47 routine/24 h) |
| 4 | KFHM | Los Angeles Downtown | 19.8 | 43° NE | — | AWOS/other | no | every 20 min (286 routine/24 h) |
| 5 | KLGB | Long Beach, Long Beach Airport | 26.4 | 122° ESE | 17 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 6 | KBUR | Burbank - Bob Hope Airport | 29.2 | 4° N | 222 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 7 | KVNY | Van Nuys, Van Nuys Airport | 31.9 | 343° NNW | 243 | ASOS | yes | hourly at :51 (24 routine/24 h) |
| 8 | KWHP | Los Angeles, Whiteman Airport | 34.7 | 358° N | 306 | AWOS/other | no | irregular (12 routine/24 h) |

Beyond the cap of 8 (not kept): KSLI (35.7 km), KEMT (36.5 km), KFUL (38.0 km), KMWS (43.0 km)

## KSFO · San Francisco Intl

8 kept of 9 reporting within 50 km. Settlement station elevation 3 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KSQL | San Carlos Airport | 15.3 | 138° SE | 1 | AWOS/other | no | hourly (44 routine/24 h) |
| 2 | KHAF | Half Moon Bay Airport | 16.7 | 225° SW | 20 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 3 | KOAK | San Francisco Bay Oakland International Airport | 17.0 | 48° NE | 3 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 4 | KHWD | Hayward, Hayward Air Terminal | 22.2 | 78° ENE | 14 | ASOS | yes | hourly at :54 (24 routine/24 h) |
| 5 | KPAO | Palo Alto Airport | 27.8 | 128° SE | 2 | AWOS/other | no | irregular (1 routine/24 h) |
| 6 | KNUQ | Mountain View, Moffett Field | 36.7 | 130° SE | 10 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 7 | KSJC | San Jose, San Jose International Airport | 48.5 | 126° SE | 18 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 8 | KLVK | Livermore, Livermore Municipal Airport | 49.2 | 80° E | 121 | ASOS | yes | hourly at :53 (24 routine/24 h) |

Beyond the cap of 8 (not kept): KCCR (49.7 km)

## KSEA · Seattle–Tacoma

7 kept of 7 reporting within 50 km. Settlement station elevation 130 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KRNT | Renton Municipal Airport | 9.3 | 53° NE | 7 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 2 | KBFI | Boeing Field - King County International Airport | 11.2 | 360° N | 6 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 3 | KTIW | Tacoma, Tacoma Narrows Airport | 27.9 | 225° SW | 96 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 4 | KPWT | Bremerton, Bremerton National Airport | 33.4 | 281° W | 134 | AWOS/other | yes | hourly at :56 (24 routine/24 h) |
| 5 | KTCM | Tacoma / McChord Air Force Base | 35.2 | 201° SSW | 98 | AWOS/other | no | hourly at :55 (24 routine/24 h) |
| 6 | KPLU | Pierce County-Thun Field | 37.9 | 177° S | 164 | AWOS/other | no | every 20 min (72 routine/24 h) |
| 7 | KGRF | Fort Lewis / Gray U. S. Army Airfield | 40.6 | 206° SSW | 92 | AWOS/other | no | hourly at :55 (25 routine/24 h) |

## KLAS · Las Vegas · Harry Reid

4 kept of 4 reporting within 50 km. Settlement station elevation 664 m.

| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |
|---|---|---|---|---|---|---|---|---|
| 1 | KHND | Las Vegas - Henderson Executive Airport | 11.0 | 165° SSE | 740 | AWOS/other | yes | hourly at :56 (24 routine/24 h) |
| 2 | KVGT | Las Vegas, North Las Vegas Airport | 15.8 | 350° N | 667 | ASOS | yes | hourly at :53 (24 routine/24 h) |
| 3 | KLSV | Nellis Air Force Base | 21.4 | 33° NNE | 570 | AWOS/other | no | hourly at :55 (23 routine/24 h) |
| 4 | KBVU | Boulder City Municipal Airport | 30.5 | 117° ESE | 671 | AWOS/other | no | every 20 min (72 routine/24 h) |

## Oddities to look at

- **KRYW** (near KAUS): only 9 METARs in the last 24 h.
- **KFHM** (near KLAX): no NWS station record; position and name from aviationweather.gov, elevation unknown.
- **KPAO** (near KSFO): only 1 METARs in the last 24 h.

## What I need from you
- Approve the lists as they are, or name stations to drop or add (e.g. near-duplicates, military fields, stations with sparse reports).
- After approval I write `data/nearby.yaml` from this list and production starts ingesting the neighbours.
