"""H2 live household billing settling (6279). Identity/existence,
never absolute pins. Checkpoint HELD: no checkpoint test here."""
import math
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld

def _run(days=60, seed=20261024, **flags):
    w = HouseholdCashWorld(base=F5World(seed=seed))
    for k, v in flags.items():
        setattr(w, k, v)
    cash0 = {}
    for _ in range(days):
        w.step()
    return w

def test_h2_live_bills_identity_and_existence():
    w = _run()
    agg = w.ledger.shadow_settlement_cum
    for kind in ("income", "rent", "arrears"):
        assert agg[kind]["due"] > 0, kind
        assert abs(agg[kind]["due"] - agg[kind]["paid"]
                   - agg[kind].get("unpaid", 0.0)) < 1e-6 * max(1.0, agg[kind]["due"]) or kind == "arrears"
    bill_kinds = [k for k in ("fares", "accommodation", "services",
                              "media", "telecom", "transit")
                  if agg.get(k, {}).get("due", 0) > 0]
    assert bill_kinds, agg.keys()
    for kind in bill_kinds:
        s = agg[kind]
        assert abs(s["due"] - s["paid"] - s["unpaid"]) <= 1e-6 * max(1.0, s["due"])
        assert s["paid"] >= 0 and s["unpaid"] >= -1e-9
    rows = w.ledger.h2_bill_rows_cum
    assert rows
    for r in rows:
        assert abs(r["due"] - r["paid"] - r["unpaid"]) <= 1e-6 * max(1.0, r["due"])
    housing = w._find_obj("HousingWorld")
    hh = housing.household_roster.households
    assert hh and all(h.cash >= -1e-9 for h in hh)
    assert all(h.arrears >= -1e-9 for h in hh)
    # remainder ledger present, power paid claim forbidden form
    assert "power_interface_minted" in agg
    assert abs(agg["power_interface_minted"]["due"] - agg["power_interface_minted"]["paid"]) <= 1e-6 * max(1.0, agg["power_interface_minted"]["due"])  # Lane A paid=due
    assert "withholding_destroyed" in agg
    assert "employed_unpaid_fte" in agg

def test_h2_flags_parent_exact_shadow_form():
    # 6427 obsolete shadow-form: payments-off shadow due
    # recorded, no bill rows, cash identity via payable
    # ledger presence asserted not mere form-absence.
    w = _run(days=30, _payments_off=True)
    agg = w.ledger.shadow_settlement_cum
    # shadow income stopped: due zero, payable form instead
    assert agg.get("income", {}).get("due", 0.0) == 0.0
    assert not getattr(w.ledger, "h2_bill_rows_cum", [])
    assert agg["rent"]["due"] > 0
    assert agg["rent"]["paid"] == 0.0
    for kind in ("services", "media", "telecom", "transit", "fares"):
        assert agg.get(kind, {}).get("due", 0.0) == 0.0
    from world_sim.entity_purse import get_payables
    assert get_payables(w.ledger).outstanding_total() > 0

def test_h2_income_rung_no_bills():
    w = _run(days=30, _payments_off=True)
    agg = w.ledger.shadow_settlement_cum
    assert agg["income"]["due"] > 0
    assert not getattr(w.ledger, "h2_bill_rows_cum", [])
