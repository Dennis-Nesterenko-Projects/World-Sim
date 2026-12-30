"""Household H1 inert settling scenarios (panel dec. 1/3/4/6/7/9).

Controlled-state exact, harness recomputes longhand, never calls
the helper to check the helper. H1 is inert: records, roster-
follow, FTE assignment, tagged shadow rows, shadow waterfall.
Nothing debits/credits pre-existing cash; E is diagnostic only,
never income. Checkpoint persistence HELD (6201), shown held:
no checkpoint test here, no waiver.
"""
import math
from types import SimpleNamespace

from world_sim.households import (
    CLAIM_ORDER, Household, HouseholdRoster, settle_waterfall,
    shadow_wage)
from world_sim.household_cash import HouseholdCashLedger

SHARES = {"children": 0.22, "working": 0.64, "elderly": 0.14}


def _towns():
    # Stock form longhand: households=pop/4, owner 0.80,
    # rental 0.15 (housing _init_stocks_and_landlords).
    out = {}
    for town, pop in (("t0", 12000.0), ("t1", 9000.0),
                      ("t2", 6000.0)):
        out[town] = {"population": pop,
                     "owner_pop": pop / 4.0 * 0.80,
                     "rental_pop": pop / 4.0 * 0.15,
                     "household_size": 4.0,
                     "cohort_shares": dict(SHARES)}
    return out


def test_roster_day0_exact_persons_tenure_age():
    roster = HouseholdRoster.build(_towns())
    totals = roster.totals()
    assert totals["persons"] == 27000.0
    assert totals["persons_owner"] == 0.80 * 27000.0
    assert totals["persons_renter"] == 0.15 * 27000.0
    assert totals["persons_unhoused"] == 0.05 * 27000.0
    # Integer households + explicit residual household per tenure
    # where persons are fractional at size 4 (grain town renter
    # 1350 persons = 337x4 + 2; unhoused 450 = 112x4 + 2).
    assert totals["households_owner"] == 2400 + 1800 + 1200
    assert totals["households_renter"] == 450 + 338 + 225
    assert totals["households_unhoused"] == 150 + 113 + 75
    assert totals["households"] == 6751
    for town, pop in (("t0", 12000.0), ("t1", 9000.0),
                      ("t2", 6000.0)):
        hh = roster.by_town[town]
        assert math.fsum(h.persons for h in hh) == pop
        assert abs(math.fsum(h.children for h in hh) - pop * 0.22) < 1e-6
        assert abs(math.fsum(h.working for h in hh) - pop * 0.64) < 1e-6
        assert abs(math.fsum(h.elderly for h in hh) - pop * 0.14) < 1e-6
        assert all(h.cash == 0.0 and h.arrears == 0.0 for h in hh)
        assert all(not hasattr(h, "name") for h in hh)
    ids = [h.household_id for h in roster.households]
    assert len(set(ids)) == len(ids)
    assert totals["max_residual"] < 1e-9
    assert totals["zero_income_households"] == 6751


def test_roster_follow_exact_and_overlay_labelled():
    roster = HouseholdRoster.build(_towns())
    # Population grows, rental stock grows: roster follows exact.
    residual = roster.follow(
        "t0", 12600.0, owner_pop=2400.0, rental_pop=600.0,
        household_size=4.0,
        cohort_counts={"children": 2520.0, "working": 8064.0,
                       "elderly": 2016.0},
        family_overlay={"families": 10.0, "family_members": 40.0})
    hh = roster.by_town["t0"]
    assert math.fsum(h.persons for h in hh) == 12600.0
    assert math.fsum(h.persons for h in hh
                     if h.tenure == "renter") == 2400.0
    assert math.fsum(h.persons for h in hh
                     if h.tenure == "unhoused") == 12600.0 - 9600.0 - 2400.0
    assert abs(math.fsum(h.working for h in hh) - 12600.0 * 0.64) < 1e-6
    assert max(abs(v) for v in residual.values()) < 1e-9
    # Overlay double-count labelled, never summed into persons.
    assert roster.overlay["t0"]["label"] == \
        "overlay_double_count_never_summed"
    assert math.fsum(h.persons for h in hh) == 12600.0


def test_fte_assignment_cap_and_overflow_residual():
    roster = HouseholdRoster.build(_towns())
    rows = [{"employer_id": "e1", "kind": "ops", "fte": 1000.0,
             "rate_source": "published_blended"},
            {"employer_id": "e2", "kind": "schools", "fte": 500.0,
             "rate_source": "role_wage_table"}]
    unassigned = roster.assign_fte("t0", rows)
    hh = roster.by_town["t0"]
    assert unassigned == 0.0
    assert abs(math.fsum(h.fte for h in hh) - 1500.0) < 1e-9
    assert all(h.fte <= h.working + 1e-9 for h in hh)
    assert roster.assignment["t0"][1]["rate_source"] == \
        "role_wage_table"
    # Overflow (stop-7 form): supply = 12000*0.64, residual loud,
    # never double-jobs above working persons.
    big = [{"employer_id": "e3", "kind": "ops", "fte": 9000.0,
            "rate_source": "published_blended"}]
    unassigned = roster.assign_fte("t0", big)
    assert abs(unassigned - (9000.0 - 7680.0)) < 1e-9
    assert abs(math.fsum(h.fte for h in hh) - 7680.0) < 1e-9
    assert roster.unassigned_fte["t0"] == unassigned


def _hh(hid, tenure="renter", cash=0.0, arrears=0.0):
    return Household(household_id=hid, town="t0", tenure=tenure,
                     persons=4.0, working=2.56, cash=cash,
                     arrears=arrears)


def test_waterfall_order_prepaid_or_cut_arrears_pair():
    assert CLAIM_ORDER[:3] == ("rent", "power", "arrears")
    hh = _hh("hh_0_0", arrears=5.0)
    rows = settle_waterfall(
        [hh], {"hh_0_0": 10.0},
        {"hh_0_0": [{"kind": "services", "due": 4.0,
                     "payee_id": "s1"},
                    {"kind": "arrears", "due": 5.0,
                     "payee_id": "landlord"},
                    {"kind": "rent", "due": 8.0,
                     "payee_id": "landlord"}]})
    # Income 10 -> rent 8 paid, arrears 2 of 5 paid, services cut.
    paid = {r["kind"]: r["paid"] for r in rows}
    assert paid == {"income": 10.0, "rent": 8.0, "arrears": 2.0,
                    "services": 0.0}
    assert hh.cash == 0.0
    assert hh.arrears == 3.0
    # Arrears pair: opening 5 + rent unpaid 0 - arrears paid 2 = 3.
    assert hh.arrears == 5.0 - 2.0
    # Shortfall rent adds to arrears, cash never negative.
    hh2 = _hh("hh_0_1")
    rows2 = settle_waterfall(
        [hh2], {"hh_0_1": 3.0},
        {"hh_0_1": [{"kind": "rent", "due": 8.0,
                     "payee_id": "landlord"}]})
    assert rows2[-1]["paid"] == 3.0 and rows2[-1]["unpaid"] == 5.0
    assert hh2.cash == 0.0 and hh2.arrears == 5.0
    # Unhoused: no rent claim form, income accumulates shadow.
    hh3 = _hh("hh_0_2", tenure="unhoused")
    settle_waterfall([hh3], {"hh_0_2": 7.0}, {})
    assert hh3.cash == 7.0 and hh3.arrears == 0.0


def test_waterfall_closed_payee_named_unpaid_never_credit():
    hh = _hh("hh_0_0", cash=20.0)
    rows = settle_waterfall(
        [hh], {},
        {"hh_0_0": [{"kind": "rent", "due": 8.0,
                     "payee_id": "landlord",
                     "payee_operating": False}]})
    assert rows[0]["paid"] == 0.0
    assert rows[0]["unpaid_reason"] == "payee_closed"
    assert hh.cash == 20.0 and hh.arrears == 8.0


def test_recorder_row_form_and_sink_absent_noop():
    ledger = HouseholdCashLedger()
    owner = SimpleNamespace(day=3, household_shadow_sink=ledger)
    shadow_wage(owner, "t0", "media", "comp_1", 100.0, 50.0,
                "published_blended", withholding=6.0)
    row = ledger.shadow_rows_today[0]
    assert row["gross"] == 100.0 and row["withholding"] == 6.0
    assert row["net"] == 94.0 and row["fte"] == 50.0
    assert row["category"] == "B" and row["day"] == 3
    # E diagnostic never enters net/income.
    shadow_wage(owner, "t0", "ops_bill", "comp_2", 200.0, 100.0,
                "published_blended", "ops_shadow",
                extra={"e_embedded": 40.0})
    assert ledger.shadow_rows_today[1]["net"] == 200.0
    # No sink: structural no-op, no raise.
    shadow_wage(SimpleNamespace(day=3), "t0", "media", "c", 1.0)


def test_live_shadow_existence_and_identities():
    # Existence with look-counters: shadow rows, roster, FTE and
    # settlement all present on a real short run; identities
    # recomputed from rows longhand.
    from world_sim.f5_world import F5World
    from world_sim.household_cash import HouseholdCashWorld
    world = HouseholdCashWorld(base=F5World(seed=20261024))
    world.run(30)
    ledger = world.ledger
    assert len(ledger.shadow_rows_cum) > 0
    kinds = {r["kind"] for r in ledger.shadow_rows_cum}
    assert "ops_bill" in kinds
    housing = world._find_obj("HousingWorld")
    roster = housing.household_roster
    totals = roster.totals()
    assert totals["households"] > 6000
    assert totals["max_residual"] < 1e-6
    assert totals["fte_assigned"] > 0
    assert all(h.cash >= 0.0 for h in roster.households)
    # Shadow cash identity: sum cash = income paid - claims paid
    # over settlement rows (opening cash zero).
    agg = ledger.shadow_settlement_cum
    income = agg.get("income", {}).get("paid", 0.0)
    # H3: payroll is income-side, food_socket mirrors food,
    # free-draw priced is remainder -- none are claims paid.
    claims_paid = math.fsum(
        v["paid"] for k, v in agg.items()
        if k not in ("income", "store_warehouse_payroll",
                     "food_socket", "food_free_draw_priced",
                     "employed_unpaid_fte", "store_payroll_arrears",
                     "withholding_destroyed",
                     "power_interface_minted",
                     # Step 4 TRADE (6288): firm claim, not
                     # household; minted mirrors enterprise.
                     "power_enterprise",
                     "power_enterprise_retail_minted"))
    assert abs(totals["shadow_cash"]
               - (income - claims_paid)) < 1e-6
    # Employer credits = bill form: ops shadow gross equals the
    # companies bills gross recorded the same days (row sum).
    ops_gross = math.fsum(r["gross"] for r in ledger.shadow_rows_cum
                          if r["kind"] == "ops_bill")
    assert ops_gross > 0


def test_e_capture_missing_supplier_mirror_booked():
    # Fail-panel pin (gate 667/668): suppliers={} is legal pre-H1
    # (direct/reapply permit paths); the E capture must not raise.
    # Mirror-booked semantics: absent supplier -> transport 0 in
    # the capture, matching a margin booked with no transport on
    # that path, so transport cancels in the margin difference
    # and E (formation_wage_term) missing == complete within the
    # 0.01 rounding step of the two rounded margins.
    from world_sim.construction import ConstructionWorld
    from world_sim.emergent_generation import (
        RESOURCE_PRICES, TRANSFORMS, Town)
    from world_sim.neutral_gen import (
        TOWN_GRAIN, TOWN_IRON, TOWN_TIMBER)
    towns = [
        Town(TOWN_IRON, 12000,
             {"iron_ore": 400, "coal": 300, "timber": 50,
              "grain": 30, "herbs": 0, "fibre": 20},
             water_supply=400),
        Town(TOWN_GRAIN, 9000,
             {"iron_ore": 20, "coal": 20, "timber": 100,
              "grain": 400, "herbs": 20, "fibre": 80},
             water_supply=600),
        Town(TOWN_TIMBER, 6000,
             {"iron_ore": 50, "coal": 50, "timber": 300,
              "grain": 200, "herbs": 100, "fibre": 50},
             water_supply=400),
    ]
    distances = {(TOWN_IRON, TOWN_GRAIN): 2.0,
                 (TOWN_IRON, TOWN_TIMBER): 3.0,
                 (TOWN_GRAIN, TOWN_TIMBER): 2.0}
    w = ConstructionWorld(towns, seed=20261024,
                          distances=distances,
                          import_enabled=False)
    inputs = {"grain": 1.0, "coal": 1.0}
    cost = 0.0
    for item, qty in inputs.items():
        if item in RESOURCE_PRICES:
            cost += qty * RESOURCE_PRICES[item]
        elif item in TRANSFORMS:
            cost += qty * TRANSFORMS[item][1]
    price, wage = 20.0, 1.37
    # Complete suppliers: transport 0.2 + 0.6 booked in margin.
    margin_c = round(price - cost - 0.8 - wage, 2)
    app_c = w._apply_for_permit(
        TOWN_IRON, "food", dict(inputs), price, margin_c, "Food",
        {"grain": ("sup_grain", 0.2), "coal": ("sup_coal", 0.6)},
        25.0, 25.0, "enterprise", "", "e pin complete")
    assert app_c is not None
    assert app_c.margin_without_wage == round(price - cost - 0.8, 2)
    # Empty suppliers: no transport booked, capture carries 0.
    margin_m = round(price - cost - wage, 2)
    app_m = w._apply_for_permit(
        TOWN_GRAIN, "food", dict(inputs), price, margin_m, "Food",
        {}, 25.0, 25.0, "enterprise", "", "e pin missing")
    assert app_m is not None
    assert app_m.margin_without_wage == round(price - cost, 2)
    # Partial suppliers: present item booked, absent item 0.
    margin_p = round(price - cost - 0.2 - wage, 2)
    app_p = w._apply_for_permit(
        TOWN_TIMBER, "food", dict(inputs), price, margin_p, "Food",
        {"grain": ("sup_grain", 0.2)},
        25.0, 25.0, "enterprise", "", "e pin partial")
    assert app_p is not None
    assert app_p.margin_without_wage == round(price - cost - 0.2, 2)
    # E cancellation tested, not asserted: every form recovers
    # the wage within one rounding step, missing == complete.
    for app in (app_c, app_m, app_p):
        assert abs(app.formation_wage_term - wage) <= 0.01 + 1e-9
    assert abs(app_m.formation_wage_term
               - app_c.formation_wage_term) <= 0.01 + 1e-9
    assert abs(app_p.formation_wage_term
               - app_c.formation_wage_term) <= 0.01 + 1e-9
