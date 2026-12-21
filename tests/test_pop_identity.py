"""Population-identity trace tests (gaps-log:19863).

The LongRun vault gap (+358.57, constant years 1-10) was a merged
settlement's orphan cohorts: pre-fix, a settlement that left
"operating" kept its cohorts stepping while the backbone read 0.0
(commit 535a1b6; proved at full-chain scale in
tests/test_demographics_ghost.py, merge day 246).  These tests
prove the SAME mechanism at unit scale, through the step()
dispatch itself (the branch the ghost fix relies on), in seconds:

* test_step_dispatch_retires_closed_settlement: a settlement
  formed through step(), then closed through the real
  ExpansionWorld._close_settlement, is retired by the next
  step() with the identity gap at 0.0.
* test_retire_off_control_reproduces_jump: with retirement
  disabled (the runner's --retire-off control, monkeypatched
  here the same way), the same close leaves the orphan cohorts
  live and the gap jumps by exactly the settlement's backbone
  population at close -- naming the creating step and its size.

No new sim record is added by this lane, so no holder-rule
record is created here; the retirement record exercised is the
pre-existing settlement_retirements entry (holder: the named
settlement; the host / origins are named in the record).
"""
import pytest

from world_sim.demographics import DemographicsWorld
from world_sim.expansion import Settlement

SEED = 20261024
POP = 300.0


def _gap(demo):
    return (demo.total_population
            - (27000.0 + demo.total_births - demo.total_deaths))


def _world_with_settlement(off=False):
    """DemographicsWorld + one operating test settlement.

    The settlement's 300 people are moved in the backbone books
    too (world migrants_by_origin += 300, settlement
    migrants_by_origin = 300), so the backbone conserves:
    remaining + settlement == 27,000 exactly.
    """
    world = DemographicsWorld(seed=SEED)
    exp = world.exp
    exp._l3_off = off
    origin = exp._union_towns()[0]
    s = Settlement(
        settlement_id="test-settlement-1",
        name="Test Settlement",
        county_id="",
        county_name="",
        origins=(origin,),
        dominant_origin=origin,
        status="operating",
        population=POP if off else 0.0,
        migrants_by_origin={origin: POP} if off else {},
    )
    exp.settlements.append(s)
    if off:
        exp.migrants_by_origin[origin] = (
            exp.migrants_by_origin.get(origin, 0.0) + POP)
    else:
        # L3a live: people arrive on a flow row, so cohorts and
        # backbone cannot disagree by construction.
        exp._move_migrants(s, {origin: POP}, kind="initial")
    return world, exp, s, origin


def test_step_dispatch_retires_closed_settlement():
    world, exp, s, origin = _world_with_settlement()
    world.step()
    assert "Test Settlement" in world.settlement_cohorts
    assert _gap(world) == pytest.approx(0.0, abs=1e-4)
    pop_before_close = float(s.population)
    # L3b: no flat daily inflow and no food layer here, so the
    # settlement holds exactly the people its flow row brought.
    assert pop_before_close == POP
    # Births-refill: the close runs inside the next step, the way
    # the lifecycle actually calls it, after that morning's ingest
    # put day 1's natural change into the stock. Closing by hand
    # between steps would strand that increment in the cohorts --
    # an off-phase call, not the mechanism under test.
    tc = world.settlement_cohorts["Test Settlement"]
    live_at_close = POP + (tc.births_total - tc.deaths_total)
    s.gov_treasury = -6000.0
    s.lifecycle_distress_days = 29
    world.step()
    assert s.status == "closed"
    assert float(s.population) == 0.0
    returned = [r for r in exp.migration_flow if r["kind"] == "return"]
    assert sum(r["moved"] for r in returned) == pytest.approx(
        live_at_close, abs=1e-6)
    assert "Test Settlement" not in world.settlement_cohorts
    assert len(world.settlement_retirements) == 1
    rec = world.settlement_retirements[0]
    assert rec["settlement"] == "Test Settlement"
    assert rec["closure_reason"] == "treasury distress"
    assert rec["backbone_population_before"] == pytest.approx(
        pop_before_close, abs=1e-6)
    assert rec["final_delta"] == pytest.approx(
        -pop_before_close, abs=1e-6)
    assert _gap(world) == pytest.approx(0.0, abs=1e-4)
    assert abs(rec["cohort_total_at_removal"]) <= 1e-6
    assert rec["actual_moved"] == pytest.approx(live_at_close, abs=1e-6)


def test_retire_off_control_reproduces_jump():
    # The orphan jump is the legacy delta path; _l3_off keeps it.
    world, exp, s, _origin = _world_with_settlement(off=True)
    world.step()
    pop_before_close = float(s.population)
    exp._close_settlement(s, "treasury distress")
    # Diagnostic control only: disable the retirement step.
    world._retire_settlement_cohorts = lambda settlement: None
    world.step()
    # Orphan cohorts still live and still stepping.
    assert "Test Settlement" in world.settlement_cohorts
    assert len(world.settlement_retirements) == 0
    # Gap jumps by exactly the settlement's backbone population
    # at close (its cohort total minus its births-minus-deaths).
    assert _gap(world) == pytest.approx(pop_before_close, abs=1e-4)
    # And it stays constant: a second day adds nothing.
    world.step()
    assert _gap(world) == pytest.approx(pop_before_close, abs=1e-4)
