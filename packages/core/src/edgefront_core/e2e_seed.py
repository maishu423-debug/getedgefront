"""Test data for the end-to-end tests (v2 Phase 10): METARs and 5-minute readings for the last
26 hours, ending a few minutes before "now". **Never for production**: refused when APP_ENV=prod,
and every row is marked (`source = "e2e-seed"`, file names `e2e.*`).

    uv run python -m edgefront_core.e2e_seed --yes-this-is-a-test-database

The values are made up but internally consistent with the real feeds (Phase 9 findings): each
station has a whole-°F "reading" curve; the METAR T-group is that reading in tenths °C (nearest),
the METAR body is the NWS half-up of the T-group, and the 5-minute value is the nearest whole °C
of the reading. Cases the UI tests need:

- KNYC and KBKF: no 5-minute data (not in the real feed either)
- KSEA: 5-minute data stops 45 minutes before now (stale)
- KDFW: one questioned (QC "Q") spike 15 minutes before the newest reading (so inside today's
  climate day), left out of the 5-minute high
- KBOS: a 40-minute gap three hours ago
- every station: a 5-minute peak 2 °F above the curve between two hourly METARs
- v3 Phase 12 nearby: the reviewed neighbours are seeded; KDFW's wind blows from KDTO's direction
  (14 kt), KDTO is 9 °F lower than 30 min earlier with the wind turned north (the upwind
  notice), the other KDFW neighbours report steadily, KADS reports nothing ("no recent reading").
  Other settlement stations' neighbours have no readings.
- v3 Phase 13 climate: KDFW has 30 years of history for today's calendar date (record high 84 °F
  tied in 1998 and 2017, record low 22 °F in 2006), normals 60/41, and a CLI intraday issued at
  about 4:30 PM CST on each of the last 10 days (the release schedule). Other stations have none.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.climate import climate_date, climate_day_bounds
from edgefront_core.db import get_engine, make_sessionmaker, session_scope
from edgefront_core.hf_store import SOURCE as HF_SOURCE
from edgefront_core.hf_store import HfReading, upsert_readings
from edgefront_core.metar_ingest import SOURCE as METAR_SOURCE
from edgefront_core.metar_ingest import store_reports, sync_high_events
from edgefront_core.models import (
    ClimateDaily,
    ClimateNormal,
    CliProduct,
    HfFile,
    HfObservation,
    MetarReport,
    Station,
)
from edgefront_core.settings import get_settings
from edgefront_core.source_health import record_success
from edgefront_core.units import f_to_c, f_to_c10

# Station positions as the enrichment step stores them in production (3 decimals), so the map has
# coordinates in a test database that was only seeded from the registry.
COORDS: dict[str, tuple[float, float]] = {
    "KNYC": (40.783, -73.967),
    "KLGA": (40.779, -73.88),
    "KBOS": (42.361, -71.011),
    "KPHL": (39.873, -75.227),
    "KDCA": (38.848, -77.034),
    "KATL": (33.64, -84.427),
    "KCLT": (35.208, -80.961),
    "KMIA": (25.791, -80.316),
    "KJAX": (30.495, -81.694),
    "KDTW": (42.231, -83.331),
    "KMDW": (41.784, -87.755),
    "KORD": (41.98, -87.904),
    "KMSP": (44.883, -93.229),
    "KBNA": (36.119, -86.689),
    "KOKC": (35.389, -97.6),
    "KDFW": (32.897, -97.022),
    "KDAL": (32.854, -96.855),
    "KAUS": (30.183, -97.68),
    "KSAT": (29.533, -98.464),
    "KHOU": (29.637, -95.282),
    "KSDF": (38.174, -85.737),
    "KDEN": (39.847, -104.656),
    "KBKF": (39.713, -104.758),
    "KPHX": (33.428, -112.003),
    "KLAX": (33.938, -118.389),
    "KSFO": (37.62, -122.366),
    "KSEA": (47.445, -122.314),
    "KLAS": (36.072, -115.163),
}
NOT_IN_FEED = frozenset({"KNYC", "KBKF"})
STALE = "KSEA"
QC_SPIKE = "KDFW"
GAP = "KBOS"
HOURS = 26
MARK = "e2e-seed"


def _base_f(sid: str) -> int:
    return 40 + int(hashlib.sha256(sid.encode()).hexdigest(), 16) % 30  # 40..69 °F


def reading_f(sid: str, tz: str, at: datetime) -> int:
    """The station's whole-°F reading: a daily curve peaking mid-afternoon local time."""
    local = at.astimezone(ZoneInfo(tz))
    h = local.hour + local.minute / 60
    v = _base_f(sid) + 9 * math.cos(2 * math.pi * (h - 15) / 24)
    if 13.3 <= h < 13.55:  # a short peak between two hourly METARs (:53 → :53)
        v += 2
    return math.floor(v + 0.5)


def _tgroup(c10: int) -> str:
    return f"{1 if c10 < 0 else 0}{abs(c10):03d}"


def _body(c10: int) -> str:
    whole = (c10 + 5) // 10  # NWS half-up of the tenths (the METAR body)
    return f"M{abs(whole):02d}" if whole < 0 else f"{whole:02d}"


def metar_item(st: Station, at: datetime) -> dict[str, object]:
    f = reading_f(st.id, st.tz, at)
    c10 = f_to_c10(f)
    d10 = f_to_c10(f - 14)
    raw = (
        f"METAR {st.id} {at:%d%H%M}Z AUTO 18008KT 10SM CLR {_body(c10)}/{_body(d10)} A3007 "
        f"RMK AO2 T{_tgroup(c10)}{_tgroup(d10)}"
    )
    return {
        "icaoId": st.id,
        "obsTime": int(at.timestamp()),
        "receiptTime": (at + timedelta(minutes=2)).isoformat().replace("+00:00", "Z"),
        "reportTime": at.isoformat().replace("+00:00", "Z"),
        "metarType": "METAR",
        "rawOb": raw,
    }


def hf_reading(st: Station, at: datetime, spike_at: datetime | None = None) -> HfReading:
    f = reading_f(st.id, st.tz, at)
    dd = "V"
    c = f_to_c(f)
    if st.id == QC_SPIKE and at == spike_at:
        c += 6  # a questioned spike: stored with its flag, left out of the high
        dd = "Q"
    return HfReading(
        st.id,
        at,
        received_at=at + timedelta(seconds=140),
        temp_c=Decimal(c),
        temp_precision="whole_c",
        dewpt_c=Decimal(f_to_c(f - 14)),
        wind_dir_deg=180,
        wind_kt=8,
        gust_kt=None,
        altim_inhg=Decimal("30.07"),
        vis_mi=Decimal(10),
        precip_in=Decimal(0),
        qc={"temperature": {"dd": dd, "qca": 123, "qcr": 0 if dd == "V" else 16}},
        raw_message=f"E2E-TEST,{st.id},{at:%y/%m/%d %H:%M:%S},{c},{f_to_c(f - 14)},180,8,30.07",
        sky=[{"cover": "SCT", "base_ft": 4500}],
    )


def seed_e2e(now: datetime) -> dict[str, int]:
    factory = make_sessionmaker(get_engine())
    end = now.replace(second=0, microsecond=0)
    end -= timedelta(minutes=end.minute % 5 + 5)  # the newest 5-minute reading: 5-9 min ago
    start = end - timedelta(hours=HOURS)
    out = {"metar": 0, "hf": 0, "nearby": 0}
    with session_scope(factory) as s:
        stations = list(s.scalars(select(Station).where(Station.active).order_by(Station.id)))
        for st in stations:
            if st.lat is None and st.id in COORDS:
                st.lat, st.lon = COORDS[st.id]
        s.execute(delete(HfObservation))
        s.execute(delete(HfFile))
        s.execute(delete(MetarReport).where(MetarReport.source == MARK))
    for st in stations:
        items = []
        t = start.replace(minute=53)
        while t <= now - timedelta(minutes=3):
            if t >= start:
                items.append(metar_item(st, t))
            t += timedelta(hours=1)
        with session_scope(factory) as s:
            res = store_reports(s, items, now)
            s.flush()
            for row in s.scalars(
                select(MetarReport).where(
                    MetarReport.station_id == st.id, MetarReport.fetched_at == now
                )
            ):
                row.source = MARK  # only the rows written here
            out["metar"] += res.new
            for _sid, day in sorted(res.affected_days):
                sync_high_events(s, st, day)
        if st.id in NOT_IN_FEED:
            continue
        last = end - timedelta(minutes=45) if st.id == STALE else end
        # the QC spike must be in today's climate day (the e2e test expects "1 reading excluded"
        # today): 15 min before the newest reading, or the day's first reading just after
        # midnight (found by test_e2e_seed_times at 00:13 CST)
        spike_at = end - timedelta(minutes=15)
        day_start, _ = climate_day_bounds(climate_date(end, st.tz, "LST"), st.tz, "LST")
        if spike_at < day_start <= end:
            spike_at = day_start
        readings = []
        t = start
        while t <= last:
            gap_from = end - timedelta(hours=3)
            if not (st.id == GAP and gap_from <= t < gap_from + timedelta(minutes=40)):
                readings.append(hf_reading(st, t, spike_at=spike_at))
            t += timedelta(minutes=5)
        with session_scope(factory) as s:
            for hour_start in sorted({r.observed_at.replace(minute=0) for r in readings}):
                batch = [r for r in readings if r.observed_at.replace(minute=0) == hour_start]
                mod = max(r.observed_at for r in batch) + timedelta(minutes=12)
                upsert_readings(
                    s, batch, source_file=f"e2e.{hour_start:%Y%m%d_%H}00.gz",
                    file_modified_at=mod, fetched_at=mod + timedelta(seconds=40),
                    now=mod + timedelta(seconds=41),
                )  # fmt: skip
            out["hf"] += len(readings)
    with session_scope(factory) as s:
        s.add(
            HfFile(
                name=f"e2e.{end:%Y%m%d_%H}00.gz",
                modified_at=end + timedelta(minutes=12),
                size_bytes=1,
                processed_at=now,
                records=out["hf"],
                our_rows=out["hf"],
            )
        )
        record_success(s, METAR_SOURCE, now, last_item_time=now - timedelta(minutes=3))
        record_success(s, HF_SOURCE, now, last_item_time=end)
    out["nearby"] = seed_nearby_e2e(factory, end, now)
    out["climate"] = seed_climate_e2e(factory, now)
    return out


CLIMATE_STATION = "KDFW"


def seed_climate_e2e(factory: sessionmaker[Session], now: datetime) -> int:
    """v3 Phase 13: made-up climate history, normals and CLI issue times for KDFW (see above)."""
    today = climate_date(now, "America/Chicago", "LST")
    sid = CLIMATE_STATION
    with session_scope(factory) as s:
        s.execute(delete(ClimateDaily).where(ClimateDaily.source_sid == MARK))
        s.execute(delete(ClimateNormal).where(ClimateNormal.source_sid == MARK))
        s.execute(delete(CliProduct).where(CliProduct.source == MARK))
        n = 0
        for k in range(1, 31):
            y = today.year - k
            if today.month == 2 and today.day == 29 and y % 4:
                continue
            d = today.replace(year=y)
            hi = 84 if y in (1998, 2017) else 60 + (k * 7) % 15
            lo = 22 if y == 2006 else 35 + (k * 5) % 12
            s.add(
                ClimateDaily(
                    station_id=sid, date=d, max_f=hi, min_f=lo, source_sid=MARK, updated_at=now
                )
            )
            n += 1
        s.add(
            ClimateNormal(
                station_id=sid,
                month=today.month,
                day=today.day,
                max_f=60,
                min_f=41,
                source_sid=MARK,
                updated_at=now,
            )
        )
        n += _seasonal_history(s, sid, today, now)
        for k in range(1, 11):  # 16:28..16:33 CST = 22:28..22:33Z
            at = datetime(
                today.year, today.month, today.day, 22, 28 + k % 6, tzinfo=UTC
            ) - timedelta(days=k)
            s.add(CliProduct(
                product_id=f"e2e-cli-{sid}-{k}", station_id=sid, issued_at=at,
                report_kind="preliminary",
                raw_text="e2e", raw_hash=f"e2e{k}", source=MARK, fetched_at=at,
            ))  # fmt: skip
    return n


def _seasonal_history(s: Session, sid: str, today: date, now: datetime) -> int:
    """For the Premium charts: a smooth made-up seasonal history 1991..yesterday and normals for
    every other calendar day. Today's calendar date keeps the fixed values the tests check."""
    skip = (today.month, today.day)

    def season(x: date) -> float:
        return math.cos(2 * math.pi * (x.timetuple().tm_yday - 200) / 365.25)

    rows = []
    d = date(1991, 1, 1)
    while d < today:
        if (d.month, d.day) != skip:
            hi = round(77 + 19 * season(d)) + ((d.toordinal() * 7919) % 13) - 6  # repeatable
            rows.append(
                {"station_id": sid, "date": d, "max_f": hi, "min_f": hi - 20,
                 "source_sid": MARK, "updated_at": now}
            )  # fmt: skip
        d += timedelta(days=1)
    for i in range(0, len(rows), 5000):
        s.execute(insert(ClimateDaily), rows[i : i + 5000])
    for k in range(366):
        x = date(2024, 1, 1) + timedelta(days=k)  # a leap year: Feb 29 included
        if (x.month, x.day) != skip:
            s.add(
                ClimateNormal(
                    station_id=sid, month=x.month, day=x.day, max_f=round(77 + 19 * season(x)),
                    min_f=round(57 + 19 * season(x)), source_sid=MARK, updated_at=now,
                )
            )  # fmt: skip
    return len(rows)


NOTICE_STATION, SILENT_NEIGHBOUR = "KDTO", "KADS"


def seed_nearby_e2e(factory: sessionmaker[Session], end: datetime, now: datetime) -> int:
    from edgefront_core.models import NearbyLink
    from edgefront_core.registry import load_nearby
    from edgefront_core.seed import seed_nearby

    with session_scope(factory) as s:
        seed_nearby(s, load_nearby())
        links = list(s.scalars(select(NearbyLink).where(NearbyLink.settlement_id == "KDFW")))
        dto = next((lk for lk in links if lk.neighbour_id == NOTICE_STATION), None)
        if dto is None:
            return 0
        wind_from = round(dto.bearing_deg) % 360
        # KDFW's wind from KDTO's direction for the last two hours (KDTO is upwind)
        recent = select(HfObservation).where(
            HfObservation.station_id == "KDFW",
            HfObservation.observed_at >= end - timedelta(hours=2),
        )
        for h in s.scalars(recent):
            h.wind_dir_deg, h.wind_kt = wind_from, 14
        # ...and its METARs in the same window: the API takes the wind from whichever reading
        # is newest, so a METAR at :53 must not say something else (it did: 18008KT, which
        # made KGPM "upwind" for a few minutes after every :53 and failed CI on PR #24)
        for m in s.scalars(
            select(MetarReport).where(
                MetarReport.station_id == "KDFW",
                MetarReport.source == MARK,
                MetarReport.observed_at >= end - timedelta(hours=2),
            )
        ):
            m.wind_dir_deg, m.wind_kt = wind_from, 14
            m.raw_text = m.raw_text.replace("18008KT", f"{wind_from:03d}14KT")
        ids = [lk.neighbour_id for lk in links if lk.neighbour_id != SILENT_NEIGHBOUR]
        stations = {x.id: x for x in s.scalars(select(Station).where(Station.id.in_(ids)))}
    rows: list[HfReading] = []
    for sid, st in stations.items():
        if st.role == "settlement":
            continue  # KDAL already has its own data
        t = end - timedelta(hours=2)
        while t <= end:
            f = reading_f(sid, st.tz, t)
            wind, kt, gust = 200, 9, None
            if sid == NOTICE_STATION:
                f = reading_f("KDFW", st.tz, t) - 2
                if t > end - timedelta(minutes=10):  # the last two readings: colder, wind turned N
                    f -= 9
                    wind, kt, gust = 10, 22, 31
            c = f_to_c(f)
            rows.append(HfReading(
                sid, t, received_at=t + timedelta(seconds=140), temp_c=Decimal(c),
                temp_precision="whole_c", dewpt_c=Decimal(f_to_c(f - 12)), wind_dir_deg=wind,
                wind_kt=kt, gust_kt=gust, altim_inhg=Decimal("30.05"), vis_mi=Decimal(10),
                precip_in=Decimal(0), qc={"temperature": {"dd": "V", "qca": 123, "qcr": 0}},
            ))  # fmt: skip
            t += timedelta(minutes=5)
    with session_scope(factory) as s:
        upsert_readings(
            s, rows, source_file=f"e2e.nearby.{end:%Y%m%d_%H}00.gz",
            file_modified_at=end + timedelta(minutes=12), fetched_at=now, now=now,
        )  # fmt: skip
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--yes-this-is-a-test-database", action="store_true", required=True)
    p.parse_args(argv)
    if get_settings().app_env == "prod":
        print("refused: APP_ENV=prod", file=sys.stderr)
        return 2
    out = seed_e2e(datetime.now(UTC))
    print(f"e2e seed: {out['metar']} METARs, {out['hf']} 5-minute readings, {out['nearby']} nearby")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
