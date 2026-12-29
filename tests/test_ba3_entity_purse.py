"""BA3 entity-class purses falsifier (6422 P3-P5/6423/6424).

Red on parent 4afd2318: no entity_purse module, fund
equal-split credits families, ops members-split credits,
shadow income credits households, provisional rent +
clawback, entity-order buyer/survivor, vehicle own-cost
sink, identities_ok vacuous True.

Green: allocator permutation-identical, unresolved legs
zero cash delta + exactly one payable, paired named legs
equal, opening creation/write-off 0.00, identity
precondition-positive, tampers red.

Ceiling: entity-class purses + consumer=payer within
class + named/unresolved payable only. Not per-person,
never money closure/Stage A/B. EarthChain absence:
build_earth_chain does not wrap HouseholdCashWorld.
"""
import copy
import pickle

import pytest

from world_sim.entity_purse import (
    PayableLedger, accumulate_unpaid, allocate, get_payables,
    note_payable, payable_gaps, payable_row)
from world_sim.household_cash import HouseholdCashLedger
from world_sim.households import Household, settle_waterfall


def test_allocator_permutation_identical_residual_rule():
    items = [("b", 4.0), ("a", 4.0), ("c", 2.0)]
    s1 = allocate(100.0, items)
    s2 = allocate(100.0, list(reversed(items)))
    assert s1 == s2
    assert abs(sum(s1.values()) - 100.0) <= 1e-6
    assert s1["a"] == pytest.approx(40.0)
    assert allocate(10.0, [("x", 0.0)]) == {}


def test_fund_unresolved_payable_no_credit():
    led = HouseholdCashLedger()
    assert led.fund_destination("TownA", "pension") == "payable"
    out = led.apply_fund_payment(
        day=3, town="TownA", kind="pension", desired=50.0,
        paid=0.0, recipients=10.0, fund_before=100.0,
        fund_after=100.0, payin=0.0)
    assert out["destination"] == "payable"
    assert out["credited_total"] == 0.0
    rows = get_payables(led).to_rows()
    assert len(rows) == 1
    assert rows[0]["creditor_kind"] == "fund_claimant_unresolved"
    assert rows[0]["original"] == 50.0
    assert rows[0]["paid"] == 0.0
    assert rows[0]["outstanding"] == 50.0
    # idempotent re-record, no duplicate
    led.apply_fund_payment(
        day=3, town="TownA", kind="pension", desired=50.0,
        paid=0.0, recipients=10.0, fund_before=100.0,
        fund_after=100.0, payin=0.0)
    assert len(get_payables(led).rows) == 1


def test_bond_no_named_buyer_unfilled():
    led = HouseholdCashLedger()
    assert led.bond_payers(["TownA"], 100.0) == []
    assert led.ba3_unfilled_rows[0]["reason"] == (
        "bond_buyer_unresolved_unfilled")


def test_shadow_income_stopped_waterfall():
    hh = [Household("hh1", "TownA", "renter", persons=4.0,
                    cash=10.0)]
    rows = settle_waterfall(
        hh, {"hh1": 25.0},
        {"hh1": [{"kind": "rent", "due": 6.0,
                  "payee_id": "landlord1"}]}, day=1)
    assert hh[0].cash == 4.0  # income not credited
    inc = [r for r in rows if r["kind"] == "income"][0]
    assert inc["paid"] == 0.0
    assert inc["unpaid_reason"] == "shadow_income_stopped"


def test_waterfall_unpaid_named_payable():
    hh = [Household("hh1", "TownA", "renter", persons=4.0,
                    cash=2.0)]
    rows = settle_waterfall(
        hh, {}, {"hh1": [{"kind": "rent", "due": 6.0,
                           "payee_id": "landlord1"}]}, day=2)
    rent = [r for r in rows if r["kind"] == "rent"][0]
    assert rent["paid"] == 2.0 and rent["unpaid"] == 4.0
    pay = rent["payable"]
    assert pay["debtor_class"] == "household"
    assert pay["debtor_id"] == "hh1"
    assert pay["creditor_id"] == "landlord1"
    assert pay["original"] == 6.0 and pay["paid"] == 2.0
    assert pay["outstanding"] == 4.0


def test_identities_precondition_positive_and_tampers():
    led = HouseholdCashLedger()
    # No opening census yet: not vacuous.
    assert led.identities_ok() is False
    led.ba3_opening = {"family_cash": 1.0,
                       "household_cash": 0.0,
                       "creation_writeoff": 0.0}
    assert led.identities_ok() is True
    note_payable(led, payable_row(
        debtor_class="family", debtor_id="f1",
        creditor_kind="vehicle_own_cost_unresolved",
        kind="vehicle_maint", original=5.0,
        incurred_day=1, source_leg_id="ba3:test:1"))
    assert led.identities_ok() is True
    # Tamper: delete payable -> red.
    del get_payables(led).rows["ba3:test:1"]
    assert led.identities_ok() is False
    assert "payable_count" in led.identity_gaps()


def test_payable_checkpoint_round_trip_no_double():
    led = HouseholdCashLedger()
    note_payable(led, payable_row(
        debtor_class="household", debtor_id="hh1",
        creditor_id="landlord1", kind="rent", original=9.0,
        paid=4.0, incurred_day=1, source_leg_id="ba3:rent:hh1"))
    state = led.to_state()
    led2 = HouseholdCashLedger.from_state(copy.deepcopy(state))
    rows = get_payables(led2).to_rows()
    assert len(rows) == 1 and rows[0]["outstanding"] == 5.0
    blob = pickle.dumps(led2)
    led3 = pickle.loads(blob)
    assert get_payables(led3).outstanding_total() == 5.0
    # old checkpoint: payable fields absent -> lazy empty
    old = {k: v for k, v in state.items()
           if not k.startswith("ba3_")}
    led4 = HouseholdCashLedger.from_state(old)
    assert get_payables(led4).rows == {}


def test_accumulate_unpaid_bounded_rows():
    led = HouseholdCashLedger()
    for day in range(5):
        accumulate_unpaid(
            led, due=10.0, paid=3.0, debtor_class="household",
            debtor_id="hh1", creditor_id="l1", kind="rent",
            incurred_day=day, source_leg_id="ba3:hh:rent:hh1")
    rows = get_payables(led).to_rows()
    assert len(rows) == 1
    assert rows[0]["original"] == 50.0
    assert rows[0]["paid"] == 15.0
    assert rows[0]["outstanding"] == 35.0


def test_ba3_off_parent_form_fund_and_identity():
    led = HouseholdCashLedger()
    led._ba3_off = True
    assert led.identities_ok() is True
    assert led.fund_destination("Nowhere", "pension") in (
        "family", "treasury", "retain")


def test_run_short_world_payables_and_shadow_stop():
    from world_sim.f5_world import F5World
    from world_sim.household_cash import HouseholdCashWorld
    world = HouseholdCashWorld(base=F5World(seed=20261024))
    world.run(5)
    led = world.ledger
    assert led.ba3_opening["creation_writeoff"] == 0.0
    assert led.ba3_opening["family_entities"] > 0
    assert led.ba3_opening["household_entities"] > 0
    rows = get_payables(led).to_rows()
    assert rows, "no payables recorded in 5d run"
    kinds = {r["kind"] for r in rows}
    assert any(k.startswith("fund_") for k in kinds)
    assert led.identities_ok() is True
    # shadow kinds censused for BA6 handoff
    assert isinstance(led.ba3_shadow_kinds, dict)


def test_ba3_off_run_no_payables():
    from world_sim.f5_world import F5World
    from world_sim.household_cash import HouseholdCashWorld
    world = HouseholdCashWorld(base=F5World(seed=20261024))
    world._ba3_off = True
    world.run(3)
    assert get_payables(world.ledger).rows == {}
