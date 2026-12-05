"""v3 Phase 13: the station page's "Today vs climate" strip and release schedule (free)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from edgefront_api import schemas as s
from edgefront_api import services
from edgefront_core import climate_charts as cc
from edgefront_core.climate import climate_date
from edgefront_core.climate_stats import Record, day_climate
from edgefront_core.models import ClimateDaily, CliProduct, Station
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


def _ytd(session: Session, st: Station, today: date) -> cc.Glance:
    """This calendar year so far (history only: today is not in it yet)."""
    start = today.replace(month=1, day=1)
    rows = [
        cc.Day(d, hi, lo)
        for d, hi, lo in session.execute(
            select(ClimateDaily.date, ClimateDaily.max_f, ClimateDaily.min_f).where(
                ClimateDaily.station_id == st.id,
                ClimateDaily.date >= start,
                ClimateDaily.date < today,
            )
        )
    ]
    normals = cc.load_normals(session, st.id)
    return (
        cc.glance(rows, normals, start, today - timedelta(days=1))
        if today > start
        else cc.glance([], normals, start, start)
    )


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
    ytd = _ytd(session, st, today)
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
        ytd_departure_hi=ytd.mean_departure_hi,
        ytd_days=sum(1 for d in ytd.days if d.hi is not None and d.normal_hi is not None),
        releases=releases,
    )


def _glance_out(g: cc.Glance) -> s.GlanceOut:
    days = [
        s.GlanceDayOut(
            date=x.d, hi=x.hi, lo=x.lo, normal_hi=x.normal_hi, normal_lo=x.normal_lo,
            record_hi=x.record_hi, record_lo=x.record_lo,
        )
        for x in g.days
    ]  # fmt: skip
    return s.GlanceOut(
        days=days,
        mean_departure_hi=g.mean_departure_hi,
        warmer_both=g.warmer_both,
        colder_both=g.colder_both,
        records_hi=g.records_hi,
        records_lo=g.records_lo,
    )


def _hist_out(
    h: cc.Histogram,
    hsf: int | None,
    nhi: int | None,
    basis: Literal["high_so_far", "normal_high"] | None,
) -> s.HistogramOut:
    return s.HistogramOut(
        first_year=h.first_year,
        last_year=h.last_year,
        window_start=f"{h.window_start[0]:02d}-{h.window_start[1]:02d}",
        window_end=f"{h.window_end[0]:02d}-{h.window_end[1]:02d}",
        days=h.days,
        bins=h.bins,
        threshold_f=h.threshold_f,
        threshold_basis=basis,
        high_so_far_f=hsf,
        normal_high_f=nhi,
        at_or_above=h.at_or_above,
        most_common=h.most_common,
    )


def climate_charts(
    session: Session, st: Station, now: datetime, rng: Literal["year", "12m"]
) -> s.ClimateChartsResponse:
    today = climate_date(now, st.tz, "LST")
    start = today.replace(month=1, day=1) if rng == "year" else today - timedelta(days=364)
    hist, normals = cc.load(session, st.id)
    hist = [x for x in hist if x.d < today]  # history only: today is not final until tomorrow
    w = cc.warmest(hist, today)
    months = cc.month_by_month(hist, normals, start, today, today)
    cal = cc.calendar(hist, normals, today)
    hsf = services.high_so_far_f(session, st, now)
    cli_hi, _ = cli_normals(session, st, today)
    nhi = (
        cli_hi
        if cli_hi is not None
        else normals.get((today.month, today.day), cc.Normal(None, None)).hi
    )
    basis: Literal["high_so_far", "normal_high"] | None = None
    thr: int | None = None
    if hsf is not None and (nhi is None or hsf >= nhi):
        thr, basis = hsf, "high_so_far"
    elif nhi is not None:
        thr, basis = nhi, "normal_high"
    return s.ClimateChartsResponse(
        generated_at=now,
        station_id=st.id,
        range=rng,
        start=start,
        end=today,
        latest_day=hist[-1].d if hist else None,
        source_sid=st.climate_source,
        threaded=bool(st.climate_source and st.climate_source.endswith("thr")),
        since=hist[0].d if hist else None,
        glance=_glance_out(cc.glance(hist, normals, start, today)),
        how_often=_hist_out(cc.how_often(hist, today, thr), hsf, nhi, basis),
        warmest=s.WarmestOut(
            month=w.month, since=w.since, top=w.top, so_far_days=w.so_far_days,
            so_far_avg=w.so_far_avg, so_far_rank=w.so_far_rank,
        ),
        months=[
            s.MonthRowOut(
                year=m.year, month=m.month, normal_avg_hi=m.normal_avg_hi, avg_hi=m.avg_hi,
                days=m.days, partial=m.partial,
            )
            for m in months
        ],
        calendar=[
            s.CalendarDayOut(date=c.d, hi=c.hi, normal_hi=c.normal_hi, diff=c.diff) for c in cal
        ],
    )  # fmt: skip
