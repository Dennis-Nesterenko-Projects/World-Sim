"""Closure scrap never resolves mid-trip (register 6135).

Ledger 618 caught an operator closure scrapping a loaded bus in
transit: _close_operator scrapped at once when the vehicle's town
held no family, with no location filter, so the fleet identity
counted the bus in two buckets until it arrived. The parent does
the same thing on a different trajectory. Both scrap paths now
wait until the vehicle is placed. The listing stays active, the
trip delivers its loads and frees its driver, and a
placed-and-no-family check then scraps promptly with the original
reason. Placed vehicles behave exactly as before, and a family
sale within the window still works in transit -- the panel held
that one for its own lane, and the last test here pins the
boundary so a later consistency edit can't slip in unruled.
"""
from world_sim.families import Family
from world_sim.neutral_gen import TOWN_GRAIN, TOWN_IRON
from world_sim.vehicles import (
    Driver, Operator, Vehicle, VehiclesWorld, resale_price,
)

PAX = 3.5
GOODS = 1.25


def _world(day=5):
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.day = day
    world.vehicles = {}
    world.operators = {}
    world.families = {}
    world.drivers = {}
    world.resales = 0
    world.resale_total = 0.0
    world.scrapped = 0
    world.breakdowns = 0
    world.events = []
    world.pax_delivered = 0.0
    world.goods_delivered = 0.0
    world.personal_delivered = 0.0
    world.pax_in_transit = 0.0
    world.goods_in_transit = 0.0
    world.personal_in_transit = 0.0
    return world


def _operator(world):
    op = Operator(operator_id="operator_0001", town=TOWN_IRON,
                  status="closed", cash=1000.0)
    world.operators[op.operator_id] = op
    return op


def _family(world, town, cash, fid="family_0001"):
    fam = Family(entity_id=fid, name=fid, town=town,
                 founder_person_id="person_0001",
                 founder_name="person_0001", tier="medium",
                 origin="pop", cash=cash)
    world.families[fam.entity_id] = fam
    return fam


def _bus(world, op, location, arrival_day=0, dest=""):
    v = Vehicle(vehicle_id="vehicle_0001", spec="bus",
                owner_kind="operator", owner_id=op.operator_id,
                town=TOWN_IRON, location=location, dest=dest,
                arrival_day=arrival_day, status="operating",
                age_days=10.0, condition=1.0)
    world.vehicles[v.vehicle_id] = v
    if location == "in_transit":
        d = Driver(driver_id="driver_0001", town=TOWN_IRON,
                   licensed=True, status="in_transit")
        world.drivers[d.driver_id] = d
        v.driver_id = d.driver_id
        v.pax_load = PAX
        v.goods_load = GOODS
        world.pax_in_transit = PAX
        world.goods_in_transit = GOODS
    return v


def _no_non_operating_in_transit(world):
    return [v.vehicle_id for v in world.vehicles.values()
            if v.location == "in_transit" and v.status != "operating"]


def test_instant_scrap_defers_until_arrival_then_scraps_promptly():
    # The 618 episode, forced. The bus's own town holds no family;
    # the arrival town does, which also pins the town predicate:
    # checking the arrival location would find that family and
    # leave the listing open instead of scrapping.
    world = _world(day=5)
    op = _operator(world)
    _family(world, TOWN_GRAIN, 100000.0)
    v = _bus(world, op, "in_transit", arrival_day=8, dest=TOWN_GRAIN)
    price = resale_price("bus", 10.0, 1.0)

    world._close_operator(op)
    assert v.status == "operating"
    assert v.location == "in_transit"
    assert world.closure_listings[v.vehicle_id]["listed_day"] == 5
    assert world.closure_listings[v.vehicle_id]["price"] == price
    assert (v.pax_load, v.goods_load) == (PAX, GOODS)
    assert v.driver_id == "driver_0001"

    for day in (5, 6, 7):
        world.day = day
        world._arrivals()
        world._process_closure_listings()
        assert v.status == "operating", day
        assert v.vehicle_id in world.closure_listings, day
        assert _no_non_operating_in_transit(world) == []

    world.day = 8
    world._arrivals()
    assert v.location == TOWN_GRAIN
    assert world.pax_delivered == PAX
    assert world.goods_delivered == GOODS
    assert world.pax_in_transit == 0.0
    assert world.goods_in_transit == 0.0
    assert world.drivers["driver_0001"].status == "available"
    assert world.drivers["driver_0001"].town == TOWN_GRAIN
    assert v.driver_id == ""

    world._process_closure_listings()
    assert v.status == "scrapped"
    assert world.scrapped == 1
    assert world.closure_listings == {}
    rec = world.closure_scrapped[0]
    assert rec["reason"] == "no_family_in_town"
    assert rec["listed_day"] == 5
    assert rec["scrap_day"] == 8
    assert rec["price"] == price
    assert world.vehicles_scrapped_no_family_town[TOWN_IRON] == 1


def test_listing_expiring_in_transit_waits_and_never_sells_late():
    # A family in the bus's town can't afford it while the window
    # is open and can afford it after expiry, while the bus is
    # still mid-trip. Neither scrap nor sale may happen then; the
    # expiry scrap lands on arrival with its own reason.
    world = _world(day=5)
    op = _operator(world)
    price = resale_price("bus", 10.0, 1.0)
    fam = _family(world, TOWN_IRON, 10.0)
    v = _bus(world, op, "in_transit", arrival_day=15, dest=TOWN_GRAIN)

    world._close_operator(op)
    assert v.vehicle_id in world.closure_listings
    world.day = 11
    world._process_closure_listings()
    assert v.status == "operating"
    assert v.owner_kind == "operator"

    fam.cash = price + 500.0
    for day in (12, 13, 14):
        world.day = day
        world._arrivals()
        world._process_closure_listings()
        assert v.status == "operating", day
        assert v.owner_kind == "operator", day
        assert v.vehicle_id in world.closure_listings, day
        assert fam.cash == price + 500.0
        assert _no_non_operating_in_transit(world) == []

    world.day = 15
    world._arrivals()
    assert world.pax_delivered == PAX
    world._process_closure_listings()
    assert v.status == "scrapped"
    rec = world.closure_scrapped[0]
    assert rec["reason"] == "no_buyer_in_window"
    assert rec["listed_day"] == 5
    assert rec["scrap_day"] == 15
    assert world.resales == 0


def test_placed_no_family_instant_scrap_unchanged():
    world = _world(day=5)
    op = _operator(world)
    _family(world, TOWN_GRAIN, 100000.0)
    v = _bus(world, op, TOWN_IRON)
    world._close_operator(op)
    assert v.status == "scrapped"
    assert world.closure_listings == {}
    rec = world.closure_scrapped[0]
    assert rec["reason"] == "no_family_in_town"
    assert rec["listed_day"] == rec["scrap_day"] == 5


def test_placed_expiry_unchanged():
    world = _world(day=5)
    op = _operator(world)
    _family(world, TOWN_IRON, 10.0)
    v = _bus(world, op, TOWN_IRON)
    world._close_operator(op)
    world.day = 11
    world._process_closure_listings()
    assert v.status == "operating"
    assert v.vehicle_id in world.closure_listings
    world.day = 12
    world._process_closure_listings()
    assert v.status == "scrapped"
    rec = world.closure_scrapped[0]
    assert rec["reason"] == "no_buyer_in_window"
    assert rec["scrap_day"] == 12


def test_placed_town_losing_last_family_scraps_promptly():
    # The named side effect the panel accepted: a placed listing
    # whose town loses its last family mid-window scraps at once
    # with the no-family reason, not at expiry as no-buyer.
    world = _world(day=5)
    op = _operator(world)
    fam = _family(world, TOWN_IRON, 10.0)
    v = _bus(world, op, TOWN_IRON)
    world._close_operator(op)
    world.day = 7
    world._process_closure_listings()
    assert v.status == "operating"
    del world.families[fam.entity_id]
    world.day = 8
    world._process_closure_listings()
    assert v.status == "scrapped"
    rec = world.closure_scrapped[0]
    assert rec["reason"] == "no_family_in_town"
    assert rec["scrap_day"] == 8


def test_mid_trip_family_sale_within_window_still_works():
    # Scope boundary (6135, majority B+C): the identity doesn't
    # break on a mid-trip sale, the loads still deliver, and the
    # sale path is deliberately untouched in this lane. If a later
    # lane rules it, this test changes with that ruling -- not
    # before.
    world = _world(day=5)
    op = _operator(world)
    price = resale_price("bus", 10.0, 1.0)
    fam = _family(world, TOWN_IRON, price + 50.0)
    v = _bus(world, op, "in_transit", arrival_day=9, dest=TOWN_GRAIN)

    world._close_operator(op)
    world.day = 6
    world._process_closure_listings()
    assert v.owner_kind == "private"
    assert v.owner_id == fam.entity_id
    assert v.status == "operating"
    assert v.location == "in_transit"
    assert fam.cash == 50.0
    assert op.cash == 1000.0 + price
    assert world.resales == 1
    assert world.closure_listings == {}

    world.day = 9
    world._arrivals()
    assert v.location == TOWN_GRAIN
    assert world.pax_delivered == PAX
    assert world.goods_delivered == GOODS
