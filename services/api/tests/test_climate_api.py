"""v3 Phase 13: /stations/{id}/climate-today (free): normals, records, release schedule."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from edgefront_api.main import create_app
from edgefront_core.db import session_scope
from edgefront_core.models import ClimateDaily, ClimateNormal, CliProduct
from edgefront_core.registry import load_registry
from edgefront_core.seed import seed
from edgefront_core.settings import Settings

NOW = datetime(2026, 12, 4, 22, 0, tzinfo=UTC)  # 4 PM CST, Dec 4
CFG = Settings(_env_file=None, app_env="test")


@pytest.fixture
def loaded(engine: Engine, session_factory: sessionmaker[Session]) -> Engine:
    with session_scope(session_factory) as s:
        seed(s, load_registry())
        for y, hi, lo in [(1998, 74, 40), (1882, 50, 10), (2017, 74, 30), (2025, 52, 33)]:
            s.add(
                ClimateDaily(
                    station_id="KDFW",
                    date=date(y, 12, 4),
                    max_f=hi,
                    min_f=lo,
                    source_sid="DFWthr",
                    updated_at=NOW,
                )
            )
        s.add(
            ClimateDaily(
                station_id="KDFW",
                date=date(2026, 12, 4),
                max_f=99,
                min_f=-9,
                source_sid="DFWthr",
                updated_at=NOW,
            )
        )
        s.add(
            ClimateNormal(
                station_id="KDFW",
                month=12,
                day=4,
                max_f=60,
                min_f=41,
                source_sid="DFWthr",
                updated_at=NOW,
            )
        )
        for i in range(8):  # CLI intraday at ~4:30 PM CST (22:30Z) for 8 days
            at = (
                datetime(2026, 12, 3 - i, 22, 28 + i % 4, tzinfo=UTC)
                if i < 3
                else datetime(2026, 11, 30 - (i - 3), 22, 30, tzinfo=UTC)
            )
            s.add(
                CliProduct(
                    product_id=f"c{i}",
                    station_id="KDFW",
                    issued_at=at,
                    report_kind="preliminary",
                    raw_text="x",
                    raw_hash=f"h{i}",
                    source="s",
                    fetched_at=at,
                )
            )
    return engine


def test_climate_today(loaded: Engine) -> None:
    c = TestClient(create_app(loaded, now=lambda: NOW, settings=CFG))
    r = c.get("/api/v1/stations/KDFW/climate-today")
    assert r.status_code == 200
    b = r.json()
    assert b["climate_date"] == "2026-12-04"
    assert (b["source_sid"], b["threaded"], b["since"]) == ("DFWthr", True, "1882-12-04")
    assert (b["normal_high_f"], b["normal_low_f"]) == (60, 41)
    assert b["record_high"] == {"value_f": 74, "years": [1998, 2017]}  # tie: both years
    assert b["record_low"] == {"value_f": 10, "years": [1882]}  # today's -9 does not count
    (cli,) = b["releases"]
    assert (cli["series"], cli["label"], cli["samples"]) == ("cli_intraday", "CLI · intraday", 8)
    assert cli["usual_local"] == "16:30"
    assert cli["next_expected_at"].startswith("2026-12-04T22:30")


def test_station_without_climate_data(loaded: Engine) -> None:
    c = TestClient(create_app(loaded, now=lambda: NOW + timedelta(days=1), settings=CFG))
    b = c.get("/api/v1/stations/KBKF/climate-today").json()
    assert (b["source_sid"], b["threaded"]) == ("KBKF", False)
    assert (b["record_high"], b["normal_high_f"], b["since"], b["releases"]) == (
        None,
        None,
        None,
        [],
    )
    assert c.get("/api/v1/stations/KZZZ/climate-today").status_code == 404


def test_cli_normal_preferred_when_the_cli_has_one(
    loaded: Engine, session_factory: sessionmaker[Session]
) -> None:
    """Owner 2026-12-05 (Q2): today's CLI normal wins, each value with its source."""
    c = TestClient(create_app(loaded, now=lambda: NOW, settings=CFG))
    b = c.get("/api/v1/stations/KDFW/climate-today").json()
    assert (b["normal_high_f"], b["normal_high_source"]) == (60, "acis")  # no CLI for today yet
    with session_scope(session_factory) as s:
        s.add(
            CliProduct(
                product_id="today",
                station_id="KDFW",
                issued_at=NOW,
                climate_date=date(2026, 12, 4),
                report_kind="preliminary",
                normal_high_f=61,
                normal_low_f=None,
                raw_text="x",
                raw_hash="t",
                source="s",
                fetched_at=NOW,
            )
        )
    b = c.get("/api/v1/stations/KDFW/climate-today").json()
    assert (b["normal_high_f"], b["normal_high_source"]) == (61, "cli")
    assert (b["normal_low_f"], b["normal_low_source"]) == (41, "acis")  # the CLI printed none


TOKEN = "climate-test-token"  # noqa: S105 - test value
PCFG = Settings(_env_file=None, app_env="test", internal_api_token=TOKEN)


def test_climate_charts_are_internal_only(loaded: Engine) -> None:
    c = TestClient(create_app(loaded, now=lambda: NOW, settings=PCFG))
    url = "/api/v1/internal/stations/KDFW/climate"
    assert c.get(url).status_code == 403
    r = c.get(url, headers={"X-Internal-Token": TOKEN})
    assert r.status_code == 200
    b = r.json()
    assert (b["range"], b["start"], b["end"]) == ("year", "2026-01-01", "2026-12-04")
    assert len(b["glance"]["days"]) == 338  # Jan 1 .. Dec 4
    dec4 = b["glance"]["days"][-1]
    assert (dec4["normal_hi"], dec4["record_hi"], dec4["record_lo"]) == (60, 74, 10)
    assert dec4["hi"] is None  # today's stored row is not final: never shown, never a record
    assert b["glance"]["records_hi"] == []
    assert b["how_often"]["days"] == 3  # 1998, 2017, 2025 are in 1991..2025; 1882 is not
    assert (b["how_often"]["bins"][0], b["how_often"]["bins"][-1]) == ([52, 1], [74, 2])
    ho = b["how_often"]
    # no METAR today in this fixture: the default threshold is the normal high (60), its range start
    assert (ho["threshold_f"], ho["threshold_basis"], ho["high_so_far_f"], ho["normal_high_f"]) == (
        60,
        "normal_high",
        None,
        60,
    )
    assert b["warmest"]["month"] == 12
    assert len(b["calendar"]) == 30  # November
    r12 = c.get(url + "?range=12m", headers={"X-Internal-Token": TOKEN}).json()
    assert (r12["start"], len(r12["glance"]["days"])) == ("2025-12-05", 365)
    assert c.get(url + "?range=all", headers={"X-Internal-Token": TOKEN}).status_code == 422


def test_ytd_departure_in_the_free_response(
    loaded: Engine, session_factory: sessionmaker[Session]
) -> None:
    with session_scope(session_factory) as s:
        s.add(
            ClimateNormal(
                station_id="KDFW",
                month=12,
                day=3,
                max_f=60,
                min_f=40,
                source_sid="DFWthr",
                updated_at=NOW,
            )
        )
        s.add(
            ClimateDaily(
                station_id="KDFW",
                date=date(2026, 12, 3),
                max_f=63,
                min_f=45,
                source_sid="DFWthr",
                updated_at=NOW,
            )
        )
    b = (
        TestClient(create_app(loaded, now=lambda: NOW, settings=CFG))
        .get("/api/v1/stations/KDFW/climate-today")
        .json()
    )
    assert (b["ytd_departure_hi"], b["ytd_days"]) == (3.0, 1)  # Dec 3 only; today (Dec 4) excluded
