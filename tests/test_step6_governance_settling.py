"""Step 6 GOVERNANCE withholding-in-gross settling (6294).
Identity/existence, never absolute pins. Checkpoint HELD."""
import math
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld


def _run(days=240, seed=20261024, gov_off=False):
    w = HouseholdCashWorld(base=F5World(seed=seed))
    if gov_off:
        w._companies._gov_off = True
    for _ in range(days):
        w.step()
    return w


def test_withholding_paid_identity_existence():
    for seed in (20261024, 20261025):
        w = _run(seed=seed)
        agg = w.ledger.shadow_settlement_cum
        slot = agg["withholding_destroyed"]
        assert slot["due"] > 0, seed
        assert abs(slot["due"] - slot["paid"]) <= 1e-6 * slot["due"]
        assert slot["unpaid"] == 0.0
        rows = [r for r in w.ledger.shadow_rows_cum
                if float(r.get("withholding", 0.0)) > 0]
        assert rows, seed
        assert {r["kind"] for r in rows} <= {"utilities", "haulers"}
        for r in rows:
            assert abs(float(r["gross"]) - float(r["net"])
                       - float(r["withholding"])) <= 1e-6 * max(
                           1.0, float(r["gross"]))
        wh = math.fsum(float(r["withholding"]) for r in rows)
        assert abs(wh - slot["due"]) <= 1e-6 * wh
        # Existence neighbours + remainders same breath.
        assert agg["food"]["due"] > 0
        assert agg["power"]["paid"] > 0
        assert agg["market_household"]["paid"] > 0
        assert abs(agg["food_free_draw_priced"]["due"] - agg["food_free_draw_priced"]["paid"] - agg["food_free_draw_priced"]["unpaid"]) <= 1e-6 * max(1.0, agg["food_free_draw_priced"]["due"])  # Lane A identity
        assert abs(agg["power_interface_minted"]["due"] - agg["power_interface_minted"]["paid"]) <= 1e-6 * max(1.0, agg["power_interface_minted"]["due"])  # Lane A paid=due


def test_levy_proved_flag_no_second_debit():
    from world_sim.companies import CompaniesWorld, Company
    from world_sim.neutral_gen import TOWN_IRON
    for off in (False, True):
        w = CompaniesWorld(seed=20261024)
        if off:
            w._gov_off = True
        comp = Company(entity_id="company_gov6", name="Gov Six",
                       town=TOWN_IRON, kind="construction",
                       cash=100000.0)
        comp.workforce = 100.0
        w.registry.add(comp)
        cash0, tax0 = comp.cash, comp.taxes_total
        wh = w._levy_taxes(comp, 0.0, 250.0, 0.0,
                           withholding_in_wage_bill=True)
        assert wh > 0
        assert abs(comp.taxes_total - tax0 - wh) <= 1e-9
        if off:
            assert abs(cash0 - comp.cash - wh) <= 1e-9
        else:
            assert comp.cash == cash0


def test_gov_off_parent_form():
    w = _run(days=120, gov_off=True)
    slot = w.ledger.shadow_settlement_cum["withholding_destroyed"]
    assert slot["due"] > 0
    assert slot["paid"] == 0.0
