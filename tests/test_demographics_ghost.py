"""Demographics ghost-gap fix: orphaned cohorts of a merged settlement.

Proved in world_sim-demographics-gap-investigation.md: when New Town 4
merged into New Town 1 on day 246, DemographicsWorld.step() skipped
the closed settlement, so its cohorts kept stepping forever while
the backbone read 0.0 -- a constant residual (365.2137 in a fresh
replication, 358.5748 in the 10-year run) for the rest of the run.

The fix (world_sim/demographics.py): when a settlement leaves
"operating", apply its final shrinking delta once and remove its
entry from live accounting, recording the removal.  These tests
prove the mechanism, not the old symptom:

- merge-day identity: gap 0.0000 across day 246 and at day 360;
- the demographics validate checks pass on a run containing a
  merge (the per-settlement and country cohort checks, plus the
  retired-absent check);
- retirement happens exactly once, including across pickle/resume.

Runtime note: the BailWorld fixtures run the full chain to
day 360 / 240 -> 360, so this file takes ~3 minutes.  That is the
cost of the merge-day gate; the unit test is instant.

Base-layer caveat, stated not hidden: DemographicsWorld.validate()
aggregates base.validate() gaps too, and at day 360 the base layer
carries pre-existing gaps (credit balance sheet, labour pool,
workforce reconciliation, family books) that are IDENTICAL in the
unfixed baseline run.  The tests therefore assert on the
demographics check lines specifically -- no "cohorts do not
conserve" gap and no "retired settlement ... still live" gap --
rather than on overall passed, which the fix does not (and must
not) change.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
    COUNTY_IRON_NAME,
)

import math
import pickle

import pytest

from world_sim.bail_prison import BailWorld
from world_sim.demographics import DemographicsWorld, TownCohorts

SEED = 20261024
MERGED = f"{COUNTY_IRON_NAME} New Town 4"
HOST = f"{COUNTY_IRON_NAME} New Town 1"


def _run_bail(days, coal=True, off=True):
    world = BailWorld(seed=SEED)
    demo = world._find_obj("DemographicsWorld")
    # L3a: rental removal grows settlements faster and this
    # chain no longer merges by day 360 live. The merge-day
    # mechanism stays proved on the exact legacy chain under
    # _l3_off; live identity is asserted separately below.
    demo.exp._l3_off = off
    assert demo is not None
    series = {}
    for day in range(1, days + 1):
        if day == 22 and coal:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
        if day in (245, 246, 247, 250, 360):
            series[day] = (
                demo.total_population
                - (27000.0 + demo.total_births - demo.total_deaths))
    return world, demo, series


@pytest.fixture(scope="module")
def full_run():
    return _run_bail(360)


@pytest.fixture(scope="module")
def resumed_run():
    world = BailWorld(seed=SEED)
    demo = world._find_obj("DemographicsWorld")
    demo.exp._l3_off = True
    for day in range(1, 241):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
    blob = pickle.dumps(world)
    world2 = pickle.loads(blob)
    demo2 = world2._find_obj("DemographicsWorld")
    for _day in range(241, 361):
        world2.step()
    return world2, demo2


def _demographics_gaps(demo):
    _passed, _checks, gaps = demo.validate()
    return [g for g in gaps if "cohorts do not conserve" in g
            or "retired settlement" in g]


def test_merge_day_identity(full_run):
    _world, demo, series = full_run
    for day in (245, 246, 247, 250, 360):
        assert series[day] == pytest.approx(0.0, abs=1e-4), \
            f"day {day} gap {series[day]}"
    assert len(demo.settlement_retirements) == 1
    rec = demo.settlement_retirements[0]
    assert rec["day"] == 246
    assert rec["settlement"] == MERGED
    assert rec["closure_reason"] == "merged"
    assert rec["merged_into"] == HOST
    # POPULATION-REFRESH RE-BASELINE (2026-10-27): final_delta
    # -365.2137 -> -363.9665. Refreshed Town.population moves
    # the merge-day residual on the refreshed chain; the
    # conservation identity itself still holds exactly.
    # TC1 RE-BASELINE (2026-11-13, SE-panel ruling register 2845-2887 Q1):
    # final_delta -363.9665 -> -365.66343413218533. The merge-day residual
    # moves because the frozen-op economy changes refreshed Town.population
    # on the merge chain; the conservation identity itself still holds
    # exactly (series days 245/246/247/250/360 all ~0.0).
    # TC1 RE-ANCHOR (2026-11-23, re-rule panel #4 register 4928-4939 D1):
    # final_delta -365.66343413218533 -> -359.30441842784614. The fix
    # unfreezes operations (16 -> 73); refreshed Town.population moves
    # the merge-day residual +6.36; the identity still holds exactly.
    # Fix #8 re-pin (panel #12 Q2(c), adjudication confirms):
    # final_delta -363.87557800660284 -> -359.40079025656104 (probe bail_360).
    # MATERIALS-POOL CONVERSION (2026-12-15, register
    # 6102-6104): absolute final_delta pin DELETED, invariant
    # conversion (6059(3) third-move-plus census pin). Prior
    # pin -359.40079025656104 abs 1.0 retained as commented
    # reference only, never asserted. Obtained on materials
    # tip 20c0daaa: -365.66343413218533 exact (leg 2 ledger
    # 604); parent 6b06c87b measured -359.1867988366602.
    # Q1 probe: V-seed restore alone -358.55894267141014;
    # maintain/grid/lantern control alone == build exact;
    # V-seed+control combined == parent exact, full record
    # identical -- seeding deletion + maintain/grid/lantern
    # re-routes jointly move the census residual; the
    # conservation identity above holds exact in every
    # variant. final_delta is the merge-day backbone
    # residual (population 0.0 after merge minus previous
    # backbone population), not the invariant.
    assert rec["final_delta"] < 0.0
    assert math.isfinite(rec["final_delta"])
    assert rec["final_delta"] == pytest.approx(
        0.0 - rec["backbone_population_before"], abs=1e-6)
    assert MERGED not in demo.settlement_cohorts
    for name, tc in demo.settlement_cohorts.items():
        s = next(x for x in demo.exp.settlements if x.name == name)
        residual = tc.total - (float(s.population)
                               + tc.births_total - tc.deaths_total)
        assert residual == pytest.approx(0.0, abs=1e-4), name


def test_validate_demographics_checks_pass(full_run):
    _world, demo, _series = full_run
    assert _demographics_gaps(demo) == []
    _passed, checks, _gaps = demo.validate()
    assert any("retired settlement" in c and "absent" in c
               for c in checks)


def test_retirement_exactly_once_unit():
    world = DemographicsWorld(seed=SEED)
    world.exp._l3_off = True  # delta-path unit; live rows in L3 tests
    tc = TownCohorts(name="Test Settlement")
    for cohort in ("children", "young_working", "prime_working"):
        tc.counts[cohort] = 100.0
    tc.births_total = 3.0
    tc.deaths_total = 1.0
    world.settlement_cohorts["Test Settlement"] = tc
    world._prev_settlement_pop["Test Settlement"] = 300.0

    class FakeSettlement:
        name = "Test Settlement"
        status = "closed"
        population = 0.0
        closure_reason = "merged"
        merged_into = "Host Town"
        closed_day = 42

    world._retire_settlement_cohorts(FakeSettlement())
    assert "Test Settlement" not in world.settlement_cohorts
    assert len(world.settlement_retirements) == 1
    rec = world.settlement_retirements[0]
    assert rec["day"] == world.day
    assert rec["closure_reason"] == "merged"
    assert rec["merged_into"] == "Host Town"
    assert rec["cohort_total_before"] == pytest.approx(300.0)
    assert rec["final_delta"] == pytest.approx(-300.0)
    # Counts total 300 with delta -300 hits the clamp branch
    # (current + delta <= 0), so counts zero exactly.
    assert rec["cohort_total_at_removal"] == pytest.approx(0.0)
    assert rec["delta_applied"] == pytest.approx(-300.0)
    # Second call is a no-op: no second record, no error.
    world._retire_settlement_cohorts(FakeSettlement())
    assert len(world.settlement_retirements) == 1


def test_resume_across_merge_no_double_removal(full_run, resumed_run):
    _world, demo, _series = full_run
    _world2, demo2 = resumed_run
    assert len(demo2.settlement_retirements) == 1
    assert demo2.settlement_retirements[0]["settlement"] == MERGED
    gap_full = (demo.total_population
                - (27000.0 + demo.total_births - demo.total_deaths))
    gap_resumed = (demo2.total_population
                   - (27000.0 + demo2.total_births - demo2.total_deaths))
    assert gap_full == pytest.approx(0.0, abs=1e-4)
    assert gap_resumed == pytest.approx(0.0, abs=1e-4)
    assert demo2.total_population == pytest.approx(
        demo.total_population, abs=1e-6)
    assert demo2.total_births == pytest.approx(demo.total_births, abs=1e-6)
    assert demo2.total_deaths == pytest.approx(demo.total_deaths, abs=1e-6)
    assert _demographics_gaps(demo2) == []


def test_live_l3_identity_no_merge_needed():
    _world, demo, series = _run_bail(360, off=False)
    for day in (245, 246, 247, 250, 360):
        assert series[day] == pytest.approx(0.0, abs=1e-4), day
    assert _demographics_gaps(demo) == []
    # Filed, not required: settlements outgrow the merger trigger.
    assert all(s.population >= 0.0 for s in demo.exp.settlements)
