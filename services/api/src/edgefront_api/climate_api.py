"""v3 Phase 13: the station page's "Today vs climate" strip and release schedule (free)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from edgefront_api import schemas as s
from edgefront_core.climate import climate_date
from edgefront_core.climate_stats import Record, day_climate
from edgefront_core.models import CliProduct, Station
from edgefront_core.release_schedule import release_schedule


def _rec(r: Record | None) -> s.ClimateRecordOut | None:
    return None if r is None else s.ClimateRecordOut(value_f=r.value_f, years=r.years)


def _hhmm(m: int | None) -> str | None:
    return None if m is None else f"{m // 60:02d}:{m % 60:02d}"


def cli_normals(session: Session, st: Station, day: date) -> tuple[int | None, int | None]:
    """The normals printed in the station's latest CLI for `day` (None where it has none)."""
    hi = lo = None
    for nh, nl in session.execute(
        select(CliProduct.normal_high_f, CliProduct.normal_low_f)
        .where(CliProduct.station_id == st.id, CliProduct.climate_date == day)
        .order_by(CliProduct.issued_at.desc())
    ):
        hi = nh if hi is None else hi
        lo = nl if lo is None else lo
        if hi is not None and lo is not None:
            break
    return hi, lo


def _pick(cli: int | None, acis: int | None) -> tuple[int | None, Literal["cli", "acis"] | None]:
    if cli is not None:
        return cli, "cli"
    return (acis, "acis") if acis is not None else (None, None)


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
    cli_hi, cli_lo = cli_normals(session, st, today)
    n_hi, src_hi = _pick(cli_hi, c.normal_high_f if c else None)
    n_lo, src_lo = _pick(cli_lo, c.normal_low_f if c else None)
    return s.ClimateTodayResponse(
        generated_at=now,
        station_id=st.id,
        climate_date=today,
        source_sid=st.climate_source,
        threaded=bool(c and c.threaded),
        since=c.since if c else None,
        normal_high_f=n_hi,
        normal_low_f=n_lo,
        normal_high_source=src_hi,
        normal_low_source=src_lo,
        record_high=_rec(c.record_high) if c else None,
        record_low=_rec(c.record_low) if c else None,
        releases=releases,
    )
