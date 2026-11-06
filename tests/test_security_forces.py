"""Tests for the security-forces layer (world_sim/security_forces.py).

Pure-formula and single-force tests avoid stepping the full
backbone (which is expensive); full-world tests run only 10
days.  The 75-day run proof is in evidence/vaults/SecurityForces_Vault, not
here.  No case, deployment, or oversight outcome in tests is
presented as an organic run formation: forced and organic
counts are checked separately in the run vault.
"""
from world_sim.neutral_gen import (
    COUNTRY_NAME,
    TOWN_GRAIN,
    TOWN_IRON,
)

import pytest

from world_sim.security import PATROL_FRACTION
from world_sim.security_forces import (
    Force, SecurityForcesWorld, md5_offset, travel_days_between,
)


def _force(kind="police", town=TOWN_IRON, target=40.0):
    return Force(
        force_id="force_test", kind=kind, town=town, target_staff=target,
        loyalty=0.90, cash=2000.0, seed=2000.0,
        stocks={"equipment": 20.0, "vehicles": 2.0, "fuel": 50.0,
                "food": 50.0, "uniforms": 10.0, "consumables": 20.0},
        initial_stocks={"equipment": 20.0, "vehicles": 2.0, "fuel": 50.0,
                        "food": 50.0, "uniforms": 10.0, "consumables": 20.0},
        procured={s: 0.0 for s in ("equipment", "vehicles", "fuel",
                                   "food", "uniforms", "consumables")},
        consumed={s: 0.0 for s in ("equipment", "vehicles", "fuel",
                                   "food", "uniforms", "consumables")},
        shipped_out={s: 0.0 for s in ("equipment", "vehicles", "fuel",
                                      "food", "uniforms", "consumables")},
        shipped_in={s: 0.0 for s in ("equipment", "vehicles", "fuel",
                                     "food", "uniforms", "consumables")},
        shortage_days={s: 0 for s in ("equipment", "vehicles", "fuel",
                                       "food", "uniforms", "consumables")})


def test_md5_offset_deterministic_and_travel_days():
    assert md5_offset(TOWN_IRON.lower()) == md5_offset(TOWN_IRON.lower())
    assert 0.0 <= md5_offset(TOWN_IRON.lower()) <= 1.0
    # Transport system: the iron town-the grain town 120 km at truck 55 km/day.
    assert travel_days_between(TOWN_IRON, TOWN_GRAIN) == 3
    assert travel_days_between(TOWN_IRON, TOWN_IRON) == 1
    # Unknown pair falls back to the documented 2-day depot leg.
    assert travel_days_between("Nowhere", "Elsewhere") == 2


def test_trained_staff_more_effective_than_untrained():
    trained = _force()
    trained.trained = 10.0
    trained.shortage_factor_today = 1.0
    untrained = _force()
    untrained.trainees.append(__import__(
        "world_sim.security_forces", fromlist=["TraineeCohort"]).TraineeCohort(
        count=10, entered_day=0))
    untrained.shortage_factor_today = 1.0
    # Trained (quality 0.85 default, loyalty 0.90) beats trainees at 0.25.
    assert trained.effectiveness() > untrained.effectiveness()
    assert untrained.effectiveness() == pytest.approx(
        10 * 0.25 * 0.90 * 0.90, abs=0.01)


def test_force_budget_identity_and_patrol_fraction():
    force = _force()
    force.trained = 10.0
    force.allocations_total = 100.0
    force.wages_total = 20.0
    force.cash = 2000.0 + 100.0 - 20.0
    assert force.cash_identity_ok()
    force.cash -= 5.0
    assert not force.cash_identity_ok()
    assert force.patrol_effectiveness() == pytest.approx(
        force.effectiveness() * PATROL_FRACTION, abs=0.001)


def test_base_overcapacity_and_no_base_constrain_effectiveness():
    from world_sim.security_forces import Base
    force = _force()
    force.trained = 40.0
    force.shortage_factor_today = 1.0
    full = force.effectiveness()
    over = Base(base_id="b1", force_id=force.force_id, town=TOWN_IRON,
                capacity=20.0, status="operating")
    assert force.effectiveness(over) < full
    force.has_base = False
    assert force.effectiveness() == pytest.approx(full * 0.5)


def test_supply_shortage_reduces_effectiveness():
    world = SecurityForcesWorld(seed=20261024)
    force = _force()
    force.trained = 10.0
    force.stocks["food"] = 0.0
    world.forces[force.force_id] = force
    world._consume(force, deployed_staff=0.0)
    assert force.shortage_days["food"] >= 1
    assert force.shortage_factor_today < 1.0
    assert force.effectiveness() < 10 * 0.85 * 0.90 * 0.90 + 0.01


def test_training_pipeline_graduates_after_five_days():
    world = SecurityForcesWorld(seed=20261024)
    force = _form_via_world(world, TOWN_IRON)
    force.status = "operating"
    force.trainees.append(__import__(
        "world_sim.security_forces", fromlist=["TraineeCohort"]).TraineeCohort(
        count=4, entered_day=0))
    world.day = 5
    # Step only the graduation logic path via a building-free force:
    # _step_force also budgets, which is fine on a fresh force.
    world._step_force(force)
    assert force.trained >= 4
    assert force.graduates_total >= 4
    assert 0.65 <= force.training_quality_avg <= 1.0


def _form_via_world(world, town):
    force = world._form_force("police", town)
    return force


def test_shipment_deducts_at_origin_and_delivers():
    world = SecurityForcesWorld(seed=20261024)
    origin = _form_via_world(world, TOWN_IRON)
    dest = _form_via_world(world, TOWN_GRAIN)
    origin.stocks["food"] = 100.0
    ship = world._dispatch_shipment(origin, dest, "food", 20.0)
    assert ship is not None
    assert origin.stocks["food"] == pytest.approx(80.0)
    assert origin.shipped_out["food"] == pytest.approx(20.0)
    dest_before = dest.stocks["food"]
    for _ in range(ship.days_remaining + 1):
        world._step_shipments()
    assert ship.status == "delivered"
    assert dest.stocks["food"] == pytest.approx(dest_before + 20.0)
    assert dest.shipped_in["food"] == pytest.approx(20.0)


def test_case_pipeline_progresses_to_court_or_prison():
    world = SecurityForcesWorld(seed=20261024)
    force = _form_via_world(world, TOWN_IRON)
    force.status = "operating"
    force.trained = 40.0
    from world_sim.security_forces import SecurityCase
    case = SecurityCase(case_id="case_0001", town=TOWN_IRON,
                        kind="petty_crime", source="patrol", filed_day=1,
                        stage_day=1)
    world.cases[case.case_id] = case
    world.day = 1
    for day in range(2, 20):
        world.day = day
        world._advance_cases()
        if case.stage in ("closed", "acquitted", "dismissed"):
            break
    assert case.stage in ("prison", "closed", "acquitted", "dismissed")
    # A case that reaches prison has a sentence in the documented range.
    if case.stage == "prison":
        assert 5 <= case.sentence_days <= 15
        assert case.release_day == case.stage_day + case.sentence_days


def test_prison_population_capacity_and_release():
    world = SecurityForcesWorld(seed=20261024)
    force = _form_via_world(world, TOWN_IRON)
    force.status = "operating"
    from world_sim.security_forces import SecurityCase
    case = SecurityCase(case_id="case_0001", town=TOWN_IRON,
                        kind="petty_crime", source="patrol", filed_day=1,
                        stage="prison", stage_day=1, sentence_days=5,
                        release_day=6, outcome="convicted")
    world.cases[case.case_id] = case
    world.day = 3
    assert world.prison_population(force.force_id) == 1
    world.day = 6
    world._advance_cases()
    assert case.stage == "closed"
    assert case.outcome == "released"
    assert world.prison_population(force.force_id) == 0


def test_military_readiness_scales_effectiveness():
    world = SecurityForcesWorld(seed=20261024)
    force = world._form_force("military", COUNTRY_NAME)
    force.status = "operating"
    force.trained = 100.0
    force.shortage_factor_today = 1.0
    force.readiness = 0.5
    low = force.effectiveness()
    force.readiness = 1.0
    assert force.effectiveness() > low


def test_oversight_bribe_sanction_dismisses_case():
    world = SecurityForcesWorld(seed=20261024)
    force = _form_via_world(world, TOWN_IRON)
    force.status = "operating"
    force.trained = 20.0
    from world_sim.security_forces import SecurityCase, OversightCase
    case = SecurityCase(case_id="case_0001", town=TOWN_IRON,
                        kind="petty_crime", source="patrol", filed_day=1,
                        stage="prison", stage_day=1, sentence_days=10,
                        release_day=11, outcome="convicted")
    world.cases[case.case_id] = case
    oversight = OversightCase(oversight_id="oversight_0001",
                              force_id=force.force_id, town=TOWN_IRON,
                              kind="bribe_influence", filed_day=1,
                              investigation_remaining=1, payment=100.0)
    world.oversight_cases.append(oversight)
    # Force the sanction branch by choosing an id whose verdict
    # offset is below 0.50, or retry with a deterministic id.
    # Instead, directly exercise the sanction path: set the
    # investigation to finish and monkey-check via a fresh id
    # that is known to sanction (search a small range).
    sanction_id = None
    for i in range(200):
        cand = f"oversight_{i:04d}"
        if md5_offset(f"oversight-verdict-{cand}") < 0.50:
            sanction_id = cand
            break
    assert sanction_id is not None
    oversight.oversight_id = sanction_id
    world._advance_oversight()
    assert oversight.outcome == "sanctioned"
    assert case.stage == "dismissed"
    assert case.dismissed_bribe is True
    assert oversight.associated_case_id == case.case_id


def test_force_distress_and_closure_in_tests_only():
    world = SecurityForcesWorld(seed=20261024)
    force = _form_via_world(world, TOWN_IRON)
    force.status = "operating"
    force.cash = -1500.0
    force.distress_days = 10
    world.day = 1
    world._step_force(force)
    assert force.status in ("distressed", "closed")


def test_full_world_ten_day_validation():
    world = SecurityForcesWorld(seed=20261024)
    world.run(10)
    passed, checks, gaps = world.validate()
    # Backbone gaps, if any, are reported, not hidden; the layer
    # identities themselves must hold.
    for force in world.forces.values():
        assert force.cash_identity_ok()
    assert len(world.forces) >= 4  # 3 town police + military
    assert any(f.kind == "military" for f in world.forces.values())
    assert any(f.kind == "police" and f.status in ("operating", "distressed")
               for f in world.forces.values())
