"""Nearby stations (v3 Phase 12 C): geometry, 30-minute change, upwind ordering and the upwind
change notice. Pure functions over plain readings, so every rule is unit-tested without a
database. Data statements only: nothing here predicts, recommends or fills in a value.

Rules (owner, Phase 12 prompt C):
- 30-min change = latest reading minus the reading closest to 30 min earlier, allowed 20-40 min
  before; none in that window -> None ("—"). Computed in °F from each reading's exact value
  (f_exact); shown rounded to whole °F, the unrounded difference kept.
- Upwind = the neighbour's bearing (from the settlement station) is within ±45° of the direction
  the settlement station's wind comes FROM. Sorted upwind first, then by distance. Calm, variable
  or missing wind -> by distance only, and the reason is said.
- Notice = an upwind neighbour that, in the last 30 min, dropped 5 °F or more, or whose wind
  turned 60° or more while blowing 10 kt or more.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from edgefront_core.models import NearbyLink, Station
from edgefront_core.registry import load_nearby
from edgefront_core.settings import Settings
from edgefront_core.units import round_half_up

R_EARTH_KM = 6371.0088
COMPASS16 = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]  # fmt: skip
WORD8 = ["north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"]

CHANGE_TARGET = timedelta(minutes=30)
CHANGE_MIN = timedelta(minutes=20)
CHANGE_MAX = timedelta(minutes=40)
UPWIND_HALF_ANGLE = 45.0
NOTICE_DROP_F = 5.0
NOTICE_SHIFT_DEG = 60.0
NOTICE_SHIFT_MIN_KT = 10


# ---------------------------------------------------------------- geometry


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH_KM * math.asin(math.sqrt(a))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial great-circle bearing from point 1 to point 2, 0-360 (0 = north)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def compass(deg: float) -> str:
    return COMPASS16[int((deg % 360 + 11.25) // 22.5) % 16]


def direction_word(deg: float) -> str:
    return WORD8[int((deg % 360 + 22.5) // 45) % 8]


def angle_diff(a: float, b: float) -> float:
    """Smallest angle between two directions, 0-180."""
    d = abs(a - b) % 360
    return 360 - d if d > 180 else d


# ---------------------------------------------------------------- readings


@dataclass(frozen=True)
class Reading:
    observed_at: datetime
    f_exact: float | None  # exact °F of the reported value (B9)
    source: str  # "metar" | "speci" | "hfmetar"
    wind_dir: int | None = None  # degrees the wind blows FROM; None = calm/variable/missing
    wind_kt: int | None = None
    gust_kt: int | None = None


@dataclass(frozen=True)
class Change:
    f: float  # unrounded difference, °F
    f_rounded: int  # whole °F (NWS rounding: .5 rounds up)
    minutes: float  # how far back the earlier reading is
    earlier: Reading


def nws_round(x: float) -> int:
    """Whole °F the NWS way (.5 rounds up, so -8.5 -> -8), as for every temperature (B9)."""
    return round_half_up(Decimal(str(x)))


def latest(readings: Sequence[Reading]) -> Reading | None:
    """The newest reading with a temperature (METAR, SPECI or 5-minute, whichever is newest)."""
    with_t = [r for r in readings if r.f_exact is not None]
    return max(with_t, key=lambda r: r.observed_at) if with_t else None


def change_30min(readings: Sequence[Reading], now_reading: Reading | None = None) -> Change | None:
    cur = now_reading or latest(readings)
    if cur is None or cur.f_exact is None:
        return None
    lo, hi = cur.observed_at - CHANGE_MAX, cur.observed_at - CHANGE_MIN
    window = [r for r in readings if r.f_exact is not None and lo <= r.observed_at <= hi]
    if not window:
        return None
    target = cur.observed_at - CHANGE_TARGET
    # closest to 30 min earlier; on a tie the older one (the full 30 min or more)
    earlier = min(window, key=lambda r: (abs((r.observed_at - target).total_seconds()),
                                         r.observed_at))  # fmt: skip
    diff = round(cur.f_exact - (earlier.f_exact or 0.0), 2)  # earlier has a value (filtered)
    minutes = (cur.observed_at - earlier.observed_at).total_seconds() / 60
    return Change(diff, nws_round(diff), minutes, earlier)


def wind_30min_ago(readings: Sequence[Reading], cur: Reading) -> Reading | None:
    """The reading closest to 30 min before `cur` (20-40 min window) that has a wind direction."""
    lo, hi = cur.observed_at - CHANGE_MAX, cur.observed_at - CHANGE_MIN
    window = [r for r in readings if r.wind_dir is not None and lo <= r.observed_at <= hi]
    target = cur.observed_at - CHANGE_TARGET
    return min(window, key=lambda r: abs((r.observed_at - target).total_seconds()), default=None)


# ---------------------------------------------------------------- upwind


def is_upwind(bearing: float, wind_from: int | None) -> bool:
    return wind_from is not None and angle_diff(bearing, wind_from) <= UPWIND_HALF_ANGLE


@dataclass(frozen=True)
class Neighbour:
    station_id: str
    distance_km: float
    bearing_deg: float


@dataclass(frozen=True)
class Ordering:
    order: list[str]  # station ids
    upwind: set[str]
    basis: str  # "wind" | "calm" | "variable" | "missing"
    note: str | None  # e.g. "wind calm: sorted by distance"


def order_neighbours(neighbours: Sequence[Neighbour], wind_dir: int | None, wind_kt: int | None,
                     variable: bool = False) -> Ordering:  # fmt: skip
    by_dist = sorted(neighbours, key=lambda n: (n.distance_km, n.station_id))
    if wind_kt == 0:
        return Ordering(
            [n.station_id for n in by_dist], set(), "calm", "wind calm: sorted by distance"
        )
    if variable:
        return Ordering([n.station_id for n in by_dist], set(), "variable",
                        "wind variable: sorted by distance")  # fmt: skip
    if wind_dir is None or wind_kt is None:
        return Ordering([n.station_id for n in by_dist], set(), "missing",
                        "no wind reading: sorted by distance")  # fmt: skip
    up = {n.station_id for n in neighbours if is_upwind(n.bearing_deg, wind_dir)}
    ordered = sorted(by_dist, key=lambda n: (n.station_id not in up, n.distance_km, n.station_id))
    return Ordering([n.station_id for n in ordered], up, "wind", None)


# ---------------------------------------------------------------- notice


def fmt_wind(r: Reading) -> str:
    if r.wind_dir is None or r.wind_kt is None:
        return "wind —"
    g = f"G{r.gust_kt}" if r.gust_kt else ""
    return f"{r.wind_dir:03d}° {r.wind_kt}{g} kt"


def upwind_notice(settlement_id: str, n: Neighbour, readings: Sequence[Reading]) -> str | None:
    """One sentence of observed facts, or None. Never words like "will", "expect", "sell", "buy"."""
    cur = latest(readings)
    if cur is None:
        return None
    ch = change_30min(readings, cur)
    dropped = ch is not None and ch.f <= -NOTICE_DROP_F
    before = wind_30min_ago(readings, cur)
    turned = (
        before is not None and cur.wind_dir is not None and before.wind_dir is not None
        and (cur.wind_kt or 0) >= NOTICE_SHIFT_MIN_KT
        and angle_diff(cur.wind_dir, before.wind_dir) >= NOTICE_SHIFT_DEG
    )  # fmt: skip
    if not (dropped or turned):
        return None
    where = f"It is {round(n.distance_km)} km upwind of {settlement_id}."
    wind = f"({fmt_wind(cur)})"
    if dropped and ch is not None:
        what = f"{n.station_id} dropped {abs(ch.f_rounded)}° in {round(ch.minutes)} min"
        if turned and cur.wind_dir is not None:
            return f"{what} with the wind turning {direction_word(cur.wind_dir)} {wind}. {where}"
        return f"{what} {wind}. {where}"
    if before is None or before.wind_dir is None or cur.wind_dir is None:
        return None  # unreachable: `turned` needs both directions
    mins = round((cur.observed_at - before.observed_at).total_seconds() / 60)
    to = direction_word(cur.wind_dir)
    turn = f"{n.station_id}'s wind turned from {before.wind_dir:03d}° to {to} {wind}"
    return f"{turn} in {mins} min. {where}"


FORBIDDEN_WORDS = ("will", "expect", "sell", "buy", "should", "likely", "forecast")


# ---------------------------------------------------------------- which stations to ingest


def ingest_station_ids(session: Session, settings: Settings) -> list[str]:
    """The 28 settlement stations, plus the reviewed neighbours once the owner has approved them
    (data/nearby.yaml `approved: true`) and NEARBY_INGEST_ENABLED=true. Nothing else, ever."""
    ids = set(session.scalars(select(Station.id).where(Station.active)))
    if settings.nearby_ingest_enabled and load_nearby().approved:
        ids |= set(session.scalars(select(NearbyLink.neighbour_id)))
    return sorted(ids)


def silent_neighbours(session: Session, now: datetime, hours: int = 72) -> list[str]:
    """Weekly re-check (A3): neighbours with no METAR for `hours`. They are flagged ("no recent
    reading" on the page, a log line, the notes on /status data), never removed silently."""
    from edgefront_core.models import MetarReport

    ids = set(session.scalars(select(Station.id).where(Station.role == "nearby")))
    recent = set(
        session.scalars(
            select(MetarReport.station_id)
            .where(
                MetarReport.station_id.in_(ids),
                MetarReport.observed_at >= now - timedelta(hours=hours),
            )
            .distinct()
        )
    )
    return sorted(ids - recent)
