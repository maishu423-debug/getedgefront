"""v3 Phase 14: forecast picking, accuracy scores, typical time of the high, NBM period dates."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from edgefront_core.forecast_stats import (
    MIN_DAYS,
    Fc,
    Obs,
    accuracy,
    nbm_period_date,
    pick_forecasts,
    score,
    typical_high_time,
)

TODAY = date(2026, 12, 5)


def fc(issued: datetime, target: date, v: float, src: str = "gfs", kind: str = "high") -> Fc:
    issue_day = (issued - timedelta(hours=6)).date()  # CST
    return Fc(src, issued, issue_day, target, kind, v, (target - issue_day).days)


def test_pick_the_latest_by_12z_of_the_issue_day() -> None:
    d = date(2026, 12, 3)
    rows = [
        fc(datetime(2026, 12, 3, 6, tzinfo=UTC), date(2026, 12, 4), 60),
        fc(datetime(2026, 12, 3, 12, tzinfo=UTC), date(2026, 12, 4), 61),  # the one
        fc(datetime(2026, 12, 3, 18, tzinfo=UTC), date(2026, 12, 4), 62),  # after 12Z: skipped
        fc(datetime(2026, 12, 4, 3, tzinfo=UTC), date(2026, 12, 4), 63),  # evening of Dec 3 CST
    ]
    got = pick_forecasts(rows)
    assert [(f.value_f, f.issue_day, f.lead_days) for f in got] == [(61, d, 1)]


def test_score_needs_min_days() -> None:
    few = [(70.0, 68, "cli")] * (MIN_DAYS - 1)
    assert score(few).bias is None
    assert score(few).days == MIN_DAYS - 1
    pairs = [(70.0, 68, "cli")] * 5 + [(66.0, 68, "acis")] * 5
    sc = score(pairs)
    assert (sc.days, sc.cli_days, sc.bias, sc.mae) == (10, 5, 0.0, 2.0)


def test_accuracy_windows_leads_and_observed_source() -> None:
    fcs, obs = [], {}
    for k in range(1, 41):  # 40 days, lead 1, always 2 °F too warm
        t = TODAY - timedelta(days=k)
        fcs.append(
            fc(
                datetime.combine(t - timedelta(days=1), datetime.min.time(), tzinfo=UTC)
                + timedelta(hours=12),
                t,
                72,
            )
        )
        obs[t] = Obs(70, 50, "cli" if k <= 12 else "acis")
    fcs.append(fc(datetime(2026, 12, 4, 12, tzinfo=UTC), TODAY, 99))  # today: not verified yet
    (row,) = accuracy(fcs, obs, TODAY)
    assert (row.source, row.lead_days, row.kind) == ("gfs", 1, "high")
    assert (row.last30.days, row.last30.cli_days, row.last30.bias, row.last30.mae) == (
        30,
        12,
        2.0,
        2.0,
    )
    assert (row.last90.days, row.last90.bias) == (40, 2.0)


def test_typical_time_of_the_high() -> None:
    t = typical_high_time(["15:40", "14:53", "16:10", "15:00", "15:20", "13:55", "15:45"], 12)
    assert (t.days, t.median_local, t.range_local) == (7, "15:20", ("14:56", "15:42"))
    assert typical_high_time(["15:00"] * 6, 12).median_local is None  # too few days


def test_nbm_period_dates_in_local_standard_time() -> None:
    cst = timedelta(hours=-6)
    # max period ends 00Z Dec 7 = 6 PM CST Dec 6: Dec 6's daytime max
    assert nbm_period_date(datetime(2026, 12, 7, 0, tzinfo=UTC), "max", cst) == date(2026, 12, 6)
    # min period ends 12Z Dec 7 = 6 AM CST Dec 7: Dec 7's morning min
    assert nbm_period_date(datetime(2026, 12, 7, 12, tzinfo=UTC), "min", cst) == date(2026, 12, 7)
    pst = timedelta(hours=-8)
    assert nbm_period_date(datetime(2026, 12, 7, 0, tzinfo=UTC), "max", pst) == date(2026, 12, 6)
