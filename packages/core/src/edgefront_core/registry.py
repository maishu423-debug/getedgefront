"""Load and validate data/stations.yaml (CONTEXT.md §5)."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from edgefront_core.models import MarketKind, Venue

DEFAULT_PATH = Path("data/stations.yaml")


class VenueEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    venue: Venue
    kind: MarketKind
    market: str | None = None
    settlement_source: str | None = None
    rules_url: str | None = None
    verified: bool = False
    verified_at: datetime | None = None

    @model_validator(mode="after")
    def _verified_needs_evidence(self) -> VenueEntry:
        if self.verified and (self.rules_url is None or self.verified_at is None):
            raise ValueError("verified: true requires rules_url and verified_at")
        return self


class StationEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^K[A-Z0-9]{3}$")
    name: str
    city: str
    state: str = Field(pattern=r"^[A-Z]{2}$")
    tz: str
    aliases: list[str] = Field(default_factory=list)
    day_basis: Literal["LST", "LOCAL"] = "LST"
    dsm_location: str | None = None
    dsm_source: Literal["nws_api", "iem"] | None = None
    cli_location: str | None = Field(None, pattern=r"^[A-Z0-9]{3}$")
    # v3 Phase 13: RCC-ACIS id for history/records/normals ("NYCthr" threaded record, or the ICAO)
    climate_source: str | None = Field(None, pattern=r"^([A-Z0-9]{3}thr|K[A-Z0-9]{3})$")
    pfm_point: str | None = None
    # Unit the station measures in (v2 Phase 9, Q36): ASOS = whole °F (default), KBKF = °C.
    native_temp_unit: Literal["F", "C"] = "F"
    # In the NOAA MADIS 5-minute ASOS feed (v2 Phase 9/10): false for KNYC and KBKF.
    five_minute_feed: bool = True
    venues: list[VenueEntry] = Field(default_factory=list)

    @field_validator("tz")
    @classmethod
    def _valid_tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown IANA time zone: {v}") from exc
        return v

    @model_validator(mode="after")
    def _dsm_source_needs_location(self) -> StationEntry:
        if self.dsm_source is not None and self.dsm_location is None:
            raise ValueError(f"{self.id}: dsm_source set without dsm_location")
        return self

    @model_validator(mode="after")
    def _unique_venues(self) -> StationEntry:
        keys = [(v.venue, v.kind) for v in self.venues]
        if len(keys) != len(set(keys)):
            raise ValueError(f"{self.id}: duplicate (venue, kind) entry")
        return self


def registry_path() -> Path:
    return Path(os.environ.get("STATIONS_FILE", str(DEFAULT_PATH)))


def load_registry(path: Path | None = None) -> list[StationEntry]:
    p = path or registry_path()
    raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"{p}: expected a list of stations")
    entries = [StationEntry.model_validate(item) for item in raw]
    ids = [e.id for e in entries]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"{p}: duplicate station ids {sorted(dupes)}")
    return entries


# ---------------------------------------------------------------- v3 Phase 12: nearby stations


class NearbyEntry(BaseModel):
    id: str = Field(pattern=r"^[A-Z0-9]{3,5}$")
    name: str
    state: str | None = None
    lat: float
    lon: float
    elev_m: float | None = None
    distance_km: float = Field(ge=0, le=50)
    bearing_deg: float = Field(ge=0, le=360)
    network: str | None = None
    five_minute: bool = False

    @field_validator("bearing_deg")
    @classmethod
    def _wrap(cls, v: float) -> float:
        return v % 360  # 359.6° rounds to 360 = north (0)


class NearbyRegistry(BaseModel):
    """data/nearby.yaml: the reviewed neighbours per settlement station (up to 8, closest first).
    `approved` stays false until the owner approves docs/nearby-review.md; neighbour ingest runs
    only when it is true (and NEARBY_INGEST_ENABLED=true)."""

    approved: bool = False
    radius_km: float = 50.0
    stations: dict[str, list[NearbyEntry]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _caps(self) -> NearbyRegistry:
        for sid, rows in self.stations.items():
            if len(rows) > 8:
                raise ValueError(f"{sid}: more than 8 neighbours")
            if [r.distance_km for r in rows] != sorted(r.distance_km for r in rows):
                raise ValueError(f"{sid}: neighbours must be closest first")
            ids = [r.id for r in rows]
            if len(set(ids)) != len(ids) or sid in ids:
                raise ValueError(f"{sid}: duplicate neighbour or itself")
        return self


def nearby_path() -> Path:
    return Path(os.environ.get("NEARBY_FILE", str(DEFAULT_PATH.parent / "nearby.yaml")))


def load_nearby(path: Path | None = None) -> NearbyRegistry:
    p = path or nearby_path()
    if not p.exists():
        return NearbyRegistry()
    return NearbyRegistry.model_validate(yaml.safe_load(p.read_text(encoding="utf-8")) or {})
