"""Tests for world_sim/property.py: management firms, brokers,
individual landlords.  No run numbers are asserted here
except through the live world objects these tests build;
a full-run proof lives in evidence/vaults/Property_Vault (run_property.py).
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.companies import Company, PERSONAL_INCOME_BY_TIER, personal_daily_tax_per_worker
from world_sim.housing import HousingUnit, price_from_rent
from world_sim.institutions import Institution
from world_sim.property import (
    BROKER_COMMISSION_RATE, MGMT_FEE_RATE, PropertyWorld, PropFirm,
)


def _world(days=10):
    w = PropertyWorld(seed=20261024)
    w.run(days)
    return w


def _add_firm(w, town, role):
    kind = "property_management" if role == "management" else "real_estate_broker"
    comp = Company(
        entity_id=w.registry._next_id("company"), name=f"Test {role} {town}",
        town=town, kind=kind, sector=kind, cash=1000.0, cash_start=1000.0,
        formed_day=w.day)
    w.registry.add(comp)
    firm = PropFirm(
        company_id=comp.entity_id, town=town, role=role, status="operating",
        formed_day=w.day, seed_capital=1000.0, staff_lab=2.0, staff_skilled=0.0)
    comp.staff = 2.0
    comp.staff_lab = 2.0
    w.firms.append(firm)
    return firm, comp


def _reset_firm(w, town, role):
    """Remove any organically formed firm of this role/town, then add one.

    A 10-day world already has organic management firms (day 6),
    so tests that need to control which firm receives a fee must
    reset first; otherwise _firm_for_town returns the organic firm.
    """
    w.firms = [f for f in w.firms if not (f.town == town and f.role == role)]
    return _add_firm(w, town, role)


def _remove_firm(w, town, role):
    w.firms = [f for f in w.firms if not (f.town == town and f.role == role)]


def _give_home(w, fam):
    unit = HousingUnit(
        entity_id=w.housing._next_id("housing_unit"), town=fam.town,
        spec="standard", status="owned", owner_family_id=fam.entity_id,
        landlord_company_id=w.landlords[fam.town].entity_id, price=100.0,
        formed_day=w.day)
    w.housing.units[unit.entity_id] = unit
    return unit


def test_management_fee_is_percentage_and_reconciles():
    w = _world()
    town = TOWN_IRON
    firm, comp = _reset_firm(w, town, "management")
    landlord = w.landlords[town]
    landlord.cash = 1000.0
    comp.cash = 500.0
    w.housing.rent_total_by_town[town] = 500.0
    before = landlord.cash + comp.cash
    w._step_managed_landlord_fee({town: 400.0})
    # Delta $100 of landlord rent -> $10 fee, re-routed, not created.
    assert firm.fees_total == MGMT_FEE_RATE * 100.0
    assert landlord.cash == 1000.0 - 10.0
    assert comp.cash == 500.0 + 10.0
    assert abs((landlord.cash + comp.cash) - before) < 1e-6


def test_management_fee_zero_when_no_rent_delta():
    w = _world()
    town = TOWN_GRAIN
    firm, comp = _add_firm(w, town, "management")
    w.housing.rent_total_by_town[town] = 300.0
    w._step_managed_landlord_fee({town: 300.0})
    assert firm.fees_total == 0.0


def test_broker_home_sale_commission_and_reconciliation():
    w = _world()
    town = TOWN_IRON
    firm, comp = _add_firm(w, town, "broker")
    comp.cash = 500.0
    commission = w._broker_home_sale(town, 1000.0, "Buyer Family")
    assert commission == BROKER_COMMISSION_RATE * 1000.0 == 30.0
    assert comp.cash == 530.0
    assert firm.commissions_total == 30.0
    sale = w.sales[-1]
    assert sale.channel == "brokered" and sale.kind == "home_purchase"
    assert sale.price == 1000.0 and sale.net_to_seller == 970.0
    # Seller receipt + broker commission = buyer price.
    assert sale.net_to_seller + sale.commission == sale.price


def test_broker_home_sale_no_broker_is_zero():
    w = _world()
    # No broker firm added anywhere: no commission, no sale record.
    before = len(w.sales)
    assert w._broker_home_sale(TOWN_TIMBER, 1000.0, "Buyer") == 0.0
    assert len(w.sales) == before


def _landlord_setup(w, town):
    """A family in `town` with a home, cash, and vacant stock."""
    fam = next(f for f in w.families.values() if f.town == town)
    _give_home(w, fam)
    stock = w.stocks[town]
    stock.vacant = 10.0
    return fam, stock


def test_individual_landlord_cash_purchase_brokered():
    w = _world()
    town = TOWN_GRAIN  # no bank operating this early: cash purchase path
    assert w._bank_for_town(town) is None
    firm, comp = _add_firm(w, town, "broker")
    comp.cash = 500.0
    fam, stock = _landlord_setup(w, town)
    fam.cash = 10000.0
    fam.deposit = 0.0
    seller = w.landlords[town]
    seller.cash = 1000.0
    vacant_before = stock.vacant
    owner_before = stock.owner_family
    price = price_from_rent(stock.rent, "standard", stock.condition)
    # Family tier may map to another spec; purchase uses its tier spec.
    unit = w._buy_landlord_unit(fam)
    assert unit is not None
    assert unit.status == "rented" and unit.tenant_occupied
    assert unit.family_id == fam.entity_id
    assert stock.vacant == vacant_before - 1.0
    assert stock.owner_family == owner_before + 1.0
    # Cash purchase: family paid the full price, seller got price - commission.
    assert fam.cash == 10000.0 - unit.price
    assert seller.cash == 1000.0 + unit.price - BROKER_COMMISSION_RATE * unit.price
    assert comp.cash == 500.0 + BROKER_COMMISSION_RATE * unit.price
    sale = [s for s in w.sales if s.kind == "purchase"][-1]
    assert sale.channel == "brokered"
    # An individual landlord is NOT a corporation and is not listed.
    assert fam.entity_id not in w.registry.companies
    assert not any(fam.entity_id in (c.member_ids if hasattr(c, "member_ids") else [])
                   for c in w.registry.corporations.values())


def test_individual_landlord_purchase_direct_without_broker():
    w = _world()
    town = TOWN_TIMBER
    assert w._bank_for_town(town) is None
    fam, stock = _landlord_setup(w, town)
    fam.cash = 10000.0
    fam.deposit = 0.0
    unit = w._buy_landlord_unit(fam)
    assert unit is not None
    sale = [s for s in w.sales if s.kind == "purchase"][-1]
    assert sale.channel == "direct" and sale.commission == 0.0
    assert sale.net_to_seller == sale.price


def test_individual_landlord_needs_home_and_wealth():
    w = _world()
    town = TOWN_GRAIN
    fam = next(f for f in w.families.values() if f.town == town)
    # No home unit yet: cannot become a landlord.
    assert w.housing._family_unit(fam.entity_id) is None
    assert w._buy_landlord_unit(fam) is None
    _give_home(w, fam)
    w.stocks[town].vacant = 10.0
    fam.cash = 10.0  # below the $150 cash minimum
    fam.deposit = 0.0
    assert w._buy_landlord_unit(fam) is None


def test_individual_landlord_one_unit_limit():
    w = _world()
    town = TOWN_GRAIN
    fam, stock = _landlord_setup(w, town)
    fam.cash = 10000.0
    fam.deposit = 0.0
    assert w._buy_landlord_unit(fam) is not None
    assert w._buy_landlord_unit(fam) is None


def test_landlord_rent_personal_tax_not_corporate():
    w = _world()
    town = TOWN_GRAIN
    firm, comp = _reset_firm(w, town, "management")
    fam, stock = _landlord_setup(w, town)
    fam.cash = 10000.0
    fam.deposit = 0.0
    unit = w._buy_landlord_unit(fam)
    assert unit is not None
    w.day = unit.formed_day + 1
    cash_before = fam.cash
    comp_cash_before = comp.cash
    w._landlord_rent_for_unit(unit)
    gross = unit.rent_gross_total
    assert gross > 0
    fee = gross * MGMT_FEE_RATE
    rate = (personal_daily_tax_per_worker(fam.tier)
            / PERSONAL_INCOME_BY_TIER[fam.tier])
    tax = (gross - fee) * rate
    # BA3 6436: rent payable net (tenant named); maintenance
    # cash-settled fam -> management firm, paired $0.20 legs.
    assert unit.fees_total == 0.0 and unit.rent_tax_total == 0.0
    assert abs(fam.cash - (cash_before - 0.20)) < 1e-9
    assert abs(comp.cash - (comp_cash_before + 0.20)) < 1e-9
    assert abs(unit.maintenance_total - 0.20) < 1e-9
    from world_sim.entity_purse import get_payables
    rows = [r for r in get_payables(w).to_rows()
            if r["kind"] == "property_rent"]
    assert rows and abs(rows[-1]["original"]
                        - (gross - fee - tax)) < 1e-6


def test_landlord_vacancy_relet_managed_faster_than_unmanaged():
    w = _world()
    town_m, town_u = TOWN_IRON, TOWN_TIMBER
    _reset_firm(w, town_m, "management")
    _remove_firm(w, town_u, "management")  # unmanaged town: no firm at all
    fam_m, _ = _landlord_setup(w, town_m)
    fam_u, _ = _landlord_setup(w, town_u)
    fam_m.cash = fam_u.cash = 10000.0
    fam_m.deposit = fam_u.deposit = 0.0
    unit_m = w._buy_landlord_unit(fam_m)
    unit_u = w._buy_landlord_unit(fam_u)
    assert unit_m is not None and unit_u is not None
    for u in (unit_m, unit_u):
        u.tenant_occupied = False
        u.vacant_days = 0
    w.day = max(unit_m.formed_day, unit_u.formed_day) + 1
    w._landlord_rent_for_unit(unit_m)
    w._landlord_rent_for_unit(unit_u)
    assert unit_m.tenant_occupied  # managed: re-let after 1 vacant day
    assert not unit_u.tenant_occupied  # unmanaged: still vacant after 1 day
    w.day += 1
    w._landlord_rent_for_unit(unit_u)
    assert unit_u.tenant_occupied  # unmanaged: re-let after 2 vacant days


def test_landlord_maintenance_unpaid_tenant_leaves():
    w = _world()
    town = TOWN_GRAIN
    fam, stock = _landlord_setup(w, town)
    fam.cash = 10000.0
    fam.deposit = 0.0
    unit = w._buy_landlord_unit(fam)
    assert unit is not None
    # Force unpaid maintenance: with rent at zero, the rent net
    # cannot cover the $0.20/day maintenance, so each day is unpaid.
    # (With normal rent, the net covers maintenance and the tenant
    # correctly stays — that is the rent test's case, not this one.)
    w.stocks[town].rent = 0.0
    for i in range(3):
        w.day = unit.formed_day + 1 + i
        fam.cash = 0.0
        w._landlord_rent_for_unit(unit)
    assert not unit.tenant_occupied


def test_landlord_mortgage_payment_and_distress_sale():
    w = _world()
    town = TOWN_IRON
    bank = Institution(
        entity_id="bank_test", kind="bank", function="credit",
        cause="test", town=town, name="Test Bank", status="operating",
        cash=100000.0, deposits=50000.0, equity=50000.0)
    w.inst.institutions.append(bank)
    fam, stock = _landlord_setup(w, town)
    fam.cash = 5000.0
    fam.deposit = 0.0
    unit = w._buy_landlord_unit(fam)
    assert unit is not None
    mort = w.prop_mortgages.get(unit.mortgage_id)
    assert mort is not None and mort.status == "active"
    assert mort.balance == mort.principal > 0
    fam.cash = 10000.0
    balance_before = mort.balance
    w._step_prop_mortgages()
    assert mort.balance < balance_before
    assert mort.paid_total > 0
    # Distress sale: seller is the town landlord, broker absent -> direct.
    landlord = w.landlords[town]
    landlord.cash = 100000.0
    fam_cash_before = fam.cash
    balance_before_sale = mort.balance
    assert w._sell_landlord_unit(fam, unit)
    assert unit.status == "sold"
    assert mort.status == "sold"
    assert fam.cash > fam_cash_before  # net proceeds received
    sale = [s for s in w.sales if s.kind == "sale"][-1]
    assert sale.channel == "direct"
    # Net = price - mortgage balance repaid to the bank - commission.
    assert abs(sale.net_to_seller
               - (sale.price - balance_before_sale - sale.commission)) < 1e-6


def test_landlord_mortgage_foreclosure_after_arrears():
    w = _world()
    town = TOWN_IRON
    bank = Institution(
        entity_id="bank_test2", kind="bank", function="credit",
        cause="test", town=town, name="Test Bank 2", status="operating",
        cash=100000.0, deposits=50000.0, equity=50000.0)
    w.inst.institutions.append(bank)
    fam, stock = _landlord_setup(w, town)
    fam.cash = 5000.0
    fam.deposit = 0.0
    unit = w._buy_landlord_unit(fam)
    mort = w.prop_mortgages[unit.mortgage_id]
    for _ in range(7):
        fam.cash = 0.0
        w._step_prop_mortgages()
    assert mort.status == "foreclosed"
    assert unit.status == "foreclosed"


def test_landlord_unit_passes_on_succession():
    w = _world()
    town = TOWN_GRAIN
    fam, stock = _landlord_setup(w, town)
    fam.cash = 10000.0
    fam.deposit = 0.0
    unit = w._buy_landlord_unit(fam)
    assert unit is not None
    w._prev_succession[fam.entity_id] = fam.succession_count
    fam.succession_count += 1
    w.day = unit.formed_day + 1
    w._step_landlord_units()
    assert any("LANDLORD INHERITED" in e and fam.name in e for e in w.events)


def test_firm_distress_closes_after_grace():
    w = _world()
    town = TOWN_IRON
    firm, comp = _add_firm(w, town, "broker")
    comp.cash = -5.0
    for _ in range(10):
        w._step_firm_wages_tax()
    assert firm.status == "closed"
    assert comp.status == "closed"


def test_short_run_validates():
    w = _world(days=15)
    ok, checks, gaps = w.validate()
    assert ok, gaps[:5]
    assert len(checks) > 0
