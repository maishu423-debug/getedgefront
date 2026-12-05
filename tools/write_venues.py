"""Write the verified venue mapping (v3 Phase 12 D, docs/venues.md, checked 2026-12-04).

- data/venues.yaml: per city, which station each venue settles on, its kinds and rule (the venue
  view on the station page reads this, built into the web app).
- data/stations.yaml: each station's `venues:` list (board/map filters), rewritten in place.

Re-run after changing the mapping below:  uv run python tools/write_venues.py
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
CHECKED = "2026-12-04"

KALSHI_URL = "https://help.kalshi.com/markets/popular-markets/weather-markets"
PMUS_URL = "https://docs.polymarket.us/faqs/weather-faqs"
PMINTL_URL = "https://polymarket.com/weather"
RH_URL = "https://robinhood.com/us/en/prediction-markets/climate/"

VENUES = {
    "kalshi": {
        "name": "Kalshi",
        "source": "The Weather Company (NWS climate report location)",
        "rule": "The high/low at {cli} as reported by The Weather Company (NWS climate report "
        "location). The NWS climate report's high comes from the station sensor and can include "
        "peaks between hourly reports, so it can be higher than any METAR.",
        "rules_url": KALSHI_URL,
    },
    "polymarket_us": {
        "name": "Polymarket US",
        "source": "NWS Daily Climate Report (CLI)",
        "rule": "Settlement is determined by the official NWS Daily Climate Report (CLI) for "
        "{station}, published by the local Weather Forecast Office.",
        "rules_url": PMUS_URL,
    },
    "polymarket": {
        "name": "Polymarket (intl)",
        "source": "Aviation Weather Center METAR",
        "rule": "Resolves from the Aviation Weather Center METARs for {station} (polymarket.com). "
        "The exact reading rule is being confirmed.",
        "rules_url": PMINTL_URL,
    },
    "robinhood": {
        "name": "Robinhood",
        "source": "NOAA Real-Time Mesoscale Analysis (RTMA)",
        "rule": "Robinhood settles on NOAA RTMA at {lat}, {lon} ({city}); we don't have that "
        "data yet.",
        "rules_url": RH_URL,
    },
}

# city (as in stations.yaml) -> venue -> station / CLI location / kinds
KALSHI = {  # live markets 2026-12-04 (rules_primary): CLI location → our station
    "New York": ("KNYC", "Central Park (CLINYC)"),
    "Chicago": ("KMDW", "Midway (CLIMDW)"),
    "Los Angeles": ("KLAX", "Los Angeles Airport (CLILAX)"),
    "Miami": ("KMIA", "Miami (CLIMIA)"),
    "Austin": ("KAUS", "Austin (CLIAUS)"),
    "Denver": ("KDEN", "Denver (CLIDEN)"),
    "Philadelphia": ("KPHL", "Philadelphia (CLIPHL)"),
    "Atlanta": ("KATL", "Atlanta (CLIATL)"),
    "Boston": ("KBOS", "Boston (CLIBOS)"),
    "Dallas": ("KDFW", "Dallas/Fort Worth (CLIDFW)"),
    "Washington": ("KDCA", "Washington National (CLIDCA)"),
    "Houston": ("KHOU", "Houston Hobby (CLIHOU)"),
    "Las Vegas": ("KLAS", "Las Vegas (CLILAS)"),
    "Minneapolis": ("KMSP", "Minneapolis (CLIMSP)"),
    "Oklahoma City": ("KOKC", "Oklahoma City (CLIOKC)"),
    "Phoenix": ("KPHX", "Phoenix (CLIPHX)"),
    "San Antonio": ("KSAT", "San Antonio (CLISAT)"),
    "Louisville": ("KSDF", "Louisville (CLISDF)"),
    "Seattle": ("KSEA", "Seattle (CLISEA)"),
    "San Francisco": ("KSFO", "San Francisco (CLISFO)"),
}
PM_US = {
    "New York": "KNYC",
    "San Francisco": "KSFO",
    "Miami": "KMIA",
    "Chicago": "KMDW",
    "Los Angeles": "KLAX",
    "Philadelphia": "KPHL",
}
PM_INTL = {  # Resolution Source ids= on the open polymarket.com markets, checked 2026-12-05
    "New York": ("KLGA", ["high", "low"]),
    "Chicago": ("KORD", ["high"]),
    "Dallas": ("KDAL", ["high"]),
    "Atlanta": ("KATL", ["high"]),
    "Miami": ("KMIA", ["high", "low"]),
    "Seattle": ("KSEA", ["high", "low"]),
    "Denver": ("KDEN", ["high", "low"]),
    "Houston": ("KHOU", ["high", "low"]),
    "San Francisco": ("KSFO", ["high"]),
    "Austin": ("KAUS", ["high", "low"]),
    "Los Angeles": ("KLAX", ["high", "low"]),
}
RH = {  # current Robinhood markets: RTMA grid point centres, as published
    "New York": (40.7141, -74.0129),
    "Chicago": (41.8776, -87.6460),
    "Los Angeles": (34.0532, -118.2459),
    "Miami": (25.7619, -80.2126),
    "Atlanta": (33.7538, -84.3768),
    "Las Vegas": (36.1686, -115.1568),
    "Dallas": (32.7795, -96.8031),
    "Phoenix": (33.4529, -112.0720),
    "Austin": (30.2702, -97.7388),
    "Nashville": (36.1675, -86.7846),
    "Detroit": (42.3325, -83.0411),
    "Houston": (29.7704, -95.3672),
    "Minneapolis": (44.9757, -93.2775),
    "San Francisco": (37.7723, -122.4095),
    "Washington": (38.8880, -77.0246),
    "Philadelphia": (39.9567, -75.1557),
    "Boston": (42.3616, -71.0703),
    "Seattle": (47.6032, -122.3184),
    "Oklahoma City": (35.4754, -97.5086),
    "San Antonio": (29.4355, -98.5040),
    "Charlotte": (35.2277, -80.8382),
    "Jacksonville": (30.3183, -81.6493),
}
RH_LOW = {"New York", "Chicago"}  # low markets opened and checked; others not verified


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def main() -> None:
    reg = yaml.safe_load((REPO / "data/stations.yaml").read_text(encoding="utf-8"))
    cand = json.loads((REPO / "data/nearby_candidates.json").read_text(encoding="utf-8"))
    coords = {sid: (s["lat"], s["lon"]) for sid, s in cand["stations"].items()}
    cities = sorted({s["city"] for s in reg})
    per_station: dict[str, list[tuple[str, str]]] = {s["id"]: [] for s in reg}
    out_cities = []
    for city in cities:
        c: dict[str, object] = {
            "city": city,
            "stations": sorted(s["id"] for s in reg if s["city"] == city),
        }
        if city in KALSHI:
            sid, cli = KALSHI[city]
            c["kalshi"] = {"station": sid, "cli": cli, "kinds": ["high", "low"]}
            per_station[sid] += [("kalshi", "high"), ("kalshi", "low")]
        if city in PM_US:
            c["polymarket_us"] = {"station": PM_US[city], "kinds": ["high"]}
            per_station[PM_US[city]].append(("polymarket_us", "high"))
        if city in PM_INTL:
            sid, kinds = PM_INTL[city]
            c["polymarket"] = {"station": sid, "kinds": kinds}
            per_station[sid] += [("polymarket", k) for k in kinds]
        if city in RH:
            pt = RH[city]
            near = min(coords, key=lambda s: km(pt, coords[s]))
            kinds = ["high", "low"] if city in RH_LOW else ["high"]
            c["robinhood"] = {
                "lat": pt[0],
                "lon": pt[1],
                "nearest": near,
                "nearest_km": round(km(pt, coords[near]), 1),
                "kinds": kinds,
            }
            per_station[near] += [("robinhood", k) for k in kinds]
        out_cities.append(c)
    (REPO / "data/venues.yaml").write_text(
        "# Venue mapping (v3 Phase 12 D). Sources and rule text: docs/venues.md. Written by\n"
        "# tools/write_venues.py; edit the mapping there, not here.\n"
        + yaml.safe_dump(
            {"checked": CHECKED, "venues": VENUES, "cities": out_cities},
            sort_keys=False,
            allow_unicode=True,
            width=100,
        ),
        encoding="utf-8",
    )
    payload = {"checked": CHECKED, "venues": VENUES, "cities": out_cities}
    (REPO / "data/venues.json").write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    text = (REPO / "data/stations.yaml").read_text(encoding="utf-8")
    url = {
        "kalshi": KALSHI_URL,
        "polymarket_us": PMUS_URL,
        "polymarket": PMINTL_URL,
        "robinhood": RH_URL,
    }
    src = {k: v["source"] for k, v in VENUES.items()}
    for sid, entries in per_station.items():
        block = re.search(rf"(?ms)^- id: {sid}\n.*?(?=^- id: |\Z)", text)
        if block is None:
            raise SystemExit(f"{sid} not found in data/stations.yaml")
        body = block.group(0)
        lines = [
            f'    - {{venue: {v}, kind: {k}, market: null, settlement_source: "{src[v]}", '
            f'rules_url: "{url[v]}", verified: true, verified_at: {CHECKED}T00:00:00Z}}'
            for v, k in entries
        ]
        new_venues = "  venues:\n" + ("\n".join(lines) + "\n" if lines else "    []\n")
        if re.search(r"(?m)^  venues:", body):
            body2 = re.sub(r"(?ms)^  venues:\n(?:    .*\n)*", new_venues, body, count=1)
        else:
            body2 = body.rstrip("\n") + "\n" + new_venues + "\n"
        text = text.replace(body, body2, 1)
    (REPO / "data/stations.yaml").write_text(text, encoding="utf-8", newline="\n")
    n = sum(len(e) for e in per_station.values())
    print(f"venues: {len(out_cities)} cities, {n} station mappings")


if __name__ == "__main__":
    main()
