"""Step 4 TRADE enterprise power payer settling (6287).
Identity/existence, never absolute pins. Checkpoint HELD."""
import math
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld


def _run(days=240, seed=20261024, trade_off=False):
    w = HouseholdCashWorld(base=F5World(seed=seed))
    if trade_off:
        w._companies._trade_off = True
    for _ in range(days):
        w.step()
    return w


def test_enterprise_payer_live_identity_existence():
    for seed in (20261024, 20261025):
        w = _run(seed=seed)
        comp = w._companies
        rows = comp.trade_power_rows_cum
        assert rows, seed
        due = math.fsum(r["due"] for r in rows)
        paid = math.fsum(r["paid"] for r in rows)
        unpaid = math.fsum(r["unpaid"] for r in rows)
        assert paid > 0 and due > 0, seed
        assert abs(due - paid - unpaid) <= 1e-6 * due
        assert abs(comp.trade_power_due_cum - due) <= 1e-6 * due
        assert abs(comp.trade_power_paid_cum - paid) <= 1e-6 * paid
        assert abs(comp.trade_power_absent_cum - unpaid) <= \
            1e-6 * max(1.0, unpaid)
        for r in rows:
            assert r["tariff"] == 6.0
            assert abs(r["due"] - r["units"] * 6.0) <= \
                1e-6 * max(1.0, r["due"])
            assert r["payer_company_id"] and r["payer_op_id"]
            if r["paid"] > 0:
                assert r["payee_op_id"] and r["paid"] == r["due"]
            else:
                assert r["payee_op_id"] == ""
        # Paid == distributor enterprise retail cum (mint
        # funded), longhand from distributor ops.
        ops = [o for o in comp.cw.operations.values()
               if o.kind == "distributor"]
        assert ops
        ent = math.fsum(o.enterprise_retail_cum for o in ops)
        assert abs(ent - paid) <= 1e-6 * max(1.0, paid), seed
        agg = w.ledger.shadow_settlement_cum
        assert agg["power_enterprise"]["paid"] > 0
        assert abs(agg["power_enterprise"]["paid"] - paid) <= \
            1e-6 * paid
        assert abs(agg["power_enterprise"]["due"] - due) <= \
            1e-6 * due
        assert agg["power"]["paid"] > 0
        assert agg["food"]["due"] > 0
        # Remainders same breath: food free + interface.
        assert abs(agg["food_free_draw_priced"]["due"] - agg["food_free_draw_priced"]["paid"] - agg["food_free_draw_priced"]["unpaid"]) <= 1e-6 * max(1.0, agg["food_free_draw_priced"]["due"])  # Lane A identity
        assert abs(agg["power_interface_minted"]["due"] - agg["power_interface_minted"]["paid"]) <= 1e-6 * max(1.0, agg["power_interface_minted"]["due"])  # Lane A paid=due
        for st in comp.cw.grid_state.values():
            assert st["delivered"] > 0


def test_trade_off_parent_form():
    w = _run(days=120, trade_off=True)
    assert not getattr(w._companies, "trade_power_rows_cum", [])
    agg = w.ledger.shadow_settlement_cum
    assert agg["power_enterprise_retail_minted"]["due"] > 0
    assert agg["power_enterprise_retail_minted"]["paid"] == 0.0
    assert agg["power"]["paid"] > 0


def test_scenario_debit_hits_company_not_op():
    w = _run(days=45)
    comp = w._companies
    before_rows = len(comp.trade_power_rows_cum)
    # Next day debit: payer company cash falls by row paid
    # relative to a trade-off twin is trajectory-dependent;
    # direct form: rows exist and op cash never debited
    # below zero by this lane (enterprise op cash stays 0
    # unless other lanes move it).
    w.step()
    assert len(comp.trade_power_rows_cum) > before_rows
    ent_ops = [o for o in comp.cw.operations.values()
               if o.kind in ("enterprise", "farm")]
    assert ent_ops and all(o.cash == 0.0 for o in ent_ops)
