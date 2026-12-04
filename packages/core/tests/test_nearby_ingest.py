"""v3 Phase 12 B: neighbour ingest is off until approved; no METAR response is ever cut off."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.metar_ingest import RESPONSE_CAP, fetch_metars, plan_batches
from edgefront_core.nearby import ingest_station_ids
from edgefront_core.registry import load_nearby, load_registry
from edgefront_core.seed import seed, seed_nearby
from edgefront_core.settings import Settings

REPO = Path(__file__).resolve().parents[3]


# ---------------------------------------------------------------- 400-report cap


class CappedAwc:
    """aviationweather.gov stand-in: every station reports `per_hour` times an hour (AWOS: 3, plus
    specials), and a response holds at most 400 reports, newest first, like the real API."""

    def __init__(self, per_hour: dict[str, float]) -> None:
        self.per_hour = per_hour
        self.sizes: list[int] = []  # what each response contained (before our split logic)

    def handler(self, request: httpx.Request) -> httpx.Response:
        ids = request.url.params["ids"].split(",")
        hours = int(request.url.params["hours"])
        reports = [
            {"icaoId": sid, "obsTime": 1_795_000_000 - k * 600, "rawOb": f"{sid} {k}"}
            for sid in ids
            for k in range(int(self.per_hour[sid] * hours))
        ]
        reports.sort(key=lambda r: -int(str(r["obsTime"])))
        body = reports[:RESPONSE_CAP]
        self.sizes.append(len(body))
        return httpx.Response(200, json=body)


def test_all_neighbours_no_response_is_ever_cut_off() -> None:
    reg = load_nearby(REPO / "data" / "nearby.yaml")
    settle = [e.id for e in load_registry(REPO / "data" / "stations.yaml")]
    neighbours = sorted({n.id for rows in reg.stations.values() for n in rows} - set(settle))
    ids = settle + neighbours
    assert len(ids) > 150
    # worst case: every neighbour an AWOS (20-min cadence + specials), settlement ASOS hourly+
    rate = dict.fromkeys(settle, 1.6) | dict.fromkeys(neighbours, 3.4)
    fake = CappedAwc(rate)
    with httpx.Client(transport=httpx.MockTransport(fake.handler)) as c:
        got: list[dict[str, Any]] = []
        for batch in plan_batches(ids, 36):
            got += fetch_metars(c, batch, 36, sleep=lambda _s: None)
    expected = sum(int(rate[s] * 36) for s in ids)
    assert len(got) == expected  # nothing lost
    assert len({(g["icaoId"], g["rawOb"]) for g in got}) == expected  # nothing doubled
    # any response that reached the cap was split and asked again; the kept ones were all below
    kept = [n for n in fake.sizes if n < RESPONSE_CAP]
    assert sum(kept) >= expected


# ---------------------------------------------------------------- switch


@pytest.fixture
def seeded(session_factory: sessionmaker[Session], tmp_path: Path) -> Path:
    with session_scope(session_factory) as s:
        seed(s, load_registry(REPO / "data" / "stations.yaml"))
    src = yaml.safe_load((REPO / "data" / "nearby.yaml").read_text(encoding="utf-8"))
    path = tmp_path / "nearby.yaml"
    path.write_text(yaml.safe_dump(src), encoding="utf-8")
    with session_scope(session_factory) as s:
        seed_nearby(s, load_nearby(path))
    return path


def _set_approved(path: Path, approved: bool) -> None:
    d = yaml.safe_load(path.read_text(encoding="utf-8"))
    d["approved"] = approved
    path.write_text(yaml.safe_dump(d), encoding="utf-8")


def test_neighbours_only_when_approved_and_switched_on(
    session_factory: sessionmaker[Session], seeded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NEARBY_FILE", str(seeded))
    on = Settings(_env_file=None, nearby_ingest_enabled=True)
    off = Settings(_env_file=None, nearby_ingest_enabled=False)
    with session_scope(session_factory) as s:
        _set_approved(seeded, False)
        assert len(ingest_station_ids(s, on)) == 28  # not approved yet
        _set_approved(seeded, True)
        assert len(ingest_station_ids(s, off)) == 28  # approved but switched off
        both = ingest_station_ids(s, on)
    assert len(both) == 28 + 158
    assert {"KDTO", "KHHR", "KJRB"} <= set(both)


def test_neighbour_rows_never_join_the_board(
    session_factory: sessionmaker[Session], seeded: Path
) -> None:
    from sqlalchemy import func, select

    from edgefront_core.models import NearbyLink, Station

    with session_scope(session_factory) as s:
        assert s.scalar(select(func.count()).select_from(Station).where(Station.active)) == 28
        nearby = s.scalar(select(func.count()).select_from(Station).where(Station.role == "nearby"))
        assert nearby == 158
        assert s.scalar(select(func.count()).where(Station.role == "nearby", Station.active)) == 0
        assert s.scalar(select(func.count()).select_from(NearbyLink)) == 184
        # a settlement station that is also a neighbour keeps its settlement row
        lga = s.get(Station, "KLGA")
        assert lga is not None and lga.role == "settlement" and lga.active  # noqa: PT018
        assert s.get(NearbyLink, ("KNYC", "KLGA")) is not None


# ---------------------------------------------------------------- the ingest keeps them


def _neighbour_items() -> list[dict[str, Any]]:
    """Real KDFW reports from the 36 h corpus, re-labelled as KDTO (a neighbour)."""
    import glob

    from core_fixtures import FIXTURES, load_json

    items: list[dict[str, Any]] = []
    for p in sorted(glob.glob(str(FIXTURES / "aviationweather" / "metar_36h_batch*.json"))):
        items += load_json("aviationweather/" + Path(p).name)
    dfw = [x for x in items if x["icaoId"] == "KDFW"][:5]
    assert dfw
    return [x | {"icaoId": "KDTO", "rawOb": x["rawOb"].replace("KDFW", "KDTO", 1)} for x in dfw]


@pytest.mark.parametrize("enabled", [True, False])
def test_metar_ingest_stores_neighbour_reports(
    session_factory: sessionmaker[Session],
    seeded: Path,
    monkeypatch: pytest.MonkeyPatch,
    enabled: bool,
) -> None:
    """Regression (2026-12-04, production): neighbours were fetched but dropped as unknown
    stations, because the store step only accepted active (settlement) stations."""
    from sqlalchemy import func, select

    from edgefront_core import metar_ingest
    from edgefront_core.models import DailyHighEvent, MetarReport

    monkeypatch.setenv("NEARBY_FILE", str(seeded))
    settings = Settings(_env_file=None, nearby_ingest_enabled=enabled)
    monkeypatch.setattr(metar_ingest, "get_settings", lambda: settings)
    items = _neighbour_items()

    def handler(request: httpx.Request) -> httpx.Response:
        ids = request.url.params["ids"].split(",")
        return httpx.Response(200, json=[x for x in items if x["icaoId"] in ids])

    now = datetime(2026, 11, 24, 16, 30, tzinfo=UTC)
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        res = metar_ingest.run_metar_ingest(session_factory, c, now=lambda: now, hours=36)
    with session_scope(session_factory) as s:
        stored = s.scalar(select(func.count()).where(MetarReport.station_id == "KDTO"))
        events = s.scalar(select(func.count()).where(DailyHighEvent.station_id == "KDTO"))
    if enabled:
        assert (res.new, res.unknown_station, stored) == (len(items), 0, len(items))
    else:  # switched off: never asked for, nothing stored
        assert (res.fetched, stored) == (0, 0)
    assert events == 0  # high/low events are for settlement stations only
    assert res.events_added == 0


class WindowedAwc:
    """aviationweather.gov with its time window: `date` (end, default now) and `hours`, both
    ends included, newest first, at most 400 reports. Stations report every `every` minutes."""

    def __init__(self, every: dict[str, int], now: datetime, cap: int = RESPONSE_CAP) -> None:
        self.every = every
        self.now = now
        self.cap = cap
        self.calls: list[dict[str, str]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        p = dict(request.url.params)
        self.calls.append(p)
        end = (
            datetime.strptime(p["date"], "%Y%m%d_%H%M").replace(tzinfo=UTC)
            if "date" in p
            else self.now
        )
        start = end - timedelta(hours=int(p["hours"]))
        out = []
        for sid in p["ids"].split(","):
            t = self.now.replace(minute=self.now.minute - self.now.minute % self.every[sid])
            while t >= start:
                if t <= end:
                    out.append(
                        {
                            "icaoId": sid,
                            "obsTime": int(t.timestamp()),
                            "rawOb": f"{sid} {t:%d%H%M}Z",
                        }
                    )
                t -= timedelta(minutes=self.every[sid])
        out.sort(key=lambda r: -int(str(r["obsTime"])))
        return httpx.Response(200, json=out[: self.cap])


def test_five_minute_station_backfill_is_split_by_time(caplog: pytest.LogCaptureFixture) -> None:
    """Production 2026-12-04: KFHM reports every 5 minutes, so 36 h is ~430 reports and a single-
    station request came back cut at 400. Its window is now halved by time until nothing is cut."""
    now = datetime(2026, 12, 4, 17, 52, tzinfo=UTC)
    fake = WindowedAwc({"KFHM": 5, "KDTO": 60}, now)
    with httpx.Client(transport=httpx.MockTransport(fake.handler)) as c:
        got = fetch_metars(c, ["KDTO", "KFHM"], 36, sleep=lambda _s: None, now=lambda: now)
    full = WindowedAwc({"KFHM": 5, "KDTO": 60}, now, cap=10_000)  # what an uncapped API returns
    with httpx.Client(transport=httpx.MockTransport(full.handler)) as c:
        want = fetch_metars(c, ["KDTO", "KFHM"], 36, sleep=lambda _s: None, now=lambda: now)
    assert len([w for w in want if w["icaoId"] == "KFHM"]) == 36 * 12  # > 400: would be cut
    assert {(g["icaoId"], g["rawOb"]) for g in got} == {(w["icaoId"], w["rawOb"]) for w in want}
    assert any("date" in call for call in fake.calls)  # the time split was used
    assert "at cap" not in caplog.text
