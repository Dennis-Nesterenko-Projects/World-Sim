"""Tests for the ten-year run + planning milestone.

No test runs 3,600 days: a full 10-year test in the suite
would make the suite unusable, and that is stated plainly
here and in run_ten_year.py.  These tests cover the period
logic on short runs and on synthetic snapshots.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from runners.run_ten_year import Refs, check_thresholds, snapshot


def _world(days=5):
    from world_sim.towns_capital import TownsCapitalWorld
    w = TownsCapitalWorld(seed=20261024, expansion_mode="population_growth",
                          capital_town=TOWN_IRON)
    for d in range(1, days + 1):
        if d == 22:
            try:
                w.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        w.step()
    return w


def test_snapshot_recomputes_from_records():
    w = _world(5)
    snap = snapshot(w, Refs(w))
    # Population identity: demographics total is the sum of cohort
    # counts plus births minus deaths is checked by the demographics
    # layer itself; here the snapshot must agree with the layer's
    # own total, not invent one.
    demo = Refs(w).get("DemographicsWorld")
    assert snap["population"] == demo.total_population
    assert snap["operations"] == len(w.cw.operations)
    # Capital-pool replacement: the snapshot "capital" is the
    # cumulative sponsor-paid total.
    _paid = sum(float(r.amount) for r in w.cw.sponsor_decisions
                if r.decision_kind in ("daily", "seed", "premises",
                                       "subsidy", "topup"))
    assert snap["capital"] == _paid
    assert snap["settlements"] == w.totals()["settlements_operating"]


def test_threshold_first_occurrence_recorded_once():
    thresholds = {}
    base = {"day": 10, "patents_expired": 0, "counties_promoted": 0,
            "bank_resolutions": 0, "pension_balance": 100.0, "welfare_balance": 100.0,
            "income_balance": 100.0, "fire_funds": 100.0, "ecology_collapsed": 0,
            "labour_shortage": 0.0, "academia_stage": 4, "economy_dissolutions": 0,
            "care_closed": 0, "hospital_turned_away": 0.0, "religion_merges": 0,
            "religion_dissolutions": 0, "landlord_sales": 0, "unemployment_expired": 0.0,
            "debt_defaults": 0}
    check_thresholds(base, thresholds)
    assert thresholds == {}
    later = dict(base, day=42, patents_expired=1, counties_promoted=1)
    check_thresholds(later, thresholds)
    assert thresholds["patent_expiry"] == 42
    assert thresholds["county_promotion"] == 42
    even_later = dict(later, day=90, patents_expired=5)
    check_thresholds(even_later, thresholds)
    assert thresholds["patent_expiry"] == 42  # first occurrence, not latest


def test_threshold_still_zero_is_not_filled():
    thresholds = {}
    snap = {"day": 360, "patents_expired": 0, "counties_promoted": 0,
            "bank_resolutions": 0, "pension_balance": 100.0, "welfare_balance": 100.0,
            "income_balance": 100.0, "fire_funds": 100.0, "ecology_collapsed": 0,
            "labour_shortage": 0.0, "academia_stage": 4, "economy_dissolutions": 0,
            "care_closed": 0, "hospital_turned_away": 0.0, "religion_merges": 0,
            "religion_dissolutions": 0, "landlord_sales": 0, "unemployment_expired": 0.0,
            "debt_defaults": 0}
    check_thresholds(snap, thresholds)
    assert "patent_expiry" not in thresholds
    assert "county_promotion" not in thresholds


def test_fund_exhaustion_threshold_uses_any_fund():
    thresholds = {}
    snap = {"day": 77, "patents_expired": 0, "counties_promoted": 0,
            "bank_resolutions": 0, "pension_balance": 100.0, "welfare_balance": -1.0,
            "income_balance": 100.0, "fire_funds": 100.0, "ecology_collapsed": 0,
            "labour_shortage": 0.0, "academia_stage": 4, "economy_dissolutions": 0,
            "care_closed": 0, "hospital_turned_away": 0.0, "religion_merges": 0,
            "religion_dissolutions": 0, "landlord_sales": 0, "unemployment_expired": 0.0,
            "debt_defaults": 0}
    check_thresholds(snap, thresholds)
    assert thresholds["fund_exhaustion"] == 77


def test_unformed_fund_zero_balance_is_not_exhaustion():
    # Day-1 artefact guard: unformed funds read $0.00, which is
    # not an exhaustion; only a negative balance counts.
    thresholds = {}
    snap = {"day": 1, "patents_expired": 0, "counties_promoted": 0,
            "bank_resolutions": 0, "pension_balance": 0.0, "welfare_balance": 0.0,
            "income_balance": 0.0, "fire_funds": 0.0, "ecology_collapsed": 0,
            "labour_shortage": 0.0, "academia_stage": 0, "economy_dissolutions": 0,
            "care_closed": 0, "hospital_turned_away": 0.0, "religion_merges": 0,
            "religion_dissolutions": 0, "landlord_sales": 0, "unemployment_expired": 0.0,
            "debt_defaults": 0}
    check_thresholds(snap, thresholds)
    assert "fund_exhaustion" not in thresholds


def test_year_boundary_snapshot_is_reproducible():
    # Two identical short runs give identical snapshots: the
    # period-snapshot logic must not depend on run history
    # beyond the layers' own records.
    w1, w2 = _world(5), _world(5)
    s1, s2 = snapshot(w1, Refs(w1)), snapshot(w2, Refs(w2))
    for key in ("population", "operations", "capital", "academia_stage",
                "pension_balance", "food_stock", "register_cases"):
        assert s1[key] == s2[key]
