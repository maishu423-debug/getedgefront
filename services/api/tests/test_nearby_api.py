"""v3 Phase 12 C: nearby-station endpoints (internal, X-Internal-Token)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from edgefront_api.main import create_app
from edgefront_core.db import session_scope
from edgefront_core.hf_store import HfReading, upsert_readings
from edgefront_core.models import MetarReport, NearbyLink
from edgefront_core.registry import load_nearby, load_registry
from edgefront_core.seed import seed, seed_nearby
from edgefront_core.settings import Settings

TOKEN = "s3cret-token"  # noqa: S105 - test value
H = {"X-Internal-Token": TOKEN}
NOW = datetime(2026, 12, 4, 20, 2, tzinfo=UTC)


def _hf(sid: str, at: datetime, c: int, wind: int, kt: int, gust: int | None = None) -> HfReading:
    return HfReading(
        sid, at, received_at=at + timedelta(minutes=2),
        temp_c=Decimal(c), temp_precision="whole_c", dewpt_c=Decimal(2),
        wind_dir_deg=wind, wind_kt=kt, gust_kt=gust, altim_inhg=Decimal("30.01"),
        vis_mi=Decimal(10), precip_in=Decimal(0), qc={"temperature": {"dd": "V"}},
    )  # fmt: skip


@pytest.fixture
def loaded(engine: Engine, session_factory: sessionmaker[Session]) -> Engine:
    with session_scope(session_factory) as s:
        seed(s, load_registry())
        seed_nearby(s, load_nearby())
        dto = s.get(NearbyLink, ("KDFW", "KDTO"))
        assert dto is not None
        brg = round(dto.bearing_deg)
    rows = []
    for k in range(0, 13):  # KDFW: every 5 min for an hour, wind straight from KDTO's direction
        rows.append(_hf("KDFW", NOW - timedelta(minutes=2 + 5 * k), 15, brg, 14))
    rows += [
        _hf("KDTO", NOW - timedelta(minutes=37), 21, 180, 8),  # 69.8 °F, wind from the south
        _hf("KDTO", NOW - timedelta(minutes=7), 16, 10, 22, 31),  # 60.8 °F: 9 °F lower, turned N
    ]
    with session_scope(session_factory) as s:
        upsert_readings(s, rows, source_file="f.gz", file_modified_at=NOW, fetched_at=NOW, now=NOW)
        s.add(MetarReport(
            station_id="KDAL", report_type="METAR", observed_at=NOW - timedelta(minutes=9),
            raw_text="METAR KDAL 041953Z 33010KT 10SM CLR 16/01 A3001 RMK AO2 T01610011",
            raw_hash="h1", temp_c=Decimal("16.1"), temp_precision="tenths", wind_dir_deg=330,
            wind_kt=10, source="t", fetched_at=NOW,
        ))  # fmt: skip
    return engine


def client(engine: Engine) -> TestClient:
    cfg = Settings(_env_file=None, app_env="test", internal_api_token=TOKEN)
    return TestClient(create_app(engine, now=lambda: NOW, settings=cfg))


def test_nearby_routes_need_the_internal_token(loaded: Engine) -> None:
    c = client(loaded)
    for p in (
        "/api/v1/internal/stations/KDFW/nearby",
        "/api/v1/internal/map/nearby?bbox=-98,32,-96,34",
    ):
        assert c.get(p).status_code == 403
        ok = c.get(p, headers=H)
        assert ok.status_code == 200, p
        assert ok.headers["Cache-Control"] == "private, no-store"


def test_station_nearby_upwind_first_with_notice(loaded: Engine) -> None:
    body = client(loaded).get("/api/v1/internal/stations/KDFW/nearby", headers=H).json()
    rows = body["stations"]
    assert rows[0]["station_id"] == "KDFW" and rows[0]["is_settlement"]  # noqa: PT018 - pinned
    assert body["order"]["basis"] == "wind"
    dto = next(r for r in rows if r["station_id"] == "KDTO")
    assert dto["upwind"] is True
    assert rows[1]["upwind"] is True  # upwind neighbours come right after the pinned row
    assert dto["latest"]["source"] == "hfmetar"
    assert dto["latest"]["temp"]["f_rounded"] == 61
    assert dto["change_30"]["f"] == pytest.approx(-9.0)
    assert dto["change_30"]["minutes"] == 30
    assert body["notice"]["station_id"] == "KDTO"
    assert body["notice"]["text"].startswith(
        "KDTO dropped 9° in 30 min with the wind turning north"
    )
    assert "upwind of KDFW" in body["notice"]["text"]
    dal = next(r for r in rows if r["station_id"] == "KDAL")
    assert dal["also_settlement"] is True
    assert dal["latest"]["source"] == "metar"
    assert dal["change_30"] is None  # one reading: nothing 20-40 min earlier
    silent = [r for r in rows if not r["is_settlement"] and r["latest"] is None]
    assert silent, "neighbours without data are listed, never filled"
    assert all(r["no_recent_reading"] and r["change_30"] is None for r in silent)
    assert all(r["high_so_far"] is None for r in silent)


def test_map_nearby_by_bbox_only(loaded: Engine) -> None:
    c = client(loaded)
    body = c.get("/api/v1/internal/map/nearby?bbox=-97.6,32.6,-96.6,33.4", headers=H).json()
    ids = {x["station_id"] for x in body["stations"]}
    assert "KDTO" in ids
    assert "KDAL" not in ids  # a settlement station: it has its own marker already
    assert all(-97.6 <= x["lon"] <= -96.6 and 32.6 <= x["lat"] <= 33.4 for x in body["stations"])
    assert c.get("/api/v1/internal/map/nearby?bbox=-130,20,-60,50", headers=H).status_code == 422
    assert c.get("/api/v1/internal/map/nearby?bbox=nonsense", headers=H).status_code == 422


def test_map_payload_carries_the_30_minute_change(loaded: Engine) -> None:
    body = client(loaded).get("/api/v1/internal/map", headers=H).json()
    dfw = next(x for x in body["stations"] if x["station_id"] == "KDFW")
    assert dfw["change_30"]["f"] == 0.0  # steady 15 °C
    assert len(body["stations"]) == 28  # neighbours never join the settlement map list


def test_status_counts_neighbours_reporting(
    loaded: Engine, session_factory: sessionmaker[Session]
) -> None:
    body = client(loaded).get("/api/v1/status").json()
    assert body["nearby"] == {"reporting_75m": 1, "total": 158}  # KDTO; KDAL is a settlement stn
