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
        assert abs(agg["food_free_draw_priced"]["due"] - agg["food_free_draw_priced"]["paid"] - agg["food_free_draw_priced"]["unpaid"]) <= 1e-6 * max(1.0, agg["food_free_draw_priced"]["due"])  # Lane A identity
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
            paid_day = sum(r["gross"] for r in grows
                           if not r.get("estate"))
            assert paid_day <= max(
                r0["cash_before"] - r0["floor"], 0.0) + 1e-9
            assert r0["cash_after"] >= min(
                r0["cash_before"], r0["floor"]) - 1e-9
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
    # Floor/arrears teeth: cash $1010, arrears $100 senior to
    # current payroll, repaid only above $1000 principal;
    # current unpaid accrues junior. Closed comp debit 0.
    comp = next(c for c in w._companies.registry.companies.values()
                if c.kind == "store" and c.staff > 0
                and c.status != "closed")
    gross = comp.staff * 2.0
    comp.cash = 1010.0
    comp.payroll_arrears_queue = [(1, 100.0)]
    comp.payroll_unpaid_streak = 0
    w._shadow_settle_day(rent_before, bills=[])
    assert abs(comp.cash - 1000.0) < 1e-9
    assert abs(sum(a for _d, a in comp.payroll_arrears_queue)
               - (90.0 + gross)) < 1e-9
    repaid = [r for r in w.ledger.shadow_rows_cum
              if r.get("rate_source") == "payroll_arrears"
              and r["employer_id"] == str(comp.entity_id)]
    assert repaid and abs(repaid[-1]["gross"] - 10.0) < 1e-9
    assert repaid[-1]["payer_id"] == str(comp.entity_id)
    assert repaid[-1]["payee"] == "household"
    # Closure teeth (6282 fallback): streak 89 + unpaid day
    # -> counter fires actual closure; estate cash pays
    # arrears claim, write-off identity, stock to loss,
    # queue cleared only via estate+writeoff (erase tamper
    # red), closed debit 0 after.
    fac = w._companies.cw.facilities[comp.entity_id]
    fac.status = "operating"
    fac.stock["food"] = 7.0
    comp.cash = 600.0
    comp.payroll_arrears_queue = [(1, 540.0)]
    comp.payroll_unpaid_streak = 89
    comp.would_have_closed_day = None
    w._shadow_settle_day(rent_before, bills=[])
    assert comp.status == "closed" and fac.status == "closed"
    assert comp.h3_closure_day == w.day
    crow = w.ledger.h3_closure_rows_cum[-1]
    assert abs(crow["arrears_at_closure"] - (540.0 + gross)) < 1e-9
    assert abs(crow["estate_paid"] - (540.0 + gross)) < 1e-9
    assert crow["writeoff"] == 0.0
    assert abs(crow["estate_paid"] + crow["writeoff"]
               - crow["arrears_at_closure"]) < 1e-9
    assert fac.stock["food"] == 0.0 and fac.loss["food"] >= 7.0
    assert comp.payroll_arrears_queue == []
    assert abs(comp.cash - (600.0 - 540.0 - gross)) < 1e-9
    # Write-off form: estate short -> remainder filed loss.
    comp2 = next(c for c in w._companies.registry.companies.values()
                 if c.kind == "store" and c is not comp
                 and c.status != "closed")
    fac2 = w._companies.cw.facilities[comp2.entity_id]
    fac2.status = "operating"
    comp2.cash = 100.0
    comp2.payroll_arrears_queue = [(1, 540.0)]
    comp2.payroll_unpaid_streak = 89
    comp2.would_have_closed_day = None
    gross2 = comp2.staff * 2.0
    w._shadow_settle_day(rent_before, bills=[])
    crow2 = w.ledger.h3_closure_rows_cum[-1]
    assert comp2.status == "closed"
    assert abs(crow2["estate_paid"] - 100.0) < 1e-9
    assert abs(crow2["writeoff"]
               - (540.0 + gross2 - 100.0)) < 1e-9
    # Replacement teeth: floor dies, payroll senior --
    # arrears repaid first, current paid, no floor hold.
    comp.status = "operating"
    fac.status = "operating"
    for _st in w._companies.stores:
        if _st.company_id == comp.entity_id:
            _st.status = "operating"
    comp.store_replacement = True
    comp.staff = 3.0
    comp.cash = 100.0
    comp.payroll_arrears_queue = [(1, 60.0)]
    comp.payroll_unpaid_streak = 0
    comp.would_have_closed_day = None
    comp.h3_closure_day = None
    w._shadow_settle_day(rent_before, bills=[])
    assert abs(comp.cash - 34.0) < 1e-9
    assert comp.payroll_arrears_queue == []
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
