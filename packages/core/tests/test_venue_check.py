"""Monthly Polymarket (intl) station check: Resolution Source ids= vs data/venues.json."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy.orm import Session, sessionmaker

from edgefront_core.db import session_scope
from edgefront_core.models import SourceHealth
from edgefront_core.venue_check import (
    PAGE,
    compare,
    expected_stations,
    found_stations,
    run_venue_check,
)

REPO = Path(__file__).resolve().parents[3]
NOW = datetime(2026, 12, 5, 10, 30, tzinfo=UTC)


def ev(title: str, sid: str | None) -> dict[str, Any]:
    src = (
        f"https://aviationweather.gov/api/data/metar?ids={sid}&format=raw&date=2026-12-06T08:00:00Z&hours=30"
        if sid
        else "https://www.weather.gov.hk/en/cis/climat.htm"
    )
    return {"title": title, "resolutionSource": src}


def live_like(**override: str) -> list[dict[str, Any]]:
    """Open markets as on 2026-12-05 (one day each), with optional {"City kind": station}."""
    expected, _ = expected_stations(REPO / "data" / "venues.json")
    names = {"New York": "NYC"}
    out = []
    for (city, kind), sid in expected.items():
        word = "Highest" if kind == "high" else "Lowest"
        sid = override.get(f"{city} {kind}", sid)
        out.append(ev(f"{word} temperature in {names.get(city, city)} on December 6?", sid))
    out.append(ev("Highest temperature in Tokyo on December 6?", "RJTT"))  # not one of our cities
    out.append(ev("Highest temperature in Hong Kong on December 6?", None))
    out.append({"title": "Will it snow in NYC this week?", "resolutionSource": ""})
    return out


class FakeGamma:
    def __init__(self, events: list[dict[str, Any]]) -> None:
        self.events = events
        self.calls: list[dict[str, str]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        p = dict(request.url.params)
        self.calls.append(p)
        assert p["tag_slug"] == "daily-temperature"
        assert p["closed"] == "false"
        off, lim = int(p["offset"]), int(p["limit"])
        return httpx.Response(200, json=self.events[off : off + lim])


def run(factory: sessionmaker[Session], events: list[dict[str, Any]]):  # type: ignore[no-untyped-def]
    fake = FakeGamma(events)
    with httpx.Client(transport=httpx.MockTransport(fake.handler)) as c:
        res = run_venue_check(
            factory, c, NOW, path=REPO / "data" / "venues.json", sleep=lambda _s: None
        )
    return res, fake


def test_mapping_matches_the_live_markets(
    session_factory: sessionmaker[Session], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    res, _ = run(session_factory, live_like())
    assert res.changed == []
    assert res.added == []
    assert res.absent == []
    assert "New York low KLGA" in res.matched  # "NYC" in Polymarket titles
    assert "polymarket station changed" not in caplog.text
    with session_scope(session_factory) as s:
        row = s.get(SourceHealth, "venue_check")
        assert row is not None
        assert row.last_success_at is not None
        assert "changed: none" in (row.notes or "")


def test_a_changed_station_is_a_warning(
    session_factory: sessionmaker[Session], caplog: pytest.LogCaptureFixture
) -> None:
    res, _ = run(session_factory, live_like(**{"Dallas high": "KDFW"}))
    assert res.changed == ["Dallas high: KDAL -> KDFW"]
    assert "polymarket station changed" in caplog.text


def test_new_market_and_closed_market(
    session_factory: sessionmaker[Session], caplog: pytest.LogCaptureFixture
) -> None:
    events = [e for e in live_like() if not e["title"].startswith("Lowest temperature in Seattle")]
    events.append(ev("Highest temperature in Boston on December 6?", "KBOS"))
    res, _ = run(session_factory, events)
    assert res.added == ["Boston high: KBOS"]  # one of our cities, not mapped for Polymarket yet
    assert res.absent == ["Seattle low"]  # no open market today: info only
    assert "polymarket market not in our mapping" in caplog.text


def test_pages_through_all_open_events(session_factory: sessionmaker[Session]) -> None:
    filler = [
        ev(f"Highest temperature in Elsewhere{i} on December 6?", "ZZZZ") for i in range(2 * PAGE)
    ]
    res, fake = run(session_factory, filler + live_like())
    assert [c["offset"] for c in fake.calls] == ["0", "50", "100"]
    assert res.changed == []
    assert res.absent == []


def test_upstream_error_is_recorded(session_factory: sessionmaker[Session]) -> None:
    down = httpx.MockTransport(lambda _r: httpx.Response(404))
    with httpx.Client(transport=down) as c, pytest.raises(httpx.HTTPStatusError):
        run_venue_check(
            session_factory, c, NOW, path=REPO / "data" / "venues.json", sleep=lambda _s: None
        )
    with session_scope(session_factory) as s:
        row = s.get(SourceHealth, "venue_check")
        assert row is not None
        assert row.last_error_at is not None


def test_two_stations_for_one_market_is_a_change() -> None:
    found = found_stations(
        [
            ev("Highest temperature in Chicago on December 6?", "KORD"),
            ev("Highest temperature in Chicago on December 7?", "KMDW"),
        ]
    )
    res = compare({("Chicago", "high"): "KORD"}, {"Chicago"}, found)
    assert res.changed == ["Chicago high: KORD -> KMDW, KORD"]
