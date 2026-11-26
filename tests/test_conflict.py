"""Tests for world_sim/conflict.py: demands, decisions, escalation,
replacement, displaced persistence and resentment.

No LLM, no voting, no scripted day-X outcome: decisions follow the
documented rule over influence, cash and stubbornness.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

from world_sim.conflict import (
    Authority, ConflictState, Decision,
    generate_demands, make_displaced_group, political_spillover,
    solidarity_bump, town_spillover, training_factor,
)
from world_sim.population_groups import (
    EmergentGroupEngine, PopulationGroup,
)


def _group(tags, size=48.0, influence=0.60, grievance=0.70, cohesion=0.75):
    g = PopulationGroup(
        entity_id="pop_assembly_workforce", name="assembly workforce",
        size=size, grievance=grievance, cohesion=cohesion, tags=set(tags),
        location=TOWN_IRON, employer_node_id="node_assembly")
    g.influence = influence
    g.update_effects(48.0)
    # update_effects recomputes influence from share/cohesion/grievance;
    # restore the intended influence for decision tests.
    g.influence = influence
    return g


def test_demand_generation_from_tags():
    quota = generate_demands(_group({"quota_push"}))
    assert any(i.kind == "lower_quota" for i in quota.items)
    shortage = generate_demands(_group({"shortage"}))
    kinds = {i.kind for i in shortage.items}
    assert "restore_supply" in kinds and "raise_wages" in kinds
    displaced = generate_demands(_group({"displaced"}))
    kinds = {i.kind for i in displaced.items}
    assert "rehire" in kinds and "compensation" in kinds
    assert quota.items != shortage.items


def test_flexible_authority_concedes_expensive_group_does_not():
    # High influence, cheap demand, flexible -> concede.
    cheap = generate_demands(_group({"price_spike"}, size=20.0, influence=0.80))
    decision = Authority("auth", "Mgmt", stubbornness=0.10, cash=500000.0).decide(cheap)
    assert decision.action == "concede"
    # Stubborn, expensive demand -> refuse.
    expensive = generate_demands(_group({"quota_push", "shortage"}, influence=0.42))
    decision = Authority("auth", "Mgmt", stubbornness=0.95, cash=500000.0).decide(expensive)
    assert decision.action == "refuse"


def test_refusal_escalates_to_strike_and_concession_reduces_grievance():
    group = _group({"quota_push", "shortage"})
    conflict = ConflictState(group_id=group.entity_id, group_name=group.name)
    authority = Authority("auth", "Mgmt", stubbornness=0.95, cash=500000.0)
    demand = generate_demands(group)
    conflict.demand = demand
    conflict.advance(authority.decide(demand), group)
    assert conflict.stage == "refused"
    assert conflict.output_multiplier() == 0.85
    # Two more refused days (no new decision) -> strike, near-zero output.
    conflict.advance(None, group)
    conflict.advance(None, group)
    assert conflict.stage == "strike"
    assert conflict.output_multiplier() == 0.05
    # Concession branch: grievance falls, group can then shrink.
    group2 = _group({"quota_push"})
    before = group2.grievance
    conflict2 = ConflictState(group_id=group2.entity_id, group_name=group2.name)
    conflict2.advance(Decision(action="concede", reason="test"), group2)
    assert group2.grievance < before
    assert conflict2.stage == "resolved"


def test_after_strike_authority_capitulates_and_nothing_hired():
    # F2: replacement deleted — a strike ends in capitulation, never a hire.
    # All-vacant outcome: nothing hired, no cost, reputation untouched.
    authority = Authority("auth", "Mgmt", stubbornness=0.95, cash=500000.0)
    group = _group({"quota_push", "shortage"})
    demand = generate_demands(group)
    decision = authority.decide_after_strike(demand)
    assert decision.action == "concede"
    # No replacement attempt ever happens: reputation stays at 1.0.
    assert authority.labour_reputation == 1.0
    # The strike resolves on concession, grievance falls.
    conflict = ConflictState(group_id=group.entity_id, group_name=group.name)
    conflict.demand = demand
    conflict.advance(decision, group)
    assert conflict.stage == "resolved"
    # The displaced group is still formed (displacement persists).
    displaced = make_displaced_group(group, size=48.0)
    assert displaced.status == "displaced"
    assert displaced.size == 48.0
    # Training: labourers recover faster than technicians (kept).
    assert training_factor("labourers", 0) == 0.40
    assert training_factor("technicians", 0) == 0.30
    assert training_factor("labourers", 3) == 0.95
    assert training_factor("technicians", 3) == 0.85


def test_displaced_persists_with_slow_resentment_decay_and_amplification():
    original = _group({"quota_push", "shortage"})
    original.resentment = 0.29
    displaced = make_displaced_group(original, size=48.0)
    assert displaced.status == "displaced"
    assert displaced.size == 48.0
    assert "displaced" in displaced.tags
    assert displaced.resentment == 0.64  # 0.29 + 0.35 displacement bump
    assert displaced.employer_node_id is None
    # Resentment decays slower than grievance.
    displaced.grievance = 0.85
    for _ in range(10):
        displaced.decay_day()
    assert displaced.resentment > displaced.grievance  # 0.64*0.98^10 vs 0.85*0.90^10
    # Resentment amplifies a later formation: raw grievance below
    # threshold, effective grievance above it.
    engine = EmergentGroupEngine()
    displaced.grievance = 0.40
    displaced.resentment = 0.60  # effective = 0.40 + 0.30 = 0.70
    displaced.cohesion = 0.70
    formed = engine.evaluate(displaced, 33.0, {"displaced"}, day=13)
    assert formed is not None
    assert formed.resentment == displaced.resentment


def test_resentment_carries_on_split_and_spillover_is_proportional():
    group = _group({"quota_push"})
    group.resentment = 0.60
    child = group.split(0.5, "pop_child", "Child Group")
    assert child.resentment == 0.60  # carried, never reset to zero
    assert child.size == 24.0 and group.size == 24.0
    assert solidarity_bump(0.60) == 0.09
    assert town_spillover(48.0, 327.0, 0.70) > town_spillover(10.0, 327.0, 0.70)
    scores = political_spillover(group)
    assert "town_council_pressure" in scores and "faction_pressure" in scores
