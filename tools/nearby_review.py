"""Write docs/nearby-review.md from data/nearby_candidates.json (v3 Phase 12 A2)."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def km(a: dict, b: dict) -> float:
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp, dl = p2 - p1, math.radians(b["lon"] - a["lon"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "data" / "nearby_candidates.json"
    d = json.loads(src.read_text(encoding="utf-8"))
    st = d["stations"]
    total = sum(len(s["neighbours"]) for s in st.values())
    uniq = {n["id"] for s in st.values() for n in s["neighbours"]}
    five = {n["id"] for s in st.values() for n in s["neighbours"] if n["five_minute"]}
    out = [
        "# Nearby stations: candidate list for review (v3 Phase 12)",
        "",
        f"Generated {d['generated_at'][:16]}Z by `tools/build_nearby.py` (data: "
        "`data/nearby_candidates.json`). **Not live until you approve it**; then it is stored in "
        "`data/nearby.yaml` and seeded into the `nearby_stations` table.",
        "",
        "## How the list was built",
        f"- **Radius {d['radius_km']:.0f} km, up to {d['max']} per station, closest first** (Q40).",
        "- **Candidates:** every U.S. station in the aviationweather.gov station list "
        "(`/api/data/stationinfo`) inside a box around the settlement station, then cut to the "
        "great-circle radius.",
        "- **Coordinates and elevation:** NWS station metadata (`api.weather.gov/stations/{id}`); "
        "the aviationweather.gov position where NWS has no record (flagged below).",
        "- **Kept only if it reported a METAR to aviationweather.gov in the last 7 days** "
        "(METAR API, last 24 h; the last 168 h for stations silent in the last day).",
        "- **Network:** `ASOS` = on NCEI's official ASOS station list (HOMR "
        "`asos-stations.txt`); anything else that reports METARs is `AWOS/other`.",
        "- **5-min:** the station appears (data provider HF-METAR) in the 6 newest real MADIS "
        "5-minute files from our LDM server.",
        "- **Cadence:** routine METARs in the last 24 h (hourly at a fixed minute, every 20 min, "
        "or irregular).",
        "- Distance and bearing are from the settlement station (great circle; bearing = direction "
        "you travel from the settlement station to reach the neighbour).",
        "",
        f"**Totals:** {total} neighbour slots, {len(uniq)} distinct stations, {len(five)} of them "
        "in the 5-minute feed. ★ = also a settlement station.",
        "",
    ]
    odd: list[str] = []
    for sid, s in st.items():
        nb = s["neighbours"]
        out += [
            f"## {sid} · {s['name']}",
            "",
            f"{len(nb)} kept of {s['candidates_within_radius']} reporting within "
            f"{d['radius_km']:.0f} km. Settlement station elevation {s['elev_m']} m.",
            "",
            "| # | ID | Name | km | Bearing | Elev m | Network | 5-min | METAR cadence (24 h) |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for i, n in enumerate(nb, 1):
            star = " ★" if n["settlement"] else ""
            elev = n["elev_m"] if n["elev_m"] is not None else "—"
            out.append(
                f"| {i} | {n['id']}{star} | {n['name']} | {n['distance_km']} | "
                f"{n['bearing_deg']}° {n['compass']} | {elev} | "
                f"{n['network']} | {'yes' if n['five_minute'] else 'no'} | {n['cadence']} |"
            )
            both = s["elev_m"] is not None and n["elev_m"] is not None
            diff = abs(n["elev_m"] - s["elev_m"]) if both else 0
            if diff > 300:
                odd.append(
                    f"- **{sid} → {n['id']}**: elevation difference {diff} m "
                    f"({s['elev_m']} vs {n['elev_m']} m): its temperatures run differently."
                )
            if not n.get("in_nws_metadata"):
                odd.append(
                    f"- **{n['id']}** (near {sid}): no NWS station record; position and "
                    "name from aviationweather.gov, elevation unknown."
                )
            tag = f"- **{n['id']}** (near {sid}):"
            if n["metar_24h"] and n["metar_24h"] < 12:
                odd.append(f"{tag} only {n['metar_24h']} METARs in the last 24 h.")
            if not n["metar_24h"]:
                odd.append(f"{tag} no METAR in the last 24 h ({n['cadence']}).")
        if s.get("dropped_beyond_cap"):
            out += [
                "",
                "Beyond the cap of 8 (not kept): "
                + ", ".join(f"{n['id']} ({n['distance_km']} km)" for n in s["dropped_beyond_cap"]),
            ]
        for i, a in enumerate(nb):
            for b in nb[i + 1 :]:
                gap = km(a, b)
                if gap < 3:
                    odd.append(
                        f"- **{a['id']} and {b['id']}** (near {sid}) are only {gap:.1f} km "
                        "apart: near-duplicates; consider keeping one."
                    )
        out.append("")
    seen: set[str] = set()
    uniq_odd = [o for o in odd if not (o in seen or seen.add(o))]
    out += (
        ["## Oddities to look at", ""]
        + (uniq_odd or ["- none"])
        + [
            "",
            "## What I need from you",
            "- Approve the lists as they are, or name stations to drop or add "
            "(e.g. near-duplicates, military fields, stations with sparse reports).",
            "- After approval I write `data/nearby.yaml` from this list and production starts "
            "ingesting the neighbours.",
            "",
        ]
    )
    (REPO / "docs" / "nearby-review.md").write_text("\n".join(out), encoding="utf-8")
    print(f"docs/nearby-review.md: {total} slots, {len(uniq)} stations, {len(uniq_odd)} oddities")


if __name__ == "__main__":
    main()
