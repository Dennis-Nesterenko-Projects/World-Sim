"""Tests for all three budget kinds."""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

from world_sim.budgets import BudgetLayer, income_factor


def test_income_factor_bounds():
    assert income_factor(2.0, 2.0) == 1.0
    assert income_factor(0.0, 2.0) == 0.75  # floor
    assert income_factor(100.0, 2.0) == 1.0  # cap
    assert income_factor(1.0, 2.0) == 0.875


def test_income_factor_constrains_service_demand():
    from world_sim.families import FamiliesWorld
    w = FamiliesWorld(seed=20261024)
    # With factor 1.0, demand is the original; with 0.75 it falls.
    from world_sim.services import SERVICE_NEEDS
    need = SERVICE_NEEDS["meals_out"]
    w.svc.income_factor_by_town = {TOWN_IRON: 1.0}
    d_full = w.svc._demand(TOWN_IRON, need)
    w.svc.income_factor_by_town = {TOWN_IRON: 0.75}
    d_low = w.svc._demand(TOWN_IRON, need)
    assert d_low < d_full
    assert abs(d_low / d_full - 0.75) < 1e-9


def test_government_budgets_reconcile():
    from world_sim.families import FamiliesWorld
    w = FamiliesWorld(seed=20261024)
    for _ in range(10):
        w.step()
    for gov in w.gov.governments.values():
        assert gov.reconciles()
    rows = w.budgets.government_variance()
    assert len(rows) == len(w.gov.governments)
    for row in rows:
        assert row["response"]  # a documented response exists


def test_company_budget_variance():
    from world_sim.families import FamiliesWorld
    w = FamiliesWorld(seed=20261024)
    for _ in range(10):
        w.step()
    rows = w.budgets.company_variance(10)
    assert len(rows) > 0
    for row in rows:
        assert row["decision"] in (
            "on plan", "hiring restraint", "dividend restraint",
            "investment restraint (revenue shortfall)")


def test_household_budget_savings_deposit():
    from world_sim.families import FamiliesWorld
    w = FamiliesWorld(seed=20261024)
    for _ in range(10):
        w.step()
    assert len(w.families) > 0
    # At least one family has a household budget with income.
    budgets = [b for b in w.budgets.household.values()
               if b.income_total > 0]
    assert len(budgets) > 0
    # Family book reconciliation holds (see FamiliesWorld.validate).
    passed, _checks, gaps = w.validate()
    fam_gaps = [g for g in gaps if "book reconciliation" in g]
    assert fam_gaps == [], fam_gaps
