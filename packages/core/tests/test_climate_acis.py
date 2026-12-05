"""v3 Phase 13: RCC-ACIS climate ingest (real responses as fixtures) and records per date."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from core_fixtures import FIXTURES
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.climate_ingest import (
    AcisError,
    parse_history,
    parse_normals,
    parse_value,
    run_climate_ingest,
)
from edgefront_core.climate_stats import day_climate
from edgefront_core.db import session_scope
from edgefront_core.models import ClimateDaily, ClimateNormal, SourceHealth, Station
from edgefront_core.registry import load_registry
from edgefront_core.seed import seed

REPO = Path(__file__).resolve().parents[3]
NOW = datetime(2026, 12, 5, 11, 0, tzinfo=UTC)


def fx(name: str) -> dict[str, Any]:
    body: dict[str, Any] = json.loads((FIXTURES / "acis" / name).read_text(encoding="utf-8"))
    return body


# ---------------------------------------------------------------- parsing


@pytest.mark.parametrize(
    ("raw", "number", "trace"),
    [
        ("52", Decimal(52), False),
        ("-3", Decimal(-3), False),
        ("0.25", Decimal("0.25"), False),
        ("T", Decimal(0), True),
        ("M", None, False),
        ("S", None, False),
        ("3.5A", None, False),
        ("", None, False),
    ],
)
def test_parse_value(raw: str, number: Decimal | None, trace: bool) -> None:
    v = parse_value(raw)
    assert (v.number, v.trace) == (number, trace)


def test_history_keeps_published_values_and_drops_empty_days() -> None:
    rows = {r.day: r for r in parse_history(fx("nycthr_1877_accumulated.json"))}
    assert rows[date(1877, 3, 16)].snow_in is None  # "S": part of the next day's total
    assert rows[date(1877, 3, 17)].snow_in is None  # "3.5A": a 2-day total, not a daily value
    assert rows[date(1877, 3, 19)].snow_in == Decimal("1.5")
    assert rows[date(1877, 3, 17)].max_f == 30
    recent = parse_history(fx("nycthr_recent.json"))
    assert recent[0].day == date(2026, 11, 1)
    assert any(r.precip_trace and r.precip_in == 0 for r in recent) or all(
        not r.precip_trace for r in recent
    )
    assert all(
        r.max_f is not None
        or r.min_f is not None
        or r.precip_in is not None
        or r.snow_in is not None
        for r in recent
    )


def test_normals_366_days_and_no_data_is_empty() -> None:
    n = parse_normals(fx("nycthr_normals.json"))
    assert len(n) == 366
    assert n[[(m, d) for m, d, *_ in n].index((12, 4))][:4] == (12, 4, 48, 37)
    assert parse_normals(fx("kbkf_normals.json")) == []  # KBKF: none published
    assert parse_history(fx("error_unknown_sid.json")) == []
    with pytest.raises(AcisError):
        parse_history({"error": "Unknown sId"})


# ---------------------------------------------------------------- ingest


class FakeAcis:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        q = json.loads(request.content)
        self.calls.append(q)
        normals = q["elems"][0].get("normal") == "1"
        if q["sid"] == "NYCthr":
            return httpx.Response(
                200, json=fx("nycthr_normals.json" if normals else "nycthr_recent.json")
            )
        if q["sid"] == "KBKF":
            return httpx.Response(
                200, json=fx("kbkf_normals.json" if normals else "kbkf_recent.json")
            )
        return httpx.Response(503)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handler))


@pytest.fixture
def two(session_factory: sessionmaker[Session]) -> sessionmaker[Session]:
    """The registry, with only KNYC (threaded) and KBKF (own record, no normals) active."""
    with session_scope(session_factory) as s:
        seed(s, load_registry(REPO / "data" / "stations.yaml"))
        s.execute(update(Station).where(Station.id.not_in(["KNYC", "KBKF"])).values(active=False))
    return session_factory


def test_registry_climate_sources() -> None:
    reg = {e.id: e.climate_source for e in load_registry(REPO / "data" / "stations.yaml")}
    assert len(reg) == 28
    assert all(reg.values())
    assert reg["KNYC"] == "NYCthr"
    assert reg["KDAL"] == "DALthr"
    assert {k for k, v in reg.items() if not (v or "").endswith("thr")} == {"KMDW", "KHOU", "KBKF"}


def test_first_run_backfills_then_recent_only(two: sessionmaker[Session]) -> None:
    fake = FakeAcis()
    with fake.client() as c:
        r1 = run_climate_ingest(two, c, NOW, sleep=lambda _s: None)
    assert sorted(r1.backfilled) == ["KBKF", "KNYC"]
    assert [q["sdate"] for q in fake.calls if "normal" not in q["elems"][0]] == ["por", "por"]
    assert r1.errors == []
    assert r1.normals == 366  # KNYC only; KBKF has none and that is not an error
    with session_scope(two) as s:
        n = s.scalar(select(func.count()).where(ClimateDaily.station_id == "KNYC"))
        assert n == len(parse_history(fx("nycthr_recent.json")))
        assert s.scalar(select(func.count()).where(ClimateNormal.station_id == "KBKF")) == 0
        row = s.get(SourceHealth, "climate")
        assert row is not None
        assert row.last_success_at is not None
    fake.calls.clear()
    with fake.client() as c:
        r2 = run_climate_ingest(two, c, NOW, sleep=lambda _s: None)
    assert (r2.new, r2.changed, r2.backfilled) == (0, 0, [])
    assert [q["sdate"] for q in fake.calls] == ["2026-10-21", "2026-10-21"]  # 45 days, no normals
    # KBKF (no normals published) is asked again on the 1st of the month only
    fake.calls.clear()
    with fake.client() as c:
        run_climate_ingest(two, c, datetime(2027, 1, 1, 11, 0, tzinfo=UTC), sleep=lambda _s: None)
    assert [(q["sid"], "normal" in q["elems"][0]) for q in fake.calls] == [
        ("KBKF", False),
        ("KBKF", True),
        ("NYCthr", False),
    ]


def test_a_revised_day_is_updated(two: sessionmaker[Session]) -> None:
    fake = FakeAcis()
    with fake.client() as c:
        run_climate_ingest(two, c, NOW, sleep=lambda _s: None)
    with session_scope(two) as s:
        s.execute(
            update(ClimateDaily)
            .where(ClimateDaily.station_id == "KNYC", ClimateDaily.date == date(2026, 12, 3))
            .values(max_f=0)
        )
    with fake.client() as c:
        r = run_climate_ingest(two, c, NOW, sleep=lambda _s: None)
    assert r.changed == 1
    with session_scope(two) as s:
        assert s.get(ClimateDaily, ("KNYC", date(2026, 12, 3))).max_f == 57  # type: ignore[union-attr]


def test_one_failing_station_does_not_stop_the_run(two: sessionmaker[Session]) -> None:
    with session_scope(two) as s:
        s.execute(update(Station).where(Station.id == "KMDW").values(active=True))
    fake = FakeAcis()  # KMDW answers 503
    with fake.client() as c:
        r = run_climate_ingest(two, c, NOW, sleep=lambda _s: None)
    assert [e.split(" ")[0] for e in r.errors] == ["KMDW"]
    assert sorted(r.backfilled) == ["KBKF", "KNYC"]


# ---------------------------------------------------------------- records


def _put(s: Session, sid: str, rows: list[tuple[date, int | None, int | None]]) -> None:
    for d, mx, mn in rows:
        s.add(
            ClimateDaily(
                station_id=sid, date=d, max_f=mx, min_f=mn, source_sid="NYCthr", updated_at=NOW
            )
        )


def test_records_ties_and_today_excluded(two: sessionmaker[Session]) -> None:
    with session_scope(two) as s:
        _put(s, "KNYC", [
            (date(1885, 12, 3), 69, 20), (date(2010, 12, 3), 69, 30), (date(1873, 12, 3), 50, -3),
            (date(2000, 12, 3), None, None), (date(2026, 12, 3), 90, -20),
            (date(1990, 12, 4), 99, -99),
        ])  # fmt: skip
        s.add(
            ClimateNormal(
                station_id="KNYC",
                month=12,
                day=3,
                max_f=46,
                min_f=20,
                source_sid="NYCthr",
                updated_at=NOW,
            )
        )
    with session_scope(two) as s:
        c = day_climate(s, s.get(Station, "KNYC"), 12, 3, before=date(2026, 12, 3))  # type: ignore[arg-type]
    assert c is not None
    assert (c.record_high.value_f, c.record_high.years) == (69, [1885, 2010])  # type: ignore[union-attr]
    assert (c.record_low.value_f, c.record_low.years) == (-3, [1873])  # type: ignore[union-attr]
    assert (c.normal_high_f, c.normal_low_f) == (46, 20)
    assert c.threaded is True
    assert c.since == date(1873, 12, 3)
    assert c.years_of_data == 4  # 1873, 1885, 2000 (all missing still counts as a year seen), 2010


def test_station_without_history_or_normals(two: sessionmaker[Session]) -> None:
    with session_scope(two) as s:
        c = day_climate(s, s.get(Station, "KBKF"), 12, 3, before=date(2026, 12, 5))  # type: ignore[arg-type]
    assert c is not None
    assert (c.record_high, c.record_low, c.normal_high_f, c.threaded) == (None, None, None, False)


def test_normal_differences_of_2f_or_more_are_listed(two: sessionmaker[Session]) -> None:
    from edgefront_core.climate_ingest import normal_differences
    from edgefront_core.models import CliProduct

    d = date(2026, 12, 4)
    with session_scope(two) as s:
        s.add(
            ClimateNormal(
                station_id="KNYC",
                month=12,
                day=4,
                max_f=48,
                min_f=37,
                source_sid="NYCthr",
                updated_at=NOW,
            )
        )
        for pid, at, hi, lo in [("old", NOW - timedelta(hours=8), 40, 37), ("new", NOW, 50, 38)]:
            s.add(
                CliProduct(
                    product_id=pid,
                    station_id="KNYC",
                    issued_at=at,
                    climate_date=d,
                    normal_high_f=hi,
                    normal_low_f=lo,
                    raw_text="x",
                    raw_hash=pid,
                    source="s",
                    fetched_at=at,
                )
            )
    with session_scope(two) as s:
        # the latest CLI only: high 50 vs 48 (2 °F, listed), low 38 vs 37 (1 °F, not listed)
        assert normal_differences(s, d) == ["KNYC 2026-12-04 high CLI 50 / RCC-ACIS 48"]
        assert normal_differences(s, date(2026, 12, 3)) == []
