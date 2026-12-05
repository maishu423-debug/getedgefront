"""v3 Phase 13 (Premium): data for the Climate page charts, from `climate_daily` and the normals.

Pure functions over the station's daily history (one row per day), so each chart is testable
without a database. Everything is history: nothing here forecasts or recommends.

- year at a glance: each day's high/low with that day's normal and the record *before* that year
- "how often": daily highs within ±7 days of today's date, 1991 to last year, in 2 °F ranges
- warmest months: average daily high of this calendar month per year (complete months only)
- month by month: average daily high per month, this period vs normal
- day by day: last complete month, each day's high vs its normal
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session

from edgefront_core.models import ClimateDaily, ClimateNormal

MD = tuple[int, int]  # (month, day)
HIST_WINDOW = 7  # ± days around today's date
HIST_FIRST_YEAR = 1991
COMPLETE_MONTH = 0.9  # a month counts in the warmest list with ≥ 90 % of its days


@dataclass(frozen=True)
class Day:
    d: date
    hi: int | None
    lo: int | None


@dataclass(frozen=True)
class Normal:
    hi: int | None
    lo: int | None


# ---------------------------------------------------------------- year at a glance


@dataclass
class GlanceDay:
    d: date
    hi: int | None
    lo: int | None
    normal_hi: int | None
    normal_lo: int | None
    record_hi: int | None  # the record before this day's year
    record_lo: int | None


@dataclass
class Glance:
    days: list[GlanceDay]
    mean_departure_hi: float | None  # average (high - normal high) over days with both
    warmer_both: int  # high above its normal and low above its normal
    colder_both: int
    records_hi: list[date] = field(default_factory=list)  # new record highs (above the old one)
    records_lo: list[date] = field(default_factory=list)


def glance(history: Sequence[Day], normals: dict[MD, Normal], start: date, end: date) -> Glance:
    by_md: dict[MD, list[Day]] = defaultdict(list)
    for x in history:
        by_md[(x.d.month, x.d.day)].append(x)
    days: list[GlanceDay] = []
    seen = {x.d: x for x in history if start <= x.d <= end}
    deps: list[int] = []
    warm = cold = 0
    rec_hi: list[date] = []
    rec_lo: list[date] = []
    d = start
    while d <= end:
        md = (d.month, d.day)
        prior = [x for x in by_md.get(md, []) if x.d.year < d.year]
        r_hi = max((x.hi for x in prior if x.hi is not None), default=None)
        r_lo = min((x.lo for x in prior if x.lo is not None), default=None)
        n = normals.get(md, Normal(None, None))
        today_row = seen.get(d)
        hi, lo = (today_row.hi, today_row.lo) if today_row else (None, None)
        days.append(GlanceDay(d, hi, lo, n.hi, n.lo, r_hi, r_lo))
        if hi is not None and n.hi is not None:
            deps.append(hi - n.hi)
        if None not in (hi, lo, n.hi, n.lo):
            warm += hi > n.hi and lo > n.lo  # type: ignore[operator]
            cold += hi < n.hi and lo < n.lo  # type: ignore[operator]
        if hi is not None and r_hi is not None and hi > r_hi:
            rec_hi.append(d)
        if lo is not None and r_lo is not None and lo < r_lo:
            rec_lo.append(d)
        d += timedelta(days=1)
    return Glance(days, round(mean(deps), 1) if deps else None, warm, cold, rec_hi, rec_lo)


# ---------------------------------------------------------------- how often


@dataclass
class Histogram:
    first_year: int
    last_year: int
    window_start: MD
    window_end: MD
    days: int
    bins: list[tuple[int, int]]  # (range start °F, count); ranges are start..start+1
    threshold_f: int | None  # bins at or above it are highlighted
    at_or_above: int
    most_common: int | None  # range start


def _md_window(today: date, k: int) -> list[MD]:
    return [
        ((today + timedelta(days=i)).month, (today + timedelta(days=i)).day)
        for i in range(-k, k + 1)
    ]


def how_often(history: Iterable[Day], today: date, threshold_f: int | None) -> Histogram:
    window = set(_md_window(today, HIST_WINDOW))
    last = today.year - 1
    highs = [
        x.hi
        for x in history
        if x.hi is not None
        and HIST_FIRST_YEAR <= x.d.year <= last
        and (x.d.month, x.d.day) in window
    ]
    counts: dict[int, int] = defaultdict(int)
    for h in highs:
        counts[h - h % 2] += 1
    bins = [(b, counts.get(b, 0)) for b in range(min(counts), max(counts) + 2, 2)] if counts else []
    thr = None if threshold_f is None else threshold_f - threshold_f % 2
    above = sum(c for b, c in bins if thr is not None and b >= thr)
    common = max(bins, key=lambda bc: (bc[1], -bc[0]))[0] if bins else None
    ws, we = today - timedelta(days=HIST_WINDOW), today + timedelta(days=HIST_WINDOW)
    return Histogram(
        HIST_FIRST_YEAR,
        last,
        (ws.month, ws.day),
        (we.month, we.day),
        len(highs),
        bins,
        thr,
        above,
        common,
    )


# ---------------------------------------------------------------- warmest months


@dataclass
class Warmest:
    month: int
    since: int | None
    top: list[tuple[int, float]]  # (year, average high), warmest first
    so_far_days: int
    so_far_avg: float | None
    so_far_rank: int | None  # where this month so far would rank among complete months


def _days_in_month(y: int, m: int) -> int:
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return (nxt - timedelta(days=1)).day


def warmest(history: Iterable[Day], today: date, n: int = 10) -> Warmest:
    m = today.month
    per: dict[int, list[int]] = defaultdict(list)
    for x in history:
        if x.d.month == m and x.hi is not None:
            per[x.d.year].append(x.hi)
    complete = {
        y: round(mean(v), 1)
        for y, v in per.items()
        if y < today.year and len(v) >= COMPLETE_MONTH * _days_in_month(y, m)
    }
    top = sorted(complete.items(), key=lambda yv: (-yv[1], yv[0]))[:n]
    cur = per.get(today.year, [])
    avg = round(mean(cur), 1) if cur else None
    rank = None if avg is None else 1 + sum(1 for v in complete.values() if v > avg)
    return Warmest(m, min(complete) if complete else None, top, len(cur), avg, rank)


# ---------------------------------------------------------------- month by month


@dataclass
class MonthRow:
    year: int
    month: int
    normal_avg_hi: float | None
    avg_hi: float | None
    days: int
    partial: bool  # the current month: days so far


def month_by_month(
    history: Iterable[Day], normals: dict[MD, Normal], start: date, end: date, today: date
) -> list[MonthRow]:
    per: dict[tuple[int, int], list[int]] = defaultdict(list)
    for x in history:
        if start <= x.d <= end and x.hi is not None:
            per[(x.d.year, x.d.month)].append(x.hi)
    out = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        nh = [nv.hi for (mm, _), nv in normals.items() if mm == m and nv.hi is not None]
        v = per.get((y, m), [])
        out.append(
            MonthRow(
                y,
                m,
                round(mean(nh), 1) if nh else None,
                round(mean(v), 1) if v else None,
                len(v),
                (y, m) == (today.year, today.month),
            )
        )
        y, m = (y + (m == 12), m % 12 + 1)
    return out


# ---------------------------------------------------------------- day by day


@dataclass
class CalendarDay:
    d: date
    hi: int | None
    normal_hi: int | None

    @property
    def diff(self) -> int | None:
        return None if self.hi is None or self.normal_hi is None else self.hi - self.normal_hi


def last_month(today: date) -> tuple[date, date]:
    end = today.replace(day=1) - timedelta(days=1)
    return end.replace(day=1), end


def calendar(history: Iterable[Day], normals: dict[MD, Normal], today: date) -> list[CalendarDay]:
    start, end = last_month(today)
    seen = {x.d: x.hi for x in history if start <= x.d <= end}
    out = []
    d = start
    while d <= end:
        out.append(
            CalendarDay(d, seen.get(d), normals.get((d.month, d.day), Normal(None, None)).hi)
        )
        d += timedelta(days=1)
    return out


# ---------------------------------------------------------------- loading


def load_normals(session: Session, station_id: str) -> dict[MD, Normal]:
    return {
        (n.month, n.day): Normal(n.max_f, n.min_f)
        for n in session.scalars(
            select(ClimateNormal).where(ClimateNormal.station_id == station_id)
        )
    }


def load(session: Session, station_id: str) -> tuple[list[Day], dict[MD, Normal]]:
    hist = [
        Day(d, hi, lo)
        for d, hi, lo in session.execute(
            select(ClimateDaily.date, ClimateDaily.max_f, ClimateDaily.min_f)
            .where(ClimateDaily.station_id == station_id)
            .order_by(ClimateDaily.date)
        )
    ]
    normals = load_normals(session, station_id)
    return hist, normals
