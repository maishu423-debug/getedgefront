"""v3 Phase 14: HRRR 2 m temperature for "rise left today" (owner 2026-12-05).

NOAA's HRRR (3 km, CONUS, hourly runs) from the NODD bucket on AWS. Per run we fetch only the
2 m temperature message of each forecast hour (HTTP Range requests from the wgrib2 `.idx`), out
to the end of the latest local climate day among our stations (capped at what the run has:
48 h for 00/06/12/18Z, else 18 h), plus the land mask once per process to choose each station's
grid point: the nearest land point among the 4 nearest (KSFO's nearest is over the bay).

Same rules as GFS: EdgeFront's own client and User-Agent, retries and timeouts, one run stored
as model "hrrr" (latest 4 kept), a /status line. Values are stored as HRRR gives them (K → °C).
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import eccodes
import httpx
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.climate import climate_date, climate_day_bounds
from edgefront_core.db import session_scope
from edgefront_core.model_store import (
    NativeValue,
    StationResult,
    apply_retention,
    get_run,
    store_station,
    upsert_run,
)
from edgefront_core.models import Station
from edgefront_core.source_health import record_failure, record_success
from edgefront_core.timeutil import utcnow
from edgefront_worker.grib.sources import Fetcher, MessageRef, parse_wgrib_idx

log = logging.getLogger("edgefront.hrrr")

MODEL = "hrrr"
SOURCE = "model-hrrr"
HRRR_AWS = "https://noaa-hrrr-bdp-pds.s3.amazonaws.com"


def hrrr_url(cycle: datetime, fxx: int) -> str:
    d, hh = cycle.strftime("%Y%m%d"), cycle.strftime("%H")
    return f"{HRRR_AWS}/hrrr.{d}/conus/hrrr.t{hh}z.wrfsfcf{fxx:02d}.grib2"


def patterns(fxx: int) -> dict[str, str]:
    fc = "anl" if fxx == 0 else f"{fxx} hour fcst"
    pats = {"temp": f":TMP:2 m above ground:{fc}:"}
    if fxx == 1:
        pats["lsm"] = f":LAND:surface:{fc}:"
    return pats


def max_fxx(cycle: datetime) -> int:
    return 48 if cycle.hour % 6 == 0 else 18


def hours_needed(cycle: datetime, stations: list[Station]) -> int:
    """Forecast hours to the end of the latest current local climate day among `stations`."""
    need = 1
    for st in stations:
        basis = "LOCAL" if st.day_basis == "LOCAL" else "LST"
        _, end = climate_day_bounds(climate_date(cycle, st.tz, basis), st.tz, basis)  # type: ignore[arg-type]
        need = max(need, math.ceil((end - cycle).total_seconds() / 3600))
    return min(need, max_fxx(cycle))


@dataclass(frozen=True)
class Point:
    index: int
    lat: float
    lon: float
    km: float
    land: bool


_POINTS: dict[tuple[int, int, str], Point] = {}  # (ni, nj, station) -> grid point, per process


def station_points(lsm_message: bytes, stations: list[Station]) -> dict[str, Point]:
    h = eccodes.codes_new_from_message(lsm_message)
    try:
        ni, nj = eccodes.codes_get(h, "Ni"), eccodes.codes_get(h, "Nj")
        out: dict[str, Point] = {}
        for st in stations:
            key = (ni, nj, st.id)
            if key not in _POINTS and st.lat is not None and st.lon is not None:
                near = eccodes.codes_grib_find_nearest(h, st.lat, st.lon, is_lsm=False, npoints=4)
                land = [n for n in near if n["value"] >= 0.5]
                best = min(land or near, key=lambda n: n["distance"])
                lon = ((best["lon"] + 180.0) % 360.0) - 180.0
                _POINTS[key] = Point(
                    int(best["index"]), best["lat"], lon, best["distance"], bool(land)
                )
            if key in _POINTS:
                out[st.id] = _POINTS[key]
        return out
    finally:
        eccodes.codes_release(h)


def values_at(message: bytes, points: dict[str, Point]) -> dict[str, float | None]:
    h = eccodes.codes_new_from_message(message)
    try:
        vals = np.asarray(eccodes.codes_get_values(h), dtype=np.float64)
        missing = (
            eccodes.codes_get(h, "missingValue")
            if eccodes.codes_get(h, "numberOfMissing")
            else None
        )
        out: dict[str, float | None] = {}
        for sid, p in points.items():
            v = float(vals[p.index])
            out[sid] = None if math.isnan(v) or (missing is not None and v == missing) else v
        return out
    finally:
        eccodes.codes_release(h)


@dataclass
class HrrrResult:
    cycle: datetime | None = None
    status: str = "up_to_date"  # up_to_date | no_cycle | complete
    steps: int = 0
    bytes: int = 0
    stations: int = 0
    no_point: list[str] = field(default_factory=list)


class HrrrIngest:
    def __init__(
        self,
        client: httpx.Client,
        *,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], datetime] = utcnow,
    ) -> None:
        self.fetch = Fetcher(client, sleep=sleep)
        self.now = now

    def _refs(self, cycle: datetime, fxx: int) -> dict[str, MessageRef] | None:
        text = self.fetch.text(hrrr_url(cycle, fxx) + ".idx")
        return None if text is None else parse_wgrib_idx(text, hrrr_url(cycle, fxx), patterns(fxx))

    def run(self, factory: sessionmaker[Session]) -> HrrrResult:
        res = HrrrResult()
        now = self.now()
        try:
            with session_scope(factory) as s:
                stations = list(
                    s.scalars(select(Station).where(Station.active).order_by(Station.id))
                )
                for s_ in stations:
                    s.expunge(s_)
            hour = now.replace(minute=0, second=0, microsecond=0)
            for back in range(1, 5):
                cycle = hour - timedelta(hours=back)
                need = hours_needed(cycle, stations)
                with session_scope(factory) as s:
                    run = get_run(s, MODEL, cycle, "")
                    if run is not None and run.status == "complete":
                        res.cycle = cycle
                        break
                if self._refs(cycle, need) is None:  # the run's last step we need isn't out yet
                    continue
                self._ingest(factory, cycle, need, stations, now, res)
                break
            else:
                res.status = "no_cycle"
            with session_scope(factory) as s:
                notes = (
                    f"cycle {res.cycle:%Y-%m-%d %HZ}, {res.steps} steps, {res.bytes} bytes"
                    if res.cycle
                    else "no cycle yet"
                )
                if res.no_point:
                    notes += f"; no grid point: {res.no_point}"
                record_success(s, SOURCE, now, last_item_time=res.cycle, notes=notes)
        except Exception as exc:
            log.exception("hrrr ingest failed", extra={"source": SOURCE})
            with session_scope(factory) as s:
                record_failure(s, SOURCE, now, f"{type(exc).__name__}: {exc}")
            raise
        log.info(
            "hrrr ingest",
            extra={"source": SOURCE, "status": res.status, "steps": res.steps, "bytes": res.bytes},
        )
        return res

    def _ingest(
        self,
        factory: sessionmaker[Session],
        cycle: datetime,
        need: int,
        stations: list[Station],
        now: datetime,
        res: HrrrResult,
    ) -> None:
        first = self._refs(cycle, 1)
        if first is None or "lsm" not in first or "temp" not in first:
            raise ValueError(f"HRRR {cycle:%Y%m%d %HZ} f01: no TMP/LAND in the index")
        points = station_points(self.fetch.message(first["lsm"]), stations)
        res.no_point = [st.id for st in stations if st.id not in points]
        series: dict[str, list[NativeValue]] = {sid: [] for sid in points}
        for fxx in range(1, need + 1):
            refs = first if fxx == 1 else self._refs(cycle, fxx)
            if refs is None or "temp" not in refs:
                raise ValueError(f"HRRR {cycle:%Y%m%d %HZ} f{fxx:02d}: no TMP in the index")
            vals = values_at(self.fetch.message(refs["temp"]), points)
            valid = cycle + timedelta(hours=fxx)
            for sid, v in vals.items():
                series[sid].append(NativeValue(valid, "temp", v, "K"))
            res.steps += 1
        res.bytes = self.fetch.bytes
        with session_scope(factory) as s:
            run = upsert_run(s, MODEL, cycle, now=now, source_url=hrrr_url(cycle, 1))
            run.fetched_at = utcnow()
            run.steps_expected = need
            run.steps_fetched = res.steps
            run.status = "complete"
            for st in stations:
                p = points.get(st.id)
                if p is None:
                    store_station(
                        s,
                        run,
                        StationResult(st.id, "not_available", "No position for this station"),
                    )
                    continue
                store_station(
                    s, run,
                    StationResult(
                        st.id, "ok", values=series[st.id], point_name="HRRR 3 km grid point",
                        grid_lat=p.lat, grid_lon=p.lon, grid_distance_km=round(p.km, 2),
                        land_fraction=1.0 if p.land else 0.0,
                    ),
                )  # fmt: skip
                res.stations += 1
            apply_retention(s, MODEL)
        res.cycle, res.status = cycle, "complete"
