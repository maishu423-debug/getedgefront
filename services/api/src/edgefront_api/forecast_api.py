"""v3 Phase 14 (Premium, internal routes): NBM range chances, model accuracy, rise left today and
the NWS forecast evolution. Data and wording only: model guidance and history, never a forecast of
ours or a recommendation."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from itertools import pairwise
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import extract, select
from sqlalchemy.orm import Session

from edgefront_api import schemas as s
from edgefront_api import services
from edgefront_core.climate import climate_date, climate_day_bounds, standard_offset
from edgefront_core.forecast_stats import (
    MIN_DAYS,
    Fc,
    Obs,
    accuracy,
    nbm_period_date,
    typical_high_time,
)
from edgefront_core.hf_store import hf_day_summary
from edgefront_core.model_catalog import BY_ID
from edgefront_core.models import (
    ClimateDaily,
    CliProduct,
    ForecastDaily,
    HfObservation,
    ModelRun,
    ModelValue,
    NbmPercentile,
    Station,
)
from edgefront_core.nbm_ranges import Percentiles, range_chances
from edgefront_core.timeutil import as_utc

LABELS = {"hrrr": "HRRR", "nws": "NWS forecast"}
NBM_LABEL = "NBM model probability, computed by EdgeFront from NBM percentiles"
NBM_CAVEAT = "NBM daytime 12-hour max, not the midnight-to-midnight climate-day high."
NBM_METHOD = (
    "A distribution through NBM's 10th/25th/50th/75th/90th percentiles (straight lines between "
    "them, normal tails with NBM's standard deviation), integrated over each whole-°F range; the "
    "open ranges at each end make the total 100 %."
)


def _label(source: str) -> str:
    return LABELS.get(source) or (BY_ID[source].label if source in BY_ID else source)


def _basis(st: Station) -> Literal["LST", "LOCAL"]:
    return "LOCAL" if st.day_basis == "LOCAL" else "LST"


# ---------------------------------------------------------------- NBM range chances


def nbm_ranges(session: Session, st: Station, now: datetime) -> s.NbmRangesResponse:
    """Today and tomorrow, each period from the newest NBM run that has it: NBP starts 24 h
    after its cycle, so today's daytime max is in the 00Z run but not in the 12Z one."""
    today = climate_date(now, st.tz, _basis(st))
    off = standard_offset(ZoneInfo(st.tz), now)
    want = (today, today + timedelta(days=1))
    rows = session.scalars(
        select(NbmPercentile)
        .where(
            NbmPercentile.station_id == st.id,
            NbmPercentile.cycle_time <= now,
            NbmPercentile.cycle_time >= now - timedelta(days=2),
        )
        .order_by(NbmPercentile.cycle_time.desc(), NbmPercentile.valid_end)
    ).all()
    newest = as_utc(rows[0].cycle_time) if rows else None
    picked: dict[tuple[date, str], NbmPercentile] = {}
    for r in rows:  # newest cycle first: the first row for a (day, kind) wins
        d = nbm_period_date(as_utc(r.valid_end), r.kind, off)
        if d in want:
            picked.setdefault((d, r.kind), r)
    days: list[s.NbmRangesDayOut] = []
    for (d, kind), r in sorted(picked.items(), key=lambda kv: (kv[0][0], kv[0][1] != "min")):
        q = (r.p10_f, r.p25_f, r.p50_f, r.p75_f, r.p90_f)
        if any(v is None for v in q) or not all(a <= b for a, b in pairwise(q)):  # type: ignore[operator]
            continue  # incomplete or out of order: no chances rather than made-up ones
        p10, p25, p50, p75, p90 = (int(v) for v in q)  # type: ignore[arg-type]
        chances = range_chances(Percentiles(p10, p25, p50, p75, p90, r.sd_f))
        days.append(
            s.NbmRangesDayOut(
                date=d,
                kind="high" if kind == "max" else "low",
                cycle_time=as_utc(r.cycle_time),
                period_end=as_utc(r.valid_end),
                percentiles=s.NbmPercentilesOut(
                    mean=r.mean_f, sd=r.sd_f, p10=p10, p25=p25, p50=p50, p75=p75, p90=p90
                ),
                chances=[s.RangeChanceOut(lo=c.lo, hi=c.hi, percent=c.percent) for c in chances],
            )
        )
    return s.NbmRangesResponse(
        generated_at=now,
        station_id=st.id,
        cycle_time=newest,
        days=days,
        label=NBM_LABEL,
        caveat=NBM_CAVEAT,
        method=NBM_METHOD,
    )


# ---------------------------------------------------------------- accuracy


def observed(session: Session, st: Station, since: date, until: date) -> dict[date, Obs]:
    out: dict[date, Obs] = {}
    for d, hi, lo in session.execute(
        select(ClimateDaily.date, ClimateDaily.max_f, ClimateDaily.min_f).where(
            ClimateDaily.station_id == st.id, ClimateDaily.date >= since, ClimateDaily.date < until
        )
    ):
        out[d] = Obs(hi, lo, "acis")
    for cd, hi, lo in session.execute(  # the CLI final wins where we have one (latest issue)
        select(CliProduct.climate_date, CliProduct.max_temp_f, CliProduct.min_temp_f)
        .where(
            CliProduct.station_id == st.id,
            CliProduct.report_kind == "final",
            CliProduct.climate_date >= since,
            CliProduct.climate_date < until,
        )
        .order_by(CliProduct.issued_at)
    ):
        if cd is not None and (hi is not None or lo is not None):
            out[cd] = Obs(hi, lo, "cli")
    return out


def model_accuracy(session: Session, st: Station, now: datetime) -> s.AccuracyResponse:
    today = climate_date(now, st.tz, _basis(st))
    since = today - timedelta(days=90)
    fcs = [
        Fc(src, as_utc(iss), climate_date(as_utc(iss), st.tz, _basis(st)), tgt, kind, v, lead)
        for src, iss, tgt, kind, v, lead in session.execute(
            select(
                ForecastDaily.source, ForecastDaily.issued_at, ForecastDaily.target_date,
                ForecastDaily.kind, ForecastDaily.value_f, ForecastDaily.lead_days,
            ).where(ForecastDaily.station_id == st.id, ForecastDaily.target_date >= since)
        )
    ]  # fmt: skip
    rows = accuracy(fcs, observed(session, st, since, today), today)

    def sc(x: object) -> s.ScoreOut:
        return s.ScoreOut(days=x.days, cli_days=x.cli_days, bias=x.bias, mae=x.mae)  # type: ignore[attr-defined]

    return s.AccuracyResponse(
        generated_at=now,
        station_id=st.id,
        min_days=MIN_DAYS,
        rows=[
            s.AccuracyRowOut(
                source=r.source, label=_label(r.source), lead_days=r.lead_days, kind=r.kind,
                last30=sc(r.last30), last90=sc(r.last90),
            )
            for r in rows
        ],
        method=(
            "Bias = average of forecast minus observed; MAE = average size of the miss, °F. One "
            "forecast per model and day: the latest issued by 12:00 UTC on the issue day. Model "
            "daily highs/lows are the highest/lowest value of each run's series within the "
            "climate day (coarse steps under-read the peak). Observed: the NWS climate report "
            "(CLI) final, or the RCC-ACIS daily value where we have no CLI."
        ),
    )  # fmt: skip


# ---------------------------------------------------------------- rise left today


def _latest_run(session: Session, model: str, now: datetime) -> ModelRun | None:
    return session.scalars(
        select(ModelRun)
        .where(ModelRun.model == model, ModelRun.status == "complete", ModelRun.cycle_time <= now)
        .order_by(ModelRun.cycle_time.desc())
        .limit(1)
    ).first()


def rise_left(session: Session, st: Station, now: datetime) -> s.RiseResponse:
    today = climate_date(now, st.tz, _basis(st))
    start, end = climate_day_bounds(today, st.tz, _basis(st))
    metar = services.high_so_far_f(session, st, now)
    hf_rows = session.scalars(
        select(HfObservation).where(
            HfObservation.station_id == st.id,
            HfObservation.observed_at >= start,
            HfObservation.observed_at <= now,
        )
    ).all()
    hf = hf_day_summary(hf_rows, start, end).high
    five = None if hf is None else round(float(hf.value_c) * 9 / 5 + 32, 1)
    highs = [v for v in (metar, five) if v is not None]
    so_far = max(highs) if highs else None
    sources = []
    for model in ("nbm", "hrrr"):
        run = _latest_run(session, model, now)
        best: tuple[float, datetime] | None = None
        if run is not None:
            for t, v, nv, nu in session.execute(
                select(ModelValue.valid_time, ModelValue.value, ModelValue.native_value, ModelValue.native_unit).where(  # noqa: E501
                    ModelValue.run_id == run.id, ModelValue.station_id == st.id,
                    ModelValue.variable == "temp", ModelValue.valid_time > now, ModelValue.valid_time < end,  # noqa: E501
                )
            ):  # fmt: skip
                f = (
                    float(nv)
                    if nv is not None and nu == "degF"
                    else (None if v is None else round(v * 9 / 5 + 32, 1))
                )
                if f is not None and (best is None or f > best[0]):
                    best = (f, as_utc(t))
        sources.append(
            s.RiseSourceOut(
                source=model,
                label=_label(model),
                run_time=as_utc(run.cycle_time) if run else None,
                max_remaining_f=best[0] if best else None,
                at=best[1] if best else None,
                rise_f=round(best[0] - so_far, 1) if best and so_far is not None else None,
            )
        )
    times = session.scalars(
        select(CliProduct.max_time_local).where(
            CliProduct.station_id == st.id,
            CliProduct.report_kind == "final",
            extract("month", CliProduct.climate_date) == today.month,
            CliProduct.max_time_local.is_not(None),
        )
    ).all()
    tt = typical_high_time([t for t in times if t], today.month)
    return s.RiseResponse(
        generated_at=now,
        station_id=st.id,
        climate_date=today,
        high_so_far_f=so_far,
        metar_high_f=metar,
        five_minute_high_f=five,
        sources=sources,
        typical_high_time=s.TypicalTimeOut(
            month=tt.month, days=tt.days, median_local=tt.median_local, range_local=tt.range_local
        ),
        note=(
            "Model guidance: the highest value each model still has for today, minus the high so "
            "far. Not a forecast by EdgeFront. Typical time from the NWS climate reports of this "
            "month (local standard time)."
        ),
    )


# ---------------------------------------------------------------- NWS forecast evolution


def evolution(
    session: Session, st: Station, now: datetime, source: str = "nws"
) -> s.EvolutionResponse:
    today = climate_date(now, st.tz, _basis(st))
    days = [today, today + timedelta(days=1)]
    rows = session.execute(
        select(
            ForecastDaily.target_date,
            ForecastDaily.kind,
            ForecastDaily.issued_at,
            ForecastDaily.value_f,
        )
        .where(
            ForecastDaily.station_id == st.id,
            ForecastDaily.source == source,
            ForecastDaily.target_date.in_(days),
        )
        .order_by(ForecastDaily.issued_at)
    ).all()
    out = []
    for d in days:
        for kind in ("high", "low"):
            pts = [
                s.EvolutionPointOut(issued_at=as_utc(i), value_f=v)
                for t, k, i, v in rows
                if t == d and k == kind
            ]
            out.append(s.EvolutionDayOut(date=d, kind=kind, points=pts))
    return s.EvolutionResponse(generated_at=now, station_id=st.id, source=source, days=out)
