"""Power paid leg settling (6279 Q4). Identity/existence,
never absolute pins. Checkpoint HELD: no checkpoint test."""
import math
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld


def _run(days=120, seed=20261024, **flags):
    w = HouseholdCashWorld(base=F5World(seed=seed))
    for k, v in flags.items():
        setattr(w, k, v)
    for _ in range(days):
        w.step()
    return w


def test_power_live_identity_and_existence():
    w = _run()
    agg = w.ledger.shadow_settlement_cum
    s = agg["power"]
    assert s["due"] > 0 and s["paid"] > 0
    assert abs(s["due"] - s["paid"] - s["unpaid"]) <= \
        1e-6 * max(1.0, s["due"])
    rows = [r for r in w.ledger.h2_bill_rows_cum
            if r["kind"] == "power"]
    assert rows
    # longhand recompute from rows, never payment counters
    assert abs(math.fsum(r["due"] for r in rows) - s["due"]) <= \
        1e-6 * max(1.0, s["due"])
    assert abs(math.fsum(r["paid"] for r in rows) - s["paid"]) <= \
        1e-6 * max(1.0, s["paid"])
    for r in rows:
        assert r["tariff"] == 6.0
        assert abs(r["due"] - r["units"] * r["tariff"]) <= \
            1e-6 * max(1.0, r["due"])
        assert abs(r["due"] - r["paid"] - r["clawed"]) <= \
            1e-6 * max(1.0, r["due"])
        if r["absent_distributor"]:
            assert r["due"] == 0.0 and r["paid"] == 0.0
            assert r["payee_id"] == ""
        if r["due"] > 0:
            assert r["payee_id"]
    # absent town-days counted, never pooled away
    assert agg["power_absent_town_days"]["due"] == \
        sum(1 for r in rows if r["absent_distributor"])
    # distributor counter net == paid cumulative (claw form)
    ops = [o for o in w._companies.cw.operations.values()
           if o.kind == "distributor"]
    assert ops
    assert abs(math.fsum(o.household_retail_cum for o in ops)
               - s["paid"]) <= 1e-6 * max(1.0, s["paid"])
    # gross due units x tariff == due
    assert abs(math.fsum(o.household_units_cum for o in ops)
               * 6.0 - s["due"]) <= 1e-6 * max(1.0, s["due"])
    # remainders filed same breath, paid 0
    # Step 4 TRADE (6287) identity remedy: minted
    # provisional funded by enterprise payer, paid > 0,
    # due == paid (absent-payee filed separate key).
    assert agg["power_enterprise_retail_minted"]["due"] > 0
    assert agg["power_enterprise_retail_minted"]["paid"] > 0
    assert abs(agg["power_enterprise_retail_minted"]["due"]
               - agg["power_enterprise_retail_minted"]["paid"]) <= 1e-6 * max(1.0, agg["power_enterprise_retail_minted"]["due"])
    assert abs(agg["power_interface_minted"]["due"] - agg["power_interface_minted"]["paid"]) <= 1e-6 * max(1.0, agg["power_interface_minted"]["due"])  # Lane A paid=due
    housing = w._find_obj("HousingWorld")
    hh = housing.household_roster.households
    assert hh and all(h.cash >= -1e-9 for h in hh)


def test_power_off_parent_form():
    w = _run(days=60, _power_off=True)
    agg = w.ledger.shadow_settlement_cum
    assert "power" not in agg
    assert not [r for r in getattr(
        w.ledger, "h2_bill_rows_cum", []) if r["kind"] == "power"]
    assert abs(agg["power_interface_minted"]["due"] - agg["power_interface_minted"]["paid"]) <= 1e-6 * max(1.0, agg["power_interface_minted"]["due"])  # Lane A paid=due
    assert agg["rent"]["due"] > 0
