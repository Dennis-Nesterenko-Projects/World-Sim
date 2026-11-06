"""Tests for world_sim/supply_chain.py. No engine, no LLM, no I/O."""

from world_sim.supply_chain import (
    Company, Inventory, Node, Recipe, SupplyChainWorld, TransportLink,
    WorkforceGroup,
)


def _world():
    maker = Node("maker", "Maker", "producer", "co_maker",
                 inventory=Inventory({"steel": 100.0, "widget": 0.0},
                                     {"steel": 500.0, "widget": 500.0}),
                 recipe=Recipe({"steel": 2.0}, "widget", 1.0),
                 base_capacity=40.0, required_workers=10.0)
    store = Node("store", "Store", "store", "co_store",
                 inventory=Inventory({"packaged_lantern": 100.0},
                                     {"packaged_lantern": 500.0}),
                 base_price=110.0, demand_per_day=50.0,
                 price_reference_stock=100.0)
    world = SupplyChainWorld(
        [maker, store],
        [Company("co_maker", "Maker Co", 10000.0),
         Company("co_store", "Store Co", 10000.0)],
        [WorkforceGroup("w1", "Makers", "maker", 10.0, 10.0)],
        [])
    return world, maker, store


def test_inventory_never_negative_and_capped():
    inv = Inventory({"a": 5.0}, {"a": 10.0})
    assert inv.consume("a", 9.0) == 5.0
    assert inv.get("a") == 0.0
    assert inv.add("a", 99.0) == 10.0
    assert inv.get("a") == 10.0


def test_production_limited_by_scarcest_input():
    world, maker, _ = _world()
    # Steel allows 50 widgets, capacity allows 40 -> capacity binds first.
    assert world.compute_production(maker) == 40.0
    # Cut steel to 30 -> only 15 widgets, even though capacity is 40.
    maker.inventory.stock["steel"] = 30.0
    assert world.compute_production(maker) == 15.0
    # Plenty of steel, but a spring-style second input at zero binds to 0.
    maker.recipe.inputs["spring"] = 1.0
    maker.inventory.stock["steel"] = 1000.0
    assert world.compute_production(maker) == 0.0


def test_workforce_shortfall_reduces_production():
    world, maker, _ = _world()
    maker.inventory.stock["steel"] = 1000.0
    # 5 of 10 required workers -> half of the 40 capacity.
    world.workforce[0].workers = 5.0
    assert world.compute_production(maker) == 20.0
    # Halted -> zero regardless of stock and workforce.
    maker.halted = True
    assert world.compute_production(maker) == 0.0


def test_transport_delivers_only_after_lead_time():
    source = Node("src", "Source", "producer", "co_src",
                  inventory=Inventory({"item": 100.0}, {"item": 500.0}))
    dest = Node("dst", "Dest", "distribution", "co_dst",
                inventory=Inventory({"item": 0.0}, {"item": 500.0}))
    world = SupplyChainWorld(
        [source, dest],
        [Company("co_src", "Src Co", 1000.0), Company("co_dst", "Dst Co", 1000.0)],
        [], [TransportLink("link1", "src", "dst", "item", 50.0, 2, 10.0, 200.0)])
    world.step_day(1)
    assert dest.inventory.get("item") == 0.0  # dispatched, still in transit
    assert world.in_transit_qty("link1") == 50.0
    world.step_day(2)
    assert dest.inventory.get("item") == 0.0  # arrives day 3, not day 2
    world.step_day(3)
    assert dest.inventory.get("item") == 50.0


def test_store_price_rises_when_stock_is_low():
    world, _, store = _world()
    store.inventory.stock["packaged_lantern"] = 100.0
    assert world.store_price(store) == 110.0
    store.inventory.stock["packaged_lantern"] = 50.0
    assert world.store_price(store) == 165.0
    store.inventory.stock["packaged_lantern"] = 0.0
    assert world.store_price(store) == 220.0


def test_cash_moves_buyer_to_seller_on_arrival_not_dispatch():
    source = Node("src", "Source", "producer", "co_src",
                  inventory=Inventory({"item": 100.0}, {"item": 500.0}))
    dest = Node("dst", "Dest", "distribution", "co_dst",
                inventory=Inventory({"item": 0.0}, {"item": 500.0}))
    world = SupplyChainWorld(
        [source, dest],
        [Company("co_src", "Src Co", 1000.0), Company("co_dst", "Dst Co", 1000.0)],
        [], [TransportLink("link1", "src", "dst", "item", 50.0, 1, 10.0, 200.0)])
    world.step_day(1)
    assert world.companies["co_src"].cash == 1000.0  # dispatch: no payment yet
    assert world.companies["co_dst"].cash == 1000.0
    world.step_day(2)  # arrival day
    assert world.companies["co_src"].cash == 1500.0
    assert world.companies["co_dst"].cash == 500.0


def test_history_index_is_per_entity_not_a_global_scan():
    world, maker, _ = _world()
    world.step_day(1)
    assert "maker" in world.history_index
    assert all(c.entity_id == "maker" for c in world.history_index["maker"])
    assert world.day_records[0].changed_entities == sorted(
        {c.entity_id for changes in world._day_delta.values() for c in changes})
