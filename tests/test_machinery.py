"""Tests for heavy machinery (world_sim/machinery.py)."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

import pickle
from types import SimpleNamespace

from world_sim.machinery import (
    SPECS, build_price, breakdown_prob, is_oversize, loads_for,
    loads_for_weight, machine_class_for, resale_price, road_factor,
    scrap_value, travel_days, Machine, MachineryWorld, OwnerAccount,
)


def _world(days):
    w = MachineryWorld(seed=20261024)
    for _ in range(days):
        w.step()
    return w


def test_build_price_covers_materials_labour_and_margin():
    # earthmoving: metal 30*5 + lumber 10*3 = 180, + 100 = 280, *1.2.
    assert build_price("earthmoving") == 336.0
    # extraction: 40*5 + 12*3 = 236, + 100 = 336, *1.2.
    assert build_price("extraction") == 403.20
    # agricultural: 15*5 + 8*3 = 99, + 100 = 199, *1.2.
    assert build_price("agricultural") == 238.80
    # plant: 25*5 + 8*3 = 149, + 100 = 249, *1.2.
    assert build_price("plant") == 298.80


def test_loads_and_oversize_rule():
    # Tungsten-cube reference case: 19,250 t / 20 t = 962.5 -> 963.
    assert loads_for_weight(19250.0) == 963
    assert loads_for("extraction") == 3
    assert loads_for("earthmoving") == 2
    assert loads_for("plant") == 2
    assert loads_for("agricultural") == 1
    assert is_oversize("extraction") is True
    assert is_oversize("earthmoving") is True
    assert is_oversize("plant") is True
    assert is_oversize("agricultural") is False


def test_travel_days_oversize_and_road_condition():
    # the iron town -> the grain town 120 km, heavy-haul 30 km/day: 4 days
    # perfect, 5 days at condition 0.90 (factor 0.975).
    assert travel_days("extraction", 120.0, 1.0) == 4
    assert travel_days("extraction", 120.0, 0.90) == 5
    # the iron town -> the timber town 180 km: 6 perfect, 7 at 0.90.
    assert travel_days("earthmoving", 180.0, 1.0) == 6
    assert travel_days("earthmoving", 180.0, 0.90) == 7
    # the grain town -> the timber town 90 km: 3 perfect, 4 at 0.90.
    assert travel_days("plant", 90.0, 1.0) == 3
    assert travel_days("plant", 90.0, 0.90) == 4
    # Agricultural (truck speed 55) is faster on the same road.
    assert travel_days("agricultural", 120.0, 1.0) == 3
    assert road_factor(1.0) == 1.0
    assert road_factor(0.0) == 0.75
    assert breakdown_prob(1.0) == 0.0
    assert breakdown_prob(0.5) == 0.125


def test_machine_class_derived_from_owner_work():
    mine = SimpleNamespace(kind="mine", sector="Mine", output="coal")
    assert machine_class_for(mine) == "extraction"
    cons = SimpleNamespace(kind="enterprise", sector="Construction",
                           output="housing_material")
    assert machine_class_for(cons) == "earthmoving"
    farm = SimpleNamespace(kind="enterprise", sector="Food", output="food")
    assert machine_class_for(farm) == "agricultural"
    factory = SimpleNamespace(kind="enterprise", sector="Metal", output="metal")
    assert machine_class_for(factory) == "plant"
    gen = SimpleNamespace(kind="generator", sector="Energy", output="energy")
    assert machine_class_for(gen) is None
    dist = SimpleNamespace(kind="distributor", sector="Energy",
                           output="power_distribution")
    assert machine_class_for(dist) is None


def test_resale_price_falls_with_age_and_condition():
    new_good = resale_price("plant", 0.0, 1.0)
    assert new_good == 298.80
    old_worn = resale_price("plant", 500.0, 0.30)
    assert old_worn < new_good
    assert old_worn >= 298.80 * 0.20
    assert scrap_value("extraction") == 90.0  # 45 t * $2


def test_in_transit_machine_not_counted_as_present():
    world = MachineryWorld.__new__(MachineryWorld)
    world.machines = {}
    m = Machine(machine_id="machine_0001", cls="plant",
                owner_kind="enterprise", owner_id="op_1",
                town=TOWN_IRON, location="in_transit",
                dest=TOWN_GRAIN, arrival_day=10)
    world.machines[m.machine_id] = m
    assert world.present_machines(TOWN_IRON) == []
    assert world.present_machines(TOWN_GRAIN) == []
    m.location = TOWN_GRAIN
    assert world.present_machines(TOWN_GRAIN) == [m]


def test_resale_cooldown_prevents_daily_churn():
    world = MachineryWorld.__new__(MachineryWorld)
    world.day = 50
    world.machines = {}
    world.owner_accounts = {}
    world.pools = {}
    world.events = []
    world.resales = 0
    world.resale_total = 0.0
    seller = SimpleNamespace(entity_id="ent_a", town=TOWN_IRON,
                             kind="enterprise", sector="Metal", workforce=20.0)
    buyer = SimpleNamespace(entity_id="ent_b", town=TOWN_IRON,
                            kind="enterprise", sector="Tools", workforce=20.0)
    world.cw = SimpleNamespace(operations={"ent_a": seller, "ent_b": buyer})
    world.owner_accounts["ent_a"] = OwnerAccount(owner_id="ent_a",
                                                 town=TOWN_IRON, cls="plant")
    world.owner_accounts["ent_b"] = OwnerAccount(owner_id="ent_b",
                                                 town=TOWN_IRON, cls="plant")
    m = Machine(machine_id="machine_0001", cls="plant",
                owner_kind="enterprise", owner_id="ent_a",
                town=TOWN_IRON, location=TOWN_IRON,
                status="operating", condition=0.50, age_days=30.0)
    world.machines[m.machine_id] = m
    world._resale()
    assert world.resales == 1
    assert m.owner_id == "ent_b"
    # Immediate second resale of the same machine is blocked.
    world._resale()
    assert world.resales == 1


def test_orphan_machine_moves_to_town_pool_not_deleted():
    world = MachineryWorld.__new__(MachineryWorld)
    world.day = 40
    world.machines = {}
    world.pools = {}
    world.events = []
    world._scrap_owners = set()
    survivor = SimpleNamespace(entity_id="ent_b", town=TOWN_IRON,
                               kind="enterprise", sector="Metal", workforce=20.0)
    world.cw = SimpleNamespace(operations={"ent_b": survivor})
    m = Machine(machine_id="machine_0001", cls="plant",
                owner_kind="enterprise", owner_id="ent_gone",
                town=TOWN_IRON, location=TOWN_IRON,
                status="operating", condition=0.90, age_days=10.0)
    world.machines[m.machine_id] = m
    world._orphans()
    assert m.owner_kind == "pool"
    assert m.status == "operating"
    assert len(world.machines) == 1


def test_short_run_validates_with_deliveries_and_cross_town_leg():
    w = _world(40)
    passed, checks, gaps = w.validate()
    assert passed, gaps
    assert w.manufactured >= 1
    assert w.delivered >= 1
    assert len(w.manufacturers) >= 1
    # At least one machine was dispatched cross-town (origin != dest),
    # i.e. a real delivery leg, not instant placement.
    dispatched = [e for e in w.events if "machine dispatched from" in e]
    assert dispatched, "no dispatch events"
    cross = [e for e in dispatched
             if e.split("dispatched from ")[1].split(" to ")[0]
             != e.split("dispatched from ")[1].split(" to ")[1].split(" (")[0]]
    assert cross, dispatched[:3]
    # No machine ever appears instantly: every manufactured machine
    # was created in transit (delivered machines have a delivered_day).
    for m in w.machines.values():
        if m.status != "scrapped" and m.delivered_day is not None:
            assert m.delivered_day > 0


def test_forced_wear_scraps_and_creates_replacement_demand():
    w = _world(35)
    live = [m for m in w.machines.values() if m.status == "operating"]
    assert live, "no operating machine to wear out"
    m = live[0]
    owner = m.owner_id
    before = w.scrapped
    m.condition = 0.05
    w._repair_and_scrap()
    assert m.status == "scrapped"
    assert w.scrapped == before + 1
    assert owner in w._scrap_owners


def test_pickle_roundtrip_totals_identical():
    w = _world(20)
    before = w.totals()
    restored = pickle.loads(pickle.dumps(w))
    after = restored.totals()
    assert set(before) == set(after)
    for key in before:
        assert before[key] == after[key], key
    assert restored.day == w.day
    assert len(restored.machines) == len(w.machines)
