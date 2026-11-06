"""Tests for the reporting ladder (world_sim/reporting.py).

All tests use synthetic DailyRecords with known cumulative
counters, so the expected period totals are arithmetic, not
run output.  One test runs the real reporting run's ladder
logic over a simulated 360-day set to prove a full year.
"""

from world_sim.reporting import (
    MONTH_DAYS, QUARTER_DAYS, YEAR_DAYS, DailyRecord, ReportingLadder,
    aggregate_from_subperiods, aggregate_period,
)


def _make_records(days, start=1, towns=("Alpha", "Beta")):
    """Cumulative counters grow by a fixed amount each day.

    passengers: +10/day country, +6 Alpha / +4 Beta.
    fares: +100/day.  Operations stock: 100 + day.
    """
    records = []
    pax = 0.0
    fares = 0.0
    pax_a = 0.0
    pax_b = 0.0
    for i, day in enumerate(range(start, start + days)):
        pax += 10.0
        fares += 100.0
        pax_a += 6.0
        pax_b += 4.0
        records.append(DailyRecord(
            day=day,
            cumulative={"passengers_delivered": pax, "fares_collected": fares},
            stocks={"operations": 100.0 + day},
            town_cumulative={
                "Alpha": {"passengers_delivered": pax_a},
                "Beta": {"passengers_delivered": pax_b},
            },
            town_stocks={"Alpha": {"operations": 60.0 + day},
                         "Beta": {"operations": 40.0 + day}},
            events=[f"Day {day}: test event"] if day == start else [],
        ))
    return records


def test_monthly_aggregation_equals_sum_of_days():
    records = _make_records(30)
    month = aggregate_period("monthly", 1, records)
    assert month.complete
    assert month.flows["passengers_delivered"] == 300.0
    assert month.flows["fares_collected"] == 3000.0
    assert month.gaps == []
    # Stocks are the last day's level, not a sum.
    assert month.stocks["operations"] == 130.0


def test_partial_month_is_labelled_partial_not_complete():
    records = _make_records(15)
    month = aggregate_period("monthly", 1, records)
    assert not month.complete
    assert month.flows["passengers_delivered"] == 150.0
    assert "partial" in month.label


def test_quarterly_equals_sum_of_months():
    ladder = ReportingLadder()
    for rec in _make_records(90):
        ladder.add(rec)
    months = ladder.periods("monthly")
    quarters = ladder.periods("quarterly")
    assert len(months) == 3 and len(quarters) == 1
    assert quarters[0].complete
    assert quarters[0].flows["passengers_delivered"] == 900.0
    rebuilt = aggregate_from_subperiods("quarterly", 1, months)
    assert rebuilt.flows["passengers_delivered"] == quarters[0].flows["passengers_delivered"]
    assert rebuilt.stocks["operations"] == quarters[0].stocks["operations"]
    assert ladder.cross_check() == []


def test_yearly_equals_sum_of_quarters_full_year_simulation():
    ladder = ReportingLadder()
    for rec in _make_records(YEAR_DAYS):
        ladder.add(rec)
    months = ladder.periods("monthly")
    quarters = ladder.periods("quarterly")
    years = ladder.periods("yearly")
    assert len(months) == 12
    assert len(quarters) == 4
    assert len(years) == 1
    assert years[0].complete
    assert years[0].flows["passengers_delivered"] == 3600.0
    assert years[0].flows["fares_collected"] == 36000.0
    rebuilt = aggregate_from_subperiods("yearly", 1, quarters)
    assert rebuilt.flows["passengers_delivered"] == years[0].flows["passengers_delivered"]
    assert ladder.cross_check() == []


def test_town_flows_sum_to_country():
    records = _make_records(30)
    month = aggregate_period("monthly", 1, records)
    total = sum(t["passengers_delivered"] for t in month.town_flows.values())
    assert total == month.flows["passengers_delivered"]
    assert month.gaps == []


def test_town_mismatch_is_reported_as_gap():
    records = _make_records(30)
    # Corrupt one town's cumulative so towns no longer sum to country.
    records[-1].town_cumulative["Alpha"]["passengers_delivered"] -= 5.0
    month = aggregate_period("monthly", 1, records)
    assert month.gaps, "a town/country mismatch must not be silent"


def test_trend_is_change_vs_previous_period():
    ladder = ReportingLadder()
    for rec in _make_records(60):
        ladder.add(rec)
    months = ladder.periods("monthly")
    assert months[0].flow_trend == {}
    assert months[1].flow_trend["passengers_delivered"] == 0.0  # steady rate
    assert months[1].stock_trend["operations"] == 30.0


def test_weekly_periods_cover_seven_days():
    ladder = ReportingLadder()
    for rec in _make_records(15):
        ladder.add(rec)
    weeks = ladder.periods("weekly")
    assert len(weeks) == 3
    assert weeks[0].complete and not weeks[-1].complete
    assert weeks[0].flows["passengers_delivered"] == 70.0


def test_records_must_be_consecutive():
    ladder = ReportingLadder()
    ladder.add(DailyRecord(day=1, cumulative={"x": 1.0}))
    try:
        ladder.add(DailyRecord(day=3, cumulative={"x": 2.0}))
    except ValueError:
        return
    raise AssertionError("non-consecutive daily records were accepted")


def test_notable_events_and_partial_quarter_from_75_days():
    ladder = ReportingLadder()
    for rec in _make_records(75):
        ladder.add(rec)
    months = ladder.periods("monthly")
    quarters = ladder.periods("quarterly")
    assert len(months) == 3
    assert months[0].complete and months[1].complete
    assert not months[2].complete  # 15 days only
    assert len(quarters) == 1 and not quarters[0].complete
    assert quarters[0].flows["passengers_delivered"] == 750.0
    assert months[0].notable_events == ["Day 1: test event"]


def test_full_run_ladder_reconciliation_on_synthetic_run():
    """End-to-end ladder shape for a 75-day run: no gaps when the
    input itself reconciles, and the cross-check passes."""
    ladder = ReportingLadder()
    for rec in _make_records(75):
        ladder.add(rec)
    all_periods = ladder.all_periods()
    assert all_periods["monthly"][0].gaps == []
    assert all_periods["quarterly"][0].gaps == []
    assert ladder.cross_check() == []
