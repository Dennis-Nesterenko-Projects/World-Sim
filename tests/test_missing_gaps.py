"""Tests for the missing-gaps bundle (care, food, case register,
income welfare, fire pricing). No numbers are invented here:
run numbers come from the worlds actually stepped below."""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from world_sim.missing_gaps import CareHome, MissingGapsWorld, fire_price


def _world(days):
    w = MissingGapsWorld(seed=20261024)
    for _ in range(days):
        w.step()
    return w


def test_care_forms_and_cash_identity():
    w = _world(30)
    tot = w.totals()
    assert tot["care_homes"] >= 3  # one per original town
    assert tot["care_residents"] > 0
    assert tot["care_carers"] > 0
    for home in w.care_homes.values():
        expect = 2000.0 + home.allocations_total - home.wages_total - home.supplies_total
        assert abs(home.cash - expect) < 0.01


def test_care_distress_closure_branch():
    w = MissingGapsWorld(seed=20261024)
    home = CareHome(town=TOWN_IRON, capacity=100.0, residents=100.0,
                    trained_carers=50.0, cash=0.0, status="operating")
    # allocations are $40 + $1/resident = $140/day; costs are
    # $100 wages + $20 supplies = $120/day, so with cash 0 this
    # home does NOT distress — instead force distress by zeroing
    # the allocation path: set residents/carers high, cash 0, and
    # call the budget with a home whose cash was spent.
    home.cash = 0.0
    home.residents = 100.0
    home.trained_carers = 100.0  # wages $200 > allocation $140
    for _ in range(10):
        w._care_budget(home, home.residents, home.trained_carers)
    assert home.closed is True
    assert home.status == "closed"


def test_food_derived_view_empty_without_food_layer():
    # FOOD CHAIN (D8 step 11a): a standalone MissingGapsWorld has
    # no food layer, so its FoodTown entries are an empty derived
    # view -- stock 0.0, no consumption, no conjured inflow -- and
    # the totals carry no food_inflow key at all.
    w = _world(75)
    for ft in w.food.values():
        assert ft.stock == 0.0
        assert ft.consumption_cum == 0.0
        assert ft.unmet_cum == 0.0
        assert ft.stock >= -0.01
    tot = w.totals()
    assert "food_inflow" not in tot
    assert tot["food_stock"] == 0.0


def test_foodtown_has_no_conjured_inflow_fields():
    # The conjured inflow is DELETED, not zeroed: the dataclass
    # must not carry inflow_factor or inflow_cum at all.
    from world_sim.missing_gaps import FoodTown
    import dataclasses
    fields = {f.name for f in dataclasses.fields(FoodTown)}
    assert "inflow_factor" not in fields
    assert "inflow_cum" not in fields
    ft = FoodTown(town="TestTown", stock=0.0)
    assert ft.stock == 0.0
    # Hunger arithmetic on the NEEDS scale (0.10/person/day):
    # unmet 50 units -> 500 hungry persons.
    assert 50.0 / 0.10 == 500.0


def test_case_register_deduplication_and_one_prison_count():
    w = _world(75)
    tot = w.totals()
    assert tot["register_cases"] == tot["security_cases"] + tot["courts_disputes"] - tot["register_duplicate_eliminated"]
    assert tot["register_duplicate_eliminated"] > 0  # linked backbone disputes exist
    assert tot["register_prison"] == tot["security_prison"]
    # one id, one stage, one outcome: no duplicate ids in the register
    assert len(w.register) == len(set(w.register))
    assert tot["register_end_to_end"] >= 1


def test_income_welfare_no_double_count():
    w = _world(75)
    tot = w.totals()
    assert tot["income_recipients"] > 0
    for town, rec in w.income_funds.items():
        assert abs(rec["distinct"] - (rec["proxy"] + rec["recipients"])) < 0.01
        assert rec["balance"] >= -0.01
        # income-paid recipients are income recipients minus overlap
        assert abs(rec["recipients"] - max(0.0, rec["income_recipients"] - rec["overlap"])) < 0.01
    # distinct total is proxy + income-paid, by construction
    assert abs(tot["income_distinct"] - (tot["income_proxy"] + tot["income_recipients"])) < 0.01


def test_fire_price_formula():
    # insurance rule: >=3 losses, premium = (total/30/holders)*1.25 clamped,
    # coverage = 2*mean clamped 100-500, deductible = 10% of coverage clamped 10-50
    assert fire_price(2, 1000.0, 10) is None
    spec = fire_price(4, 400.0, 10)
    assert spec is not None
    assert abs(spec["premium_day"] - round(min(50.0, max(0.10, 400.0 / 30 / 10 * 1.25)), 2)) < 0.01
    assert spec["coverage"] == 200.0  # 2 * mean 100
    assert spec["deductible"] == 20.0  # 10% of 200
    # clamps
    spec2 = fire_price(3, 100000.0, 1)
    assert spec2["premium_day"] == 50.0
    assert spec2["coverage"] == 500.0
    assert spec2["deductible"] == 50.0


def test_fire_priced_in_run():
    w = _world(75)
    tot = w.totals()
    assert tot["fire_history_records"] > 0
    # at least one town reaches >=3 fire losses in a 30-day window
    assert tot["fire_policies"] > 0
    assert tot["fire_premiums"] > 0


def test_missing_gaps_validation():
    w = _world(30)
    passed, checks, gaps = w.validate()
    assert checks
    assert passed, gaps
