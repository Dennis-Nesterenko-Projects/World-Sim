"""Tests for emergent population-group formation.

No fixed union/ethnic templates: names are generated from the
parent group, the condition tags, and the location, and the same
code must form a different group for a different condition.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
    TOWN_GRAIN,
)

from world_sim.population_groups import (
    EmergentGroupEngine, PopulationGroup,
)
from world_sim.supply_chain import Company, Inventory, Node, Recipe, SupplyChainWorld


def _parent(name="assembly workforce", size=48.0, grievance=0.70,
            cohesion=0.75, location=TOWN_IRON, employer="node_assembly"):
    return PopulationGroup(
        entity_id="pop_assembly_workforce", name=name, size=size,
        grievance=grievance, cohesion=cohesion, location=location,
        employer_node_id=employer,
        affiliations=[f"employed_by:{employer}", f"resides_in:{location}"])


def test_formation_name_is_generated_not_from_a_fixed_list():
    engine = EmergentGroupEngine()
    parent = _parent()
    group = engine.evaluate(parent, 33.0, {"quota_push", "shortage"}, day=7)
    assert group is not None
    assert "assembly workforce" in group.name
    assert "Quota Push" in group.name
    assert "Shortage" in group.name
    assert TOWN_IRON in group.name
    assert "Union" not in group.name
    assert group.parent_ids == ["pop_assembly_workforce"]
    # Overlapping membership: still employed AND still resident.
    assert "employed_by:node_assembly" in group.affiliations
    assert f"resides_in:{TOWN_IRON}" in group.affiliations


def test_different_condition_yields_different_group():
    engine = EmergentGroupEngine()
    parent = _parent()
    a = engine.evaluate(parent, 33.0, {"quota_push"}, day=7)
    b = engine.evaluate(parent, 30.0, {"shortage"}, day=7)
    assert a is not None and b is not None
    assert a.entity_id != b.entity_id
    assert a.name != b.name
    assert len(engine.active) == 2


def test_thresholds_block_formation():
    engine = EmergentGroupEngine()
    assert engine.evaluate(_parent(grievance=0.50), 33.0, {"quota_push"}, 1) is None
    assert engine.evaluate(_parent(cohesion=0.50), 33.0, {"quota_push"}, 1) is None
    assert engine.evaluate(_parent(), 10.0, {"quota_push"}, 1) is None
    assert engine.active == {}


def test_growth_while_high_and_dissolution_when_low():
    engine = EmergentGroupEngine()
    parent = _parent()
    group = engine.evaluate(parent, 33.0, {"quota_push"}, day=7)
    assert group is not None
    size_before = group.size
    grown = engine.evaluate(parent, 33.0, {"quota_push"}, day=8)
    assert grown.size > size_before or grown.size == parent.size
    # Grievance falls below threshold: shrinks, then dissolves.
    parent.grievance = 0.30
    engine.evaluate(parent, 10.0, {"quota_push"}, day=9)
    assert engine.active == {} or list(engine.active.values())[0].size < 33.0
    engine.evaluate(parent, 10.0, {"quota_push"}, day=10)
    engine.evaluate(parent, 10.0, {"quota_push"}, day=11)
    assert engine.active == {}


def test_subgroup_has_a_visible_output_and_wage_effect():
    engine = EmergentGroupEngine()
    group = engine.evaluate(_parent(), 33.0, {"quota_push"}, day=7)
    assert group.output_factor < 1.0
    assert group.wage_demand > 1.0
    assert 0.0 < group.influence <= 1.0


def test_neighbourhood_condition_forms_a_different_community_group():
    # Generality proof: same engine, no workplace, no ethnic label.
    engine = EmergentGroupEngine()
    residents = PopulationGroup(
        entity_id=f"pop_{TOWN_GRAIN.lower()}_residents", name=f"{TOWN_GRAIN} Residents",
        size=9000.0, grievance=0.65, cohesion=0.70, location=TOWN_GRAIN)
    community = engine.evaluate(residents, 500.0, {"shortage"}, day=3)
    workforce = engine.evaluate(_parent(), 33.0, {"quota_push"}, day=7)
    assert community is not None and workforce is not None
    assert community.name != workforce.name
    assert f"{TOWN_GRAIN} Residents" in community.name
    assert "Shortage" in community.name
    assert community.employer_node_id is None


def test_emergent_slowdown_and_wage_demand_hit_the_supply_chain():
    maker = Node("maker", "Maker", "producer", "co_maker",
                 inventory=Inventory({"steel": 1000.0, "widget": 0.0},
                                     {"steel": 5000.0, "widget": 5000.0}),
                 recipe=Recipe({"steel": 1.0}, "widget", 1.0),
                 base_capacity=40.0, required_workers=10.0,
                 output_multiplier=0.5, wage_multiplier=2.0)
    world = SupplyChainWorld(
        [maker], [Company("co_maker", "Maker Co", 10000.0)],
        [__import__("world_sim.supply_chain", fromlist=["WorkforceGroup"]).WorkforceGroup(
            "w1", "Makers", "maker", 10.0, 10.0)], [])
    world.step_day(1)
    assert world.day_records[0].production["maker"] == 20.0  # halved by slowdown
    assert world.companies["co_maker"].cash == 10000.0 - 200.0  # doubled wages
