"""Tests for the emergency-services layer (world_sim/emergency.py)."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import pytest

from world_sim.emergency import (
    EmergencyWorld, Incident, Station, distance_km, md5_offset,
    response_hours,
)


def _station(service="fire", town=TOWN_IRON, target=30.0):
    st = Station(station_id="stn_test", service=service, town=town,
                 target_staff=target, status="operating", formed_day=3,
                 trained=target, cash=2000.0, seed=2000.0, capacity=36.0,
                 stocks={"equipment": 50.0, "medical_supplies": 50.0,
                         "fuel": 200.0, "food": 100.0, "uniforms": 20.0,
                         "consumables": 50.0})
    st.initial_stocks = dict(st.stocks)
    st.procured = {s: 0.0 for s in st.stocks}
    st.consumed = {s: 0.0 for s in st.stocks}
    st.vehicle_count = 3
    return st


def test_md5_deterministic():
    assert md5_offset("x") == md5_offset("x")
    assert 0.0 <= md5_offset("x") <= 1.0


def test_station_budget_identity():
    st = _station()
    st.allocations_total = 100.0
    st.cash = 2100.0
    assert st.cash_identity_ok()
    st.cash = 2000.0
    assert not st.cash_identity_ok()


def test_trained_more_effective_than_trainees():
    from world_sim.emergency import TraineeCohort
    full = _station()
    full.trained = 30.0
    trainee_only = _station()
    trainee_only.trained = 0.0
    trainee_only.trainees = [TraineeCohort(count=30, entered_day=1, quality=0.85)]
    assert full.effectiveness() > trainee_only.effectiveness()
    assert trainee_only.effectiveness() > 0.0


def test_response_hours_same_town_and_distance():
    world = EmergencyWorld(seed=20261024)
    assert response_hours(TOWN_IRON, TOWN_IRON, world.exp, 0.90, 30.0, 30.0) == 1.0
    far = response_hours(TOWN_IRON, TOWN_TIMBER, world.exp, 0.90, 30.0, 30.0)
    near = response_hours(TOWN_IRON, TOWN_GRAIN, world.exp, 0.90, 30.0, 30.0)
    assert far > near > 1.0
    # Poor roads slow response; understaffing adds a penalty.
    bad_road = response_hours(TOWN_IRON, TOWN_GRAIN, world.exp, 0.50, 30.0, 30.0)
    assert bad_road > near
    understaffed = response_hours(TOWN_IRON, TOWN_GRAIN, world.exp, 0.90, 0.0, 30.0)
    assert understaffed > near


def test_dispatch_nearest_and_queueing():
    world = EmergencyWorld(seed=20261024)
    # Two fire stations: one in the incident town, one far away.
    near = _station(service="fire", town=TOWN_IRON)
    far = _station(service="fire", town=TOWN_TIMBER)
    world.stations = {f"fire|{TOWN_IRON}": near, f"fire|{TOWN_TIMBER}": far}
    inc = Incident(incident_id="inc_1", kind="fire", town=TOWN_IRON,
                   severity=1, filed_day=1)
    world.incidents = {"inc_1": inc}
    world._dispatch()
    assert inc.responder_town == TOWN_IRON
    assert inc.status in ("responded", "failed")
    # Overload: capacity is trained//10 + 1 = 4; queue the rest.
    world2 = EmergencyWorld(seed=20261024)
    solo = _station(service="fire", town=TOWN_IRON)
    solo.trained = 0.0
    solo.trainees = []
    world2.stations = {f"fire|{TOWN_IRON}": solo}
    for i in range(6):
        world2.incidents[f"inc_{i}"] = Incident(
            incident_id=f"inc_{i}", kind="fire", town=TOWN_IRON,
            severity=1, filed_day=1)
    world2._dispatch()
    queued = [i for i in world2.incidents.values() if i.status == "queued"]
    assert len(queued) == 5  # capacity 1 (0 trained -> max(1, 0+1))
    assert solo.dispatched_today == 1


def test_fire_damage_contained_less_than_uncontained():
    world = EmergencyWorld(seed=20261024)
    good = _station(service="fire", town=TOWN_IRON)
    good.vehicle_condition = 0.95
    good.condition = 1.0
    inc = Incident(incident_id="inc_1", kind="fire", town=TOWN_IRON,
                   severity=1, filed_day=1)
    world._resolve(inc, good)
    assert inc.outcome == "contained"
    assert inc.damage == 10.0
    assert inc.damage_prevented == 40.0
    bad = _station(service="fire", town=TOWN_IRON)
    bad.trained = 0.0
    bad.trainees = []
    bad.vehicle_condition = 0.5
    bad.condition = 0.5
    inc2 = Incident(incident_id="inc_2", kind="fire", town=TOWN_IRON,
                    severity=3, filed_day=1)
    world._resolve(inc2, bad)
    assert inc2.outcome == "failed_overwhelmed"
    assert inc2.damage == 150.0


def test_medical_outcome_and_layer_death_not_backbone():
    world = EmergencyWorld(seed=20261024)
    good = _station(service="ambulance", town=TOWN_IRON)
    inc = Incident(incident_id="inc_1", kind="medical", town=TOWN_IRON,
                   severity=1, filed_day=1)
    world._resolve(inc, good)
    assert inc.outcome == "treated"
    assert world.medical_treated == 1
    bad = _station(service="ambulance", town=TOWN_IRON)
    bad.trained = 0.0
    bad.trainees = []
    inc2 = Incident(incident_id="inc_2", kind="medical", town=TOWN_IRON,
                    severity=3, filed_day=1)
    world._resolve(inc2, bad)
    assert inc2.outcome == "failed_overwhelmed"
    assert world.medical_layer_deaths == 1


def test_incident_probabilities_bounded():
    world = EmergencyWorld(seed=20261024)
    for kind in ("fire", "medical", "accident", "rescue"):
        p = world.incident_probability(kind, TOWN_IRON)
        assert 0.0 < p < 1.0


def test_station_distress_closure():
    world = EmergencyWorld(seed=20261024)
    st = _station()
    # Overstaffed station: wages (100 trained x $2) exceed the
    # daily allocation (20 + 2 x 30 target), so cash stays negative.
    st.trained = 100.0
    st.cash = -10.0
    world.stations = {f"fire|{TOWN_IRON}": st}
    for _ in range(10):
        world._daily_costs(st)
    assert st.status == "closed"


def test_full_run_validation():
    world = EmergencyWorld(seed=20261024)
    world.run(10)
    passed, checks, gaps = world.validate()
    assert passed, gaps
    assert len(world.stations) > 0
    assert len(world.incidents) > 0
    # Incident accounting: nothing lost.
    total = len(world.incidents)
    accounted = (sum(1 for i in world.incidents.values()
                     if i.status in ("responded", "failed"))
                 + world.queued_incidents)
    assert accounted == total
    # Fire history matches fire incidents exactly.
    fires = world.incidents_by_kind.get("fire", 0)
    assert len(world.fire_history) == fires
