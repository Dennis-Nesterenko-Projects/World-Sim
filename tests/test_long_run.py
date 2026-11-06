"""Tests for the long-run harness (period export only).

No test runs 360 days in the suite, and no test runs
3,600 days: a full 10-year test would make the suite
unusable, and that is stated plainly here and in
run_long_run.py.  The 360-day diagnostic is the main
agent's re-measurement, not a suite test.

The harness-vs-control test runs two 75-day runs:
the harness (monthly aggregates from light_sample) and
a control (daily year_snapshot, the independent full-
snapshot path, aggregated to monthly means/ends).
Money must match to the cent and counts exactly, up
to a 0.011 tolerance that covers float rounding only.
A harness difference is a bug, not a rule change, since
the sim itself is not changed by the harness.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from runners.run_long_run import (
    MONTHLY_KEYS,
    Refs,
    check_thresholds,
    identity_at_year,
    light_sample,
    run_long_run,
    year_snapshot,
)


def _step_world(days):
    # BailPrisonWorld is the current top world: it takes seed
    # only, and its MigrationSettlementWorld base defaults to
    # expansion_mode="population_growth" and capital_town=
    # "the iron town" (the harness's fixed config).
    from world_sim.bail_prison import BailPrisonWorld
    world = BailPrisonWorld(seed=20261024)
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
    return world


def _read_csv(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def test_period_export_file_count_short_run(tmp_path):
    result = run_long_run(31, tmp_path / "out", progress_path=tmp_path / "progress.log",
                          verbose=False)
    files = result["files"]
    # Period files only: monthly + threshold + identity +
    # run summary.  No daily files, no per-entity files.
    assert files == ["IdentitySeries.csv", "MonthlyAggregates.csv",
                     "RunSummary.md", "ThresholdLog.csv"]
    monthly = _read_csv(tmp_path / "out" / "MonthlyAggregates.csv")
    assert len(monthly) == 2  # 1 full month + 1 partial month
    assert monthly[0]["days_in_month"] == "30"
    assert monthly[0]["partial"] == "no"
    assert monthly[1]["days_in_month"] == "1"
    assert monthly[1]["partial"] == "yes"
    assert not list((tmp_path / "out").glob("Day_*.md"))
    assert not list((tmp_path / "out").glob("Year_*.md"))  # no year boundary in 31 days
    progress = (tmp_path / "progress.log").read_text()
    assert "RUN START" in progress
    assert "MONTH day 30" in progress
    assert "RUN END" in progress


def test_monthly_aggregates_match_daily_snapshot_control(tmp_path):
    # Harness run.
    harness = run_long_run(75, tmp_path / "harness", progress_path=tmp_path / "prog.log",
                           verbose=False)
    harness_months = harness["monthly_rows"]
    assert len(harness_months) == 3  # 30 + 30 + 15 partial
    # Control run: daily full snapshot, aggregated monthly.
    world = _step_world(0)
    # _step_world(0) gives a day-0 world; step day by day
    # here so the snapshot is taken after each step, exactly
    # as the harness samples after its step.
    from world_sim.bail_prison import BailPrisonWorld
    world = BailPrisonWorld(seed=20261024)
    refs = Refs(world)
    control_months = []
    sums = {k: 0.0 for k in MONTHLY_KEYS}
    count = 0
    last = None
    for day in range(1, 76):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
        snap = year_snapshot(world, refs)
        for k in MONTHLY_KEYS:
            sums[k] += float(snap.get(k, 0.0))
        count += 1
        last = snap
        if day % 30 == 0 or day == 75:
            row = {}
            for k in MONTHLY_KEYS:
                row[f"{k}_mean"] = sums[k] / max(1, count)
                row[f"{k}_end"] = float(last.get(k, 0.0))
            control_months.append(row)
            sums = {k: 0.0 for k in MONTHLY_KEYS}
            count = 0
    assert len(control_months) == len(harness_months) == 3
    for hm, cm in zip(harness_months, control_months):
        for k in MONTHLY_KEYS:
            for suffix in ("_mean", "_end"):
                hv = float(hm[f"{k}{suffix}"])
                cv = float(cm[f"{k}{suffix}"])
                assert abs(hv - cv) <= 0.011, \
                    f"{k}{suffix}: harness {hv} != control {cv}"


def test_year_boundary_identity_series_present(tmp_path):
    world = _step_world(5)
    refs = Refs(world)
    integ = refs.get("IntegrationWorld")
    initial = 0.0
    if integ is not None:
        try:
            initial = float(integ.totals().get("trade_stock_total", 0.0))
        except Exception:
            initial = 0.0
    # Note: initial here is the day-5 stock, not day-0, so
    # the graduates-minus-trade-change value in this test
    # is not the run value; the test checks the series
    # SHAPE and the identities that do not depend on the
    # baseline (demographics gap, float diff, labour diff).
    row = identity_at_year(world, refs, initial)
    for key in ("demographics_gap", "fund_max_discrepancy",
                "deaths_attributed_minus_all_cause",
                "graduates_minus_trade_change",
                "labour_claims_minus_supply",
                "capital_per_operation", "capital_per_capita",
                "float_forward", "float_reverse", "float_diff"):
        assert key in row
    # Demographics gap must be small (cohort arithmetic),
    # and forward/reverse float sums must agree closely.
    assert abs(row["demographics_gap"]) < 2.0
    assert abs(row["float_diff"]) < 1e-6
    # Attributed deaths sum to all-cause by construction.
    assert abs(row["deaths_attributed_minus_all_cause"]) < 1e-6


def test_ecosystem_collapse_log_carries_town_and_type(tmp_path):
    result = run_long_run(5, tmp_path / "out", progress_path=tmp_path / "prog.log",
                          verbose=False, _force_collapse=(TOWN_IRON, "forest"))
    log = _read_csv(tmp_path / "out" / "ThresholdLog.csv")
    events = [r for r in log if r["name"] == "ecosystem_collapse_event"]
    assert len(events) == 1
    assert events[0]["town"] == TOWN_IRON
    assert events[0]["type"] == "forest"
    assert events[0]["day"] == "1"
    families = [r for r in log if r["name"] == "ecosystem_collapse"]
    assert len(families) == 1
    assert families[0]["town"] == TOWN_IRON
    assert families[0]["type"] == "forest"
    # Still-0 families are present as rows, not omitted.
    still = [r for r in log if r["status"] == "still-0"]
    assert still, "still-0 threshold families must be reported, not omitted"
    assert any(r["name"] == "patent_expiry" for r in still)


def test_threshold_first_crossing_recorded_once():
    thresholds = {}
    log = []
    sample = {"debt_defaults": 0.0, "labour_shortage": 0.0,
              "unemployment_expired": 0.0, "patents_expired": 0,
              "counties_promoted": 0.0, "bank_resolutions": 0,
              "economy_dissolutions": 0, "pension_balance": 100.0,
              "unemployment_balance": 100.0, "welfare_balance": 100.0,
              "income_balance": 100.0, "fire_funds": 100.0,
              "care_closed": 0, "hospital_turned_away": 0.0,
              "religion_merges": 0.0, "religion_dissolutions": 0.0,
              "landlord_sales": 0, "academia_stage": 4.0}
    from unittest.mock import MagicMock
    new = check_thresholds(sample, 10, thresholds, log, MagicMock(), MagicMock(),
                           set(), {}, 4.0)
    assert new == [] and thresholds == {}
    later = dict(sample, patents_expired=1, academia_stage=4.0)
    new = check_thresholds(later, 42, thresholds, log, MagicMock(), MagicMock(),
                           set(), {}, 4.0)
    assert thresholds["patent_expiry"]["day"] == 42
    even_later = dict(later, patents_expired=5)
    check_thresholds(even_later, 90, thresholds, log, MagicMock(), MagicMock(),
                     set(), {}, 4.0)
    assert thresholds["patent_expiry"]["day"] == 42  # first, not latest


def test_fund_exhaustion_uses_zero_with_recipients():
    thresholds = {}
    log = []
    from unittest.mock import MagicMock
    sample = {"debt_defaults": 0.0, "labour_shortage": 0.0,
              "unemployment_expired": 0.0, "patents_expired": 0,
              "counties_promoted": 0.0, "bank_resolutions": 0,
              "economy_dissolutions": 0, "pension_balance": 0.0,
              "unemployment_balance": 0.0, "welfare_balance": 0.0,
              "income_balance": 0.0, "fire_funds": 0.0,
              "care_closed": 0, "hospital_turned_away": 0.0,
              "religion_merges": 0.0, "religion_dissolutions": 0.0,
              "landlord_sales": 0, "academia_stage": 0.0}
    check_thresholds(sample, 1, thresholds, log, MagicMock(), MagicMock(),
                     set(), {}, 0.0)
    assert "fund_exhaustion" not in thresholds
    exhausted = dict(sample, welfare_balance=0.0, welfare_recipients=3)
    check_thresholds(exhausted, 77, thresholds, log, MagicMock(), MagicMock(),
                     set(), {}, 0.0)
    assert thresholds["fund_exhaustion"]["day"] == 77
    assert thresholds["fund_exhaustion"]["identity"] == "fund=welfare"
    silent = {}
    neg = dict(sample, welfare_balance=-1.0)
    check_thresholds(neg, 90, silent, log, MagicMock(), MagicMock(),
                     set(), {}, 0.0)
    assert "fund_exhaustion" not in silent


def test_light_sample_keys_complete():
    world = _step_world(3)
    refs = Refs(world)
    sample = light_sample(world, refs)
    assert list(sample.keys()) == MONTHLY_KEYS
    assert sample["population"] > 27000.0
    assert sample["operations"] >= 0.0
