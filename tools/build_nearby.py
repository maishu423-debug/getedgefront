"""Build the neighbour candidate list for each settlement station (v3 Phase 12 A1).

Sources (all official/public, cited in docs/nearby-review.md):
- settlement and neighbour coordinates + elevation: NWS station metadata
  (api.weather.gov/stations/{id});
- candidates inside a box around each settlement station: aviationweather.gov stationinfo API;
- network: NCEI HOMR ASOS station list (www.ncei.noaa.gov/access/homr/file/asos-stations.txt);
  a METAR station not on it is "AWOS/other";
- "reported in the last 7 days" and the usual cadence: aviationweather.gov METAR API (24 h, then
  168 h for stations silent in the last day), requested in batches that can't reach the
  400-report cap;
- in the MADIS 5-minute feed: station IDs in recent real HFMETAR files from the LDM API.

Usage: uv run python tools/build_nearby.py <out.json>   (reads CONTACT_EMAIL and MADIS_API_TOKEN
from .env for the User-Agent and the LDM API; prints neither).
"""

from __future__ import annotations

import io
import json
import math
import sys
import time
import urllib.request
import zlib
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[1]
RADIUS_KM = 50.0
MAX_NEIGHBOURS = 8
R_EARTH_KM = 6371.0088
COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
           "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]  # fmt: skip


def env() -> dict[str, str]:
    out = {}
    for line in (REPO / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


ENV = env()
UA = f"EdgeFront/1.0 (getedgefront.com; {ENV.get('CONTACT_EMAIL', '')})"


def get(url: str, headers: dict[str, str] | None = None, tries: int = 3) -> bytes:
    for i in range(tries):
        try:
            hdrs = {"User-Agent": UA, **(headers or {})}
            req = urllib.request.Request(url, headers=hdrs)  # noqa: S310 - fixed https hosts
            with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310
                return bytes(r.read())
        except Exception as exc:
            if i == tries - 1:
                raise
            print(f"  retry {url[:80]}: {exc}", file=sys.stderr)
            time.sleep(5 * (i + 1))
    raise RuntimeError("unreachable")


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH_KM * math.asin(math.sqrt(a))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def compass(deg: float) -> str:
    return COMPASS[int((deg + 11.25) // 22.5) % 16]


def nws_station(sid: str) -> dict[str, Any] | None:
    try:
        d = json.loads(get(f"https://api.weather.gov/stations/{sid}",
                           {"Accept": "application/geo+json"}))  # fmt: skip
    except Exception:
        return None
    lon, lat = d["geometry"]["coordinates"]
    el = (d["properties"].get("elevation") or {}).get("value")
    return {"lat": lat, "lon": lon, "elev_m": round(el) if el is not None else None,
            "name": d["properties"].get("name")}  # fmt: skip


def asos_calls() -> set[str]:
    lines = get("https://www.ncei.noaa.gov/access/homr/file/asos-stations.txt").decode("latin-1")
    rows = lines.splitlines()
    dash = rows[1]
    cols, start = [], 0
    for part in dash.split(" "):
        if part:
            cols.append((start, start + len(part)))
        start += len(part) + 1
    header = [rows[0][a:b].strip() for a, b in cols]
    ci, si = header.index("CALL"), header.index("ST")
    out = set()
    for r in rows[2:]:
        call, st = r[cols[ci][0] : cols[ci][1]].strip(), r[cols[si][0] : cols[si][1]].strip()
        if call and st and len(st) == 2:
            out.add(call if len(call) == 4 else f"K{call}")
    return out


def metar_counts(ids: list[str], hours: int) -> dict[str, dict[str, Any]]:
    """Reports per station; batches sized so no response can reach the 400-report cap."""
    per = max(1, 380 // (hours * 3 + 10))  # AWOS can report every 20 min (3/hour) plus specials
    out: dict[str, dict[str, Any]] = {}
    for i in range(0, len(ids), per):
        batch = ids[i : i + per]
        url = (f"https://aviationweather.gov/api/data/metar?ids={','.join(batch)}"
               f"&hours={hours}&format=json")  # fmt: skip
        body = get(url, {"Accept": "application/json"})
        data = json.loads(body) if body.strip() else []
        if len(data) >= 400 and hours <= 24:  # counts would be cut off: never accept that
            raise RuntimeError(f"response hit the 400-report cap: {batch}")
        for m in data:
            new = {"n": 0, "routine": 0, "last": None, "minutes": Counter()}
            o = out.setdefault(m["icaoId"], new)
            o["n"] += 1
            if (m.get("metarType") or "METAR") == "METAR":
                o["routine"] += 1
                t = datetime.fromtimestamp(m["obsTime"], UTC)
                o["minutes"][t.minute] += 1
            t = m.get("reportTime") or m.get("obsTime")
            ts = t if isinstance(t, str) else datetime.fromtimestamp(t, UTC).isoformat()
            o["last"] = max(o["last"] or ts, ts)
        time.sleep(1.2)
    return out


def madis_station_ids(n_files: int = 6) -> set[str]:
    sys.path.insert(0, str(REPO / "services" / "worker" / "src"))
    from scipy.io import netcdf_file

    base = "https://ldm.getedgefront.com"
    auth = {"Authorization": f"Bearer {ENV['MADIS_API_TOKEN']}"}
    listing = json.loads(get(f"{base}/api/v1/hfmetar/files", auth))
    files = listing["files"] if isinstance(listing, dict) else listing
    names = sorted((f["name"] for f in files), reverse=True)[:n_files]
    ids: set[str] = set()
    for name in names:
        raw = zlib.decompress(get(f"{base}/api/v1/hfmetar/{name}", auth), 16 + zlib.MAX_WBITS)
        nc = netcdf_file(io.BytesIO(raw), mmap=False)
        try:
            v = nc.variables
            sids = [b"".join(r).decode().strip("\x00 ") for r in v["stationId"][:]]
            prov = ([b"".join(r).decode().strip("\x00 ") for r in v["dataProvider"][:]]
                    if "dataProvider" in v else ["HF-METAR"] * len(sids))  # fmt: skip
            ids |= {s for s, p in zip(sids, prov, strict=True) if p == "HF-METAR"}
        finally:
            nc.close()
        print(f"  {name}: {len(ids)} HF-METAR stations so far", file=sys.stderr)
    return ids


def cadence(o: dict[str, Any] | None, hours: int) -> str:
    if not o or not o["routine"]:
        return "none in 24 h"
    per_hour = o["routine"] / hours
    mins = sorted(m for m, c in o["minutes"].items() if c >= max(2, o["routine"] * 0.1))
    if per_hour >= 2.5:
        return f"every 20 min ({o['routine']} routine/24 h)"
    if per_hour >= 0.8:
        at = f" at :{mins[0]:02d}" if len(mins) == 1 else ""
        return f"hourly{at} ({o['routine']} routine/24 h)"
    return f"irregular ({o['routine']} routine/24 h)"


def main() -> None:
    out_path = Path(sys.argv[1])
    reg = yaml.safe_load((REPO / "data" / "stations.yaml").read_text(encoding="utf-8"))
    settle = {s["id"]: s for s in reg}
    print("settlement stations: NWS metadata", file=sys.stderr)
    meta = {sid: nws_station(sid) for sid in settle}
    print("NCEI ASOS list", file=sys.stderr)
    asos = asos_calls()
    print("candidates: AWC stationinfo", file=sys.stderr)
    cands: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for sid, m in meta.items():
        if not m:
            raise RuntimeError(f"no NWS metadata for settlement station {sid}")
        dlat, dlon = 0.47, 0.47 / math.cos(math.radians(m["lat"]))
        lo = f"{m['lat'] - dlat:.3f},{m['lon'] - dlon:.3f}"
        bbox = f"{lo},{m['lat'] + dlat:.3f},{m['lon'] + dlon:.3f}"
        rows = json.loads(get(f"https://aviationweather.gov/api/data/stationinfo?bbox={bbox}&format=json",
                              {"Accept": "application/json"}))  # fmt: skip
        for r in rows:
            nid = r.get("icaoId") or r.get("id")
            if not nid or nid == sid or r.get("country") != "US":
                continue
            d = haversine_km(m["lat"], m["lon"], r["lat"], r["lon"])
            if d <= RADIUS_KM:
                cands[sid].append({"id": nid, "awc_name": r.get("site"), "awc_lat": r["lat"],
                                   "awc_lon": r["lon"], "state": r.get("state")})  # fmt: skip
        time.sleep(1.0)
    all_ids = sorted({c["id"] for v in cands.values() for c in v})
    print(f"{len(all_ids)} candidate IDs; METAR 24 h", file=sys.stderr)
    day = metar_counts(all_ids, 24)
    silent = [i for i in all_ids if i not in day]
    print(f"{len(silent)} silent in 24 h; METAR 168 h", file=sys.stderr)
    week = metar_counts(silent, 168) if silent else {}
    print("MADIS 5-minute feed station IDs", file=sys.stderr)
    madis = madis_station_ids()
    print("neighbour metadata (NWS)", file=sys.stderr)
    nmeta: dict[str, dict[str, Any] | None] = {}
    result: dict[str, Any] = {"generated_at": datetime.now(UTC).isoformat(), "radius_km": RADIUS_KM,
                              "max": MAX_NEIGHBOURS, "stations": {}}  # fmt: skip
    for sid, m in meta.items():
        rows = []
        for c in cands[sid]:
            nid = c["id"]
            recent = day.get(nid) or week.get(nid)
            if not recent:
                continue  # no METAR to aviationweather.gov in 7 days
            if nid not in nmeta:
                nmeta[nid] = nws_station(nid)
                time.sleep(0.4)
            nm = nmeta[nid] or {}
            lat, lon = nm.get("lat", c["awc_lat"]), nm.get("lon", c["awc_lon"])
            d = haversine_km(m["lat"], m["lon"], lat, lon)
            if d > RADIUS_KM:
                continue
            b = bearing_deg(m["lat"], m["lon"], lat, lon)
            rows.append({
                "id": nid, "name": nm.get("name") or c["awc_name"], "lat": round(lat, 5),
                "lon": round(lon, 5), "elev_m": nm.get("elev_m"), "distance_km": round(d, 1),
                "bearing_deg": round(b) % 360, "compass": compass(b),
                "network": "ASOS" if nid in asos else "AWOS/other",
                "five_minute": nid in madis, "settlement": nid in settle,
                "cadence": cadence(day.get(nid), 24) if nid in day else
                           f"none in 24 h; last report {week[nid]['last']}",
                "metar_24h": (day.get(nid) or {}).get("n", 0),
                "in_nws_metadata": nmeta[nid] is not None,
            })  # fmt: skip
        rows.sort(key=lambda r: r["distance_km"])
        result["stations"][sid] = {
            "name": settle[sid]["name"],
            "lat": m["lat"],
            "lon": m["lon"],
            "elev_m": m["elev_m"],
            "five_minute": sid in madis,
            "candidates_within_radius": len(rows),
            "neighbours": rows[:MAX_NEIGHBOURS],
            "dropped_beyond_cap": rows[MAX_NEIGHBOURS:],
        }
    out_path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"wrote {out_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
