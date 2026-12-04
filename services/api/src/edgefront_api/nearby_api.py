"""v3 Phase 12 C: nearby stations for Premium (internal routes, X-Internal-Token like Phase 10).

For a settlement station and each reviewed neighbour (data/nearby.yaml → nearby_links):
- latest reading = the newest of METAR/SPECI and 5-minute data, with its source and time (B9);
- 30-min change, high/low so far for the settlement station's climate day, wind;
- upwind flags + ordering from the settlement station's latest wind, and the upwind notice.
No data, no row: a neighbour without a reading in the last 75 minutes says so and never borrows
another station's value. 5-minute readings MADIS rejected or questioned are left out, as on the
existing 5-minute high/low.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from edgefront_api import schemas as s
from edgefront_api import services
from edgefront_core.climate import climate_date, climate_day_bounds, effective_reports
from edgefront_core.hf_store import qc_failed
from edgefront_core.models import HfObservation, MetarReport, NearbyLink, Station
from edgefront_core.nearby import (
    Neighbour,
    Reading,
    change_30min,
    compass,
    latest,
    order_neighbours,
    upwind_notice,
)
from edgefront_core.registry import load_nearby
from edgefront_core.timeutil import as_utc
from edgefront_core.units import metar_temp_value, temp_value

RECENT = timedelta(minutes=75)
SERIES_BACK = timedelta(hours=2)


@dataclass
class Point:
    reading: Reading
    temp: s.TempValueOut
    wind_vrb: bool = False


def _day(st: Station, now: datetime) -> tuple[datetime, datetime]:
    b = services.basis(st)
    return climate_day_bounds(climate_date(now, st.tz, b), st.tz, b)


def points_for(
    session: Session, stations: dict[str, Station], since: datetime, now: datetime
) -> dict[str, list[Point]]:
    """Every usable reading per station since `since` (METAR effective + 5-minute), oldest first."""
    ids = list(stations)
    out: dict[str, list[Point]] = defaultdict(list)
    rows = session.scalars(
        select(MetarReport)
        .where(
            MetarReport.station_id.in_(ids),
            MetarReport.observed_at >= since,
            MetarReport.observed_at <= now,
        )
        .order_by(MetarReport.observed_at, MetarReport.id)
    ).all()
    by_station: dict[str, list[MetarReport]] = defaultdict(list)
    for r in rows:
        by_station[r.station_id].append(r)
    for sid, reps in by_station.items():
        st = stations[sid]
        for r in effective_reports(reps):
            if r.temp_c is None:
                continue
            at = as_utc(r.observed_at)
            tv = metar_temp_value(r.temp_c, r.temp_precision, at, native_unit=services._unit(st))
            src = "speci" if r.report_type == "SPECI" else "metar"
            out[sid].append(
                Point(
                    Reading(
                        at,
                        float(tv.f_exact),
                        src,
                        None if r.wind_vrb else r.wind_dir_deg,
                        r.wind_kt,
                        r.gust_kt,
                    ),
                    services._temp_out(tv),
                    bool(r.wind_vrb),
                )
            )
    for h in session.scalars(
        select(HfObservation)
        .where(
            HfObservation.station_id.in_(ids),
            HfObservation.observed_at >= since,
            HfObservation.observed_at <= now,
        )
        .order_by(HfObservation.observed_at)
    ):
        if h.temp_c is None or h.temp_precision not in ("whole_c", "tenths_c") or qc_failed(h.qc):
            continue
        st = stations[h.station_id]
        at = as_utc(h.observed_at)
        p = cast(Literal["whole_c", "tenths_c"], h.temp_precision)
        tv = temp_value(Decimal(h.temp_c), p, "hfmetar", at, services._unit(st))
        out[h.station_id].append(
            Point(
                Reading(at, float(tv.f_exact), "hfmetar", h.wind_dir_deg, h.wind_kt, h.gust_kt),
                services._temp_out(tv),
            )
        )
    for sid in out:
        out[sid].sort(key=lambda p: p.reading.observed_at)
    return out


def _reading_out(p: Point, now: datetime) -> s.NearbyReadingOut:
    r = p.reading
    return s.NearbyReadingOut(
        source=cast(Literal["metar", "speci", "hfmetar"], r.source),
        observed_at=r.observed_at,
        age_minutes=max(0, int((now - r.observed_at).total_seconds() // 60)),
        temp=p.temp,
        wind=s.NearbyWindOut(
            dir_deg=r.wind_dir, kt=r.wind_kt, gust_kt=r.gust_kt, variable=p.wind_vrb
        ),
    )


def _change_out(points: list[Point]) -> s.NearbyChangeOut | None:
    ch = change_30min([p.reading for p in points])
    if ch is None:
        return None
    return s.NearbyChangeOut(
        f=ch.f,
        f_rounded=ch.f_rounded,
        minutes=round(ch.minutes, 1),
        from_source=cast(Literal["metar", "speci", "hfmetar"], ch.earlier.source),
        from_observed_at=ch.earlier.observed_at,
    )


def _extreme(
    points: list[Point], start: datetime, end: datetime, high: bool
) -> s.NearbyExtremeOut | None:
    day = [p for p in points if start <= p.reading.observed_at < end]
    if not day:
        return None
    pick = (max if high else min)(
        day, key=lambda p: (p.temp.f_exact, -p.reading.observed_at.timestamp())
    )
    return s.NearbyExtremeOut(
        temp=pick.temp,
        observed_at=pick.reading.observed_at,
        source=cast(Literal["metar", "speci", "hfmetar"], pick.reading.source),
    )


def _row(
    st: Station,
    link: NearbyLink | None,
    points: list[Point],
    now: datetime,
    day: tuple[datetime, datetime],
    upwind: set[str],
    settlement: bool,
) -> s.NearbyStationOut:
    cur = latest([p.reading for p in points])
    cur_p = next((p for p in reversed(points) if p.reading is cur), None) if cur else None
    return s.NearbyStationOut(
        station_id=st.id,
        name=st.official_name or st.name,
        is_settlement=settlement,
        also_settlement=st.role == "settlement" and not settlement,
        distance_km=link.distance_km if link else 0.0,
        bearing_deg=link.bearing_deg if link else None,
        compass=compass(link.bearing_deg) if link else None,
        upwind=st.id in upwind,
        network=link.network if link else None,
        five_minute=link.five_minute if link else None,
        latest=_reading_out(cur_p, now) if cur_p else None,
        change_30=_change_out(points),
        high_so_far=_extreme(points, day[0], day[1], True),
        low_so_far=_extreme(points, day[0], day[1], False),
        no_recent_reading=cur is None or now - cur.observed_at > RECENT,
    )


def station_nearby(session: Session, st: Station, now: datetime) -> s.NearbyResponse:
    links = list(
        session.scalars(
            select(NearbyLink).where(NearbyLink.settlement_id == st.id).order_by(NearbyLink.rank)
        )
    )
    neigh = {
        x.id: x
        for x in session.scalars(
            select(Station).where(Station.id.in_([lk.neighbour_id for lk in links]))
        )
    }
    stations = {st.id: st} | neigh
    day = _day(st, now)
    pts = points_for(session, stations, min(day[0], now - SERIES_BACK), now)
    home = latest([p.reading for p in pts.get(st.id, [])])
    home_p = next((p for p in reversed(pts.get(st.id, [])) if p.reading is home), None)
    nb = [Neighbour(lk.neighbour_id, lk.distance_km, lk.bearing_deg) for lk in links]
    order = order_neighbours(
        nb,
        home.wind_dir if home else None,
        home.wind_kt if home else None,
        variable=bool(home_p and home_p.wind_vrb),
    )
    by_link = {lk.neighbour_id: lk for lk in links}
    rows = [_row(st, None, pts.get(st.id, []), now, day, set(), True)]
    rows += [
        _row(neigh[i], by_link[i], pts.get(i, []), now, day, order.upwind, False)
        for i in order.order
        if i in neigh
    ]
    notice = None
    for n in sorted((n for n in nb if n.station_id in order.upwind), key=lambda n: n.distance_km):
        text = upwind_notice(st.id, n, [p.reading for p in pts.get(n.station_id, [])])
        if text:
            notice = s.NearbyNoticeOut(station_id=n.station_id, text=text)
            break
    return s.NearbyResponse(
        generated_at=now,
        station_id=st.id,
        approved=load_nearby().approved,
        order=s.NearbyOrderOut(
            basis=cast(Literal["wind", "calm", "variable", "missing"], order.basis),
            note=order.note,
            wind_from_deg=home.wind_dir if home else None,
            wind_kt=home.wind_kt if home else None,
        ),
        stations=rows,
        notice=notice,
    )


def map_nearby(
    session: Session, now: datetime, bbox: tuple[float, float, float, float]
) -> s.MapNearbyResponse:
    w, so, e, n = bbox
    links = list(session.scalars(select(NearbyLink)))
    parents: dict[str, list[str]] = defaultdict(list)
    for lk in links:
        parents[lk.neighbour_id].append(lk.settlement_id)
    cand = [
        x
        for x in session.scalars(
            select(Station).where(Station.id.in_(list(parents)), Station.role == "nearby")
        )
        if x.lat is not None and x.lon is not None and so <= x.lat <= n and w <= x.lon <= e
    ]
    stations = {x.id: x for x in cand}
    pts = points_for(session, stations, now - SERIES_BACK, now) if stations else {}
    out = []
    for x in sorted(cand, key=lambda x: x.id):
        p = pts.get(x.id, [])
        cur = latest([q.reading for q in p])
        cur_p = next((q for q in reversed(p) if q.reading is cur), None) if cur else None
        out.append(
            s.MapNearbyOut(
                station_id=x.id,
                name=x.official_name or x.name,
                lat=float(x.lat or 0),
                lon=float(x.lon or 0),
                settlements=sorted(parents[x.id]),
                also_settlement=x.role == "settlement",
                latest=_reading_out(cur_p, now) if cur_p else None,
                change_30=_change_out(p),
                no_recent_reading=cur is None or now - cur.observed_at > RECENT,
            )
        )
    return s.MapNearbyResponse(generated_at=now, stations=out)


def settlement_change(
    session: Session, stations: dict[str, Station], now: datetime
) -> dict[str, s.NearbyChangeOut | None]:
    pts = points_for(session, stations, now - SERIES_BACK, now)
    return {sid: _change_out(pts.get(sid, [])) for sid in stations}


def nearby_reporting(session: Session, now: datetime) -> s.NearbyStatusOut:
    """/status: neighbour stations (not the settlement stations, which have their own lines)
    with a METAR or 5-minute reading in the last 75 minutes."""
    ids = set(session.scalars(select(Station.id).where(Station.role == "nearby")))
    if not ids:
        return s.NearbyStatusOut(reporting_75m=0, total=0)
    since = now - RECENT
    seen = set(
        session.scalars(
            select(MetarReport.station_id)
            .where(MetarReport.station_id.in_(ids), MetarReport.observed_at >= since)
            .distinct()
        )
    )
    seen |= set(
        session.scalars(
            select(HfObservation.station_id)
            .where(HfObservation.station_id.in_(ids), HfObservation.observed_at >= since)
            .distinct()
        )
    )
    return s.NearbyStatusOut(reporting_75m=len(seen), total=len(ids))
