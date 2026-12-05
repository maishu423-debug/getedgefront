"""v3 Phase 14: internal forecast routes: NBM ranges, accuracy, rise left today, evolution."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from edgefront_api.main import create_app
from edgefront_core.db import session_scope
from edgefront_core.models import ClimateDaily, CliProduct, ForecastDaily, ModelRun, ModelValue
from edgefront_core.nbp_ingest import store
from edgefront_core.parsers.nbp import decode_bulletin
from edgefront_core.registry import load_registry
from edgefront_core.seed import seed
from edgefront_core.settings import Settings

TOKEN = "fc-test-token"  # noqa: S105 - test value
H = {"X-Internal-Token": TOKEN}
CFG = Settings(_env_file=None, app_env="test", internal_api_token=TOKEN)
NOW = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)  # noon CST, Dec 5
FIX = (
    Path(__file__).resolve().parents[3] / "packages" / "core" / "tests" / "fixtures" / "nomads_nbp"
)
BASE = "/api/v1/internal/stations/KDFW/forecast"


@pytest.fixture
def loaded(engine: Engine, session_factory: sessionmaker[Session]) -> Engine:
    with session_scope(session_factory) as s:
        seed(s, load_registry())
        nbp, _ = decode_bulletin(
            (FIX / "blend_nbptx_t12z_20261205_3stations.txt").read_text(), ["KDFW"]
        )
        store(s, nbp, NOW)
    return engine


def client(engine: Engine) -> TestClient:
    return TestClient(create_app(engine, now=lambda: NOW, settings=CFG))


def test_routes_need_the_internal_token(loaded: Engine) -> None:
    c = client(loaded)
    for part in ("ranges", "accuracy", "rise", "evolution"):
        assert c.get(f"{BASE}/{part}").status_code == 403
        assert c.get(f"{BASE}/{part}", headers=H).status_code == 200


def test_nbm_ranges_today_and_tomorrow(
    loaded: Engine, session_factory: sessionmaker[Session]
) -> None:
    # an older (00Z) run that still has today's (Dec 5) daytime max and this morning's min
    from edgefront_core.models import NbmPercentile

    with session_scope(session_factory) as s:
        c0 = datetime(2026, 12, 5, 0, tzinfo=UTC)
        for end, kind, p in [
            (datetime(2026, 12, 5, 12, tzinfo=UTC), "min", (40, 42, 44, 46, 48)),
            (datetime(2026, 12, 6, 0, tzinfo=UTC), "max", (60, 62, 64, 66, 68)),
        ]:
            s.add(
                NbmPercentile(
                    station_id="KDFW",
                    cycle_time=c0,
                    valid_end=end,
                    kind=kind,
                    fhr=12,
                    mean_f=p[2],
                    sd_f=2,
                    p10_f=p[0],
                    p25_f=p[1],
                    p50_f=p[2],
                    p75_f=p[3],
                    p90_f=p[4],
                    fetched_at=NOW,
                )
            )
        # the 00Z run also has Dec 6's max, but the 12Z run is newer for it
        s.add(
            NbmPercentile(
                station_id="KDFW",
                cycle_time=c0,
                valid_end=datetime(2026, 12, 7, 0, tzinfo=UTC),
                kind="max",
                fhr=48,
                mean_f=50,
                sd_f=2,
                p10_f=46,
                p25_f=48,
                p50_f=50,
                p75_f=52,
                p90_f=54,
                fetched_at=NOW,
            )
        )
    b = client(loaded).get(f"{BASE}/ranges", headers=H).json()
    assert b["cycle_time"].startswith("2026-12-05T12:00")
    assert b["caveat"] == "NBM daytime 12-hour max, not the midnight-to-midnight climate-day high."
    assert b["label"].startswith("NBM model probability")
    got = {(d["date"], d["kind"], d["cycle_time"][11:13]) for d in b["days"]}
    # today from the 00Z run (the 12Z one starts at +24 h); tomorrow from the newer 12Z run
    assert got == {
        ("2026-12-05", "low", "00"),
        ("2026-12-05", "high", "00"),
        ("2026-12-06", "low", "12"),
        ("2026-12-06", "high", "12"),
    }
    for d in b["days"]:
        assert sum(c["percent"] for c in d["chances"]) == 100
        assert d["chances"][0]["lo"] is None
        assert d["chances"][-1]["hi"] is None
    hi = next(d for d in b["days"] if d["kind"] == "high" and d["date"] == "2026-12-06")
    assert hi["percentiles"] == {
        "mean": 66,
        "sd": 3,
        "p10": 61,
        "p25": 64,
        "p50": 67,
        "p75": 69,
        "p90": 70,
    }


def test_accuracy_uses_cli_then_acis(
    loaded: Engine, session_factory: sessionmaker[Session]
) -> None:
    with session_scope(session_factory) as s:
        for k in range(1, 13):
            t = date(2026, 12, 5) - timedelta(days=k)
            issued = datetime.combine(
                t - timedelta(days=1), datetime.min.time(), tzinfo=UTC
            ) + timedelta(hours=12)
            s.add(
                ForecastDaily(
                    station_id="KDFW",
                    source="nbm",
                    issued_at=issued,
                    target_date=t,
                    kind="high",
                    value_f=71,
                    steps=24,
                    lead_days=1,
                    created_at=NOW,
                )
            )
            s.add(
                ClimateDaily(
                    station_id="KDFW",
                    date=t,
                    max_f=70,
                    min_f=50,
                    source_sid="DFWthr",
                    updated_at=NOW,
                )
            )
        s.add(
            CliProduct(
                product_id="c",
                station_id="KDFW",
                issued_at=NOW,
                climate_date=date(2026, 12, 4),
                report_kind="final",
                max_temp_f=67,
                raw_text="x",
                raw_hash="h",
                source="s",
                fetched_at=NOW,
            )
        )
    b = client(loaded).get(f"{BASE}/accuracy", headers=H).json()
    assert b["min_days"] == 10
    (row,) = b["rows"]
    assert (row["source"], row["label"], row["lead_days"], row["kind"]) == ("nbm", "NBM", 1, "high")
    # 11 days at +1 °F (ACIS 70), Dec 4 at +4 °F (CLI 67 wins over ACIS 70)
    assert row["last30"] == {"days": 12, "cli_days": 1, "bias": 1.2, "mae": 1.2}


def test_rise_left_today(loaded: Engine, session_factory: sessionmaker[Session]) -> None:
    with session_scope(session_factory) as s:
        run = ModelRun(
            model="hrrr",
            cycle_time=NOW - timedelta(hours=2),
            issuer="",
            available_at=NOW,
            status="complete",
            steps_fetched=1,
        )
        s.add(run)
        s.flush()
        for h, f in [(-1, 60.0), (1, 72.0), (3, 75.0), (14, 90.0)]:  # +14 h is tomorrow (CST)
            s.add(
                ModelValue(
                    run_id=run.id,
                    station_id="KDFW",
                    valid_time=NOW + timedelta(hours=h),
                    variable="temp",
                    value=(f - 32) * 5 / 9,
                    unit="degC",
                    native_value=f + 459.67,
                    native_unit="K",
                )
            )
        for i, t in enumerate(["15:40", "14:53", "16:10", "15:00", "15:20", "13:55", "15:45"]):
            s.add(
                CliProduct(
                    product_id=f"t{i}",
                    station_id="KDFW",
                    issued_at=NOW - timedelta(days=i + 1),
                    climate_date=date(2025, 12, i + 1),
                    report_kind="final",
                    max_time_local=t,
                    raw_text="x",
                    raw_hash=f"t{i}",
                    source="s",
                    fetched_at=NOW,
                )
            )
    b = client(loaded).get(f"{BASE}/rise", headers=H).json()
    hrrr = next(x for x in b["sources"] if x["source"] == "hrrr")
    assert (hrrr["label"], hrrr["max_remaining_f"]) == ("HRRR", 75.0)  # only what is left of today
    assert hrrr["rise_f"] is None  # no high so far in this fixture: no difference shown
    nbm = next(x for x in b["sources"] if x["source"] == "nbm")
    assert nbm["run_time"] is None
    assert b["typical_high_time"] == {
        "month": 12,
        "days": 7,
        "median_local": "15:20",
        "range_local": ["14:56", "15:42"],
    }
    assert "Not a forecast by EdgeFront" in b["note"]


def test_nws_evolution(loaded: Engine, session_factory: sessionmaker[Session]) -> None:
    with session_scope(session_factory) as s:
        for h, v in [(-20, 70.0), (-8, 72.0), (-2, 71.0)]:
            s.add(
                ForecastDaily(
                    station_id="KDFW",
                    source="nws",
                    issued_at=NOW + timedelta(hours=h),
                    target_date=date(2026, 12, 5),
                    kind="high",
                    value_f=v,
                    steps=1,
                    lead_days=0,
                    created_at=NOW,
                )
            )
    b = client(loaded).get(f"{BASE}/evolution", headers=H).json()
    today_high = next(d for d in b["days"] if d["date"] == "2026-12-05" and d["kind"] == "high")
    assert [p["value_f"] for p in today_high["points"]] == [70.0, 72.0, 71.0]
    assert {(d["date"], d["kind"]) for d in b["days"]} == {
        ("2026-12-05", "high"),
        ("2026-12-05", "low"),
        ("2026-12-06", "high"),
        ("2026-12-06", "low"),
    }
