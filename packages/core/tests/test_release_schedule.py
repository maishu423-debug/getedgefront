"""v3 Phase 13: release schedule learned from our own DSM/CLI issue times (local standard time)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.models import CliProduct, DsmProduct, Station
from edgefront_core.registry import load_registry
from edgefront_core.release_schedule import MIN_SAMPLES, release_schedule
from edgefront_core.seed import seed

REPO = Path(__file__).resolve().parents[3]
CST = timedelta(hours=-6)  # KDFW local standard time


def lst(d: date, hh: int, mm: int) -> datetime:
    """A local-standard clock time at KDFW, as UTC."""
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=UTC) - CST


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> sessionmaker[Session]:
    with session_scope(session_factory) as s:
        seed(s, load_registry(REPO / "data" / "stations.yaml"))
    return session_factory


def add_dsm(s: Session, at: datetime, cdate: date, kind: str = "so_far", n: int = 0) -> None:
    s.add(DsmProduct(
        product_id=f"d{at.isoformat()}{n}", station_id="KDFW", source="nws_api", issued_at=at,
        climate_date=cdate, report_kind=kind, issue_key="FINAL" if kind == "final" else f"{n:04d}",
        raw_text="x", raw_hash=f"h{at.isoformat()}{n}", fetched_at=at,
    ))  # fmt: skip


def add_cli(s: Session, at: datetime, kind: str) -> None:
    s.add(CliProduct(
        product_id=f"c{at.isoformat()}", station_id="KDFW", issued_at=at, report_kind=kind,
        raw_text="x", raw_hash=f"h{at.isoformat()}", source="s", fetched_at=at,
    ))  # fmt: skip


def rows(db: sessionmaker[Session], now: datetime):  # type: ignore[no-untyped-def]
    with session_scope(db) as s:
        return {r.series: r for r in release_schedule(s, s.get(Station, "KDFW"), now)}  # type: ignore[arg-type]


def test_median_range_and_next_expected(db: sessionmaker[Session]) -> None:
    today = date(2026, 12, 5)
    with session_scope(db) as s:
        for i, (m_dsm, m_cli) in enumerate(
            [(14, 28), (15, 30), (16, 31), (16, 33), (17, 30), (18, 29), (19, 35), (16, 30)]
        ):
            d = today - timedelta(days=i + 1)
            add_dsm(s, lst(d, 17, m_dsm), d)
            add_dsm(s, lst(d, 9, 0), d, n=900)  # an earlier "so far" DSM the same day: not counted
            add_dsm(s, lst(d + timedelta(days=1), 1, 5), d, kind="final")  # next-morning final
            add_cli(s, lst(d, 16, m_cli), "preliminary")
            add_cli(s, lst(d + timedelta(days=1), 0, 20 + i), "final")
    r = rows(db, lst(today, 12, 0))  # noon CST: nothing issued yet today
    dsm, intra, final = r["dsm"], r["cli_intraday"], r["cli_final"]
    assert (dsm.label, dsm.samples, dsm.median_min) == ("DSM", 8, 17 * 60 + 16)
    assert (dsm.p25_min, dsm.p75_min) == (17 * 60 + 16, 17 * 60 + 17)  # interpolated quartiles
    assert dsm.next_expected_at == lst(today, 17, 16)
    assert dsm.issued_today_at is None
    assert intra.median_min == 16 * 60 + 30
    assert final.median_min == 24  # 00:20..00:27: median 00:23.5, rounded half to even


def test_issued_today_moves_next_to_tomorrow(db: sessionmaker[Session]) -> None:
    today = date(2026, 12, 5)
    with session_scope(db) as s:
        for i in range(MIN_SAMPLES):
            d = today - timedelta(days=i + 1)
            add_cli(s, lst(d, 16, 30), "preliminary")
        add_cli(s, lst(today, 16, 31), "preliminary")
    r = rows(db, lst(today, 17, 0))["cli_intraday"]
    assert r.issued_today_at == lst(today, 16, 31)
    assert r.next_expected_at == lst(today + timedelta(days=1), 16, 30)


def test_late_report_is_still_expected_today(db: sessionmaker[Session]) -> None:
    today = date(2026, 12, 5)
    with session_scope(db) as s:
        for i in range(MIN_SAMPLES):
            add_cli(s, lst(today - timedelta(days=i + 1), 16, 30), "preliminary")
    r = rows(db, lst(today, 17, 30))["cli_intraday"]  # an hour late
    assert r.issued_today_at is None
    assert r.next_expected_at == lst(today, 16, 30)


def test_times_around_midnight_wrap(db: sessionmaker[Session]) -> None:
    today = date(2026, 12, 5)
    with session_scope(db) as s:
        for i, (hh, mm) in enumerate(
            [(23, 55), (0, 5), (0, 10), (23, 58), (0, 2), (0, 15), (0, 1)]
        ):
            d = today - timedelta(days=i + 1)
            add_cli(s, lst(d if hh == 23 else d + timedelta(days=1), hh, mm), "final")
    r = rows(db, lst(today, 12, 0))["cli_final"]
    assert r.median_min == 2  # 00:02, not noon (the linear mean of 23:55 and 00:05)
    assert (r.p25_min, r.p75_min) == (0, 8)  # -0.5..7.5 min around midnight, not 09:00..17:00


def test_too_few_samples_no_estimate(db: sessionmaker[Session]) -> None:
    today = date(2026, 12, 5)
    with session_scope(db) as s:
        for i in range(MIN_SAMPLES - 1):
            add_cli(s, lst(today - timedelta(days=i + 1), 16, 30), "preliminary")
    r = rows(db, lst(today, 12, 0))["cli_intraday"]
    assert (r.samples, r.median_min, r.next_expected_at) == (MIN_SAMPLES - 1, None, None)
    assert "dsm" not in rows(db, lst(today, 12, 0))  # never received: no row at all
