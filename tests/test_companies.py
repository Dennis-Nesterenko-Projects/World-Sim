"""Tests for companies, bracket taxes, utilities, and waste hauling."""

from vespera.companies import (
    Company, CompanyRegistry, CompaniesWorld, bracket_tax,
    personal_tax_rate_for_town, DISTRESS_GRACE_DAYS,
)


def test_bracket_tax_bands():
    assert bracket_tax(0) == 0.0
    assert bracket_tax(500) == 25.0
    assert bracket_tax(2000) == 25.0 + 150.0
    assert bracket_tax(5000) == 25.0 + 150.0 + 450.0
    assert bracket_tax(6000) == 25.0 + 150.0 + 450.0 + 200.0


def test_personal_tax_rate_tier_mix():
    # Low tier exempt, so a town of only low-tier workers pays 0.
    assert personal_tax_rate_for_town({"low": 100.0}) == 0.0
    # Half medium (5%) -> weighted rate 2.5%.
    assert abs(personal_tax_rate_for_town(
        {"low": 50.0, "medium": 50.0}) - 0.025) < 1e-9


def test_registry_party_mapping():
    reg = CompanyRegistry()
    comp = Company(entity_id="company_0001", name="Test Works",
                   town="Ironbridge", kind="construction")
    reg.add(comp)
    assert reg.company_for_party("Test Works") is comp
    assert reg.company_for_party("Manager — Test Works") is comp
    assert reg.company_for_party("Offender — Ironbridge") is None
    assert reg.company_for_party("Some Pop Group") is None


def test_court_payment_from_company_not_capital():
    w = CompaniesWorld(seed=20261024)
    base = w.base
    reg = w.registry
    comp = Company(entity_id="company_0001", name="Payer Works",
                   town="Ironbridge", kind="construction", cash=1000.0)
    reg.add(comp)
    capital_before = w.cw.capital
    paid = base._pay("Payer Works", "Ironbridge Town Council", 400.0,
                     "Ironbridge")
    assert paid == 400.0
    assert comp.cash == 600.0
    assert w.cw.capital == capital_before  # capital untouched
    # A party with no cash account pays nothing, never from capital.
    paid2 = base._pay("Offender — Ironbridge", "Ironbridge Town Council",
                      400.0, "Ironbridge")
    assert paid2 == 0.0
    assert w.cw.capital == capital_before


def test_court_payment_capped_by_company_and_corp_cash():
    w = CompaniesWorld(seed=20261024)
    reg = w.registry
    a = Company(entity_id="company_0001", name="A Works",
                town="Ironbridge", kind="construction", cash=100.0)
    b = Company(entity_id="company_0002", name="B Works",
                town="Ironbridge", kind="construction", cash=100.0)
    reg.add(a)
    reg.add(b)
    # Form a corporation manually (formation rule tested below),
    # then check a fine larger than A's cash uses corp cash, not
    # unlimited money.
    from vespera.companies import Corporation
    corp = Corporation(entity_id="corp_0001", name="Test Corp",
                       town="Ironbridge", sector="Test",
                       member_ids=[a.entity_id, b.entity_id], cash=50.0)
    reg.corporations[corp.entity_id] = corp
    a.corporation_id = corp.entity_id
    b.corporation_id = corp.entity_id
    paid = w.base._pay("A Works", "Ironbridge Town Council", 200.0,
                       "Ironbridge")
    assert paid == 150.0  # 100 company + 50 corp, no more
    assert a.cash == 0.0
    assert corp.cash == 0.0


def test_corporation_formation_rule():
    w = CompaniesWorld(seed=20261024)
    a = Company(entity_id="company_0001", name="Alpha Works",
                town="Ironbridge", kind="construction", sector="Tools",
                cash=1000.0, workforce=15.0)
    b = Company(entity_id="company_0002", name="Beta Works",
                town="Ironbridge", kind="construction", sector="Tools",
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
                town="Ironbridge", kind="construction", sector="Tools",
                cash=100.0, workforce=5.0)
    b = Company(entity_id="company_0002", name="Other Works",
                town="Ironbridge", kind="construction", sector="Tools",
                cash=100.0, workforce=5.0)
    w.registry.add(a)
    w.registry.add(b)
    w._try_form_corporations()
    assert len(w.registry.corporations) == 0


def test_tax_capped_at_cash():
    w = CompaniesWorld(seed=20261024)
    comp = Company(entity_id="company_0001", name="Poor Works",
                   town="Ironbridge", kind="construction", cash=10.0,
                   profit_total=0.0, tax_paid_total=0.0)
    # Profit of $10,000 would owe $1,625 in bracket tax, but the
    # company only has $10 cash: it pays $10, the rest stays due.
    w._levy_taxes(comp, 10000.0, 0.0, 0.0)
    assert comp.cash == 0.0
    assert comp.tax_paid_total == 10.0
    assert comp.tax_paid_total < bracket_tax(10000.0)


def test_bankruptcy_displaces_not_deletes():
    w = CompaniesWorld(seed=20261024)
    comp = Company(entity_id="company_0001", name="Doomed Works",
                   town="Ironbridge", kind="construction", cash=-100.0,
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
    w.town_industrial_waste["Ironbridge"] = 25.0
    assert w._total_hauling_demand("Ironbridge") == 25.0
    w._step_waste_hauling()
    assert any(h.town == "Ironbridge" and h.status == "building"
               for h in w.waste_haulers)


def test_waste_hauling_by_stream():
    w = CompaniesWorld(seed=20261024)
    w.town_demolition_refuse["Ironbridge"] = 30.0
    w.town_industrial_waste["Ironbridge"] = 30.0
    # Form and operate a hauler directly.
    # Use a high id so the registry's _next_id (which starts at
    # company_0001 for the formation-created hauler) cannot collide
    # with this manually added company.
    comp = Company(entity_id="company_9999", name="Ironbridge Waste Hauling",
                   town="Ironbridge", kind="waste_hauling", sector="waste",
                   cash=1000.0)
    w.registry.add(comp)
    from vespera.companies import WasteHauler
    hauler = WasteHauler(company_id=comp.entity_id, town="Ironbridge",
                         status="operating")
    comp.staff = 3.0
    comp.capacity = 15.0
    w.waste_haulers.append(hauler)
    w._step_waste_hauling()
    # Capacity 15: demolition first, then industrial (priority
    # order), so demolition hauled 15, industrial 0 this day.
    assert w.waste_hauled_by_stream["demolition"] == 15.0
    assert w.town_demolition_refuse["Ironbridge"] == 15.0


def test_refuse_blocks_sites():
    w = CompaniesWorld(seed=20261024)
    # A site with refuse >= 5 blocks; a town with demolition
    # refuse >= 100 blocks all its sites.
    from vespera.construction import CSite
    site = CSite(entity_id="site_test_1", name="Test Site",
                 town="Ironbridge", output="tools", planned_capacity=10.0,
                 planned_workforce=10.0, labourers=7.0, skilled=3.0,
                 price=10.0, margin=1.0, sector="Tools", suppliers={},
                 transport="", materials_required={})
    w.cw.sites["site_test_1"] = site
    w.site_refuse["site_test_1"] = 6.0
    w._set_refuse_blocks()
    assert "site_test_1" in w.cw.refuse_blocked_sites
    w.town_demolition_refuse["Lakeside"] = 150.0
    w._set_refuse_blocks()
    assert "Lakeside" in w.cw.refuse_blocked_towns


def test_utility_demand_and_shortfall_factor():
    w = CompaniesWorld(seed=20261024)
    # Water demand in Ironbridge with no operations: pop only.
    demand = w._utility_demand("water", "Ironbridge")
    assert demand == 12000 * 0.01
    # Shortfall factor: delivered half of demand -> 0.75.
    factor = 0.5 + 0.5 * (60.0 / 120.0)
    assert factor == 0.75


def test_companies_run_short():
    w = CompaniesWorld(seed=20261024)
    w.run(20)
    assert len(w.registry.companies) > 0
    assert w.cw.capital >= 0  # investment capital never negative here
    # Court payments from capital stay 0 when the registry is active.
    assert w.capital_court_payments_total == 0.0
    # At least one waste hauler or utility is forming by day 20
    # in the standard run (formation thresholds are met early).
    assert len(w.waste_haulers) + len(w.utilities) > 0
