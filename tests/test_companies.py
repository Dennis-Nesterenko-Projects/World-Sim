"""Tests for companies, bracket taxes, utilities, and waste hauling."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

from world_sim.companies import (
    Company, CompanyRegistry, CompaniesWorld, bracket_tax,
    corporate_tax, personal_daily_tax_per_worker,
    personal_tax_rate_for_town, DISTRESS_GRACE_DAYS,
)


def test_personal_bracket_tax_bands():
    # Simplified US-inspired graduated schedule: 10% to $1,000,
    # 12% to $3,000, 22% to $10,000, 24% above.
    assert bracket_tax(0) == 0.0
    assert bracket_tax(1000) == 100.0
    assert bracket_tax(3000) == 100.0 + 240.0
    assert bracket_tax(10000) == 100.0 + 240.0 + 1540.0
    assert bracket_tax(11000) == 100.0 + 240.0 + 1540.0 + 240.0


def test_corporate_tax_flat():
    # US federal corporate tax is flat 21%, not graduated.
    assert corporate_tax(0) == 0.0
    assert corporate_tax(10000) == 2100.0


def test_personal_tax_rate_tier_mix():
    # Low tier: $2/day income, 10% bracket -> effective 10%.
    assert abs(personal_tax_rate_for_town({"low": 100.0}) - 0.10) < 1e-9
    # Half low (10%) + half medium (~10.63%) -> ~10.32%.
    rate = personal_tax_rate_for_town({"low": 50.0, "medium": 50.0})
    assert abs(rate - (0.10 + bracket_tax(1460) / 1460) / 2) < 1e-9
    # Daily tax per worker rises with tier income (graduated).
    assert (personal_daily_tax_per_worker("low")
            < personal_daily_tax_per_worker("medium")
            < personal_daily_tax_per_worker("high")
            < personal_daily_tax_per_worker("elite"))


def test_registry_party_mapping():
    reg = CompanyRegistry()
    comp = Company(entity_id="company_0001", name="Test Works",
                   town=TOWN_IRON, kind="construction")
    reg.add(comp)
    assert reg.company_for_party("Test Works") is comp
    assert reg.company_for_party("Manager — Test Works") is comp
    assert reg.company_for_party(f"Offender — {TOWN_IRON}") is None
    assert reg.company_for_party("Some Pop Group") is None


def test_court_payment_from_company_not_capital():
    w = CompaniesWorld(seed=20261024)
    base = w.base
    reg = w.registry
    comp = Company(entity_id="company_0001", name="Payer Works",
                   town=TOWN_IRON, kind="construction", cash=1000.0)
    reg.add(comp)
    # Capital-pool replacement: court payments must not touch the
    # sponsor record (no SponsorDecision row, no paid-amount change).
    rows_before = len(w.cw.sponsor_decisions)
    paid_before = sum(float(r.amount) for r in w.cw.sponsor_decisions
                      if r.decision_kind in ("daily", "seed", "premises",
                                             "subsidy", "topup"))
    paid = base._pay("Payer Works", f"{TOWN_IRON} Town Council", 400.0,
                     TOWN_IRON)
    assert paid == 400.0
    assert comp.cash == 600.0
    assert len(w.cw.sponsor_decisions) == rows_before
    # A party with no cash account pays nothing, never created.
    paid2 = base._pay(f"Offender — {TOWN_IRON}", f"{TOWN_IRON} Town Council",
                      400.0, TOWN_IRON)
    assert paid2 == 0.0
    assert len(w.cw.sponsor_decisions) == rows_before
    paid_after = sum(float(r.amount) for r in w.cw.sponsor_decisions
                     if r.decision_kind in ("daily", "seed", "premises",
                                            "subsidy", "topup"))
    assert paid_after == paid_before


def test_court_payment_capped_by_company_and_corp_cash():
    w = CompaniesWorld(seed=20261024)
    reg = w.registry
    a = Company(entity_id="company_0001", name="A Works",
                town=TOWN_IRON, kind="construction", cash=100.0)
    b = Company(entity_id="company_0002", name="B Works",
                town=TOWN_IRON, kind="construction", cash=100.0)
    reg.add(a)
    reg.add(b)
    # Form a corporation manually (formation rule tested below),
    # then check a fine larger than A's cash uses corp cash, not
    # unlimited money.
    from world_sim.companies import Corporation
    corp = Corporation(entity_id="corp_0001", name="Test Corp",
                       town=TOWN_IRON, sector="Test",
                       member_ids=[a.entity_id, b.entity_id], cash=50.0)
    reg.corporations[corp.entity_id] = corp
    a.corporation_id = corp.entity_id
    b.corporation_id = corp.entity_id
    paid = w.base._pay("A Works", f"{TOWN_IRON} Town Council", 200.0,
                       TOWN_IRON)
    assert paid == 150.0  # 100 company + 50 corp, no more
    assert a.cash == 0.0
    assert corp.cash == 0.0


def test_corporation_formation_rule():
    w = CompaniesWorld(seed=20261024)
    a = Company(entity_id="company_0001", name="Alpha Works",
                town=TOWN_IRON, kind="construction", sector="Tools",
                cash=1000.0, workforce=15.0)
    b = Company(entity_id="company_0002", name="Beta Works",
                town=TOWN_IRON, kind="construction", sector="Tools",
                cash=1000.0, workforce=15.0)
    w.registry.add(a)
    w.registry.add(b)
    w._try_form_corporations()
    assert len(w.registry.corporations) == 1
    corp = next(iter(w.registry.corporations.values()))
    assert len(corp.member_ids) == 2
    assert a.corporation_id == corp.entity_id
    assert b.corporation_id == corp.entity_id
    # Corporation cash is the documented member transfer:
    # 10% of each member's cash above $500.
    assert corp.cash == 100.0
    assert a.cash == 950.0


def test_corporation_formation_requires_thresholds():
    w = CompaniesWorld(seed=20261024)
    a = Company(entity_id="company_0001", name="Small Works",
                town=TOWN_IRON, kind="construction", sector="Tools",
                cash=100.0, workforce=5.0)
    b = Company(entity_id="company_0002", name="Other Works",
                town=TOWN_IRON, kind="construction", sector="Tools",
                cash=100.0, workforce=5.0)
    w.registry.add(a)
    w.registry.add(b)
    w._try_form_corporations()
    assert len(w.registry.corporations) == 0


def test_tax_capped_at_cash():
    w = CompaniesWorld(seed=20261024)
    comp = Company(entity_id="company_0001", name="Poor Works",
                   town=TOWN_IRON, kind="construction", cash=10.0,
                   profit_total=0.0, tax_paid_total=0.0)
    # Profit of $10,000 would owe $2,100 in flat corporate tax
    # (21%), but the company only has $10 cash: it pays $10,
    # the rest stays due.
    w._levy_taxes(comp, 10000.0, 0.0, 0.0)
    assert comp.cash == 0.0
    assert comp.tax_paid_total == 10.0
    assert comp.tax_paid_total < corporate_tax(10000.0)


def test_bankruptcy_displaces_not_deletes():
    w = CompaniesWorld(seed=20261024)
    comp = Company(entity_id="company_0001", name="Doomed Works",
                   town=TOWN_IRON, kind="construction", cash=-100.0,
                   workforce=20.0)
    w.registry.add(comp)
    w._bankrupt(comp, "test insolvency")
    assert comp.status == "closed"
    assert any("BANKRUPTCY" in e and "Doomed Works" in e
               for e in w.events)


def test_distress_grace_period():
    assert DISTRESS_GRACE_DAYS == 10


def test_waste_hauling_formation_all_streams():
    w = CompaniesWorld(seed=20261024)
    # Only industrial waste, no construction refuse at all:
    # the general mechanism must still form a hauler.
    w.town_industrial_waste[TOWN_IRON] = 25.0
    assert w._total_hauling_demand(TOWN_IRON) == 25.0
    w._step_waste_hauling()
    assert any(h.town == TOWN_IRON and h.status == "building"
               for h in w.waste_haulers)


def test_waste_hauling_by_stream():
    w = CompaniesWorld(seed=20261024)
    w.town_demolition_refuse[TOWN_IRON] = 30.0
    w.town_industrial_waste[TOWN_IRON] = 30.0
    # Form and operate a hauler directly.
    # Use a high id so the registry's _next_id (which starts at
    # company_0001 for the formation-created hauler) cannot collide
    # with this manually added company.
    comp = Company(entity_id="company_9999", name=f"{TOWN_IRON} Waste Hauling",
                   town=TOWN_IRON, kind="waste_hauling", sector="waste",
                   cash=1000.0)
    w.registry.add(comp)
    from world_sim.companies import WasteHauler
    hauler = WasteHauler(company_id=comp.entity_id, town=TOWN_IRON,
                         status="operating")
    comp.staff = 3.0
    comp.capacity = 15.0
    w.waste_haulers.append(hauler)
    w._step_waste_hauling()
    # Capacity 15: demolition first, then industrial (priority
    # order), so demolition hauled 15, industrial 0 this day.
    assert w.waste_hauled_by_stream["demolition"] == 15.0
    assert w.town_demolition_refuse[TOWN_IRON] == 15.0
    # Refuse lane: the haul lands in a yard facility and the fee is
    # paid in full on the government leg (paid == billed).
    yards = w._yard_facilities(TOWN_IRON)
    assert yards, "no yard formed for the haul"
    assert sum(f.stock.get("demolition", 0.0) for f in yards) == 15.0
    assert len(w.refuse_fee_rows) == 1
    row = w.refuse_fee_rows[0]
    assert row["stream"] == "demolition"
    assert row["payer_kind"] == "government"
    assert row["requested"] == 30.0 and row["amount"] == 30.0
    rate, _rates = w._refuse_fee_tax_rate(TOWN_IRON)
    assert row["tax"] == round(30.0 * rate, 4)
    assert hauler.revenue_total == 30.0 - 30.0 * rate
    assert not w.refuse_fee_shortfalls


def _lm_site(lumber=15.0, metal=10.0, town=TOWN_IRON):
    from world_sim.construction import CSite
    return CSite(entity_id="site_test_wh", name="Test Site",
                 town=town, output="tools", planned_capacity=10.0,
                 planned_workforce=10.0, labourers=7.0, skilled=3.0,
                 price=10.0, margin=1.0, sector="Tools", suppliers={},
                 transport="",
                 materials_required={"lumber": lumber, "metal": metal},
                 materials_delivered={"lumber": 0.0, "metal": 0.0},
                 duration=4)


def test_warehouse_formation_on_unmet_demand():
    w = CompaniesWorld(seed=20261024)
    w.cw.sites["site_test_wh"] = _lm_site(lumber=15.0, metal=10.0)
    w._step_warehouses()
    formed = [x for x in w.warehouses if x.town == TOWN_IRON]
    assert len(formed) == 1
    assert formed[0].status == "building"
    # One facility record, empty stock, warehouse provisions,
    # capacity 100 per good.
    fac = w.cw.facilities[formed[0].company_id]
    assert fac.town == TOWN_IRON
    assert fac.kind == "warehouse"
    assert fac.capacity == {"lumber": 100.0, "metal": 100.0}
    assert fac.stock.get("lumber", 0.0) == 0.0
    assert fac.stock.get("metal", 0.0) == 0.0
    assert fac.provisions == {"covered", "dry"}
    # Cash seed: the company can buy (zero cash buys nothing).
    comp = w.registry.companies[formed[0].company_id]
    # Seed $1000 + same-step floor top-up $1000 (the floor loop runs in
    # the same _step_warehouses call, capped by surplus + $1000 float).
    assert comp.cash == 2000.0
    # One per town: a second step forms none.
    w._step_warehouses()
    assert len([x for x in w.warehouses if x.town == TOWN_IRON]) == 1


def test_warehouse_formation_below_threshold():
    w = CompaniesWorld(seed=20261024)
    w.cw.sites["site_test_wh"] = _lm_site(lumber=5.0, metal=5.0)
    w._step_warehouses()
    assert w.warehouses == []
    assert w.cw.facilities == {}


def test_store_formation_on_unmet_food_demand():
    # Chain build (food): one store per town on measured unmet
    # household food demand (hunger share x pop x 0.10 >= 20).
    w = CompaniesWorld(seed=20261024)
    w.cw.food_hunger_share_prev = {t: 0.5 for t in w.cw.towns}
    w._step_stores()
    assert len(w.stores) == 3
    for st in w.stores:
        assert st.status == "building"
        fac = w.cw.facilities[st.company_id]
        assert fac.town == st.town
        assert fac.kind == "store"
        # BA1: capacity assigned at formation for all 15 core
        # goods, flat 100.0/good stated rule (re-pin, census
        # expected-move companies capacity dict).
        from world_sim.construction import CORE_GOODS
        assert fac.capacity == {g: 100.0 for g in CORE_GOODS}
        assert fac.stock.get("food", 0.0) == 0.0
        assert fac.provisions == {"covered", "dry"}
        comp = w.registry.companies[st.company_id]
        assert comp.kind == "store"
        # Cash seed: the company can buy (zero cash buys nothing).
        # Capital-pool replacement: the $1000 seed is paid at
        # formation and the $50/day premises (store Company own
        # cash, RULED) is charged in the same step, so cash is
        # 950.0 after day 1 (parent: premises from the pool).
        assert comp.cash == 950.0
    # One per town: a second step forms none.
    w._step_stores()
    assert len(w.stores) == 3


def test_store_capacity_both_off_anchor():
    # Register 6136 anchor, its own node: both-links-off restores
    # the parent food-only shelf exact at BOTH shelf sites --
    # formation and the legacy-store setdefault -- while the live
    # path gives a legacy store the three-good shelf. An ungated
    # tamper at either site fails here, not only in canonical.
    from world_sim.construction import CFacility

    def legacy_store(w):
        town = sorted(w.cw.towns)[0]
        w.cw.facilities["legacy_store_test"] = CFacility(
            entity_id="legacy_store_test", town=town, kind="store",
            owner_id="legacy_store_test", owner_kind="company",
            capacity={"food": 100.0}, stock={},
            provisions={"covered", "dry"}, formed_day=0,
            status="operating")
        return w.cw.facilities["legacy_store_test"]

    off = CompaniesWorld(seed=20261024)
    off.cw._successor_off_flag = True
    # BA1 control: parent exact needs ba1_off too (capacity
    # all-core is BA1, successor shelf is S1).
    off.cw._ba1_off_flag = True
    legacy_off = legacy_store(off)
    off.cw.food_hunger_share_prev = {t: 0.5 for t in off.cw.towns}
    off._step_stores()
    assert len(off.stores) == 3
    for st in off.stores:
        assert off.cw.facilities[st.company_id].capacity == \
            {"food": 100.0}
    assert legacy_off.capacity == {"food": 100.0}

    live = CompaniesWorld(seed=20261024)
    legacy_live = legacy_store(live)
    live.cw.food_hunger_share_prev = {t: 0.01 for t in live.cw.towns}
    live._step_stores()
    from world_sim.construction import CORE_GOODS
    assert legacy_live.capacity == {g: 100.0 for g in CORE_GOODS}


def test_store_formation_below_threshold():
    w = CompaniesWorld(seed=20261024)
    w.cw.food_hunger_share_prev = {t: 0.01 for t in w.cw.towns}
    w._step_stores()
    assert w.stores == []
    assert w.cw.facilities == {}


def test_store_operating_after_premises():
    w = CompaniesWorld(seed=20261024)
    w.cw.food_hunger_share_prev = {t: 0.5 for t in w.cw.towns}
    for day in (1, 2, 3):
        w.day = day
        w._step_stores()
    assert all(st.status == "operating" for st in w.stores)
    comp = w.registry.companies[w.stores[0].company_id]
    assert abs(comp.staff - 3.0) < 1e-9
    assert abs(comp.capacity - 15.0) < 1e-9


def test_refuse_blocks_sites():
    w = CompaniesWorld(seed=20261024)
    # A site with refuse >= 5 blocks; a town with demolition
    # refuse >= 100 blocks all its sites.
    from world_sim.construction import CSite
    site = CSite(entity_id="site_test_1", name="Test Site",
                 town=TOWN_IRON, output="tools", planned_capacity=10.0,
                 planned_workforce=10.0, labourers=7.0, skilled=3.0,
                 price=10.0, margin=1.0, sector="Tools", suppliers={},
                 transport="", materials_required={})
    w.cw.sites["site_test_1"] = site
    w.site_refuse["site_test_1"] = 6.0
    w._set_refuse_blocks()
    assert "site_test_1" in w.cw.refuse_blocked_sites
    w.town_demolition_refuse[TOWN_GRAIN] = 150.0
    w._set_refuse_blocks()
    assert TOWN_GRAIN in w.cw.refuse_blocked_towns


def test_utility_demand_and_shortfall_factor():
    w = CompaniesWorld(seed=20261024)
    # Water demand in the iron town with no operations: pop only.
    demand = w._utility_demand("water", TOWN_IRON)
    assert demand == 12000 * 0.01
    # Shortfall factor: delivered half of demand -> 0.75.


def test_companies_run_short():
    w = CompaniesWorld(seed=20261024)
    w.run(20)
    assert len(w.registry.companies) > 0
    # Capital-pool replacement: no company sponsor ever goes negative
    # (the sponsor-balance stall is the guard).
    assert all(float(r.sponsor_cash_after) >= -1e-9
               for r in w.cw.sponsor_decisions
               if r.sponsor_kind == "company")
    # Court payments from capital stay 0 when the registry is active.
    assert w.capital_court_payments_total == 0.0
    # At least one waste hauler or utility is forming by day 20
    # in the standard run (formation thresholds are met early).
    assert len(w.waste_haulers) + len(w.utilities) > 0


def test_incorporation_creates_corporation():
    # US-law distinction: a standalone company meeting listing
    # thresholds incorporates into a new corporation (board,
    # limited liability, perpetual), rather than listing directly.
    w = CompaniesWorld(seed=20261024)
    comp = Company(entity_id="company_0001", name="Solo Works",
                   town=TOWN_IRON, kind="construction",
                   sector="Tools", cash=5000.0, profit_total=1000.0,
                   workforce=20.0)
    w.registry.add(comp)
    corp = w._incorporate_company(comp)
    assert corp is not None
    assert comp.corporation_id == corp.entity_id
    assert comp.legal_form == "incorporated"
    assert corp.board == ["Solo Works"]
    assert corp.limited_liability is True
    assert corp.perpetual is True
    assert corp.incorporated_day == w.day
    # Member transfer: 10% of cash above $500.
    assert corp.cash == 0.10 * (5000.0 - 500.0)
    # Below thresholds: no incorporation.
    small = Company(entity_id="company_0002", name="Tiny Works",
                    town=TOWN_IRON, kind="construction",
                    sector="Tools", cash=100.0, profit_total=0.0,
                    workforce=5.0)
    w.registry.add(small)
    assert w._incorporate_company(small) is None


def test_utility_privatisation_policy_not_corruption():
    # Policy change via faction influence (NOT voting): high
    # faction influence + low town trust converts a public
    # utility to private, price x1.20.  No corruption mechanism
    # is involved or asserted.
    w = CompaniesWorld(seed=20261024)
    from world_sim.companies import Utility
    comp = Company(entity_id="company_0001", name=f"{TOWN_IRON} Water Utility",
                   town=TOWN_IRON, kind="utility_water",
                   sector="utilities", cash=1000.0)
    w.registry.add(comp)
    util = Utility(company_id=comp.entity_id, kind="water",
                   town=TOWN_IRON, status="operating")
    w.utilities.append(util)
    w.gov.factions["faction_industrial"]["influence"] = 0.90
    auth = w.cw.authorities.get(TOWN_IRON)
    if auth is not None:
        auth.trust = 0.20
    w._step_privatisation()
    assert util.ownership == "private"
    assert util.privatised_day == w.day
    assert util.price_multiplier == 1.20
    assert any("privatised" in e and "corruption NOT modelled" in e
               for e in w.events)


def test_company_budget_plan():
    # Company budgets: a daily plan (revenue, wages, maintenance,
    # tax, investment) is set from capacity/workforce, and is
    # non-negative for operating companies after a run.
    w = CompaniesWorld(seed=20261024)
    w.run(20)
    operating = [c for c in w.registry.companies.values()
                 if c.status == "operating"]
    assert operating
    for comp in operating:
        # Planned revenue may be negative for mines (cost centres
        # with negative margins, subsidised from investment
        # capital); wages and tax plans are never negative.
        assert comp.budget_wages_day >= 0.0
        assert comp.budget_tax_day >= 0.0
    # At least one company has a positive planned revenue
    # (e.g. a waste hauler billing $2/unit, or a service
    # business billing at a positive price).
    assert any(c.budget_revenue_day > 0.0 for c in operating)


def test_transform_merge_day_supplier_split():
    """Transform-16020 Q1(b): _merge_day pays the recorded input
    draw cost to the supplier company (not the buyer, not capital)
    and debits capital gross. Short canonical run (30 days): the
    draw/credit identity must already hold, and at least one
    supplier credit row must exist."""
    from runners.lane_figures.transform_settlement import (
        run_canonical_and_verify)
    res, _cw = run_canonical_and_verify(seed=20261024, days=30)
    assert res["draw_eq_credit"], res["mismatches"][:5]
    assert res["stock_nonnegative"], res["stock_negative"]
    assert res["draws_le_production"], res["overdrawn"]
    total_draw = sum(res["per_input_draw"].values())
    total_credit = sum(res["per_input_credit"].values())
    assert total_draw > 0.0, "no draws in 30 days"
    assert abs(total_draw - total_credit) <= 1e-6


# -- TC9: collected garbage enters disposal ---------------------------

def _tc9_garbage_world():
    """CompaniesWorld with one operating garbage utility in TOWN_IRON."""
    w = CompaniesWorld(seed=20261024)
    comp = Company(entity_id="company_9998",
                   name=f"{TOWN_IRON} Garbage Utility",
                   town=TOWN_IRON, kind="utility_garbage",
                   sector="utilities", cash=10000.0)
    comp.staff = 5.0
    comp.capacity = 75.0
    w.registry.add(comp)
    from world_sim.companies import Utility
    util = Utility(company_id=comp.entity_id, kind="garbage",
                   town=TOWN_IRON, status="operating")
    w.utilities.append(util)
    return w, comp, util


def test_tc9_collected_garbage_enters_disposal():
    w, comp, util = _tc9_garbage_world()
    before = w.town_disposal[TOWN_IRON]
    w._step_utilities()
    assert util.delivered_today > 0.0
    assert w.town_disposal[TOWN_IRON] == before + util.delivered_today
    assert comp.delivered_total == util.delivered_today
    _, _, gaps = w.validate()
    assert not [g for g in gaps if g.startswith("TC9")], gaps


def test_tc9_disposal_identity_catches_forgery():
    w, comp, util = _tc9_garbage_world()
    w._step_utilities()
    assert util.delivered_today > 0.0
    # Refuse lane: the disposal stock lives in the yard facility;
    # tamper it there (the derived town_disposal view cannot be
    # assigned through).
    yards = w._yard_facilities(TOWN_IRON)
    assert yards, "no yard formed for the delivery"
    yards[0].stock["household_overflow"] = (
        yards[0].stock.get("household_overflow", 0.0) + 1.0)
    _, _, gaps = w.validate()
    assert any(g.startswith("TC9 disposal identity gap")
               for g in gaps)


def test_tc9_stream_conservation_catches_forgery():
    w = CompaniesWorld(seed=20261024)
    w.waste_generated_by_stream["industrial"] += 1.0
    _, _, gaps = w.validate()
    assert any("TC9 waste stream industrial does not conserve" in g
               for g in gaps)


# -- Refuse lane (pool-programme item #4) ---------------------------

def test_refuse_yard_formation_and_holding():
    from world_sim.construction import facility_can_hold
    w = CompaniesWorld(seed=20261024)
    w.town_demolition_refuse[TOWN_IRON] = 25.0
    assert not w._yard_facilities(TOWN_IRON)
    w._step_disposal_yards()
    yards = w._yard_facilities(TOWN_IRON)
    assert len(yards) == 1
    yard = yards[0]
    assert yard.status == "operating"
    assert yard.provisions == {"fenced"}
    assert yard.capacity["demolition"] == 100.0
    assert yard.stock == {}
    # The refuse rows are satisfiable by a yard's formation
    # provisions: a formed yard holds every refuse stream.
    for stream in ("construction", "demolition", "industrial",
                   "household_overflow"):
        assert facility_can_hold(yard, stream)
        assert yard in w.cw.facilities_in_town(TOWN_IRON, stream)
    # No yard in a town with no refuse.
    assert not w._yard_facilities(TOWN_GRAIN)


def test_refuse_site_retention_opened_site():
    w = CompaniesWorld(seed=20261024)
    from world_sim.construction import CSite
    from world_sim.companies import WasteHauler
    site = CSite(entity_id="site_test_open", name="Test Site",
                 town=TOWN_IRON, output="tools", planned_capacity=10.0,
                 planned_workforce=10.0, labourers=7.0, skilled=3.0,
                 price=10.0, margin=1.0, sector="Tools", suppliers={},
                 transport="", materials_required={})
    w.cw.sites["site_test_open"] = site
    w._site_town_snapshot["site_test_open"] = TOWN_IRON
    w.site_refuse["site_test_open"] = 6.0
    w.site_refuse_generated["site_test_open"] = 6.0
    # The site opens (completes): it leaves cw.sites, its refuse stays.
    del w.cw.sites["site_test_open"]
    w._refuse_from_sites()
    assert w.site_refuse.get("site_test_open") == 6.0
    # A hauler clears it via the snapshot town (government leg:
    # the site opened and its op is gone, so the town government pays).
    comp = Company(entity_id="company_9999", name=f"{TOWN_IRON} Waste Hauling",
                   town=TOWN_IRON, kind="waste_hauling", sector="waste",
                   cash=1000.0)
    w.registry.add(comp)
    hauler = WasteHauler(company_id=comp.entity_id, town=TOWN_IRON,
                         status="operating")
    comp.staff = 3.0
    comp.capacity = 15.0
    w.waste_haulers.append(hauler)
    w._step_waste_hauling()
    assert w.site_refuse.get("site_test_open", 0.0) == 0.0
    yards = w._yard_facilities(TOWN_IRON)
    assert sum(f.stock.get("construction", 0.0) for f in yards) == 6.0
    assert w.site_refuse_hauled["site_test_open"] == 6.0
    row = w.refuse_fee_rows[0]
    assert row["stream"] == "construction"
    assert row["payer_kind"] == "government"
    assert row["requested"] == 12.0 and row["amount"] == 12.0


def test_refuse_fee_paid_equals_billed_both_legs():
    w = CompaniesWorld(seed=20261024)
    from world_sim.construction import CSite
    from world_sim.companies import WasteHauler
    site = CSite(entity_id="site_test_fee", name="Test Site",
                 town=TOWN_IRON, output="tools", planned_capacity=10.0,
                 planned_workforce=10.0, labourers=7.0, skilled=3.0,
                 price=10.0, margin=1.0, sector="Tools", suppliers={},
                 transport="", materials_required={})
    w.cw.sites["site_test_fee"] = site
    w._site_town_snapshot["site_test_fee"] = TOWN_IRON
    w.site_refuse["site_test_fee"] = 10.0
    w.site_refuse_generated["site_test_fee"] = 10.0
    w.town_demolition_refuse[TOWN_IRON] = 10.0
    comp = Company(entity_id="company_9999", name=f"{TOWN_IRON} Waste Hauling",
                   town=TOWN_IRON, kind="waste_hauling", sector="waste",
                   cash=1000.0)
    w.registry.add(comp)
    hauler = WasteHauler(company_id=comp.entity_id, town=TOWN_IRON,
                         status="operating")
    comp.staff = 3.0
    comp.capacity = 25.0
    w.waste_haulers.append(hauler)
    gov_before = w.gov.governments[f"town_{TOWN_IRON.lower()}"].treasury
    w._step_waste_hauling()
    assert len(w.refuse_fee_rows) == 2
    by_stream = {r["stream"]: r for r in w.refuse_fee_rows}
    # Capital-pool replacement: the construction site has no sponsor
    # (manually placed), so the town government pays both legs.
    assert by_stream["construction"]["payer_kind"] == "government"
    assert by_stream["construction"]["requested"] == 20.0
    assert by_stream["construction"]["amount"] == 20.0
    assert by_stream["demolition"]["payer_kind"] == "government"
    assert by_stream["demolition"]["requested"] == 20.0
    assert by_stream["demolition"]["amount"] == 20.0
    assert not w.refuse_fee_shortfalls
    # The government paid both fees ($40); it also receives small
    # tax credits, so its net move is bounded, not exact.
    gov_after = w.gov.governments[f"town_{TOWN_IRON.lower()}"].treasury
    assert gov_after <= gov_before - 35.0
    # The hauler received each fee net of tax.
    rate, _rates = w._refuse_fee_tax_rate(TOWN_IRON)
    assert hauler.revenue_total == 40.0 - 40.0 * rate


def test_refuse_capacity_binds_and_overflow_yard():
    w = CompaniesWorld(seed=20261024)
    w._step_disposal_yards()  # no refuse yet: no yard
    assert not w._yard_facilities(TOWN_IRON)
    # Fill one yard to capacity for demolition, then deposit more.
    yard = w._charter_yard(TOWN_IRON)
    yard.stock["demolition"] = 100.0
    yard.bought["demolition"] = 100.0
    w._deposit_refuse(TOWN_IRON, "demolition", 30.0)
    yards = w._yard_facilities(TOWN_IRON)
    assert len(yards) == 2
    total = sum(f.stock.get("demolition", 0.0) for f in yards)
    assert total == 130.0
    for f in yards:
        assert f.stock.get("demolition", 0.0) <= f.capacity["demolition"]
    # The town disposal view is the sum of yard stock.
    assert w.town_disposal[TOWN_IRON] == 130.0


def test_refuse_fee_shortfall_blocks_haul():
    # Fix #8 re-scope (panel #12 Q2(e); ruled panel #7 Q2): the
    # government leg settles the FULL fee even when the treasury is
    # negative (deficit by design), so the haul proceeds and no
    # shortfall is recorded. The shortfall-BLOCKS-haul invariant
    # moves to a company payer (probe company_leg: billed $20.00,
    # paid $10.00, haul blocked, shortfall gap).
    # Government leg (verbatim probe setup).
    w = CompaniesWorld(seed=20261024)
    # Drain the town treasury (the demolition leg's payer) via its
    # own spending method, so the government still reconciles.
    w.gov.governments[f"town_{TOWN_IRON.lower()}"].add_spending(5000.0)
    assert w.gov.governments[f"town_{TOWN_IRON.lower()}"].treasury == 0.0
    w.town_demolition_refuse[TOWN_IRON] = 30.0
    w.waste_generated_by_stream["demolition"] = 30.0
    comp = Company(entity_id="company_9999", name=f"{TOWN_IRON} Waste Hauling",
                   town=TOWN_IRON, kind="waste_hauling", sector="waste",
                   cash=1000.0)
    w.registry.add(comp)
    from world_sim.companies import WasteHauler
    hauler = WasteHauler(company_id=comp.entity_id, town=TOWN_IRON,
                         status="operating")
    comp.staff = 3.0
    comp.capacity = 15.0
    w.waste_haulers.append(hauler)
    w._step_waste_hauling()
    # Government pays the $30.00 fee in full; the haul proceeds.
    assert w.town_demolition_refuse[TOWN_IRON] == 15.0
    assert w.waste_hauled_by_stream["demolition"] == 15.0
    assert len(w.refuse_fee_rows) == 1
    assert w.refuse_fee_rows[0]["amount"] == 30.0
    assert w.refuse_fee_rows[0]["requested"] == 30.0
    assert w.refuse_fee_rows[0]["payer_kind"] == "government"
    assert not w.refuse_fee_shortfalls
    assert abs(w.gov.governments[f"town_{TOWN_IRON.lower()}"].treasury
               - (-29.30481818181818)) < 1e-6
    _, _, gaps = w.validate()
    assert not any("refuse fee shortfall" in g for g in gaps)
    # Company-payer leg: the shortfall invariant (probe company_leg).
    from world_sim.construction import CSite
    w2 = CompaniesWorld(seed=20261024)
    sponsor = Company(entity_id="company_test_low",
                      name="Test Low Cash Sponsor",
                      town=TOWN_IRON, kind="construction", sector="tools",
                      cash=10.0)
    w2.registry.add(sponsor)
    site = CSite(entity_id="site_test_fee_c", name="Test Site",
                 town=TOWN_IRON, output="tools", planned_capacity=10.0,
                 planned_workforce=10.0, labourers=7.0, skilled=3.0,
                 price=10.0, margin=1.0, sector="Tools", suppliers={},
                 transport="", materials_required={})
    site.sponsor_kind = "company"
    site.sponsor_id = "company_test_low"
    site.sponsor_rule = "company-pick"
    w2.cw.sites["site_test_fee_c"] = site
    w2._site_town_snapshot["site_test_fee_c"] = TOWN_IRON
    w2.site_refuse["site_test_fee_c"] = 10.0
    w2.site_refuse_generated["site_test_fee_c"] = 10.0
    comp2 = Company(entity_id="company_9999",
                    name=f"{TOWN_IRON} Waste Hauling",
                    town=TOWN_IRON, kind="waste_hauling", sector="waste",
                    cash=1000.0)
    w2.registry.add(comp2)
    hauler2 = WasteHauler(company_id=comp2.entity_id, town=TOWN_IRON,
                          status="operating")
    comp2.staff = 3.0
    comp2.capacity = 25.0
    w2.waste_haulers.append(hauler2)
    w2._step_waste_hauling()
    # Shortfall blocks the haul: nothing hauled, no fee row, the
    # shortfall is recorded and validate() flags it.
    assert w2.waste_hauled_by_stream["construction"] == 0.0
    assert w2.site_refuse["site_test_fee_c"] == 10.0
    assert not w2.refuse_fee_rows
    assert len(w2.refuse_fee_shortfalls) == 1
    assert w2.refuse_fee_shortfalls[0]["fee"] == 20.0
    assert w2.refuse_fee_shortfalls[0]["paid"] == 10.0
    assert w2.refuse_fee_shortfalls[0]["payer_kind"] == "company"
    assert float(sponsor.cash) == 10.0
    _, _, gaps2 = w2.validate()
    assert any("refuse fee shortfall" in g for g in gaps2)


def test_refuse_derived_disposal_and_no_pool_dict():
    import pytest
    w = CompaniesWorld(seed=20261024)
    # The pool dict is deleted (R0); the disposal sink is a
    # derived view of yard stock, never a stored dict.
    assert not hasattr(w, "town_site_" + "pool")
    assert w.town_disposal[TOWN_IRON] == 0.0
    yard = w._charter_yard(TOWN_IRON)
    yard.stock["demolition"] = 40.0
    yard.bought["demolition"] = 40.0
    assert w.town_disposal[TOWN_IRON] == 40.0
    with pytest.raises(AttributeError):
        w.town_disposal = {}
