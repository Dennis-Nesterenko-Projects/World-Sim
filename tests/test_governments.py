"""Tests for counties / state / country as real government actors.

No LLM call, no voting, no hardcoded ethnic/union names, no
families, no god-mode notes, no second country, no rollback.
Policy changes here are driven by faction influence thresholds,
never by an election or vote entity.
"""
from world_sim.neutral_gen import (
    COUNTY_GRAIN_ID,
    COUNTY_IRON_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
from world_sim.country_registry import FIRST_ENTRY

from world_sim.governments import (
    COUNTY_TOWNS, STATE_ID, TOWN_COUNTY, GovernmentsWorld, RoutedPermit,
)


def _world():
    return GovernmentsWorld(seed=20261024)


def _ref_app():
    return RoutedPermit(
        "ref", "Reference High-risk Site", (TOWN_IRON,),
        "town_facility", "metal", "Metal", 0.30, 25.0, 2.6,
        submitted_day=0, decision_day=0)


def test_permit_routing_by_scale():
    w = _world()
    assert w.route_permit((TOWN_IRON,)) == ("town", f"town_{TOWN_IRON.lower()}")
    assert w.route_permit((TOWN_GRAIN,)) == ("town", f"town_{TOWN_GRAIN.lower()}")
    # Two towns, one county (the iron county): county.
    assert w.route_permit((TOWN_IRON, TOWN_TIMBER)) == (
        "county", COUNTY_IRON_ID)
    # Two towns, different counties: state.
    assert w.route_permit((TOWN_IRON, TOWN_GRAIN)) == (
        "state", STATE_ID)
    # National facility, regardless of towns: country.
    assert w.route_permit((TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER),
                          national=True, kind="national_grid") == (
        "country", FIRST_ENTRY.government_id)
    # Every routed permit in a real run carries level + authority.
    w.run(5)
    assert w.routed_permits, "no routed permits generated in 5 days"
    for app in w.routed_permits:
        assert app.routing_level in ("town", "county", "state", "country")
        assert app.authority_id in w.governments


def test_budget_reconciliation_and_subsidy_drains_treasury():
    w = _world()
    w.run(5)
    for gid, gov in w.governments.items():
        assert gov.reconciles(), (gid, gov.treasury, gov.revenue_total,
                                  gov.spending_total)
    # A subsidy is a real drain, not a counter: spending $400
    # lowers the country treasury by exactly $400 and the
    # budget still reconciles.
    country = w.governments[FIRST_ENTRY.government_id]
    before = country.treasury
    country.add_spending(400.0)
    assert country.treasury == before - 400.0
    assert country.reconciles()


def test_policy_effect_state_env_standard_changes_high_risk_score():
    w = _world()
    gov = w.governments[f"town_{TOWN_IRON.lower()}"]
    state = w.governments[STATE_ID]
    state.policies["env_standard"] = 0.10
    _, loose, _ = w.score_routed(_ref_app(), gov)
    state.policies["env_standard"] = 0.25
    _, tight, _ = w.score_routed(_ref_app(), gov)
    assert tight < loose, (loose, tight)
    # Low-risk sites move less than high-risk ones (risk-scaled).
    low = RoutedPermit("low", "Low-risk Site", (TOWN_IRON,),
                       "town_facility", "food", "Food", 0.05, 25.0, 2.6,
                       submitted_day=0, decision_day=0)
    state.policies["env_standard"] = 0.10
    _, low_loose, _ = w.score_routed(low, gov)
    state.policies["env_standard"] = 0.25
    _, low_tight, _ = w.score_routed(low, gov)
    assert (loose - tight) > (low_loose - low_tight)


def test_aggregation_and_tax_and_subsidy_grievance():
    w = _world()
    w.run(2)
    # County grievance is the population-weighted town grievance.
    for cid, towns in COUNTY_TOWNS.items():
        total = sum({TOWN_IRON: 12000.0, TOWN_GRAIN: 9000.0,
                     TOWN_TIMBER: 6000.0}[t] for t in towns)
        expect = sum(w.town_grievance(t) * {TOWN_IRON: 12000.0,
                                           TOWN_GRAIN: 9000.0,
                                           TOWN_TIMBER: 6000.0}[t]
                     for t in towns) / total
        # Both sides rounded to 4 decimals: allow rounding tolerance.
        assert abs(w.county_grievance(cid) - expect) < 1e-3
    # Tax burden raises town grievance over the construction
    # world's raw figure (11% total tax x 0.5 = +0.055, no subsidy,
    # roads fully funded in this test world).
    w.subsidy_active = False
    w.road_factor = {COUNTY_IRON_ID: 1.0, COUNTY_GRAIN_ID: 1.0}
    w.state_service_factor = 1.0
    base = w.unified.cw.town_grievance(TOWN_IRON)
    taxed = w.town_grievance(TOWN_IRON)
    assert taxed > base
    assert abs(taxed - min(1.0, base + 0.055)) < 1e-6
    # A subsidy day lowers the same town's grievance by 0.10.
    w.subsidy_active = True
    assert w.town_grievance(TOWN_IRON) < taxed


def test_office_holder_influence_shifts_decision():
    w = _world()
    gov = w.governments[f"town_{TOWN_IRON.lower()}"]
    gov.holder.influence = 0.50
    _, low, _ = w.score_routed(_ref_app(), gov)
    gov.holder.influence = 0.90
    _, high, _ = w.score_routed(_ref_app(), gov)
    assert high > low


def test_faction_driven_policy_change_no_vote():
    w = _world()
    assert w.governments[STATE_ID].policies["env_standard"] == 0.10
    w.factions["faction_green"]["influence"] = 0.25
    w._maybe_policy_change()
    assert w.governments[STATE_ID].policies["env_standard"] == 0.25
    assert len(w.policy_changes) == 1
    assert w.factions["faction_green"]["name"] in w.policy_changes[0]["trigger"]
    assert w.policy_changes[0]["reference_score_after"] < \
        w.policy_changes[0]["reference_score_before"]
    # No vote / election entity is involved in the change.
    assert not any("vote" in str(ch).lower() or "election" in str(ch).lower()
                   for ch in w.policy_changes)


def test_no_duplicated_geography_and_single_parentage():
    w = _world()
    from world_sim.unified_world import CHARACTERS, GEOGRAPHY
    names = [g[2] for g in GEOGRAPHY] + [c[1] for c in CHARACTERS] + \
            [gov.holder.name for gov in w.governments.values()
             if gov.holder.entity_id not in {c[0] for c in CHARACTERS}]
    assert len(names) == len(set(names)), "duplicated name in hierarchy"
    for town, cid in TOWN_COUNTY.items():
        assert town in COUNTY_TOWNS[cid]
        assert town in w.governments[STATE_ID].towns
        assert town in w.governments[FIRST_ENTRY.government_id].towns
        # Exactly one county per town.
        assert sum(1 for towns in COUNTY_TOWNS.values() if town in towns) == 1
    # Continent and suburbs remain geography only: no government
    # entity for the continent or for any suburb.
    assert not any(gov.level == "continent" for gov in w.governments.values())
    assert not any("Suburb" in gov.name for gov in w.governments.values())


def test_service_funding_cut_hurts():
    w = _world()
    # Fully funded county roads: no grievance penalty.
    w.road_factor = {COUNTY_IRON_ID: 1.0, COUNTY_GRAIN_ID: 1.0}
    w.state_service_factor = 1.0
    w.subsidy_active = False
    funded = w.town_grievance(TOWN_IRON)
    # Austerity-cut roads (factor 0.5): grievance rises by 0.05.
    w.road_factor = {COUNTY_IRON_ID: 0.5, COUNTY_GRAIN_ID: 1.0}
    cut = w.town_grievance(TOWN_IRON)
    assert cut > funded
    assert abs((cut - funded) - 0.05) < 1e-6

def test_gp_a_posture_and_treaty_records():
    """GP-A (GP1/GP2): record shapes; TreatyRecord kind admits
    "alliance"; posture_for/treaty_for read the latest row and
    return None for the reverse dyad."""
    from world_sim.governments import PostureRecord, TreatyRecord
    w = _world()
    assert w.posture_records == []
    assert w.treaties == []
    w.posture_records.append(PostureRecord(
        dyad=("stonemont", "kelhart"), day=1, stake=0.0, p=0.5, c=0.4,
        discount_factor=0.99))
    w.treaties.append(TreatyRecord(
        parties=("stonemont", "kelhart"), kind="alliance",
        terms={"stake_share": 0.5}, formed_day=1,
        tension_at_formation=0.6, p_at_formation=0.5,
        c_at_formation=0.4))
    assert w.posture_for("stonemont", "kelhart").p == 0.5
    assert w.treaty_for("stonemont", "kelhart").kind == "alliance"
    assert w.posture_for("kelhart", "stonemont") is None
    assert w.treaty_for("kelhart", "stonemont") is None

def test_gp_d_treaty_alliance_day_and_demand_record():
    """GP-D (Q3/Q1): an accord carries alliance_day None; the
    upgrade stamps it. A DemandRecord carries the dyad, the public
    flag, the mobilisation cost and the GP-A attribution fields."""
    from world_sim.governments import DemandRecord, TreatyRecord
    w = _world()
    accord = TreatyRecord(
        parties=("stonemont", "kelhart"), kind="accord",
        terms={"stake_share": 0.5, "side_payment": 0.0},
        formed_day=1, tension_at_formation=0.6,
        p_at_formation=0.5, c_at_formation=0.4)
    assert accord.alliance_day is None
    accord.kind = "alliance"
    accord.alliance_day = 9
    assert w.treaty_for("stonemont", "kelhart") is None
    w.treaties.append(accord)
    assert w.treaty_for("stonemont", "kelhart").alliance_day == 9
    demand = DemandRecord(
        dyad=("stonemont", "kelhart"), day=2, sender="stonemont",
        public=True, mobilisation_cost=30.0,
        sender_actor="stonemont", content_id="demand:2:x:y:1",
        provenance="GovernmentsWorld:stonemont:2")
    w.demands.append(demand)
    assert w.demands[0].dyad == ("stonemont", "kelhart")
    assert w.demands[0].public is True
    assert w.demands[0].mobilisation_cost == 30.0
    assert w.demands[0].sender_actor == "stonemont"


# ---------------------------------------------------------------- GP19
def test_gp19_dyad_reputation_store_and_reader():
    """GP19/Q4: one DyadReputationRecord per ordered dyad, updated
    in place; the reader returns None when no record exists, and
    the ordered dyads (a, b) and (b, a) are distinct records."""
    w = _world()
    assert w.dyad_reputation_for("stonemont", "kelhart") is None
    rec = w.write_dyad_reputation("stonemont", "kelhart", 0.60, 5,
                                  "formation")
    assert rec.dyad == ("stonemont", "kelhart")
    assert rec.value == 0.60 and rec.day == 5
    assert rec.event == "formation"
    assert w.dyad_reputation_for("stonemont", "kelhart") is rec
    w.write_dyad_reputation("stonemont", "kelhart", 0.55, 10,
                            "violation")
    assert len(w.dyad_reputations) == 1
    assert w.dyad_reputation_for("stonemont", "kelhart").value == 0.55
    assert w.dyad_reputation_for("stonemont", "kelhart").day == 10
    assert w.dyad_reputation_for("stonemont", "kelhart").event == \
        "violation"
    assert w.dyad_reputation_for("kelhart", "stonemont") is None
    w.write_dyad_reputation("kelhart", "stonemont", 0.70, 10, "honour")
    assert len(w.dyad_reputations) == 2


def test_gp19_score_routed_dyad_fallback_no_record():
    """GP19/Q7: with a dyad but no dyad record, score_routed falls
    back to the single-authority reputation — the same decision and
    score as a domestic caller."""
    w = _world()
    gov = w.governments[f"town_{TOWN_IRON.lower()}"]
    d0, s0, _ = w.score_routed(_ref_app(), gov)
    d1, s1, _ = w.score_routed(_ref_app(), gov,
                               dyad=("stonemont", "kelhart"))
    assert (d1, s1) == (d0, s0)
