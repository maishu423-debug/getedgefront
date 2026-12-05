"""v3 Phase 13: when a station's DSM and CLI reports usually come out, learned from our own data.

For each report series (DSM, CLI intraday, CLI final) we take the issue times of the last
WINDOW_DAYS days in local standard time (LST, as the reports themselves use), and give the median
and the typical range (25th-75th percentile). Fewer than MIN_SAMPLES issues: no estimate yet.
It is not an NWS schedule, and the page says so.

A day's last DSM is the one counted (some stations issue several "so far" DSMs a day).
Times around midnight (CLI finals at 11:55 PM or 12:20 AM) are handled on a circle, not a line.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from statistics import median
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from edgefront_core.climate import standard_offset
from edgefront_core.models import CliProduct, DsmProduct, Station
from edgefront_core.timeutil import as_utc

WINDOW_DAYS = 60
MIN_SAMPLES = 7
Series = Literal["dsm", "cli_intraday", "cli_final"]
LABEL: dict[Series, str] = {
    "dsm": "DSM",
    "cli_intraday": "CLI · intraday",
    "cli_final": "CLI · final",
}
DAY = 1440


@dataclass
class ScheduleRow:
    series: Series
    label: str
    samples: int
    median_min: int | None  # minutes after local-standard midnight, 0..1439
    p25_min: int | None
    p75_min: int | None
    issued_today_at: datetime | None  # UTC, when one was issued in today's expected window
    next_expected_at: datetime | None  # UTC


def _lst(at: datetime, tz: ZoneInfo) -> datetime:
    at = as_utc(at)
    return (at + standard_offset(tz, at)).replace(tzinfo=None)


def _circular(minutes: list[int]) -> list[int]:
    """Unwrap times that straddle midnight onto one side, so the median makes sense."""
    if not minutes:
        return minutes
    late = sum(1 for m in minutes if m >= 18 * 60)
    early = sum(1 for m in minutes if m < 6 * 60)
    if late and early:
        if early >= late:
            return [m - DAY if m >= 18 * 60 else m for m in minutes]
        return [m + DAY if m < 6 * 60 else m for m in minutes]
    return minutes


def _pct(sorted_vals: list[int], q: float) -> int:
    i = (len(sorted_vals) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(sorted_vals) - 1)
    return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (i - lo))


def _row(series: Series, issued: list[datetime], tz: ZoneInfo, now: datetime) -> ScheduleRow:
    local = [_lst(t, tz) for t in issued]
    mins = _circular([t.hour * 60 + t.minute for t in local])
    if len(mins) < MIN_SAMPLES:
        return ScheduleRow(series, LABEL[series], len(mins), None, None, None, None, None)
    s = sorted(mins)
    med, p25, p75 = round(median(s)), _pct(s, 0.25), _pct(s, 0.75)
    # the expected instant on a local-standard day (a negative median = the evening before)
    off = standard_offset(tz, now)
    today = _lst(now, tz).date()

    def at(d: date) -> datetime:
        return datetime(d.year, d.month, d.day, tzinfo=UTC) + timedelta(minutes=med) - off

    window = timedelta(hours=6)  # an issue within 6 h of today's expected time is today's
    expected = at(today)
    done = [as_utc(t) for t in issued if abs(as_utc(t) - expected) <= window]
    issued_today = max(done) if done else None
    if issued_today is not None or now > expected + window:
        nxt = at(today + timedelta(days=1))
    else:
        nxt = expected  # still to come today (or running late)
    return ScheduleRow(
        series, LABEL[series], len(mins), med % DAY, p25 % DAY, p75 % DAY, issued_today, nxt
    )


def release_schedule(session: Session, station: Station, now: datetime) -> list[ScheduleRow]:
    tz = ZoneInfo(station.tz)
    since = now - timedelta(days=WINDOW_DAYS)
    rows: list[ScheduleRow] = []
    dsm = session.execute(
        select(DsmProduct.issued_at, DsmProduct.climate_date, DsmProduct.report_kind).where(
            DsmProduct.station_id == station.id, DsmProduct.issued_at >= since
        )
    ).all()
    if dsm:
        last: dict[date, datetime] = {}
        for issued, cdate, kind in dsm:
            if kind == "final" or cdate is None:
                continue  # the next-morning final is not the daily release people wait for
            if cdate not in last or as_utc(issued) > as_utc(last[cdate]):
                last[cdate] = issued
        rows.append(_row("dsm", list(last.values()), tz, now))
    cli = session.execute(
        select(CliProduct.issued_at, CliProduct.report_kind).where(
            CliProduct.station_id == station.id,
            CliProduct.issued_at >= since,
            CliProduct.is_correction.is_(False),
        )
    ).all()
    if cli:
        rows.append(_row("cli_intraday", [t for t, k in cli if k == "preliminary"], tz, now))
        rows.append(_row("cli_final", [t for t, k in cli if k == "final"], tz, now))
    return [r for r in rows if r.samples > 0]
