"""H3 food checkout + store/warehouse payroll settling.
Identity/existence, never absolute pins. Checkpoint HELD."""
from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld

def _run(days=60, seed=20261024, **flags):
    w = HouseholdCashWorld(base=F5World(seed=seed))
    for k, v in flags.items():
        setattr(w, k, v)
    for _ in range(days):
        w.step()
    return w

def test_h3_payroll_live_and_food_identity():
    for seed in (20261024, 20261025):
        w = _run(seed=seed)
        agg = w.ledger.shadow_settlement_cum
        # payroll existence: staff hired, company debited,
        # household income credited (proved form)
        assert agg["store_warehouse_payroll"]["due"] > 0, seed
        # Prepaid-or-cut: due = paid + unpaid, paid > 0,
        # unpaid filed employed-unpaid, never negative cash.
        _pr = agg["store_warehouse_payroll"]
        assert abs(_pr["due"] - _pr["paid"] - _pr["unpaid"]) \
            <= 1e-6 * max(1.0, _pr["due"])
        assert _pr["paid"] > 0
        rows = [r for r in w.ledger.shadow_rows_cum
                if r["kind"] in ("stores_staff", "warehouses_staff")
                and r["category"] == "proved_shadow"]
        assert rows and all(r["gross"] > 0 for r in rows)
        for c in w._companies.registry.companies.values():
            if c.kind in ("store", "warehouse"):
                assert c.cash >= -1e-9 or c.status == "closed", \
                    (seed, c.town, c.kind, c.cash, c.status)
        assert {r["town"] for r in rows}  # per-town existence below
        for town in {r["town"] for r in rows}:
            assert sum(r["gross"] for r in rows
                       if r["town"] == town) > 0
        # food checkout identity; delivered may be absent
        # (named, look-counter = free draw priced remainder)
        food = agg["food"]
        assert abs(food["due"] - food["paid"]
                   - food["unpaid"]) <= 1e-6 * max(1.0, food["due"])
        assert agg["food_socket"]["due"] == food["due"]
        assert agg["food_free_draw_priced"]["due"] >= 0
        assert agg["food_free_draw_priced"]["paid"] == 0.0
        for r in getattr(w.ledger, "h3_food_rows_cum", []):
            assert r["payer"] == "household"
            assert abs(r["due"] - r["paid"] - r["unpaid"]) \
                <= 1e-6 * max(1.0, r["due"])
            assert abs(r["paid"] - r["store_credit"]
                       - r["tax_credit"]) <= 1e-6 * max(1.0, r["paid"])
        # families no longer pay food: reimbursement rows
        # carry household_debit, family_debit 0
        for r in getattr(w._market, "food_reimbursement_rows",
                         []) or []:
            assert r["family_debit"] == 0.0
        housing = w._find_obj("HousingWorld")
        hh = housing.household_roster.households
        assert hh and all(h.cash >= -1e-9 for h in hh)

def test_h3_food_checkout_scenario_teeth():
    # Absent live delivered food -> labelled scenario:
    # injected paid-channel entry settles prepaid-or-cut.
    w = _run(days=30)
    agg0 = dict(w.ledger.shadow_settlement_cum["food"])
    town = sorted(w._find_obj("HousingWorld")
                  .household_roster.by_town)[0]
    rate, tiers = w._market._tax_rate_total(town)
    w._h3_food_today = [{
        "town": town, "facility": "scenario", "base": 1000.0,
        "dist_base": 1000.0, "rate": rate, "tiers": dict(tiers),
        "tax_due": 1000.0 * rate, "due": 1000.0 * (1 + rate)}]
    rent_before = dict(getattr(
        w._find_obj("HousingWorld"), "rent_total_by_town", {}))
    w._shadow_settle_day(rent_before, bills=[])
    food = w.ledger.shadow_settlement_cum["food"]
    assert abs(food["due"] - agg0["due"] - 1000.0 * (1 + rate)) < 1e-6
    assert 0 < food["paid"] - agg0["paid"] <= 1000.0 * (1 + rate)
    assert abs((food["due"] - agg0["due"])
               - (food["paid"] - agg0["paid"])
               - (food["unpaid"] - agg0["unpaid"])) < 1e-6
    row = w.ledger.h3_food_rows_cum[-1]
    assert row["facility_id"] == "scenario"
    assert abs(row["paid"] - row["store_credit"]
               - row["tax_credit"]) < 1e-6

def test_h3_payments_off_parent_form():
    w = _run(days=30, _payments_off=True)
    agg = w.ledger.shadow_settlement_cum
    assert agg.get("store_warehouse_payroll", {}).get(
        "due", 0.0) == 0.0
    unpaid = [r for r in w.ledger.shadow_rows_cum
              if r["category"] == "employed_unpaid_shadow"]
    assert unpaid and sum(r["fte"] for r in unpaid) > 0
    assert not getattr(w.ledger, "h3_food_rows_cum", [])
