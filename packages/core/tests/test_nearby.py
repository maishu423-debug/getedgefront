"""v3 Phase 12 C/G: nearby-station geometry, 30-minute change, upwind ordering and notice."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from edgefront_core.nearby import (
    FORBIDDEN_WORDS,
    Neighbour,
    Reading,
    angle_diff,
    bearing_deg,
    change_30min,
    compass,
    distance_km,
    is_upwind,
    latest,
    order_neighbours,
    upwind_notice,
)

T0 = datetime(2026, 12, 4, 18, 0, tzinfo=UTC)


def at(minutes_before: float, f: float | None, src: str = "hfmetar", wind: int | None = None,
       kt: int | None = None, gust: int | None = None) -> Reading:  # fmt: skip
    return Reading(T0 - timedelta(minutes=minutes_before), f, src, wind, kt, gust)


# ---------------------------------------------------------------- geometry (known pairs)


@pytest.mark.parametrize(
    ("a", "b", "km", "brg", "pt"),
    [
        # NWS coordinates; distance and bearing checked against the research tool's output
        ((32.89743, -97.02196), (32.84711, -96.85177), 16.9, 110, "ESE"),  # KDFW -> KDAL
        ((40.77898, -73.96925), (40.77945, -73.88027), 7.5, 89, "E"),  # KNYC -> KLGA
        ((41.78600, -87.75200), (41.96019, -87.93162), 24.7, 323, "NW"),  # KMDW -> KORD
    ],
)
def test_distance_and_bearing_known_pairs(
    a: tuple[float, float], b: tuple[float, float], km: float, brg: int, pt: str
) -> None:
    assert distance_km(*a, *b) == pytest.approx(km, abs=0.6)
    assert bearing_deg(*a, *b) == pytest.approx(brg, abs=2)
    assert compass(bearing_deg(*a, *b)) == pt


def test_compass_and_angles_wrap_across_north() -> None:
    assert compass(0) == "N" and compass(359) == "N" and compass(11.3) == "NNE"  # noqa: PT018
    assert angle_diff(350, 20) == 30
    assert angle_diff(10, 190) == 180


# ---------------------------------------------------------------- 30-minute change


def test_change_exactly_30_min_ago() -> None:
    ch = change_30min([at(30, 60.8), at(0, 52.7)])
    assert ch is not None
    assert ch.f == pytest.approx(-8.1)
    assert ch.f_rounded == -8
    assert ch.minutes == 30


def test_change_only_22_or_only_38_min_ago_is_used() -> None:
    assert change_30min([at(22, 60.0), at(0, 62.0)]).minutes == 22  # type: ignore[union-attr]
    assert change_30min([at(38, 60.0), at(0, 62.0)]).minutes == 38  # type: ignore[union-attr]


def test_closest_to_30_wins_and_a_tie_takes_the_older() -> None:
    ch = change_30min([at(38, 50.0), at(25, 55.0), at(0, 60.0)])
    assert ch is not None and ch.minutes == 25  # noqa: PT018 - |25-30| < |38-30|
    tie = change_30min([at(35, 50.0), at(25, 55.0), at(0, 60.0)])
    assert tie is not None and tie.minutes == 35  # noqa: PT018


def test_no_reading_in_the_window_is_none() -> None:
    assert change_30min([at(15, 60.0), at(45, 58.0), at(0, 62.0)]) is None
    assert change_30min([at(0, 62.0)]) is None
    assert change_30min([]) is None


def test_mixed_metar_and_5_minute_sources() -> None:
    # latest is a 5-minute reading, the one 30 min before is an hourly METAR (tenths, exact °F)
    rs = [at(30, 71.06, "metar"), at(10, 70.0, "hfmetar"), at(0, 69.8, "hfmetar")]
    ch = change_30min(rs)
    assert ch is not None and ch.earlier.source == "metar"  # noqa: PT018
    assert ch.f == pytest.approx(-1.26)
    assert ch.f_rounded == -1
    # a METAR newer than the newest 5-minute reading is the latest
    assert latest([at(5, 70.0, "hfmetar"), at(2, 69.98, "speci")]).source == "speci"  # type: ignore[union-attr]


def test_rounding_of_the_difference_is_nws_style() -> None:
    assert change_30min([at(30, 60.0), at(0, 51.5)]).f_rounded == -8  # type: ignore[union-attr]
    assert change_30min([at(30, 51.5), at(0, 60.0)]).f_rounded == 9  # type: ignore[union-attr]


# ---------------------------------------------------------------- upwind


def test_upwind_edges_and_wrap() -> None:
    # wind from 320° → upwind bearings 275..5
    assert is_upwind(275, 320) and is_upwind(5, 320)  # noqa: PT018 - exactly ±45° counts
    assert not is_upwind(274, 320) and not is_upwind(6, 320)  # noqa: PT018
    # wind 350° vs a neighbour at bearing 20° (30° apart across north)
    assert is_upwind(20, 350)
    assert not is_upwind(20, None)


NB = [Neighbour("KDTO", 38.0, 330), Neighbour("KDAL", 16.3, 110), Neighbour("KADS", 19.2, 15),
      Neighbour("KGPM", 22.2, 225)]  # fmt: skip


def test_order_upwind_first_then_distance() -> None:
    o = order_neighbours(NB, wind_dir=350, wind_kt=14)
    assert o.upwind == {"KDTO", "KADS"}
    assert o.order == ["KADS", "KDTO", "KDAL", "KGPM"]
    assert o.basis == "wind" and o.note is None  # noqa: PT018


@pytest.mark.parametrize(
    ("d", "kt", "vrb", "basis", "note"),
    [
        (None, 0, False, "calm", "wind calm: sorted by distance"),
        (None, 4, True, "variable", "wind variable: sorted by distance"),
        (None, None, False, "missing", "no wind reading: sorted by distance"),
    ],
)
def test_calm_variable_missing_sort_by_distance(
    d: int | None, kt: int | None, vrb: bool, basis: str, note: str
) -> None:
    o = order_neighbours(NB, d, kt, variable=vrb)
    assert o.order == ["KDAL", "KADS", "KGPM", "KDTO"]
    assert o.upwind == set()
    assert (o.basis, o.note) == (basis, note)


# ---------------------------------------------------------------- notice


DTO = Neighbour("KDTO", 37.4, 330)


def test_notice_on_a_drop_with_the_wind_turning() -> None:
    rs = [at(30, 70.0, wind=180, kt=8), at(0, 61.0, wind=10, kt=22, gust=31)]
    text = upwind_notice("KDFW", DTO, rs)
    assert text == ("KDTO dropped 9° in 30 min with the wind turning north (010° 22G31 kt). "
                    "It is 37 km upwind of KDFW.")  # fmt: skip


def test_notice_on_a_drop_alone_and_on_a_wind_shift_alone() -> None:
    drop = upwind_notice("KDFW", DTO, [at(30, 70.0, wind=200, kt=6), at(0, 64.4, wind=210, kt=7)])
    assert drop is not None and drop.startswith("KDTO dropped 6° in 30 min (210° 7 kt).")  # noqa: PT018
    shift = upwind_notice("KDFW", DTO, [at(30, 70.0, wind=180, kt=9), at(0, 69.0, wind=260, kt=12)])
    assert shift is not None and shift.startswith("KDTO's wind turned from 180° to west")  # noqa: PT018


@pytest.mark.parametrize(
    "rs",
    [
        [at(30, 70.0, wind=180, kt=8), at(0, 65.1, wind=200, kt=8)],  # dropped 4.9 °F only
        [at(30, 70.0, wind=180, kt=8), at(0, 69.0, wind=250, kt=9)],  # 70° turn but 9 kt
        [at(30, 70.0, wind=180, kt=12), at(0, 69.0, wind=230, kt=12)],  # 50° turn
        [at(50, 75.0, wind=180, kt=12), at(0, 60.0, wind=10, kt=20)],  # nothing 20-40 min back
    ],
)
def test_no_notice_below_the_thresholds(rs: list[Reading]) -> None:
    assert upwind_notice("KDFW", DTO, rs) is None


def test_notice_wording_states_facts_only() -> None:
    text = upwind_notice("KDFW", DTO, [at(30, 70.0, wind=180, kt=8), at(0, 61.0, wind=10, kt=22)])
    assert text is not None
    words = text.lower().replace(".", " ").replace(",", " ").split()
    assert not any(w in words for w in FORBIDDEN_WORDS)
