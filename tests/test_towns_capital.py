"""Tests for the new-town pop-up option + capital city designation.

No run numbers are asserted from memory: the full-run test
asserts structure (mode, trigger, conservation, capital
identity) and reads the run's own totals, while the
small-world tests prove the mode switch, the growth-only
trigger, the lifted cap, charter routing, county promotion,
capital budget identity, and distress/closure.
"""
from world_sim.neutral_gen import (
    COUNTY_IRON_ID,
    STATE_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
    COUNTY_IRON_NAME,
)
from world_sim.country_registry import FIRST_ENTRY

from world_sim.expansion import (
    COUNTY_POP_MIN, MAX_SETTLEMENTS,
    MIN_YOUNGEST_SETTLEMENT_POP, ExpansionWorld, Settlement,
    SettlementEnterprise,
)
from world_sim.towns_capital import (
    CAPITAL_SEED, CAPITAL_TOWN, POP_GROWTH_TOTAL_MIN, TownsCapitalWorld,
)


def _exp():
    return ExpansionWorld(seed=20261024)


def test_pressure_mode_is_default_and_cap_is_two():
    exp = _exp()
    assert exp.expansion_mode == "pressure"
    assert exp.max_settlements_limit == float(MAX_SETTLEMENTS)
    assert MAX_SETTLEMENTS == 2


def test_population_growth_starts_candidate_without_pressure():
    exp = _exp()
    exp.expansion_mode = "population_growth"
    exp.max_settlements_limit = float("inf")
    # Suppress pressure entirely: no town is pressured, so the
    # old trigger cannot fire.
    exp._pressured_towns = lambda: []
    exp._pop_growth_ready = True
    exp.step()
    assert exp._candidate is not None
    assert exp._candidate.trigger == "population_growth"
    # Growth candidates are country-wide: all backbone towns
    # are origins, so the charter routes to the state.
    assert set(exp._candidate.origins) == {TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER}
    assert exp._candidate.charter_level == "state"


def test_pressure_alone_never_starts_candidate_in_growth_mode():
    exp = _exp()
    exp.expansion_mode = "population_growth"
    exp.max_settlements_limit = float("inf")
    exp._pop_growth_ready = False
    # Force every town to look pressured for the full window.
    exp._pressure_days = {t: 10 for t in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)}
    exp.step()
    assert exp._candidate is None


def test_third_town_can_form_under_growth_option():
    # L3b: settlements no longer grow on a flat preset, and
    # this stack has no food layer, so a founded town sits at
    # founding size and the brake blocks the next candidate
    # forever. That is the finding, not a re-imposed cap. To
    # prove the cap of 2 is still lifted, the test fills the
    # youngest town to the brake threshold through real flow
    # rows (scenario setup, people come from the origins) and
    # lets the live lifecycle found the next one, twice.
    exp = _exp()
    exp.expansion_mode = "population_growth"
    exp.max_settlements_limit = float("inf")
    for _ in range(300):
        exp._pop_growth_ready = True
        exp.step()
        if len(exp.settlements) >= 3:
            break
        youngest = exp._youngest_operating_settlement()
        if (youngest is not None and exp._candidate is None
                and youngest.population < MIN_YOUNGEST_SETTLEMENT_POP):
            need = MIN_YOUNGEST_SETTLEMENT_POP - youngest.population
            exp._move_migrants(youngest, {TOWN_IRON: need},
                               kind="initial")
    assert len(exp.settlements) >= 3
    assert all(s.trigger == "population_growth" for s in exp.settlements)
    # Population conservation in the expansion ledger. This world
    # is standalone expansion -- nobody armed a natural snapshot
    # -- so 27,000 exactly is still the right literal here.
    total = (sum(exp.remaining_population(t) for t in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER))
             + sum(s.population for s in exp.settlements))
    assert exp._births_live_snapshot() is None
    assert abs(total - 27000.0) <= 1.0


def test_charter_routing_single_county_vs_multi_county():
    exp = _exp()
    exp._start_candidate(TOWN_IRON, [TOWN_IRON, TOWN_TIMBER], "pressure")
    assert exp._candidate.charter_level == "county"
    assert exp._candidate.charter_authority_id == COUNTY_IRON_ID
    exp._candidate = None
    exp._start_candidate(TOWN_IRON, [TOWN_IRON, TOWN_GRAIN], "pressure")
    assert exp._candidate.charter_level == "state"
    assert exp._candidate.charter_authority_id == STATE_ID


def test_charter_denial_drops_candidate():
    exp = _exp()
    exp._start_candidate(TOWN_IRON, [TOWN_IRON, TOWN_TIMBER], "pressure")
    # Force a failing score by pointing at a nonexistent
    # authority (score 0.0 < 0.50 bar).
    exp._candidate.charter_authority_id = "county_nonexistent"
    for _ in range(3):
        exp._step_candidate()
    assert exp._candidate is None


def test_county_promotion_at_unchanged_threshold():
    assert COUNTY_POP_MIN == 2000.0
    exp = _exp()
    s = Settlement(
        settlement_id="settlement_test", name="Test Town",
        county_id=COUNTY_IRON_ID, county_name=COUNTY_IRON_NAME,
        origins=(TOWN_IRON,), dominant_origin=TOWN_IRON,
        status="operating", population=2000.0, housing_total=500.0,
        gov_treasury=100000.0)
    s.links = []
    exp.settlements.append(s)
    exp._step_settlement(s)
    assert len(s.counties) == 1
    assert s.counties[0].formed_day == exp.day


def test_county_not_promoted_below_threshold():
    exp = _exp()
    s = Settlement(
        settlement_id="settlement_test2", name="Test Town 2",
        county_id=COUNTY_IRON_ID, county_name=COUNTY_IRON_NAME,
        origins=(TOWN_IRON,), dominant_origin=TOWN_IRON,
        status="operating", population=1900.0, housing_total=500.0,
        gov_treasury=100000.0)
    s.links = []
    exp.settlements.append(s)
    exp._step_settlement(s)
    assert s.counties == []


def test_settlement_enterprise_distress_closes():
    exp = _exp()
    s = Settlement(
        settlement_id="settlement_test3", name="Test Town 3",
        county_id=COUNTY_IRON_ID, county_name=COUNTY_IRON_NAME,
        origins=(TOWN_IRON,), dominant_origin=TOWN_IRON,
        status="operating")
    ent = SettlementEnterprise(name="Test Enterprise", spec="general_goods",
                               cash=-10.0)
    for _ in range(10):
        exp._distress_check(s, ent)
    assert ent.status == "closed"


def test_capital_designation_and_budget_identity():
    world = TownsCapitalWorld(seed=20261024)
    world.run(10)
    cap = world.capital
    assert cap.town == CAPITAL_TOWN == TOWN_IRON
    assert cap.designation_day == 1
    assert cap.seat_government_id == FIRST_ENTRY.government_id
    assert cap.chancellor_name == FIRST_ENTRY.country_holder[1]
    assert cap.staff == 12.0  # max(5, 12000 // 1000)
    assert abs(cap.fund_balance - (CAPITAL_SEED + cap.allocations_total
                                   - cap.spending_total)) <= 0.01
    assert cap.allocations_total == 50.0 * 10
    assert cap.spending_total == 30.0 * 10
    assert cap.fund_balance == CAPITAL_SEED + 200.0
    # Capital spending lives in its own fund: the wrapped
    # country government's own spending total is a backbone
    # figure and is not credited with capital admin cost by
    # this layer (the layer never calls add_spending on it).
    passed, _checks, gaps = world.validate()
    assert passed and not gaps


def test_capital_is_a_setting_not_hardcoded_town():
    world = TownsCapitalWorld(seed=20261024, capital_town=TOWN_GRAIN)
    world.run(1)
    assert world.capital_town == TOWN_GRAIN
    assert world.capital.town == TOWN_GRAIN
    assert world.capital.staff == 9.0  # max(5, 9000 // 1000)


def test_full_run_mode_trigger_conservation_and_capital():
    world = TownsCapitalWorld(seed=20261024, expansion_mode="population_growth")
    world.run(75)
    tot = world.totals()
    assert world.expansion_mode == "population_growth"
    # UPDATED for the 2026-10-25 town-spawn brake (old
    # baseline: 6 operating in 75 days; new: 1, at 964
    # people, just under the 1,000 fill-first threshold).
    # The lifted cap is proved by test_third_town_can_form
    # over a longer run, not by this 75-day run.
    assert tot["settlements_operating"] == 1.0
    assert tot["growth_triggered_towns"] == tot["settlements_operating"]
    assert tot["pressure_triggered_towns"] == 0.0
    # Live ledger: 27,000 plus the snapshot's natural change.
    _snap = world._find_obj("ExpansionWorld")._births_live_snapshot()
    assert abs(tot["expansion_population_total"]
               - (27000.0 + _snap["global_natural"])) <= 1.0
    assert tot["counties_promoted"] == 0.0  # none reaches 2,000 in-run
    assert world.capital.designation_day == 1
    assert abs(world.capital.fund_balance - (CAPITAL_SEED
                                             + world.capital.allocations_total
                                             - world.capital.spending_total)) <= 0.01
    passed, _checks, gaps = world.validate()
    assert passed and not gaps
    reach = world.reach_table()
    assert reach  # at least one new town, with a reach row
    # Every operating town is reached by at least the
    # places()-iterating systems (care, food, income).
    for name, row in reach.items():
        assert row["care_home"] or row["food_stock"] or row["income_welfare"], name
