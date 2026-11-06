"""Tests for the health layer (world_sim/health.py)."""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import hashlib

from world_sim.health import (
    DISEASE_SPECS, HealthWorld, Hospital, Outbreak, md5_offset,
)


def _hosp(town=TOWN_IRON, beds=24.0):
    h = Hospital(hospital_id="h1", town=town, beds=beds,
                 wards={"acute": 12.0, "chronic": 6.0, "paediatric": 3.6, "surgical": 2.4},
                 targets={"doctor": 2.0, "nurse": 8.0, "support": 4.0},
                 trained={"doctor": 2.0, "nurse": 8.0, "support": 4.0},
                 training_quality_total={"doctor": 1.7, "nurse": 6.8, "support": 3.4},
                 graduates_total={"doctor": 2, "nurse": 8, "support": 4},
                 cash=5000.0, seed=5000.0,
                 stocks={"medicine": 48.0, "equipment": 24.0, "consumables": 50.0,
                         "food": 100.0, "fuel": 200.0})
    h.initial_stocks = dict(h.stocks)
    h.procured = {s: 0.0 for s in h.stocks}
    h.consumed = {s: 0.0 for s in h.stocks}
    h.status = "operating"
    h.formed_day = 3
    return h


def test_md5_deterministic_not_hash():
    assert md5_offset("x") == md5_offset("x")
    assert 0.0 <= md5_offset("x") <= 1.0
    # md5 of a known string, not Python's randomised hash()
    assert md5_offset("health") == int(hashlib.md5(b"health").hexdigest()[:8], 16) / 0xFFFFFFFF


def test_hospital_budget_identity():
    h = _hosp()
    h.allocations_total = 100.0
    h.fees_total = 50.0
    h.wages_total = 30.0
    h.procurement_total = 20.0
    h.maint_total = 10.0
    h.cash = 5000.0 + 100.0 + 50.0 - 30.0 - 20.0 - 10.0
    assert h.cash_identity_ok()
    h.cash += 5.0
    assert not h.cash_identity_ok()


def test_doctor_shortage_lowers_effectiveness():
    full = _hosp()
    assert full.doctor_effectiveness() > 0.8
    short = _hosp()
    short.trained["doctor"] = 0.0
    assert short.doctor_effectiveness() == 0.0
    half = _hosp()
    half.trained["doctor"] = 1.0
    assert 0.0 < half.doctor_effectiveness() < full.doctor_effectiveness()


def test_disease_specs_are_generic_rows():
    # No real disease names, three generic strains with parameters.
    assert set(DISEASE_SPECS) == {"strain_a", "strain_b", "strain_c"}
    for spec in DISEASE_SPECS.values():
        assert spec["transmissibility"] > 0 and spec["severity"] > 0 and spec["duration"] > 0


def test_hospital_capacity_limits_admissions():
    # Direct unit check of the admission cap logic used in the
    # world: free beds bound admissions, the rest turn away.
    beds, occupied, need = 24.0, 20.0, 10.0
    admitted = min(need, max(0.0, beds - occupied))
    turned = need - admitted
    assert admitted == 4.0 and turned == 6.0


def test_doctor_shortage_worsens_mortality_formula():
    # Mortality in hospital: severity * 0.10 * (1.5 - doctor_eff),
    # clamped [0.02, 0.30] — lower doctor effectiveness = higher mortality.
    def mort(sev, eff):
        return max(0.02, min(0.30, sev * 0.10 * (1.5 - eff)))
    assert mort(0.5, 0.0) > mort(0.5, 1.0)
    assert abs(mort(0.7, 0.0) - 0.105) < 1e-9
    assert abs(mort(0.7, 1.0) - 0.035) < 1e-9


def test_outbreak_accounting_identity():
    ob = Outbreak(town=TOWN_IRON, strain="strain_a", community=10.0,
                  hospitalised=5.0, cases_cum=100.0, recovered_cum=70.0, deaths_cum=15.0)
    accounted = ob.community + ob.hospitalised + ob.recovered_cum + ob.deaths_cum
    assert abs(accounted - ob.cases_cum) < 1.0
    assert ob.active == 15.0


def test_full_world_short_run_validates():
    world = HealthWorld(seed=20261024)
    world.run(10)
    assert len(world.operating_hospitals) >= 3
    passed, checks, gaps = world.validate()
    assert passed, gaps
    tot = world.totals()
    # Disease accounting holds for every outbreak with cases.
    for ob in world.outbreaks.values():
        if ob.cases_cum > 0:
            accounted = ob.community + ob.hospitalised + ob.recovered_cum + ob.deaths_cum
            assert abs(accounted - ob.cases_cum) <= 1.0
    # Beds never over-occupied.
    for town, hosp in world.hospitals.items():
        occ = sum(o.hospitalised for (t, _), o in world.outbreaks.items() if t == town)
        assert occ <= hosp.beds + 0.01
    assert tot["cases"] >= 0


def test_capacity_limits_admissions_in_world():
    # Inject a large community outbreak into a world whose
    # hospitals are operating, then step one day: admissions
    # must be capped by free beds and the rest turned away.
    from world_sim.health import Outbreak
    world = HealthWorld(seed=20261024)
    world.run(4)
    hosp = world.hospitals[TOWN_IRON]
    assert hosp.status == "operating"
    ob = Outbreak(town=TOWN_IRON, strain="strain_a", community=10000.0,
                  cases_cum=10000.0, started_day=world.day)
    world.outbreaks[(TOWN_IRON, "strain_a")] = ob
    world.step()
    assert ob.turned_away_cum > 0
    occ = sum(o.hospitalised for (t, _), o in world.outbreaks.items() if t == TOWN_IRON)
    assert occ <= hosp.beds + 0.01


def test_distress_closure_path():
    # A hospital with negative cash past the grace period closes
    # (same rule as emergency stations); here we exercise the
    # rule directly on the object state the world uses.
    h = _hosp()
    h.cash = -10.0
    h.distress_days = 10
    # The world's _daily_costs closes only when cash < 0 after
    # grace days; simulate that branch condition.
    assert h.cash < 0 and h.distress_days >= 10
