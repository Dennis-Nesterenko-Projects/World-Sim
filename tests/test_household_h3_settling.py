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
        # Floor + junior arrears (FAIL panel 2026-12-25):
        # identity due = paid + delta-arrears, cum arrears
        # unpaid = live per-company queue balance, floor
        # invariant per store-day from filed rows.
        arr = agg["store_payroll_arrears"]
        assert abs(arr["due"] - arr["paid"] - arr["unpaid"]) \
            <= 1e-6 * max(1.0, arr["due"])
        stores = [c for c in w._companies.registry.companies.values()
                  if c.kind == "store"]
        bal = sum(a for c in stores
                  for _d, a in getattr(c, "payroll_arrears_queue", []))
        assert abs(bal - arr["unpaid"]) <= 1e-6 * max(1.0, bal)
        for c in stores:
            assert getattr(c, "payroll_arrears_max", 0.0) >= \
                sum(a for _d, a in getattr(
                    c, "payroll_arrears_queue", [])) - 1e-9
        assert agg["store_would_have_closed"]["due"] == sum(
            1 for c in stores
            if getattr(c, "would_have_closed_day", None))
        groups = {}
        for r in w.ledger.shadow_rows_cum:
            if r["kind"] == "stores_staff" and "floor" in r:
                groups.setdefault(
                    (r["day"], r["employer_id"]), []).append(r)
        assert groups
        for grows in groups.values():
            r0 = grows[0]
            assert r0["floor"] == 1000.0
            paid_day = sum(r["gross"] for r in grows)
            # Arrears-senior (closure panel): arrears repaid
            # may debit below floor, capped at cash_before;
            # current portion only above floor after arrears.
            assert r0["arrears_repaid"] <= max(
                r0["cash_before"], 0.0) + 1e-9
            assert paid_day - r0["arrears_repaid"] <= max(
                r0["cash_before"] - r0["arrears_repaid"]
                - r0["floor"], 0.0) + 1e-9
            assert r0["cash_after"] >= -1e-9
            assert abs(r0["reorder_cap"] - max(
                0.0, r0["cash_before"]
                - r0["arrears_before"])) < 1e-9
            assert abs(r0["arrears_after"] - r0["arrears_before"]
                       - r0["unpaid"] + r0["arrears_repaid"]) < 1e-9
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
    # Arrears-senior teeth: cash $1010, arrears $100 repaid
    # from reserved cash below $1000 floor; current payroll
    # above floor only (0 here), unpaid accrues junior.
    # Closed comp debit 0.
    comp = next(c for c in w._companies.registry.companies.values()
                if c.kind == "store" and c.staff > 0
                and c.status != "closed")
    gross = comp.staff * 2.0
    comp.cash = 1010.0
    comp.payroll_arrears_queue = [(1, 100.0)]
    comp.payroll_unpaid_streak = 0
    w._shadow_settle_day(rent_before, bills=[])
    assert abs(comp.cash - 910.0) < 1e-9
    assert abs(sum(a for _d, a in comp.payroll_arrears_queue)
               - gross) < 1e-9
    repaid = [r for r in w.ledger.shadow_rows_cum
              if r.get("rate_source") == "payroll_arrears"
              and r["employer_id"] == str(comp.entity_id)]
    assert repaid and abs(repaid[-1]["gross"] - 100.0) < 1e-9
    assert repaid[-1]["payer_id"] == str(comp.entity_id)
    assert repaid[-1]["payee"] == "household"
    # Reorder-bypass tamper red: store cash $100, arrears
    # $60 reserve -> inventory transfer capped at $40,
    # reserve row filed; arrears forge cannot spend reserve.
    seller = next(c for c in w._companies.registry.companies.values()
                  if c.kind == "warehouse")
    comp.cash = 100.0
    comp.payroll_arrears_queue = [(1, 60.0)]
    paid, _tax = w._market._transfer(
        comp, seller, 100.0, comp.town, "successor_store_sale")
    assert abs(paid - 40.0) < 1e-9
    assert abs(comp.cash - 60.0) < 1e-9
    _rrow = w._market.transfer_tax_rows[-1]
    assert _rrow["arrears_before"] == 60.0
    assert _rrow["reorder_cap"] == 40.0
    comp.status = "closed"
    comp.cash = 5000.0
    comp.payroll_arrears_queue = [(1, 50.0)]
    w._shadow_settle_day(rent_before, bills=[])
    assert comp.cash == 5000.0
    assert comp.payroll_arrears_queue == [(1, 50.0)]

def test_h3_payments_off_parent_form():
    w = _run(days=30, _payments_off=True)
    agg = w.ledger.shadow_settlement_cum
    assert agg.get("store_warehouse_payroll", {}).get(
        "due", 0.0) == 0.0
    unpaid = [r for r in w.ledger.shadow_rows_cum
              if r["category"] == "employed_unpaid_shadow"]
    assert unpaid and sum(r["fte"] for r in unpaid) > 0
    assert not getattr(w.ledger, "h3_food_rows_cum", [])
    # Payments off: no floor/arrears writes, parent form exact.
    assert agg.get("store_payroll_arrears", {}).get(
        "due", 0.0) == 0.0
    for c in w._companies.registry.companies.values():
        assert not getattr(c, "payroll_arrears_queue", [])
