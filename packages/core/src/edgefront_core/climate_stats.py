"""v3 Phase 13: records and normals for a calendar day, computed from `climate_daily`.

Records are computed, not stored, so they always follow the stored history. Only days before
`before` count: today never sets a record here (the official word is the CLI's). A tied record
keeps every year it was reached, oldest first (the CLI quotes one year; ACIS the latest).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import extract, select
from sqlalchemy.orm import Session

from edgefront_core.models import ClimateDaily, ClimateNormal, Station


@dataclass
class Record:
    value_f: int
    years: list[int] = field(default_factory=list)


@dataclass
class DayClimate:
    station_id: str
    source_sid: str
    threaded: bool  # an NWS threaded record (matches the CLI); else the station's own record
    since: date | None  # first day of history
    month: int
    day: int
    normal_high_f: int | None
    normal_low_f: int | None
    record_high: Record | None
    record_low: Record | None
    years_of_data: int


def _extreme(rows: list[tuple[date, int]], high: bool) -> Record | None:
    if not rows:
        return None
    best = max(v for _, v in rows) if high else min(v for _, v in rows)
    return Record(best, sorted({d.year for d, v in rows if v == best}))


def day_climate(
    session: Session, station: Station, month: int, day: int, before: date
) -> DayClimate | None:
    if not station.climate_source:
        return None
    q = select(ClimateDaily.date, ClimateDaily.max_f, ClimateDaily.min_f).where(
        ClimateDaily.station_id == station.id,
        extract("month", ClimateDaily.date) == month,
        extract("day", ClimateDaily.date) == day,
        ClimateDaily.date < before,
    )
    rows = session.execute(q).all()
    since = session.scalar(
        select(ClimateDaily.date)
        .where(ClimateDaily.station_id == station.id)
        .order_by(ClimateDaily.date)
        .limit(1)
    )
    normal = session.get(ClimateNormal, (station.id, month, day))
    highs = [(d, mx) for d, mx, _ in rows if mx is not None]
    lows = [(d, mn) for d, _, mn in rows if mn is not None]
    return DayClimate(
        station_id=station.id,
        source_sid=station.climate_source,
        threaded=station.climate_source.endswith("thr"),
        since=since,
        month=month,
        day=day,
        normal_high_f=normal.max_f if normal else None,
        normal_low_f=normal.min_f if normal else None,
        record_high=_extreme(highs, high=True),
        record_low=_extreme(lows, high=False),
        years_of_data=len({d.year for d, _, _ in rows}),
    )
