"""v3 Phase 14: keep each forecast's daily high/low per station (table `forecast_dailies`).

Model runs and NWS forecasts are kept only briefly (latest 4 runs per model, latest 3 NWS
forecasts per station), so this job, every 30 minutes, copies what model accuracy and the NWS
forecast evolution need before those rows are pruned:

- model runs (status "complete"): for each station and climate day (the station's day basis) that
  the run covers end to end at its own time step, the highest and lowest temperature in the run's
  series within the day. A day the run starts or ends inside is skipped: its max/min would be cut
  short. Coarse steps under-read the true peak; the step count is stored with each value.
- NWS forecasts: a daytime period's temperature is the high for the local date it starts on; a
  night period's is the low for the local date it ends on.

Nothing is interpolated or adjusted. Idempotent: a forecast already archived is skipped.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from itertools import pairwise
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.climate import climate_date, climate_day_bounds
from edgefront_core.db import session_scope
from edgefront_core.models import ForecastDaily, ModelRun, ModelValue, NwsForecast, Station
from edgefront_core.parsers.forecast import parse_periods
from edgefront_core.source_health import record_failure, record_success
from edgefront_core.timeutil import as_utc

log = logging.getLogger("edgefront.forecast_archive")

SOURCE = "forecast_archive"
KEEP_DAYS = 120
LOOKBACK = timedelta(days=3)  # runs/forecasts newer than this are considered each pass


def _basis(st: Station) -> str:
    return "LOCAL" if st.day_basis == "LOCAL" else "LST"


def _f(value_c: float | None, native: float | None, native_unit: str | None) -> float | None:
    if native is not None and native_unit == "degF":
        return float(native)
    return None if value_c is None else round(value_c * 9 / 5 + 32, 1)


@dataclass(frozen=True)
class DayValue:
    target: date
    kind: str
    value_f: float
    steps: int


def regular_step(gaps: Sequence[timedelta]) -> timedelta:
    """The longest step the series takes regularly (3+ times): a run may change step (NBM:
    hourly NBH, then 3-hourly NBS), but a one-off longer gap is a missing step, not a step."""
    counts: dict[timedelta, int] = {}
    for g in gaps:
        counts[g] = counts.get(g, 0) + 1
    regular = [g for g, n in counts.items() if n >= 3]
    return max(regular) if regular else min(gaps)


def series_days(points: Sequence[tuple[datetime, float]], tz: str, basis: str) -> list[DayValue]:
    """Daily high/low for each climate day the series covers end to end: it starts within one
    step of the day's start, reaches its last step, and has no gap longer than a regular step."""
    pts = sorted((as_utc(t), v) for t, v in points)
    if len(pts) < 2:
        return []
    step = regular_step([b[0] - a[0] for a, b in pairwise(pts)])
    slack = timedelta(minutes=1)
    out: list[DayValue] = []
    d = climate_date(pts[0][0], tz, basis)  # type: ignore[arg-type]
    last = climate_date(pts[-1][0], tz, basis)  # type: ignore[arg-type]
    while d <= last:
        start, end = climate_day_bounds(d, tz, basis)  # type: ignore[arg-type]
        inside = [(t, v) for t, v in pts if start <= t < end]
        covered = (
            inside
            and pts[0][0] <= start + step
            and pts[-1][0] >= end - step
            and inside[0][0] - start <= step + slack
            and end - inside[-1][0] <= step + slack
            and all((b[0] - a[0]) <= step + slack for a, b in pairwise(inside))
        )
        if covered:
            vals = [v for _, v in inside]
            out.append(DayValue(d, "high", max(vals), len(vals)))
            out.append(DayValue(d, "low", min(vals), len(vals)))
        d += timedelta(days=1)
    return out


def nws_days(periods_json: object, tz: str) -> list[DayValue]:
    if not isinstance(periods_json, list):
        return []
    z = ZoneInfo(tz)
    out: dict[tuple[date, str], DayValue] = {}
    for p in parse_periods({"properties": {"periods": periods_json}}):
        if p.temperature_f is None:
            continue
        if p.is_daytime:
            key = (p.start.astimezone(z).date(), "high")
        else:
            key = (p.end.astimezone(z).date(), "low")
        out.setdefault(key, DayValue(key[0], key[1], float(p.temperature_f), 1))
    return list(out.values())


@dataclass
class ArchiveResult:
    runs: int = 0
    nws: int = 0
    rows: int = 0
    pruned: int = 0
    errors: list[str] = field(default_factory=list)


def _have(s: Session, source: str, issued: datetime) -> set[str]:
    return set(
        s.scalars(
            select(ForecastDaily.station_id)
            .where(ForecastDaily.source == source, ForecastDaily.issued_at == issued)
            .distinct()
        )
    )


def _write(
    s: Session, st: Station, source: str, issued: datetime, days: list[DayValue], now: datetime
) -> int:
    issue_day = climate_date(issued, st.tz, _basis(st))  # type: ignore[arg-type]
    for dv in days:
        s.add(
            ForecastDaily(
                station_id=st.id, source=source, issued_at=issued, target_date=dv.target,
                kind=dv.kind, value_f=dv.value_f, steps=dv.steps,
                lead_days=(dv.target - issue_day).days, created_at=now,
            )
        )  # fmt: skip
    return len(days)


def run_forecast_archive(factory: sessionmaker[Session], now: datetime) -> ArchiveResult:
    res = ArchiveResult()
    since = now - LOOKBACK
    try:
        with session_scope(factory) as s:
            stations = {st.id: st for st in s.scalars(select(Station).where(Station.active))}
            runs = list(
                s.scalars(
                    select(ModelRun).where(
                        ModelRun.status == "complete", ModelRun.cycle_time >= since
                    )
                )
            )
        for run in runs:
            with session_scope(factory) as s:
                issued = as_utc(run.cycle_time)
                done = _have(s, run.model, issued)
                series: dict[str, list[tuple[datetime, float]]] = defaultdict(list)
                for sid, t, v, nv, nu in s.execute(
                    select(
                        ModelValue.station_id, ModelValue.valid_time, ModelValue.value,
                        ModelValue.native_value, ModelValue.native_unit,
                    ).where(ModelValue.run_id == run.id, ModelValue.variable == "temp")
                ):  # fmt: skip
                    f = _f(v, nv, nu)
                    if f is not None and sid in stations and sid not in done:
                        series[sid].append((t, f))
                wrote = 0
                for sid, pts in series.items():
                    st = stations[sid]
                    wrote += _write(
                        s, st, run.model, issued, series_days(pts, st.tz, _basis(st)), now
                    )
                res.rows += wrote
                res.runs += 1 if wrote else 0
        with session_scope(factory) as s:
            for fc in s.scalars(select(NwsForecast).where(NwsForecast.fetched_at >= since)):
                nst = stations.get(fc.station_id)
                if nst is None:
                    continue
                issued = as_utc(fc.update_time or fc.generated_at or fc.fetched_at)
                if nst.id in _have(s, "nws", issued):
                    continue
                n = _write(s, nst, "nws", issued, nws_days(fc.periods, nst.tz), now)
                s.flush()
                res.rows += n
                res.nws += 1 if n else 0
            gone = s.execute(
                delete(ForecastDaily).where(
                    ForecastDaily.issued_at < now - timedelta(days=KEEP_DAYS)
                )
            )
            res.pruned = int(getattr(gone, "rowcount", 0) or 0)
            record_success(
                s, SOURCE, now,
                notes=f"runs {res.runs}, nws {res.nws}, rows {res.rows}, pruned {res.pruned}",
            )  # fmt: skip
    except Exception as exc:
        log.exception("forecast archive failed", extra={"source": SOURCE})
        with session_scope(factory) as s:
            record_failure(s, SOURCE, now, f"{type(exc).__name__}: {exc}")
        raise
    log.info(
        "forecast archive",
        extra={"source": SOURCE, "runs": res.runs, "nws": res.nws, "count_new": res.rows},
    )
    return res
