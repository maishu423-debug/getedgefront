"""v3 Phase 14: HRRR 2 m temperature ingest (land-mask message and idx are real fixtures)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.models import ModelRun, ModelRunStation, ModelValue, SourceHealth, Station
from edgefront_core.registry import load_registry
from edgefront_core.seed import seed
from edgefront_worker.grib import hrrr
from edgefront_worker.grib.sources import parse_wgrib_idx

FIX = Path(__file__).parent / "fixtures" / "grib"
REPO = Path(__file__).resolve().parents[3]
LAND = (FIX / "hrrr_land_f01.grib2").read_bytes()
POS = {"KDFW": (32.898, -97.019), "KSFO": (37.619, -122.375), "KMIA": (25.791, -80.316)}


def test_urls_patterns_and_hours() -> None:
    c = datetime(2026, 12, 5, 14, tzinfo=UTC)
    assert (
        hrrr.hrrr_url(c, 7)
        == "https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.20261205/conus/hrrr.t14z.wrfsfcf07.grib2"
    )
    refs = parse_wgrib_idx((FIX / "hrrr_f01.idx").read_text(), "u", hrrr.patterns(1))
    assert (refs["temp"].offset, refs["temp"].length) == (46043002, 47196351 - 46043002)
    assert refs["lsm"].offset == 157611683
    assert "lsm" not in hrrr.patterns(2)
    assert (hrrr.max_fxx(c), hrrr.max_fxx(c.replace(hour=12))) == (18, 48)


class _St:
    def __init__(self, sid: str, tz: str) -> None:
        self.id, self.tz, self.day_basis = sid, tz, "LST"
        pos = POS.get(sid)
        self.lat: float | None = pos[0] if pos else None
        self.lon: float | None = pos[1] if pos else None


def test_hours_to_the_end_of_the_latest_local_climate_day() -> None:
    sts = [_St("KDFW", "America/Chicago"), _St("KSFO", "America/Los_Angeles")]
    # 14Z: KSFO's climate day (PST) ends at 08Z tomorrow = 18 h; KDFW's at 06Z = 16 h
    assert hrrr.hours_needed(datetime(2026, 12, 5, 14, tzinfo=UTC), sts) == 18  # type: ignore[arg-type]
    # 12Z (a 48 h run): 20 h to KSFO's 08Z
    assert hrrr.hours_needed(datetime(2026, 12, 5, 12, tzinfo=UTC), sts) == 20  # type: ignore[arg-type]
    # 09Z, an 18 h run: KSFO needs 23 h, capped at 18
    assert hrrr.hours_needed(datetime(2026, 12, 5, 9, tzinfo=UTC), sts) == 18  # type: ignore[arg-type]


def test_nearest_land_point_on_the_real_grid() -> None:
    hrrr._POINTS.clear()
    pts = hrrr.station_points(LAND, [_St(s, "UTC") for s in POS])  # type: ignore[misc]
    assert set(pts) == set(POS)
    assert all(p.land for p in pts.values())
    assert all(p.km < 5 for p in pts.values())
    assert (
        pts["KSFO"].km > 1.76
    )  # the nearest point (1.76 km) is over the bay: a land point instead
    assert all(v == 1.0 for v in hrrr.values_at(LAND, pts).values())


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> sessionmaker[Session]:
    with session_scope(session_factory) as s:
        seed(s, load_registry(REPO / "data" / "stations.yaml"))
        s.execute(update(Station).where(Station.id.not_in(list(POS))).values(active=False))
        for sid, (lat, lon) in POS.items():
            s.execute(update(Station).where(Station.id == sid).values(lat=lat, lon=lon))
    return session_factory


def fake_bucket(cycle: datetime, last_fxx: int) -> tuple[httpx.Client, list[str]]:
    """Every step's idx lists TMP at 0 and LAND after it; every range answers the land message
    (so the 'temperatures' are 0/1 K: enough to test the pipeline, not the physics)."""
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen.append(url)
        fxx = int(url.split("wrfsfcf")[1][:2])
        if url.endswith(".idx"):
            if not url.startswith(hrrr.hrrr_url(cycle, fxx)) or fxx > last_fxx:
                return httpx.Response(404)
            fc = f"{fxx} hour fcst"
            return httpx.Response(
                200,
                text=f"1:0:d={cycle:%Y%m%d%H}:TMP:2 m above ground:{fc}:\n2:{len(LAND)}:d={cycle:%Y%m%d%H}:LAND:surface:{fc}:\n",  # noqa: E501
            )
        return httpx.Response(206, content=LAND)

    return httpx.Client(transport=httpx.MockTransport(handler)), seen


def test_run_stores_the_newest_complete_cycle_once(db: sessionmaker[Session]) -> None:
    hrrr._POINTS.clear()
    now = datetime(2026, 12, 5, 15, 20, tzinfo=UTC)
    cycle = datetime(2026, 12, 5, 13, tzinfo=UTC)  # 14Z's last step isn't out: 13Z is used
    need = 19  # to KSFO's 08Z
    client, _seen = fake_bucket(cycle, need)
    with client:
        r = hrrr.HrrrIngest(client, sleep=lambda _s: None, now=lambda: now).run(db)
    assert (r.cycle, r.status, r.steps, r.stations) == (cycle, "complete", 18, 3)  # 13Z: max 18 h
    with session_scope(db) as s:
        run = s.scalars(select(ModelRun).where(ModelRun.model == "hrrr")).one()
        assert (run.status, run.steps_fetched) == ("complete", 18)
        vals = s.scalars(
            select(ModelValue).where(ModelValue.run_id == run.id, ModelValue.station_id == "KDFW")
        ).all()
        assert len(vals) == 18
        assert vals[0].valid_time.replace(tzinfo=UTC) == cycle + timedelta(hours=1)
        assert (vals[0].native_unit, vals[0].unit) == ("K", "degC")
        rs = s.get(ModelRunStation, (run.id, "KSFO"))
        assert rs is not None and rs.land_fraction == 1.0  # noqa: PT018
        h = s.get(SourceHealth, "model-hrrr")
        assert h is not None and "cycle 2026-12-05 13Z" in (h.notes or "")  # noqa: PT018
    client2, seen2 = fake_bucket(cycle, need)
    with client2:
        r2 = hrrr.HrrrIngest(client2, sleep=lambda _s: None, now=lambda: now).run(db)
    assert (r2.status, r2.cycle) == ("up_to_date", cycle)
    assert not any(not u.endswith(".idx") for u in seen2)  # nothing downloaded again
