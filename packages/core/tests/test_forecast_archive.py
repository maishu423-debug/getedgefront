"""v3 Phase 14: each forecast's daily high/low per station and climate day (forecast_dailies)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from core_fixtures import load_json
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.forecast_archive import nws_days, run_forecast_archive, series_days
from edgefront_core.models import ForecastDaily, ModelRun, ModelValue, NwsForecast
from edgefront_core.registry import load_registry
from edgefront_core.seed import seed

REPO = Path(__file__).resolve().parents[3]
CHI = "America/Chicago"  # KDFW, LST = UTC-6: a climate day is 06:00Z..06:00Z


def hourly(
    start: datetime, hours: int, step: int = 1, base: float = 50.0
) -> list[tuple[datetime, float]]:
    return [(start + timedelta(hours=h), base + (h % 24)) for h in range(0, hours, step)]


def test_series_days_full_coverage_only() -> None:
    # hourly from Dec 5 06:00Z (local-standard midnight) for 48 h: Dec 5 and Dec 6 complete
    pts = hourly(datetime(2026, 12, 5, 6, tzinfo=UTC), 48)
    days = {(d.target, d.kind): d for d in series_days(pts, CHI, "LST")}
    assert set(days) == {
        (date(2026, 12, 5), "high"),
        (date(2026, 12, 5), "low"),
        (date(2026, 12, 6), "high"),
        (date(2026, 12, 6), "low"),
    }
    assert (
        days[(date(2026, 12, 5), "high")].value_f,
        days[(date(2026, 12, 5), "low")].value_f,
    ) == (73.0, 50.0)
    assert days[(date(2026, 12, 5), "high")].steps == 24


def test_a_day_the_run_starts_inside_is_skipped() -> None:
    pts = hourly(datetime(2026, 12, 5, 12, tzinfo=UTC), 48)  # starts at 6 AM CST: Dec 5 partial
    assert {d.target for d in series_days(pts, CHI, "LST")} == {date(2026, 12, 6)}


def test_coarse_steps_cover_a_day_but_gaps_do_not() -> None:
    six = hourly(datetime(2026, 12, 5, 6, tzinfo=UTC), 30, step=6)  # AIFS-like: 06,12,18,00,06Z
    got = series_days(six, CHI, "LST")
    assert {d.target for d in got} == {date(2026, 12, 5)}
    assert next(d for d in got if d.kind == "high").steps == 4
    gappy = [
        p for p in hourly(datetime(2026, 12, 5, 6, tzinfo=UTC), 30) if not 10 <= p[0].hour <= 14
    ]
    assert series_days(gappy, CHI, "LST") == []


def test_a_run_that_changes_step_nbh_then_nbs() -> None:
    """NBM: hourly for 25 h, then 3-hourly. Days in the 3-hourly part count (a bug found by the
    backfill test: a single median step rejected every 3-hour gap)."""
    c = datetime(2026, 12, 5, 12, tzinfo=UTC)
    pts = [(c + timedelta(hours=h), 50.0 + h % 7) for h in range(1, 26)]
    pts += [(c + timedelta(hours=h), 60.0 + h % 5) for h in range(28, 76, 3)]
    got = {d.target for d in series_days(pts, CHI, "LST")}
    assert got == {date(2026, 12, 6), date(2026, 12, 7)}  # Dec 5 starts mid-run; Dec 8 is cut
    missing_one = [p for p in pts if p[0] != c + timedelta(hours=46)]  # one 3-hourly step lost
    assert date(2026, 12, 7) not in {d.target for d in series_days(missing_one, CHI, "LST")}


def test_nws_periods_high_by_start_date_low_by_end_date() -> None:
    periods = load_json("nws_forecast/KDFW_forecast.json")["properties"]["periods"]
    days = nws_days(periods, CHI)
    first_day = next(p for p in periods if p["isDaytime"])
    first_night = next(p for p in periods if not p["isDaytime"])
    hi = next(
        d for d in days if d.kind == "high" and d.target.isoformat() == first_day["startTime"][:10]
    )
    assert hi.value_f == first_day["temperature"]
    lo = next(
        d for d in days if d.kind == "low" and d.target.isoformat() == first_night["endTime"][:10]
    )
    assert lo.value_f == first_night["temperature"]
    assert len({(d.target, d.kind) for d in days}) == len(days)


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> sessionmaker[Session]:
    with session_scope(session_factory) as s:
        seed(s, load_registry(REPO / "data" / "stations.yaml"))
    return session_factory


NOW = datetime(2026, 12, 6, 12, tzinfo=UTC)


def test_archive_models_and_nws_once(db: sessionmaker[Session]) -> None:
    cycle = datetime(2026, 12, 5, 0, tzinfo=UTC)
    with session_scope(db) as s:
        run = ModelRun(
            model="nbm",
            cycle_time=cycle,
            issuer="",
            available_at=cycle,
            status="complete",
            steps_fetched=1,
        )
        partial = ModelRun(
            model="gfs",
            cycle_time=cycle,
            issuer="",
            available_at=cycle,
            status="partial",
            steps_fetched=1,
        )
        s.add_all([run, partial])
        s.flush()
        for t, f in hourly(datetime(2026, 12, 5, 1, tzinfo=UTC), 60):
            for r in (run, partial):
                s.add(
                    ModelValue(
                        run_id=r.id,
                        station_id="KDFW",
                        valid_time=t,
                        variable="temp",
                        value=(f - 32) * 5 / 9,
                        unit="degC",
                        native_value=f,
                        native_unit="degF",
                    )
                )
        periods = load_json("nws_forecast/KDFW_forecast.json")["properties"]["periods"]
        s.add(
            NwsForecast(
                station_id="KDFW",
                office="FWD",
                update_time=NOW - timedelta(hours=2),
                periods=periods,
                source="t",
                fetched_at=NOW - timedelta(hours=1),
            )
        )
    r1 = run_forecast_archive(db, NOW)
    assert (r1.runs, r1.nws) == (1, 1)  # the partial GFS run is not archived
    with session_scope(db) as s:
        nbm = s.scalars(select(ForecastDaily).where(ForecastDaily.source == "nbm")).all()
        assert {(x.target_date, x.kind, x.lead_days) for x in nbm} == {
            (date(2026, 12, 5), "high", 1), (date(2026, 12, 5), "low", 1),
            (date(2026, 12, 6), "high", 2), (date(2026, 12, 6), "low", 2),
        }  # fmt: skip
        # the 00Z cycle is on Dec 4 in local standard time (6 PM CST), so Dec 5 is lead 1
        assert (s.scalar(select(func.count()).where(ForecastDaily.source == "nws")) or 0) > 0
    r2 = run_forecast_archive(db, NOW)
    assert (r2.runs, r2.nws, r2.rows) == (0, 0, 0)  # idempotent


def test_old_rows_are_pruned(db: sessionmaker[Session]) -> None:
    with session_scope(db) as s:
        s.add(
            ForecastDaily(
                station_id="KDFW",
                source="nbm",
                issued_at=NOW - timedelta(days=121),
                target_date=date(2026, 8, 8),
                kind="high",
                value_f=90,
                steps=24,
                lead_days=1,
                created_at=NOW,
            )
        )
    assert run_forecast_archive(db, NOW).pruned == 1
