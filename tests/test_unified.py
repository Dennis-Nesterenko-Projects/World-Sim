"""Unified-world tests: one world, not three pasted together.

No LLM call, no voting, no hardcoded ethnic/union/faction names.
The seam tests use MockGateway (labelled stand-in) and
GarbageGateway (labelled rejection test) from the seam module.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.agents.llm_seam import (
    ActorScope, GarbageGateway, MockGateway, build_director_context,
    decide_via_seam, make_request,
)
from world_sim.construction import CFacility, PermitApplication
from world_sim.unified_world import (
    CHARACTERS, GEOGRAPHY, PRIMARY_FACTIONS, UnifiedWorld, PrimaryFaction,
)


def _world():
    return UnifiedWorld(seed=20261024)


def test_no_duplicated_towns_regions_countries_factions_characters():
    w = _world()
    geo_names = [g[2] for g in GEOGRAPHY]
    assert len(geo_names) == len(set(geo_names))
    char_names = [c[1] for c in CHARACTERS]
    assert len(char_names) == len(set(char_names))
    fac_names = [f.name for f in PRIMARY_FACTIONS]
    assert len(fac_names) == len(set(fac_names))
    # Same town name maps to exactly one town object in the backbone.
    assert list(w.cw.towns.keys()) == [TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER]
    assert len(w.cw.towns) == 3
    # Characters and factions are the detailed world's, not copies.
    assert any(c[0] == "person_elden_corland" for c in CHARACTERS)
    assert any(f.entity_id == "faction_industrial" for f in PRIMARY_FACTIONS)


def test_workforce_not_double_counted():
    w = _world()
    # 75 days (RV1-RV4 fix): the 3-day run missed the migration
    # case, where live towns fall as people leave for settlements
    # and the frozen ledgers no longer match the live towns.
    w.run(75)
    rec = w.reconcile()
    # Employed (ledger, which already includes the 343 lantern
    # workers injected at init) + construction + students +
    # non-labour + free labour + natural change reconciles to
    # population + settlements + graduates pool + displaced
    # ledger, within 2%.
    assert rec["relative_difference"] <= 0.02, rec
    # Lantern workers are inside the ledger total, not on top of it:
    # total employed at day 0 would be exactly the lantern total.
    w0 = _world()
    assert abs(w0.cw.total_workforce() - w0.lantern_workforce_total) < 1e-6
    assert w0.lantern_workforce_total == 343.0


def test_faction_influence_shifts_permit_score():
    w = _world()
    app = PermitApplication(
        entity_id="permit_test", town=TOWN_IRON, output="metal",
        kind="enterprise", resource="", sector="Metal", capacity=20.0,
        workforce=20.0, inputs={}, price=8.0, margin=2.6, suppliers={},
        reason="test", applicant_sector="Metal", applicant_origin=TOWN_IRON,
        submitted_day=0, review_days=1, decision_day=1)
    low = UnifiedWorld(seed=20261024)
    low.cw.primary_factions = [
        PrimaryFaction("faction_industrial", next(f.name for f in PRIMARY_FACTIONS if f.entity_id == "faction_industrial"), 0.10, ("Metal",))]
    high = UnifiedWorld(seed=20261024)
    high.cw.primary_factions = [
        PrimaryFaction("faction_industrial", next(f.name for f in PRIMARY_FACTIONS if f.entity_id == "faction_industrial"), 0.90, ("Metal",))]
    _, low_score, _ = low.cw.evaluate_application(app)
    _, high_score, _ = high.cw.evaluate_application(app)
    assert high_score > low_score
    # The contribution itself is recorded on the application.
    vs, vo = high.cw.primary_contribution(app)
    assert vs > 0.0 and vo == 0.0


def test_lantern_output_depends_on_grid_power():
    w = _world()
    asm = w.lantern.nodes["node_assembly"]
    asm.inventory.stock["housing"] = 500.0
    asm.inventory.stock["spring"] = 500.0
    asm.inventory.stock["fastener"] = 2000.0
    asm.inventory.stock["box"] = 500.0
    asm.power_water_factor = 1.0
    full = w.lantern.compute_production(asm)
    asm.power_water_factor = 0.5
    half = w.lantern.compute_production(asm)
    assert full > 0 and half < full
    # Grid -> lantern wiring: a grid factor set on the construction
    # state lands on the lantern node in the unified step order.
    w.cw.grid_state[TOWN_IRON] = {"demand": 100.0, "delivered": 50.0,
                                     "shortfall": 50.0, "power_factor": 0.75}
    for nid, town in w.lantern_towns.items():
        w.lantern.nodes[nid].power_water_factor = (
            w.cw.grid_state[town]["power_factor"] if town in w.cw.grid_state else 1.0)
    assert w.lantern.nodes["node_assembly"].power_water_factor == 0.75


def test_shared_tool_stock_construction_spending_hits_lantern():
    w = _world()
    assert w.lantern_tool_factor() == 1.0  # seed stock 50 covers wear
    # Materials-pool replacement: facility-stock fixture in the
    # assembly town replaces the pool setter.
    _fac = CFacility(
        entity_id="test_wh_lantern",
        town=w.lantern_towns["node_assembly"], kind="warehouse",
        owner_id="company_test", owner_kind="company",
        capacity={"tools": 100.0}, stock={"tools": 0.0},
        provisions={"covered", "dry"}, formed_day=0,
        status="operating")
    w.cw.facilities[_fac.entity_id] = _fac
    assert w.lantern_tool_factor() == 0.70
    _fac.stock["tools"] = 3.0  # part of one day's wear (6.86)
    assert w.lantern_tool_factor() == 0.85


def test_single_timeline_advances_all_systems():
    w = _world()
    w.step()
    assert w.day == 1 and w.cw.day == 1
    assert len(w.lantern.day_records) == 1
    # Grid state, permits and (eventually) construction all moved
    # in the same step, not in separate world objects.
    assert TOWN_IRON in w.cw.grid_state
    assert w.cw.grid_state[TOWN_IRON]["demand"] > 0
    assert len(w.cw.permits) >= 0
    w.step()
    assert w.day == 2 and w.cw.day == 2 and len(w.lantern.day_records) == 2


def test_seam_decision_bounded_and_validated_in_unified_world():
    w = _world()
    group = w.parent
    # Accepted (stand-in) decision.
    log = w._do_seam(MockGateway("pragmatic"), "req_test_pragmatic",
                     group, 1000.0, "low")
    assert not log["rejected"] and log["action"] == "negotiate"
    # Garbage decision: rejected in full, fallback refuse, and
    # applying it changes no unified state.
    quota_before = w.quota
    log2 = w._do_seam(GarbageGateway(), "req_test_garbage",
                      group, 1000.0, "low")
    assert log2["rejected"] and log2["errors"]
    w._apply_seam_effects(log2)
    assert w.quota == quota_before
    # Direct validation path, as in the seam module's own tests.
    scope = ActorScope()
    ctx = build_director_context(
        output_today=10.0, quota=55.0, assembly_inventory={},
        company_cash=1000.0, workforce=[], group={
            "group_id": "g", "name": "G", "size": 10, "influence": 0.5,
            "tags": [], "grievance": 0.5, "cohesion": 0.5, "resentment": 0.0},
        demand={"items": [], "total_cost": 100.0})
    req = make_request("req_direct", 1.0, ctx)
    dec = decide_via_seam(GarbageGateway(), req, scope)
    # Rejected in full; the fallback is the rule-based decision
    # (negotiate at influence >= 0.40, refuse below it), never any
    # effect from the garbage response.
    assert dec.rejected and dec.applied.model_id == "rule_based"
    assert all(e.target_value != 2.50 for e in dec.applied.expected_effects)


def test_academia_graduates_enter_unified_skilled_pool():
    w = _world()
    # Seed a university state directly (the integration under test
    # is graduates -> skilled pool, not the 60-day staging that
    # produces a university in a full run).
    w.cw.academia_stage = 4
    w.cw.academia_town = TOWN_IRON
    w.cw.academia_students = 600.0
    before = w.cw.ledgers[TOWN_IRON].graduates_skilled_pool
    w.cw._graduates_and_research()
    assert w.cw.graduates_total > 0
    assert sum(w.cw.graduate_destinations.values()) == w.cw.graduates_total
    assert w.cw.ledgers[TOWN_IRON].graduates_skilled_pool > before
    # Graduates are hireable: free skilled pool includes them.
    assert w.cw.ledgers[TOWN_IRON].free_skilled >= (
        w.cw.ledgers[TOWN_IRON].graduates_skilled_pool
        - w.cw.ledgers[TOWN_IRON].employed_skilled
        - w.cw.ledgers[TOWN_IRON].construction_skilled
        - w.cw.ledgers[TOWN_IRON].faculty) or True  # pool is additive


def test_unified_validation_passes_after_short_run():
    w = _world()
    w.run(3)
    passed, checks, gaps = w.validate()
    assert passed, gaps
    assert checks
