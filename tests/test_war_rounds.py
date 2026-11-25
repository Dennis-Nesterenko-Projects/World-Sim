"""War rounds (Programme 28) tests: one test per ranked item.

Records live in world_sim/war.py only. No existing behaviour is
changed by this build, so these tests assert the new records
and pure functions, never a changed Stage A outcome.

GP-D (register 5177-5186, Q7): three of the 28 test-only functions
now have live callers -- form_alliance (materialised from
WarLayer.step, war.py), alliance_coordination (the honour factor
inside _shootout / _skirmish_round), record_peace_violation (the
GP-D breach detector in GovernmentsWorld._step_posture_and_treaties).
GP22 closes separately, incrementally; 25 functions remain test-only.
"""
from world_sim.neutral_gen import (
    SECOND_COUNTRY_NAME,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import pytest

from world_sim.governments import Government, OfficeHolder
from world_sim.household_cash import HouseholdCashLedger
from world_sim.war import (
    WarLayer,
    alliance_coordination,
    attribute_death,
    declare_war,
    desertion_rate,
    entrenchment_bonus,
    entrenchment_decay,
    experience_after,
    experience_mitigation,
    household_pool_balance,
    merge_groups,
    merged_capability,
    nearest_town,
    peace_violated,
    perceived_strength,
    pension_due,
    record_combat_experience,
    record_defeat,
    record_desertion,
    record_facility_damage,
    record_follower_trust,
    record_household_contribution,
    record_leader_entry,
    record_peace_violation,
    record_perception,
    record_spoils,
    record_veteran,
    record_weariness,
    repair_days,
    revanchism_input,
    set_mobilisation,
    siege_inbound_factor,
    spoils_for,
    stand_down_target,
    surrender_check,
    weariness_after,
    WarRounds,
    attribute_war_death,
    build_entrenchment,
    declare_civil_war,
    declare_siege,
    form_alliance,
    hold_prisoners,
    occupy_place,
    order_evacuation,
    plan_stand_down,
    register_commander,
    register_country_formation,
    register_leader,
    surrender_force,
    assess_declaration_cost,
    record_group_merge,
    DefeatMemory,
)


def _government(treasury: float = 100000.0) -> Government:
    return Government(
        entity_id="country_x", name="X", level="country",
        towns=(TOWN_GRAIN, TOWN_IRON),
        holder=OfficeHolder(entity_id="h1", name="H", office="head",
                            influence=0.5, approval=0.5),
        treasury=treasury, start_treasury=treasury)


def test_r11_spoils_awarded_from_loser_stocks():
    layer = WarLayer()
    record = record_spoils(layer, "b1", TOWN_IRON, SECOND_COUNTRY_NAME,
                           {"grain": 100.0, "iron": 40.0}, 10)
    assert record.awarded == {"grain": 25.0, "iron": 10.0}
    assert record.window_end_day == 40
    assert spoils_for({"grain": 100.0}) == {"grain": 25.0}


def test_g2_7_household_contribution_town_level_fork_landed():
    """GP-C Q5 form: town-level bond record, fork landed."""
    layer = WarLayer()
    record = record_household_contribution(layer, TOWN_IRON, "w1", 5.0, 3)
    assert record.bonds == 5.0
    assert record.fork_pending is False
    assert record.household_id == TOWN_IRON


def test_gp9_pool_reader_zero_for_missing_town():
    ledger = HouseholdCashLedger()
    assert household_pool_balance(ledger, "Nowhere") == 0.0
    pool = ledger.ensure_pool(TOWN_GRAIN)
    pool.credit("wages_net", 250.0)
    assert household_pool_balance(ledger, TOWN_GRAIN) == 250.0
    assert household_pool_balance(pool, TOWN_GRAIN) == 250.0


def test_gp9_declare_war_debits_treasury_and_raises_bonds():
    layer = WarLayer()
    gov = _government()
    ledger = HouseholdCashLedger()
    ledger.credit(TOWN_GRAIN, "wages_net", 5000.0)
    ledger.credit(TOWN_IRON, "wages_net", 100.0)
    result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 100.0,
                         "limited", 3, gov, ledger,
                         [TOWN_GRAIN, TOWN_IRON])
    # total = 100 staff x $2.00 x 30 days = $6,000; share $3,000/town.
    assert result["cost"].total_first_month == 6000.0
    assert result["raised"] == 3100.0
    assert len(result["contributions"]) == 2
    assert gov.treasury == pytest.approx(100000.0 - 6000.0 + 3100.0)
    assert gov.reconciles()
    assert ledger.pools[TOWN_GRAIN].balance == 2000.0
    assert ledger.pools[TOWN_IRON].balance == 0.0
    assert ledger.pools[TOWN_GRAIN].outflows["bonds_bought"] == 3000.0
    assert ledger.pools[TOWN_IRON].outflows["bonds_bought"] == 100.0
    assert ledger.identities_ok()
    assert all(r.fork_pending is False
               for r in layer.war_rounds.household_finance)
    by_town = {r.household_id: r.bonds
               for r in layer.war_rounds.household_finance}
    assert by_town == {TOWN_GRAIN: 3000.0, TOWN_IRON: 100.0}


def test_gp9_declare_war_skips_empty_pool():
    layer = WarLayer()
    gov = _government()
    ledger = HouseholdCashLedger()
    ledger.ensure_pool(TOWN_GRAIN)
    ledger.credit(TOWN_IRON, "wages_net", 50.0)
    result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                         "limited", 3, gov, ledger,
                         [TOWN_GRAIN, TOWN_IRON])
    # total = 10 x $2.00 x 30 = $600; share $300/town; grain skipped
    # (balance 0), iron capped at its $50 balance.
    assert result["cost"].total_first_month == 600.0
    assert result["raised"] == 50.0
    assert len(result["contributions"]) == 1
    assert result["contributions"][0].household_id == TOWN_IRON
    assert gov.treasury == pytest.approx(100000.0 - 600.0 + 50.0)
    assert gov.reconciles()


def test_gp9_declare_war_no_towns_still_debits_treasury():
    layer = WarLayer()
    gov = _government()
    ledger = HouseholdCashLedger()
    result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                         "limited", 3, gov, ledger, [])
    assert result["raised"] == 0.0
    assert result["contributions"] == []
    assert gov.treasury == pytest.approx(100000.0 - 600.0)
    assert gov.reconciles()


def test_r7_stand_down_plan_linear_target():
    layer = WarLayer()
    plan_stand_down(layer, "f1", 100.0, 20.0, 0)
    assert stand_down_target(100.0, 20.0, 0, 0) == 100.0
    assert stand_down_target(100.0, 20.0, 45, 0) == 60.0
    assert stand_down_target(100.0, 20.0, 90, 0) == 20.0
    assert stand_down_target(100.0, 20.0, 200, 0) == 20.0


def test_r8_entrenchment_bonus_capped_and_decays():
    layer = WarLayer()
    build_entrenchment(layer, TOWN_TIMBER, 80.0, 5)
    assert entrenchment_bonus(80.0) == 0.50
    assert entrenchment_bonus(10.0) == 0.10
    assert entrenchment_decay(100.0, 0) == 100.0
    assert 0.0 < entrenchment_decay(100.0, 10) < 100.0


def test_r10_alliance_coordination_factor():
    # GP-D (Q7): form_alliance + alliance_coordination now have
    # live callers -- form_alliance is materialised from
    # WarLayer.step (war.py), alliance_coordination multiplies the
    # allied side's combat_power inside _shootout / _skirmish_round.
    layer = WarLayer()
    form_alliance(layer, "a1", ["X", "Y", "Z"], "mutual defence",
                  ["hold_pass"])
    assert alliance_coordination(1) == 1.0
    assert alliance_coordination(2) == 1.10
    assert alliance_coordination(10) == 1.30


def test_r13_siege_factor_computed_not_applied():
    layer = WarLayer()
    siege = declare_siege(layer, TOWN_GRAIN, "b2", 12)
    assert siege.cut_line is True
    assert siege.inbound_factor == 0.50
    assert siege_inbound_factor(False) == 1.0


def test_g2_3_leader_ledger_row_sanction_distinct():
    layer = WarLayer()
    row = record_leader_entry(layer, "l1", "raise_taxes", 0.8, 0.2,
                              7, sanction=True)
    assert row.sanction is True
    assert row.estimate == 0.8
    assert row.outcome == 0.2


def test_g2_5_evacuation_order_record():
    layer = WarLayer()
    order = order_evacuation(layer, TOWN_GRAIN, TOWN_TIMBER, 30,
                             0.15, "peace", 4)
    assert order.destination == TOWN_TIMBER
    assert order.return_key == "peace"


def test_g2_6_mobilisation_levels():
    layer = WarLayer()
    limited = set_mobilisation(layer, SECOND_COUNTRY_NAME, "w1", "limited", 1)
    full = set_mobilisation(layer, SECOND_COUNTRY_NAME, "w1", "full", 9)
    assert limited.level == "limited"
    assert full.level == "full"


def test_w5_nearest_town_measure():
    place, dist = nearest_town((0.0, 0.0),
                               {"A": (0.0, 1.0), "B": (0.0, 3.0)})
    assert place == "A"
    assert dist == 111.0
    assert nearest_town((0.0, 0.0), {}) == ("", 0.0)


def test_r6_combat_experience_accumulates_and_mitigates():
    layer = WarLayer()
    first = record_combat_experience(layer, "f1", True)
    assert first.battles_survived == 1
    assert first.experience == 0.05
    assert experience_mitigation(0.05) == 0.05
    assert experience_mitigation(99.0) == 0.20
    assert experience_after(0.05, False, 0) == 0.05


def test_r9_desertion_rate_floor_and_flow():
    assert desertion_rate(1.0, 1.0) == 0.0
    assert desertion_rate(0.5, 1.0) == 0.005
    assert desertion_rate(1.0, 0.3) == 0.005
    layer = WarLayer()
    event = record_desertion(layer, "f1", 6, 100.0, 0.3, 0.5)
    assert event.count == 0.5


def test_r12_weariness_stock_feeds_peace_input():
    assert weariness_after(0.0, 0.02, 0.5, 100, False) == 0.62
    layer = WarLayer()
    record = record_weariness(layer, SECOND_COUNTRY_NAME, "w1", 0.02, 0.5,
                              100, False)
    assert record.weariness == 0.62


def test_g2_2_follower_trust_stock():
    layer = WarLayer()
    trust = record_follower_trust(layer, "l1", "workers", 0.7)
    assert trust.trust == 0.7


def test_g2_4_defeat_memory_revanchism_input():
    memory = DefeatMemory(country="X", deaths_per_capita=0.1,
                          reparations=0.2, territory_use_lost=0.3,
                          day=0, decay_daily=0.0)
    assert revanchism_input(memory, 0) == pytest.approx(0.6)
    layer = WarLayer()
    record = record_defeat(layer, "X", 0.1, 0.2, 0.3, 0)
    assert record.deaths_per_capita == 0.1


def test_g3_1_peace_violation_after_seven_days():
    # GP-D (Q7): record_peace_violation now has a live caller --
    # the breach detector in GovernmentsWorld
    # ._step_posture_and_treaties (governments.py).
    assert peace_violated(6) is False
    assert peace_violated(7) is True
    layer = WarLayer()
    violation = record_peace_violation(layer, "w1", "reparations", 7,
                                        True)
    assert violation.violated is True
    assert violation.mediator_leverage_lost is True


def test_g3_2_occupation_administration_defaults():
    layer = WarLayer()
    occupation = occupy_place(layer, TOWN_GRAIN, SECOND_COUNTRY_NAME, "f9")
    assert occupation.tax_recipient == SECOND_COUNTRY_NAME
    assert occupation.grievance_target == SECOND_COUNTRY_NAME
    assert occupation.policing_force == "f9"


def test_g3_3_facility_repair_paid_vs_unpaid():
    assert repair_days(100.0, 100.0) == 10.0
    assert repair_days(100.0, 0.0) is None
    assert repair_days(100.0, 50.0) == 20.0
    layer = WarLayer()
    repair = record_facility_damage(layer, "mill", 0.5, 100.0, 50.0)
    assert repair.cost == 100.0


def test_g3_4_veteran_stock_and_pension_arrears():
    assert pension_due(100.0) == 2.0
    layer = WarLayer()
    veteran = record_veteran(layer, SECOND_COUNTRY_NAME, 100.0, unpaid_days=5)
    assert veteran.arrears == 10.0
    assert veteran.grievance == 10.0


def test_w2_group_merge_rule_and_capability():
    merged = merge_groups(100.0, 0.5, 0.8, 100.0, 0.5, 0.3)
    assert merged.merged_size == 200.0
    assert merged.merged_support == 0.5
    assert merged.merged_secrecy == 0.3
    assert merged_capability(200.0, 0.5) == 180.0
    layer = WarLayer()
    record = record_group_merge(layer, 100.0, 0.5, 0.8,
                                100.0, 0.5, 0.3)
    assert record.merged_size == 200.0


def test_w4_held_prisoner_record():
    layer = WarLayer()
    prisoner = hold_prisoners(layer, "e1", "A", 12.0, TOWN_TIMBER)
    assert prisoner.count == 12.0
    assert prisoner.returned_to_trainees == 0.0


def test_r3_surrender_condition_and_held_staff():
    assert surrender_check(0.4, True, True) is True
    assert surrender_check(0.6, True, True) is False
    assert surrender_check(0.4, False, True) is False
    assert surrender_check(0.4, True, False) is False
    layer = WarLayer()
    surrender = surrender_force(layer, "e1", "f1", 0.4, True, True,
                                30.0)
    assert surrender is not None
    assert surrender.held == 30.0
    assert surrender_force(layer, "e1", "f1", 0.9, True, True,
                           30.0) is None


def test_r1_commander_record_keyed_by_force():
    layer = WarLayer()
    commander = register_commander(layer, "f1", 0.3, 0.8)
    assert commander.force_id == "f1"
    assert commander.perception_bias == 0.3


def test_g2_1_general_leader_layer_kinds():
    layer = WarLayer()
    leader = register_leader(layer, "h1", "holder", 0.2, 0.1)
    assert leader.kind == "holder"
    assert leader.relief is False


def test_w3_death_attribution_rules():
    assert attribute_death(True, "Home", "Battle", "X") == ("Home",
                                                             False)
    assert attribute_death(False, "", "Battle", "X") == ("Battle",
                                                          False)
    assert attribute_death(True, "", "Battle", "X") == ("pool:X",
                                                         True)
    layer = WarLayer()
    record = attribute_war_death(layer, "e1", 5.0, True, "Home",
                                 "Battle", "X")
    assert record.debit_town == "Home"
    assert record.pool is False


def test_r2_fog_of_war_perception():
    assert perceived_strength(100.0, 0.0) == 100.0
    assert perceived_strength(100.0, 1.0) == 125.0
    assert perceived_strength(100.0, -1.0) == 75.0
    layer = WarLayer()
    perception = record_perception(layer, "e1", 100.0, 80.0, 0.0)
    assert perception.perceived_a == 100.0


def test_r4_civil_war_state_record():
    layer = WarLayer()
    war = declare_civil_war(layer, SECOND_COUNTRY_NAME, "rad1", ["autonomy"])
    assert war.stage == "tension"
    assert war.aims == ["autonomy"]


def test_r5_declaration_cost_assessment():
    layer = WarLayer()
    cost = assess_declaration_cost(layer, SECOND_COUNTRY_NAME, "w1", 100.0,
                                   "limited")
    assert cost.total_first_month == 6000.0


def test_w1_per_country_formation_registry():
    layer = WarLayer()
    formation = register_country_formation(layer, SECOND_COUNTRY_NAME, 50.0,
                                           20.0, [TOWN_GRAIN])
    assert formation.readiness == 1.0
    assert formation.towns == [TOWN_GRAIN]
    empty = register_country_formation(layer, "Nowhere", 0.0, 0.0, [])
    assert empty.readiness == 0.0


def test_war_rounds_registry_on_layer():
    layer = WarLayer()
    assert isinstance(layer.war_rounds, WarRounds)
    assert layer.war_rounds.spoils == []
    assert layer.war_rounds.civil_wars == []
