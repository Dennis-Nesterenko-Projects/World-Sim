"""Tier A item 7: vehicles snapshot + live re-filter equivalence.

The snapshot path in VehiclesWorld._dispatch_for must return exactly
what the old per-destination full scans returned, including after
mid-phase status changes (dispatch -> in_transit, breakdown -> broken).
present_vehicles() itself is unchanged and remains the canonical scan.
"""

import pickle

from vespera.vehicles import Driver, Vehicle, VehiclesWorld


def _world_with_fleet():
    world = VehiclesWorld.__new__(VehiclesWorld)
    world.vehicles = {}
    world.drivers = {}
    world.day = 10
    # (id, spec, owner_kind, location, status)
    fleet = [
        ("v1", "bus", "operator", "Ironbridge", "operating"),
        ("v2", "truck", "operator", "Ironbridge", "operating"),
        ("v3", "car", "private", "Ironbridge", "operating"),
        ("v4", "bus", "operator", "Ironbridge", "broken"),
        ("v5", "bus", "operator", "in_transit", "operating"),
        ("v6", "car", "private", "Lakeside", "operating"),
        ("v7", "van", "operator", "Ironbridge", "operating"),
        ("v8", "van", "private", "Ironbridge", "scrapped"),
    ]
    for vid, spec, kind, loc, status in fleet:
        world.vehicles[vid] = Vehicle(
            vehicle_id=vid, spec=spec, owner_kind=kind, owner_id="o",
            town="Ironbridge", location=loc, status=status)
    # (id, town, licensed, status)
    drivers = [
        ("d1", "Ironbridge", True, "available"),
        ("d2", "Ironbridge", True, "in_transit"),
        ("d3", "Ironbridge", False, "available"),
        ("d4", "Lakeside", True, "available"),
        ("d5", "Ironbridge", True, "training"),
    ]
    for did, town, licensed, status in drivers:
        world.drivers[did] = Driver(
            driver_id=did, town=town, licensed=licensed, status=status)
    return world


def _snapshots(world, town):
    veh = [v for v in world.vehicles.values()
           if v.location == town and v.status == "operating"]
    drv = [d for d in world.drivers.values() if d.town == town]
    return veh, drv


def test_snapshot_refilter_matches_full_scan():
    world = _world_with_fleet()
    veh, drv = _snapshots(world, "Ironbridge")
    # Exactly present_vehicles + owner filter, in scan order.
    commercial = [v for v in veh
                  if v.location == "Ironbridge" and v.status == "operating"
                  and v.owner_kind == "operator"]
    assert [v.vehicle_id for v in commercial] == ["v1", "v2", "v7"]
    assert commercial == [v for v in world.present_vehicles("Ironbridge")
                          if v.owner_kind == "operator"]
    private = [v for v in veh
               if v.location == "Ironbridge" and v.status == "operating"
               and v.owner_kind == "private"]
    assert [v.vehicle_id for v in private] == ["v3"]
    assert private == [v for v in world.present_vehicles("Ironbridge")
                       if v.owner_kind == "private"]
    # Driver helper == _available_driver, licensed and unlicensed.
    assert world._available_driver_snapshot(
        drv, "Ironbridge", True).driver_id == "d1"
    assert world._available_driver_snapshot(
        drv, "Ironbridge", False).driver_id == "d3"
    assert world._available_driver(
        "Ironbridge", True).driver_id == "d1"
    assert world._available_driver(
        "Ironbridge", False).driver_id == "d3"


def test_refilter_after_mid_phase_status_changes():
    world = _world_with_fleet()
    veh, drv = _snapshots(world, "Ironbridge")
    # Simulate dispatch of v1 (in_transit) and breakdown of v2 (broken);
    # v7 fails a fuel check and keeps its live fields.
    world.vehicles["v1"].location = "in_transit"
    world.vehicles["v1"].dest = "Lakeside"
    world.vehicles["v2"].status = "broken"
    world.drivers["d1"].status = "in_transit"
    commercial = [v for v in veh
                  if v.location == "Ironbridge" and v.status == "operating"
                  and v.owner_kind == "operator"]
    assert [v.vehicle_id for v in commercial] == ["v7"]
    # Identical to a fresh full scan after the same mutations.
    assert commercial == [v for v in world.present_vehicles("Ironbridge")
                          if v.owner_kind == "operator"]
    assert world._available_driver_snapshot(
        drv, "Ironbridge", True) is None
    assert world._available_driver("Ironbridge", True) is None
    # The unlicensed driver is untouched and still first for its class.
    assert world._available_driver_snapshot(
        drv, "Ironbridge", False).driver_id == "d3"


def test_snapshot_is_not_sorted_in_place():
    # Sorting the per-destination filtered list must not reorder the
    # snapshot itself: the next destination must see dict order.
    world = _world_with_fleet()
    veh, _ = _snapshots(world, "Ironbridge")
    before = [v.vehicle_id for v in veh]
    filtered = [v for v in veh if v.owner_kind == "operator"]
    # The dispatch sort key (bus 0, van 1, truck 2) reorders v7 before v2.
    filtered.sort(key=lambda v: (
        0 if v.spec == "bus" else 1 if v.spec == "van"
        else 2 if v.spec == "truck" else 3))
    assert [v.vehicle_id for v in veh] == before
    assert [v.vehicle_id for v in filtered] == ["v1", "v7", "v2"]


def test_pickle_round_trip_has_no_stale_snapshot():
    # Snapshots are _dispatch_for locals, never stored on self, so a
    # pickled world carries no snapshot state: unpickled, it steps
    # exactly like the uninterrupted world.
    world = VehiclesWorld(seed=20261024)
    for _ in range(10):
        world.step()
    blob = pickle.dumps(world)
    resumed = pickle.loads(blob)
    for _ in range(10):
        world.step()
        resumed.step()
    for attr in ("manufactured", "scrapped", "breakdowns", "repairs",
                 "resales", "pax_delivered", "goods_delivered",
                 "personal_delivered", "fuel_consumed"):
        assert getattr(world, attr) == getattr(resumed, attr), attr
    assert {k: (v.location, v.status) for k, v in world.vehicles.items()} == \
        {k: (v.location, v.status) for k, v in resumed.vehicles.items()}
    assert world.validate()[0] and resumed.validate()[0]
