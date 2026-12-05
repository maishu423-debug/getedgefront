"""v3 Phase 14: model accuracy, typical time of the daily high, NBM daytime dates. Pure functions.

Accuracy (CONTEXT_v3 row 14): per station, source and lead, the bias (mean forecast - observed)
and mean absolute error of the daily high and low over the last 30 and 90 days.

- One forecast per (source, target day, lead, high/low): the latest issued by 12:00 UTC on the
  issue day (early morning in the US). Hourly models would otherwise count up to 24 times a day,
  and the 90-day NBM backfill has only the 12 UTC run, so this keeps the windows comparable.
- Observed: the NWS CLI final for that day when we have it, else the RCC-ACIS daily value (the
  same official observation; the threaded record matches the CLI). Each figure says how many days
  came from each.
- A figure needs MIN_DAYS verified days; until then only the count is given.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from statistics import mean, median

MIN_DAYS = 10
CUTOFF = time(12, 0)  # UTC


@dataclass(frozen=True)
class Fc:
    source: str
    issued_at: datetime  # UTC
    issue_day: date  # local standard date of the issue
    target: date
    kind: str  # high | low
    value_f: float
    lead_days: int


def pick_forecasts(rows: Iterable[Fc]) -> list[Fc]:
    """The latest forecast issued by 12:00 UTC of its issue day, per source/target/lead/kind."""
    best: dict[tuple[str, date, int, str], Fc] = {}
    for f in rows:
        if f.issued_at > datetime.combine(f.issue_day, CUTOFF, tzinfo=UTC):
            continue  # issued after 12:00 UTC of its issue day
        key = (f.source, f.target, f.lead_days, f.kind)
        if key not in best or f.issued_at > best[key].issued_at:
            best[key] = f
    return list(best.values())


@dataclass(frozen=True)
class Obs:
    high: int | None
    low: int | None
    source: str  # cli | acis


@dataclass(frozen=True)
class Score:
    days: int
    cli_days: int
    bias: float | None  # forecast - observed, °F
    mae: float | None


def score(pairs: Sequence[tuple[float, int, str]]) -> Score:
    """(forecast, observed, observed source) → bias/MAE, or only the count below MIN_DAYS."""
    n = len(pairs)
    cli = sum(1 for _, _, src in pairs if src == "cli")
    if n < MIN_DAYS:
        return Score(n, cli, None, None)
    err = [f - o for f, o, _ in pairs]
    return Score(n, cli, round(mean(err), 1), round(mean(abs(e) for e in err), 1))


@dataclass(frozen=True)
class AccuracyRow:
    source: str
    lead_days: int
    kind: str
    last30: Score
    last90: Score


def accuracy(
    forecasts: Iterable[Fc],
    observed: dict[date, Obs],
    today: date,
    leads: Sequence[int] = (1, 2, 3),
) -> list[AccuracyRow]:
    pairs: dict[tuple[str, int, str], list[tuple[date, float, int, str]]] = {}
    for f in pick_forecasts(forecasts):
        if f.lead_days not in leads or not (today - timedelta(days=90) <= f.target < today):
            continue
        o = observed.get(f.target)
        val = None if o is None else (o.high if f.kind == "high" else o.low)
        if o is None or val is None:
            continue
        pairs.setdefault((f.source, f.lead_days, f.kind), []).append(
            (f.target, f.value_f, val, o.source)
        )
    out = []
    for (src, lead, kind), ps in sorted(pairs.items()):
        recent = [(fv, ov, s) for d, fv, ov, s in ps if d >= today - timedelta(days=30)]
        allp = [(fv, ov, s) for _, fv, ov, s in ps]
        out.append(AccuracyRow(src, lead, kind, score(recent), score(allp)))
    return out


# ---------------------------------------------------------------- typical time of the high


@dataclass(frozen=True)
class TypicalTime:
    month: int
    days: int
    median_local: str | None  # "HH:MM" local standard time
    range_local: tuple[str, str] | None  # 25th-75th percentile


def _hhmm(m: float) -> str:
    m = round(m) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def typical_high_time(times: Iterable[str], month: int, min_days: int = 7) -> TypicalTime:
    """From the CLI 'time of the max' ("HH:MM" LST) of this month's days."""
    mins = sorted(int(t[:2]) * 60 + int(t[3:5]) for t in times if t and len(t) >= 5)
    if len(mins) < min_days:
        return TypicalTime(month, len(mins), None, None)

    def pct(q: float) -> float:
        i = (len(mins) - 1) * q
        lo, hi = int(i), min(int(i) + 1, len(mins) - 1)
        return mins[lo] + (mins[hi] - mins[lo]) * (i - lo)

    return TypicalTime(month, len(mins), _hhmm(median(mins)), (_hhmm(pct(0.25)), _hhmm(pct(0.75))))


# ---------------------------------------------------------------- NBM daytime periods


def nbm_period_date(valid_end: datetime, kind: str, std_offset: timedelta) -> date:
    """The local (standard-time) date an NBP period belongs to: a max period (ends 00 UTC) is
    the daytime of the evening it ends in; a min period (ends 12 UTC) is the morning it ends."""
    local_end = valid_end + std_offset
    return (local_end - timedelta(hours=6)).date() if kind == "max" else local_end.date()
