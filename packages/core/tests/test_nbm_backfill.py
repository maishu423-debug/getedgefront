"""v3 Phase 14: one-time NBM backfill of forecast_dailies from the AWS archive (owner Q3)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from core_fixtures import FIXTURES
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.models import ForecastDaily
from edgefront_core.nbm_backfill import already_done, archive_url, run_nbm_backfill
from edgefront_core.registry import load_registry
from edgefront_core.seed import seed

REPO = Path(__file__).resolve().parents[3]
NBH = (FIXTURES / "nomads_text" / "nbh_2026112512.txt").read_bytes()
NBS = (FIXTURES / "nomads_text" / "nbs_2026112512.txt").read_bytes()
NOW = datetime(2026, 11, 27, 15, tzinfo=UTC)  # 2 days back: Nov 25 12Z (fixtures) and Nov 26 12Z


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> sessionmaker[Session]:
    with session_scope(session_factory) as s:
        seed(s, load_registry(REPO / "data" / "stations.yaml"))
    return session_factory


def handler(req: httpx.Request) -> httpx.Response:
    c = datetime(2026, 11, 25, 12, tzinfo=UTC)
    if str(req.url) == archive_url("nbh", c):
        return httpx.Response(200, content=NBH)
    if str(req.url) == archive_url("nbs", c):
        return httpx.Response(200, content=NBS)
    return httpx.Response(404)  # Nov 26: not in the archive


def test_backfill_writes_dailies_once_and_records_the_totals(db: sessionmaker[Session]) -> None:
    assert (
        archive_url("nbs", datetime(2026, 9, 6, 12, tzinfo=UTC))
        == "https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.20260906/12/text/blend_nbstx.t12z"
    )
    ticks = iter([0.0, 42.0])
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        r = run_nbm_backfill(db, c, NOW, days=2, sleep=lambda _s: None, clock=lambda: next(ticks))
    assert (r.days_done, r.days_missing, r.seconds) == (1, ["2026-11-26"], 42.0)
    assert r.bytes == len(NBH) + len(NBS)
    assert r.rows > 0
    with session_scope(db) as s:
        rows = s.scalars(select(ForecastDaily).where(ForecastDaily.source == "nbm")).all()
        assert {x.issued_at.replace(tzinfo=UTC) for x in rows} == {
            datetime(2026, 11, 25, 12, tzinfo=UTC)
        }
        assert {x.lead_days for x in rows} >= {1, 2}  # the 3-hourly NBS days are kept too
        n = s.scalar(select(func.count()).select_from(ForecastDaily))
    assert already_done(db)
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        r2 = run_nbm_backfill(db, c, NOW, days=2, sleep=lambda _s: None)
    assert (r2.days_done, r2.days_skipped, r2.bytes) == (0, 1, 0)
    with session_scope(db) as s:
        assert s.scalar(select(func.count()).select_from(ForecastDaily)) == n
