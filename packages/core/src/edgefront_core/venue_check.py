"""Monthly Polymarket (intl) station check (owner, 2026-12-05).

The station each polymarket.com temperature market uses is the `ids=` in its Resolution Source
link (an aviationweather.gov METAR URL). This reads the open "daily-temperature" events from
Polymarket's public Gamma API and compares them with data/venues.json. It never changes the
mapping: a different station is logged as a warning for the owner to review, then
tools/write_venues.py is updated by hand.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.http import get_with_retry
from edgefront_core.registry import registry_path
from edgefront_core.source_health import record_failure, record_success

log = logging.getLogger("edgefront.venue_check")

SOURCE = "venue_check"
GAMMA_URL = "https://gamma-api.polymarket.com/events"
PAGE = 50  # bigger pages are served gzip-only; httpx asks for gzip anyway
MAX_PAGES = 40
TITLE = re.compile(r"^(Highest|Lowest) temperature in (.+?) on ", re.IGNORECASE)
IDS = re.compile(r"[?&]ids=([A-Z0-9]{3,4})\b")
CITY_ALIASES = {"NYC": "New York"}  # Polymarket's title name → our city name

Key = tuple[str, str]  # (city, "high" | "low")


def venues_path() -> Path:
    return registry_path().parent / "venues.json"


def expected_stations(path: Path | None = None) -> tuple[dict[Key, str], set[str]]:
    """Polymarket (intl) mapping from data/venues.json: {(city, kind): station}, and our cities."""
    data = json.loads((path or venues_path()).read_text(encoding="utf-8"))
    out: dict[Key, str] = {}
    cities: set[str] = set()
    for c in data["cities"]:
        cities.add(c["city"])
        pm = c.get("polymarket")
        if pm:
            for kind in pm["kinds"]:
                out[(c["city"], kind)] = pm["station"]
    return out, cities


def fetch_events(
    client: httpx.Client, *, sleep: Callable[[float], None] = time.sleep
) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for page in range(MAX_PAGES):
        r = get_with_retry(
            client,
            GAMMA_URL,
            params={
                "tag_slug": "daily-temperature",
                "closed": "false",
                "limit": str(PAGE),
                "offset": str(page * PAGE),
            },
            sleep=sleep,
        )
        r.raise_for_status()
        body = r.json()
        if not isinstance(body, list):
            raise ValueError("gamma: expected a JSON list")
        events += body
        if len(body) < PAGE:
            break
    return events


def found_stations(events: Iterable[dict[str, Any]]) -> dict[Key, set[str]]:
    """{(city, kind): stations in the open markets' Resolution Source links}."""
    out: dict[Key, set[str]] = {}
    for e in events:
        m = TITLE.match(str(e.get("title") or ""))
        if not m:
            continue
        city = CITY_ALIASES.get(m.group(2), m.group(2))
        kind = "high" if m.group(1).lower() == "highest" else "low"
        ids = IDS.search(str(e.get("resolutionSource") or ""))
        out.setdefault((city, kind), set()).add(ids.group(1) if ids else "?")
    return out


@dataclass
class VenueCheckResult:
    events: int = 0
    matched: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)  # a different station: warning
    added: list[str] = field(default_factory=list)  # a market we don't map yet: warning
    absent: list[str] = field(default_factory=list)  # no open market right now: info


def compare(
    expected: dict[Key, str], cities: set[str], found: dict[Key, set[str]]
) -> VenueCheckResult:
    res = VenueCheckResult()
    for (city, kind), sid in sorted(expected.items()):
        got = found.get((city, kind))
        if not got:
            res.absent.append(f"{city} {kind}")
        elif got != {sid}:
            res.changed.append(f"{city} {kind}: {sid} -> {', '.join(sorted(got))}")
        else:
            res.matched.append(f"{city} {kind} {sid}")
    for (city, kind), got in sorted(found.items()):
        if city in cities and (city, kind) not in expected:
            res.added.append(f"{city} {kind}: {', '.join(sorted(got))}")
    return res


def run_venue_check(
    factory: sessionmaker[Session],
    client: httpx.Client,
    now: datetime,
    *,
    path: Path | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> VenueCheckResult:
    try:
        expected, cities = expected_stations(path)
        events = fetch_events(client, sleep=sleep)
        res = compare(expected, cities, found_stations(events))
        res.events = len(events)
    except Exception as exc:
        log.exception("venue check failed", extra={"source": SOURCE})
        with session_scope(factory) as s:
            record_failure(s, SOURCE, now, f"{type(exc).__name__}: {exc}")
        raise
    if res.changed:
        log.warning("polymarket station changed", extra={"source": SOURCE, "changed": res.changed})
    if res.added:
        log.warning(
            "polymarket market not in our mapping", extra={"source": SOURCE, "added": res.added}
        )
    log.info(
        "venue check",
        extra={
            "source": SOURCE,
            "events": res.events,
            "matched": len(res.matched),
            "absent": res.absent,
        },
    )
    notes = "; ".join(
        [
            f"polymarket: {len(res.matched)} match",
            f"changed: {', '.join(res.changed) or 'none'}",
            f"new: {', '.join(res.added) or 'none'}",
            f"no open market: {', '.join(res.absent) or 'none'}",
        ]
    )
    with session_scope(factory) as s:
        record_success(s, SOURCE, now, notes=notes[:2000])
    return res
