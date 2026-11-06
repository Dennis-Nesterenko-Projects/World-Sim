"""Tests for world_sim/security.py: forces, emergent radicalisation,
abstract disruption, and crackdown backlash. Abstract simulation
levels only; no real-world method detail is tested or asserted.
"""
from world_sim.neutral_gen import (
    COUNTRY_NAME,
    TOWN_IRON,
)
from world_sim.population_groups import PopulationGroup
from world_sim.security import (
    RadicalGroup, apply_response, act_succeeds, decide_response,
    make_military, make_police, replenish_radical, try_form_insurgent,
    try_form_lone_actor,
)


def _parent(grievance=0.9, resentment=0.7, cohesion=0.8, size=45.0):
    return PopulationGroup(
        entity_id="pop_displaced_test", name="Displaced Test Workers",
        size=size, grievance=grievance, cohesion=cohesion,
        resentment=resentment, tags={"quota_push", "shortage", "displaced"},
        location=TOWN_IRON, employer_node_id=None)


def test_forces_exist_with_capacity_and_loyalty():
    police = make_police()
    army = make_military()
    assert police.kind == "police" and police.capacity == 40.0
    assert police.loyalty == 0.90
    assert police.loyalty_to == f"{TOWN_IRON} town government"
    assert army.kind == "military" and army.capacity == 300.0
    assert army.loyalty == 0.95
    assert army.loyalty_to == f"{COUNTRY_NAME} central government"
    assert army.effectiveness() > police.effectiveness()
    assert police.patrol_effectiveness() < police.effectiveness()


def test_insurgent_not_below_higher_thresholds():
    # Below effective grievance.
    low = _parent(grievance=0.3, resentment=0.7)
    assert try_form_insurgent(low, day=1, conflict_reached_replacement=True) is None
    # Below resentment.
    low_r = _parent(resentment=0.3)
    assert try_form_insurgent(low_r, day=1, conflict_reached_replacement=True) is None
    # Below cohesion.
    low_c = _parent(cohesion=0.5)
    assert try_form_insurgent(low_c, day=1, conflict_reached_replacement=True) is None
    # No displacement/replacement yet: repeated refusal not reached.
    ok = _parent()
    assert try_form_insurgent(ok, day=1, conflict_reached_replacement=False) is None


def test_insurgent_forms_above_thresholds_from_displaced_parent():
    group = try_form_insurgent(_parent(), day=11, conflict_reached_replacement=True)
    assert group is not None
    assert group.kind == "insurgent"
    assert group.size < 45.0  # a fraction of its parent, not the whole parent
    assert group.size >= 5.0
    assert group.capability() > 0
    assert group.support > 0
    # Name is generated from parent + location + tags, not a fixed list.
    assert "Displaced Test Workers" in group.name
    assert TOWN_IRON in group.name
    assert group.name != "Insurgents"


def test_lone_actor_from_extreme_isolated_grievance_not_ordinary():
    isolated = _parent(grievance=0.95, resentment=0.75, cohesion=0.25, size=10.0)
    lone = try_form_lone_actor(isolated, day=20, last_lone_day=-99)
    assert lone is not None
    assert lone.kind == "lone_actor" and lone.size == 1.0
    # Ordinary group grievance with high cohesion: no lone actor.
    ordinary = _parent(grievance=0.7, resentment=0.4, cohesion=0.8)
    assert try_form_lone_actor(ordinary, day=20, last_lone_day=-99) is None
    # Suppressed parent: cohesion ignored, resentment still high.
    suppressed_parent = _parent(grievance=0.6, resentment=0.7, cohesion=0.8)
    lone2 = try_form_lone_actor(suppressed_parent, day=20, last_lone_day=-99,
                                suppressed_parent=True)
    assert lone2 is not None
    # Cooldown: no second lone actor within 5 days.
    assert try_form_lone_actor(isolated, day=22, last_lone_day=20) is None


def test_heavy_response_reduces_more_but_backlashes_more():
    def fresh():
        return RadicalGroup(entity_id="r1", name="Test Group", kind="insurgent",
                            size=20.0, secrecy=0.7, support=0.6,
                            location=TOWN_IRON)
    light_force = make_police()
    light = fresh()
    light_result = apply_response(light_force, "investigate", sympathy=0.6, radical=light)
    heavy_force = make_police()
    heavy = fresh()
    heavy_result = apply_response(heavy_force, "military", sympathy=0.6, radical=heavy)
    assert heavy.capability() < light.capability()
    assert heavy_result["resentment_delta"] > light_result["resentment_delta"]
    assert heavy_result["town_delta"] > light_result["town_delta"]
    assert heavy_result["cost"] > light_result["cost"]


def test_loyalty_falls_after_crackdown_on_high_sympathy_population():
    high = make_police()
    group = RadicalGroup(entity_id="r1", name="Test Group", kind="insurgent",
                         size=20.0, secrecy=0.7, support=0.8, location=TOWN_IRON)
    before = high.loyalty
    apply_response(high, "military", sympathy=0.8, radical=group)
    assert high.loyalty < before
    low = make_police()
    group2 = RadicalGroup(entity_id="r1", name="Test Group", kind="insurgent",
                          size=20.0, secrecy=0.7, support=0.1, location=TOWN_IRON)
    before_low = low.loyalty
    apply_response(low, "military", sympathy=0.1, radical=group2)
    assert before_low - low.loyalty < before - high.loyalty


def test_replenish_grows_unsuppressed_group_but_not_suppressed_one():
    group = RadicalGroup(entity_id="r1", name="Test Group", kind="insurgent",
                         size=6.0, secrecy=0.7, support=0.5, location=TOWN_IRON)
    replenish_radical(group, parent_resentment=0.8, parent_effective_grievance=0.95)
    assert group.size > 6.0
    assert group.support > 0.5
    suppressed = RadicalGroup(entity_id="r2", name="Test Group", kind="insurgent",
                              size=3.0, secrecy=0.7, support=0.5, location=TOWN_IRON)
    replenish_radical(suppressed, parent_resentment=0.8, parent_effective_grievance=0.95)
    assert suppressed.size == 3.0
    calm = RadicalGroup(entity_id="r3", name="Test Group", kind="insurgent",
                        size=6.0, secrecy=0.7, support=0.5, location=TOWN_IRON)
    replenish_radical(calm, parent_resentment=0.3, parent_effective_grievance=0.6)
    assert calm.size == 6.0


def test_act_succeeds_against_patrol_but_not_deployed_military():
    group = RadicalGroup(entity_id="r1", name="Test Group", kind="insurgent",
                         size=12.0, secrecy=0.8, support=0.6, location=TOWN_IRON)
    police = make_police()
    assert act_succeeds(group, police.patrol_effectiveness())
    army = make_military()
    assert not act_succeeds(group, army.patrol_effectiveness())
    assert decide_response(group, act_yesterday=True, acts_count=1) == "arrest"
    assert decide_response(group, act_yesterday=True, acts_count=2) == "military"
