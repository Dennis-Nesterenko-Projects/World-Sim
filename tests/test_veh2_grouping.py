"""Tier A item-7 follow-up: grouping + step-local memoisation equivalence.

_training collapses to one grouping pass, _orders to by-owner and
by-town groupings, _resale to a by-owner count dict maintained
through the loop, and places()/_place_population()/_distance() are
memoised within one step only. Each must return exactly what the
original scans returned. Worlds are built with __new__ (as in the
item-7 snapshot tests) so the grouped paths are tested directly,
plus one real-world step test for memo discard.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import pickle

from world_sim.families import Family
from world_sim.vehicles import (
    Driver, Manufacturer, Operator, Vehicle, VehiclesWorld,
)


class _Exp:
    settlements = []


def _bare_world():
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.vehicles = {}
    world.drivers = {}
    world.manufacturers = {}
    world.operators = {}
    world.roads = {}
    world.day = 10
    world.exp = _Exp()
    world.pax_queue = {}
    world.goods_queue = {}
    world.personal_queue = {}
    world.events = []
    world.resales = 0
    world.resale_total = 0.0
    world._counter = 0
    return world


def test_training_grouping_matches_scans():
    world = _bare_world()
    # the iron town: 1 operating operator (need 3), 2 licensed available
    # (< 3), 0 trainees -> one trainee must start. One in-transit
    # licensed driver must NOT count as available.
    world.operators["o1"] = Operator(operator_id="o1", town=TOWN_IRON,
                                     status="operating")
    world.drivers["d1"] = Driver(driver_id="d1", town=TOWN_IRON,
                                 licensed=True, status="available")
    world.drivers["d2"] = Driver(driver_id="d2", town=TOWN_IRON,
                                 licensed=True, status="available")
    world.drivers["d3"] = Driver(driver_id="d3", town=TOWN_IRON,
                                 licensed=True, status="in_transit")
    # A trainee with 1 day left graduates in the same step.
    world.drivers["d4"] = Driver(driver_id="d4", town=TOWN_IRON,
                                 licensed=False, status="training",
                                 training_days_left=1)
    # the grain town: no operators -> need 0 -> no trainee, whatever the
    # licensed count (0 < 0 is false).
    # the timber town: 1 operator but 5 licensed available (>= 3) -> none.
    world.operators["o2"] = Operator(operator_id="o2", town=TOWN_TIMBER,
                                     status="operating")
    for i in range(5):
        world.drivers[f"h{i}"] = Driver(driver_id=f"h{i}",
                                        town=TOWN_TIMBER, licensed=True,
                                        status="available")
    world._training()
    trainees = [d for d in world.drivers.values() if d.status == "training"]
    assert len(trainees) == 1
    assert trainees[0].town == TOWN_IRON
    # New trainee trains from day one, as in the original code.
    assert trainees[0].training_days_left == 4
    assert world.drivers["d4"].status == "available"
    assert world.drivers["d4"].licensed is True


def test_orders_grouping_matches_scans():
    world = _bare_world()
    world.operators["op1"] = Operator(operator_id="op1", town=TOWN_IRON,
                                      status="operating", cash=100000.0)
    # op2 already at MAX_FLEET (10) -> skipped.
    world.operators["op2"] = Operator(operator_id="op2", town=TOWN_GRAIN,
                                      status="operating", cash=100000.0)
    for i in range(10):
        world.vehicles[f"f{i}"] = Vehicle(
            vehicle_id=f"f{i}", spec="bus", owner_kind="operator",
            owner_id="op2", town=TOWN_GRAIN, location=TOWN_GRAIN,
            status="operating")
    world.manufacturers["m1"] = Manufacturer(manufacturer_id="m1",
                                             town=TOWN_IRON,
                                             status="operating", queue=[])
    world.manufacturers["m2"] = Manufacturer(manufacturer_id="m2",
                                             town=TOWN_GRAIN,
                                             status="operating", queue=[])
    world.manufacturers["m3"] = Manufacturer(manufacturer_id="m3",
                                             town=TOWN_TIMBER,
                                             status="operating", queue=[])
    world.families = {
        "family_0001": Family(entity_id="family_0001", name="Tamper family",
                              town=TOWN_IRON, founder_person_id="person_0001",
                              founder_name="Tamper Founder", tier="medium", origin="pop",
                              cash=100000.0),
        "family_0002": Family(entity_id="family_0002", name="Tamper family",
                              town=TOWN_GRAIN, founder_person_id="person_0001",
                              founder_name="Tamper Founder", tier="medium", origin="pop",
                              cash=100000.0),
        "family_0003": Family(entity_id="family_0003", name="Tamper family",
                              town=TOWN_TIMBER, founder_person_id="person_0001",
                              founder_name="Tamper Founder", tier="medium", origin="pop",
                              cash=100000.0),
    }
    # the iron town family already owns 3 -> skipped; the timber town family
    # owns 0 -> orders a car.
    for i in range(3):
        world.vehicles[f"p{i}"] = Vehicle(
            vehicle_id=f"p{i}", spec="car", owner_kind="private",
            owner_id="family_0001", town=TOWN_IRON,
            location=TOWN_IRON, status="operating")
    # Unmet demand: the iron town pax dominates goods -> bus order.
    world.pax_queue[(TOWN_IRON, TOWN_GRAIN)] = 500.0
    world.goods_queue[(TOWN_IRON, TOWN_GRAIN)] = 10.0
    world._orders()
    assert len(world.manufacturers["m1"].queue) == 1
    assert world.manufacturers["m1"].queue[0]["spec"] == "bus"
    assert world.manufacturers["m1"].queue[0]["buyer_id"] == "op1"
    # the grain town family owns 0 -> it orders a car from m2 as well.
    assert len(world.manufacturers["m2"].queue) == 1
    assert world.manufacturers["m2"].queue[0]["spec"] == "car"
    assert world.manufacturers["m2"].queue[0]["buyer_id"] == "family_0002"
    assert len(world.manufacturers["m3"].queue) == 1
    assert world.manufacturers["m3"].queue[0]["spec"] == "car"
    assert world.manufacturers["m3"].queue[0]["buyer_id"] == "family_0003"


def test_resale_count_dict_tracks_resales_within_loop():
    world = _bare_world()
    world.operators["s"] = Operator(operator_id="s", town=TOWN_IRON,
                                    status="operating", cash=100000.0)
    world.operators["b"] = Operator(operator_id="b", town=TOWN_IRON,
                                    status="operating", cash=100000.0)
    # Buyer at MAX_FLEET - 1 (9): can buy exactly one more vehicle.
    for i in range(9):
        world.vehicles[f"b{i}"] = Vehicle(
            vehicle_id=f"b{i}", spec="bus", owner_kind="operator",
            owner_id="b", town=TOWN_IRON, location=TOWN_IRON,
            status="operating", age_days=10.0)
    # Family cannot afford either vehicle, so the operator path decides.
    world.families = {
        "family_0001": Family(entity_id="family_0001", name="Tamper family",
                              town=TOWN_IRON, founder_person_id="person_0001",
                              founder_name="Tamper Founder", tier="medium", origin="pop",
                              cash=0.0),
    }
    world.vehicles["v1"] = Vehicle(
        vehicle_id="v1", spec="bus", owner_kind="operator", owner_id="s",
        town=TOWN_IRON, location=TOWN_IRON, status="operating",
        age_days=30.0, condition=0.5)
    world.vehicles["v2"] = Vehicle(
        vehicle_id="v2", spec="bus", owner_kind="operator", owner_id="s",
        town=TOWN_IRON, location=TOWN_IRON, status="operating",
        age_days=30.0, condition=0.5)
    world._resale()
    assert world.resales == 1
    assert world.vehicles["v1"].owner_id == "b"
    # After v1, buyer is at MAX_FLEET, so v2 must NOT go to b.
    assert world.vehicles["v2"].owner_id == "s"
    buyer_fleet = [v for v in world.vehicles.values()
                   if v.owner_kind == "operator" and v.owner_id == "b"
                   and v.status != "scrapped"]
    assert len(buyer_fleet) == 10


def test_step_memo_fallback_and_ordered_distance_key():
    world = _bare_world()
    world.day = 3
    # No memo attribute on a bare world -> live computation.
    assert world._step_memo() is None
    assert world._place_population(TOWN_IRON) == 12000.0
    assert world._distance(TOWN_IRON, TOWN_GRAIN) == \
        world._distance_live(TOWN_IRON, TOWN_GRAIN)
    # With a memo active, both directions of a non-core pair are
    # memoised separately: the fallback link is md5 over the ORDERED
    # pair, so a sorted key would change values.
    world._step_memo_state = {"day": 3, "places": None, "pop": {},
                              "dist": {}}
    d_ab = world._distance("Nowhere", "Elsewhere")
    d_ba = world._distance("Elsewhere", "Nowhere")
    assert d_ab == world._distance_live("Nowhere", "Elsewhere")
    assert d_ba == world._distance_live("Elsewhere", "Nowhere")
    assert ("Nowhere", "Elsewhere") in world._step_memo_state["dist"]
    assert ("Elsewhere", "Nowhere") in world._step_memo_state["dist"]
    # Places memo returns a copy, never the memoised list itself.
    first = world.places()
    assert first == world.places()
    assert world.places() is not world._step_memo_state["places"]
    # A stale memo (wrong day) is ignored.
    world._step_memo_state["day"] = 99
    assert world._step_memo() is None


def test_step_discards_memo_and_pickle_round_trip():
    world = VehiclesWorld(seed=20261024)
    for _ in range(5):
        world.step()
    assert world._step_memo_state is None
    blob = pickle.dumps(world)
    resumed = pickle.loads(blob)
    assert resumed._step_memo_state is None
    for _ in range(5):
        world.step()
        resumed.step()
    assert world._step_memo_state is None
    assert resumed._step_memo_state is None
    for attr in ("manufactured", "scrapped", "breakdowns", "repairs",
                 "resales", "pax_delivered", "goods_delivered",
                 "personal_delivered", "fuel_consumed"):
        assert getattr(world, attr) == getattr(resumed, attr), attr
    assert {k: (v.location, v.status) for k, v in world.vehicles.items()} == \
        {k: (v.location, v.status) for k, v in resumed.vehicles.items()}
    assert world.validate()[0] and resumed.validate()[0]
