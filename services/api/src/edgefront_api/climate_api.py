"""v3 Phase 13: the station page's "Today vs climate" strip and release schedule (free)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from edgefront_api import schemas as s
from edgefront_core.climate import climate_date
from edgefront_core.climate_stats import Record, day_climate
from edgefront_core.models import Station
from edgefront_core.release_schedule import release_schedule


def _rec(r: Record | None) -> s.ClimateRecordOut | None:
    return None if r is None else s.ClimateRecordOut(value_f=r.value_f, years=r.years)


def _hhmm(m: int | None) -> str | None:
    return None if m is None else f"{m // 60:02d}:{m % 60:02d}"


def climate_today(session: Session, st: Station, now: datetime) -> s.ClimateTodayResponse:
    today = climate_date(now, st.tz, "LST")
    c = day_climate(session, st, today.month, today.day, before=today)
    releases = [
        s.ReleaseRowOut(
            series=r.series,
            label=r.label,
            samples=r.samples,
            usual_local=_hhmm(r.median_min),
            range_local=None
            if r.p25_min is None or r.p75_min is None
            else (_hhmm(r.p25_min) or "", _hhmm(r.p75_min) or ""),
            issued_today_at=r.issued_today_at,
            next_expected_at=r.next_expected_at,
        )
        for r in release_schedule(session, st, now)
    ]
    return s.ClimateTodayResponse(
        generated_at=now,
        station_id=st.id,
        climate_date=today,
        source_sid=st.climate_source,
        threaded=bool(c and c.threaded),
        since=c.since if c else None,
        normal_high_f=c.normal_high_f if c else None,
        normal_low_f=c.normal_low_f if c else None,
        record_high=_rec(c.record_high) if c else None,
        record_low=_rec(c.record_low) if c else None,
        releases=releases,
    )
