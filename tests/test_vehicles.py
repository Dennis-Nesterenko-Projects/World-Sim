"""Tests for the vehicle backbone (world_sim/vehicles.py)."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

from world_sim.vehicles import (
    SPECS, breakdown_prob, build_price, resale_price, road_factor,
    travel_days, VehiclesWorld, Vehicle,
)


def test_travel_days_road_condition_slows_route():
    # the iron town <-> the timber town, van, 180 km: 3 days on perfect
    # roads, 4 days at condition 0.88 (factor 0.97).
    assert travel_days("van", 180.0, 1.0) == 3
    assert travel_days("van", 180.0, 0.88) == 4
    assert road_factor(1.0) == 1.0
    assert road_factor(0.0) == 0.75


def test_breakdown_prob_rises_as_condition_falls_and_doubles_unlicensed():
    assert breakdown_prob(1.0, True) == 0.0
    assert breakdown_prob(0.5, True) == 0.125
    assert breakdown_prob(0.5, False) == 0.25
    assert breakdown_prob(0.0, False) <= 0.60


def test_resale_price_falls_with_age_and_condition():
    new_good = resale_price("van", 0.0, 1.0)
    old_worn = resale_price("van", 500.0, 0.30)
    assert new_good == 300.0
    assert old_worn < new_good
    assert old_worn >= 300.0 * 0.20


def test_build_price_covers_materials_labour_and_margin():
    # van: metal 10*5 + lumber 5*3 = 65, + 100 labour = 165, *1.2 = 198.
    assert build_price("van") == 198.0
    assert build_price("bus") > build_price("van")


def test_in_transit_vehicle_not_counted_as_present():
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.vehicles = {}
    v = Vehicle(vehicle_id="vehicle_0001", spec="van", owner_kind="operator",
                owner_id="op_1", town=TOWN_IRON, location="in_transit",
                dest=TOWN_GRAIN, arrival_day=10)
    world.vehicles[v.vehicle_id] = v
    assert world.present_vehicles(TOWN_IRON) == []
    assert world.present_vehicles(TOWN_GRAIN) == []
    v.location = TOWN_GRAIN
    assert world.present_vehicles(TOWN_GRAIN) == [v]


def test_present_capacity_comes_from_present_vehicles_only():
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.vehicles = {}
    a = Vehicle(vehicle_id="vehicle_0001", spec="bus", owner_kind="operator",
                owner_id="op_1", town=TOWN_IRON, location=TOWN_IRON)
    b = Vehicle(vehicle_id="vehicle_0002", spec="bus", owner_kind="operator",
                owner_id="op_1", town=TOWN_IRON, location="in_transit",
                dest=TOWN_GRAIN, arrival_day=10)
    world.vehicles[a.vehicle_id] = a
    world.vehicles[b.vehicle_id] = b
    pax, goods = world.present_capacity(TOWN_IRON)
    assert pax == SPECS["bus"]["pax"]
    assert goods == SPECS["bus"]["goods"]


def test_fuel_consumption_scales_with_distance_and_spec():
    assert SPECS["bus"]["fuel"] * 180.0 == 14.4
    assert SPECS["car"]["fuel"] * 180.0 == 7.2
    assert SPECS["bus"]["fuel"] > SPECS["car"]["fuel"]


def test_repair_restores_condition_and_counts_out_of_service():
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.vehicles = {}
    world.out_of_service_days = 0
    world.repairs = 0
    world.day = 1
    v = Vehicle(vehicle_id="vehicle_0001", spec="van", owner_kind="operator",
                owner_id="op_1", town=TOWN_IRON, location=TOWN_IRON,
                status="broken", repair_days_left=2, condition=0.30)
    world.vehicles[v.vehicle_id] = v
    world._repair()
    assert v.status == "broken"
    assert world.out_of_service_days == 1
    world._repair()
    assert v.status == "operating"
    assert v.condition == 0.85
    assert world.repairs == 1


def test_driver_training_graduates_to_licensed():
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.drivers = {}
    world.places = lambda: [TOWN_IRON]
    world.operators = {}
    from world_sim.vehicles import Driver
    d = Driver(driver_id="driver_0001", town=TOWN_IRON, licensed=False,
               status="training", training_days_left=1)
    world.drivers[d.driver_id] = d
    world._training()
    assert d.licensed is True
    assert d.status == "available"


def test_full_world_short_run_validates():
    world = VehiclesWorld(seed=20261024)
    for _ in range(10):
        world.step()
    passed, checks, gaps = world.validate()
    assert passed, gaps
    assert world.manufactured >= 1
    assert len(world.vehicles) >= 1
    assert world.pax_delivered >= 0
    assert world.fuel_consumed > 0
