"""Step 5 MONEY market household paid leg settling (6290).
Identity/existence, never absolute pins. Checkpoint HELD."""
import math
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld


def _run(days=240, seed=20261024, money_off=False):
    w = HouseholdCashWorld(base=F5World(seed=seed))
    if money_off:
        w._money_off = True
    for _ in range(days):
        w.step()
    return w


def test_market_household_paid_identity_existence():
    for seed in (20261024, 20261025):
        w = _run(seed=seed)
        rows = w.ledger.money_rows_cum
        assert rows, seed
        due = math.fsum(r["due"] for r in rows)
        paid = math.fsum(r["paid"] for r in rows)
        unpaid = math.fsum(r["unpaid"] for r in rows)
        net = math.fsum(r["seller_net"] for r in rows)
        tax = math.fsum(sum(r["tax_credits"].values())
                        + sum(r["tax_skipped"].values())
                        for r in rows)
        assert due > 0 and paid > 0, seed
        assert abs(due - paid - unpaid) <= 1e-6 * due
        assert abs(paid - net - tax) <= 1e-6 * max(1.0, paid)
        for r in rows:
            assert abs(r["due"] - r["qty"] * r["clearing"]) \
                <= 1e-6 * max(1.0, r["due"])
            if r["paid"] > 0:
                assert r["seller_id"]
            assert r["writer"] in ("spot", "phase4")
        # Rows due reconciles shadow + absent-seller due.
        absent = math.fsum(r["due"] for r in rows
                           if not r["seller_id"])
        shadow = float(w._market.mkt_shadow_total)
        assert abs(due - absent - shadow) <= 1e-6 * due, \
            (seed, due, absent, shadow)
        agg = w.ledger.shadow_settlement_cum
        slot = agg["market_household"]
        assert abs(slot["due"] - due) <= 1e-6 * due
        assert abs(slot["paid"] - paid) <= 1e-6 * paid
        assert abs(slot["unpaid"] - unpaid) \
            <= 1e-6 * max(1.0, unpaid)
        # Existence neighbours + remainders same breath.
        assert agg["food"]["due"] > 0
        assert agg["power"]["paid"] > 0
        assert abs(agg["food_free_draw_priced"]["due"] - agg["food_free_draw_priced"]["paid"] - agg["food_free_draw_priced"]["unpaid"]) <= 1e-6 * max(1.0, agg["food_free_draw_priced"]["due"])  # Lane A identity
        assert abs(agg["power_interface_minted"]["due"] - agg["power_interface_minted"]["paid"]) <= 1e-6 * max(1.0, agg["power_interface_minted"]["due"])  # Lane A paid=due
        for st in w._companies.cw.grid_state.values():
            assert st["delivered"] > 0


def test_money_off_parent_form():
    w = _run(days=120, money_off=True)
    agg = w.ledger.shadow_settlement_cum
    assert agg["market_household"]["due"] > 0
    assert agg["market_household"]["paid"] == 0.0
    assert float(w._market.mkt_shadow_total) > 0
    assert any("unfunded after P3" in a
               for a in w.ledger.anomalies)


def test_scenario_rows_today_settle_same_day():
    w = _run(days=45)
    before = len(w.ledger.money_rows_cum)
    w.step()
    assert len(w.ledger.money_rows_cum) > before
    today = [r for r in w.ledger.money_rows_cum
             if r["day"] == int(w.day)]
    assert today
    assert math.fsum(r["paid"] for r in today) >= 0.0
