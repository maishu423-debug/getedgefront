"""v3 Phase 13 Premium charts: pure calculations over a small hand-made history."""

from __future__ import annotations

from datetime import date, timedelta

from edgefront_core.climate_charts import (
    Day,
    Normal,
    calendar,
    glance,
    how_often,
    last_month,
    month_by_month,
    warmest,
)

TODAY = date(2026, 12, 5)


def test_glance_records_are_from_earlier_years_only() -> None:
    hist = [
        Day(date(1990, 1, 2), 70, 20),
        Day(date(2010, 1, 2), 75, 30),
        Day(date(2026, 1, 2), 80, 15),
    ]
    normals = {(1, 2): Normal(55, 35)}
    g = glance(hist, normals, date(2026, 1, 1), date(2026, 1, 3))
    d2 = g.days[1]
    assert (d2.hi, d2.lo, d2.normal_hi, d2.record_hi, d2.record_lo) == (80, 15, 55, 75, 20)
    assert g.records_hi == [date(2026, 1, 2)]  # 80 beats 75
    assert g.records_lo == [date(2026, 1, 2)]  # 15 beats 20
    assert g.mean_departure_hi == 25.0  # only Jan 2 has a high and a normal
    assert (g.warmer_both, g.colder_both) == (0, 0)  # high above normal, low below: neither
    assert g.days[0].hi is None  # a day with no data stays empty, never filled in


def test_glance_warmer_and_colder_on_both() -> None:
    hist = [Day(date(2026, 3, 1), 70, 50), Day(date(2026, 3, 2), 40, 20)]
    normals = {(3, 1): Normal(60, 40), (3, 2): Normal(60, 40)}
    g = glance(hist, normals, date(2026, 3, 1), date(2026, 3, 2))
    assert (g.warmer_both, g.colder_both) == (1, 1)
    assert g.records_hi == []  # no earlier year: no record to beat


def test_how_often_window_years_bins_threshold() -> None:
    hist = [
        Day(date(1990, 12, 5), 99, None),  # before 1991: left out
        Day(date(2000, 12, 5), 60, None),
        Day(date(2001, 11, 28), 61, None),  # 7 days before: in
        Day(date(2002, 11, 27), 90, None),  # 8 days before: out
        Day(date(2003, 12, 12), 71, None),  # 7 days after: in
        Day(date(2026, 12, 4), 50, None),  # this year: out
    ]
    h = how_often(hist, TODAY, threshold_f=71)
    assert (h.first_year, h.last_year, h.days) == (1991, 2025, 3)
    assert h.bins == [(60, 2), (62, 0), (64, 0), (66, 0), (68, 0), (70, 1)]
    assert (h.threshold_f, h.at_or_above, h.most_common) == (70, 1, 60)  # 71 is in the 70-71 range
    assert (h.window_start, h.window_end) == ((11, 28), (12, 12))


def test_warmest_complete_months_and_so_far_rank() -> None:
    hist = []
    for y, base in [(2020, 60), (2021, 65), (2022, 55)]:
        hist += [Day(date(y, 12, d), base, None) for d in range(1, 32)]
    hist += [Day(date(2023, 12, d), 90, None) for d in range(1, 10)]  # incomplete: not ranked
    hist += [Day(date(2026, 12, d), 62, None) for d in range(1, 4)]
    w = warmest(hist, TODAY)
    assert w.top == [(2021, 65.0), (2020, 60.0), (2022, 55.0)]
    assert (w.since, w.so_far_days, w.so_far_avg, w.so_far_rank) == (2020, 3, 62.0, 2)


def test_month_by_month_and_partial_month() -> None:
    normals = {(11, d): Normal(70, 50) for d in range(1, 31)} | {
        (12, d): Normal(60, 40) for d in range(1, 32)
    }
    hist = [Day(date(2026, 11, d), 72, None) for d in range(1, 31)] + [
        Day(date(2026, 12, 1), 50, None)
    ]
    rows = month_by_month(hist, normals, date(2026, 11, 1), date(2026, 12, 5), TODAY)
    assert [(r.month, r.normal_avg_hi, r.avg_hi, r.days, r.partial) for r in rows] == [
        (11, 70.0, 72.0, 30, False),
        (12, 60.0, 50.0, 1, True),
    ]


def test_calendar_is_last_complete_month() -> None:
    assert last_month(TODAY) == (date(2026, 11, 1), date(2026, 11, 30))
    assert last_month(date(2026, 1, 3)) == (date(2025, 12, 1), date(2025, 12, 31))
    normals = {(11, 1): Normal(70, 50)}
    cal = calendar([Day(date(2026, 11, 1), 66, None)], normals, TODAY)
    assert len(cal) == 30
    assert (cal[0].hi, cal[0].normal_hi, cal[0].diff) == (66, 70, -4)
    assert (cal[1].hi, cal[1].diff) == (None, None)


def test_how_often_empty_history() -> None:
    h = how_often([], TODAY, None)
    assert (h.bins, h.days, h.most_common, h.at_or_above) == ([], 0, None, 0)


def test_glance_leap_day() -> None:
    hist = [Day(date(2024, 2, 29), 70, 40)]
    g = glance(hist, {}, date(2028, 2, 28), date(2028, 3, 1))
    assert [x.record_hi for x in g.days] == [None, 70, None]
    assert g.days[1].d == date(2028, 2, 28) + timedelta(days=1)
