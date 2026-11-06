"""Tests for the housing market."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.housing import (
    HousingWorld, Mortgage, TownStock, housing_factor,
    mortgage_daily_payment, price_from_rent, rent_update,
)
from world_sim.institutions import Institution


def test_rent_moves_with_vacancy():
    # Vacancy below target (5%) -> rent rises; above -> falls.
    assert rent_update(2.50, 0.02, 1.0) > 2.50
    assert rent_update(2.50, 0.10, 1.0) < 2.50
    assert rent_update(2.50, 0.05, 1.0) == 2.50
    # Clamped to $1-$12.
    assert rent_update(11.90, 0.0, 1.0) <= 12.00
    assert rent_update(1.05, 0.50, 1.0) >= 1.00


def test_price_and_payment():
    assert price_from_rent(2.50, "standard", 1.0) == 600.00
    assert price_from_rent(2.50, "large", 1.0) == 780.00
    assert price_from_rent(2.50, "small", 1.0) == 420.00
    assert abs(mortgage_daily_payment(480.0, 0.12, 60)
               - (480.0 / 60 + 480.0 * 0.12 / 60)) < 1e-9


def test_housing_factor():
    # Low burden, good condition, no crowding -> near 1.0.
    assert housing_factor(0.20, 1.0, 0) == 1.0
    # High burden lowers the factor; crowding lowers it further.
    assert housing_factor(0.625, 0.90, 0) < 1.0
    assert housing_factor(0.625, 0.90, 1) < housing_factor(0.625, 0.90, 0)
    assert housing_factor(10.0, 0.10, 5) >= 0.80 * 0.90 * 0.95 - 0.01


def test_stock_accounting_initial():
    stock = TownStock(town=TOWN_IRON, total=3150.0, owner_pop=2400.0,
                      rental_pop=450.0, vacant=300.0)
    assert stock.check() is None
    stock.vacant = 299.0
    assert stock.check() is not None


def test_world_landlords_and_builds():
    world = HousingWorld(seed=20261024)
    assert set(world.landlords) == {TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER}
    for comp in world.landlords.values():
        assert comp.kind == "housing" and comp.cash == 0.0
    totals_before = {t: s.total for t, s in world.stocks.items()}
    for _ in range(5):
        world.step()
    # One 20-unit project per town starts day 1 (vacancy 9.5% < 12%)
    # and completes on day 4.
    for town, before in totals_before.items():
        assert world.stocks[town].total == before + 20.0
    assert sum(world.rent_total_by_town.values()) > 0
    # Rent moved from its $2.50 start in at least one town.
    assert any(s.rent != s.rent_start for s in world.stocks.values())
    # Housing factor is applied (burden 2.50/4 = 0.625 > 0.30).
    assert all(f < 1.0 for f in world.housing_factor_by_town.values())
    passed, _checks, gaps = world.validate()
    assert passed, gaps


class _StubFamily:
    def __init__(self, entity_id, town, name, cash):
        self.entity_id = entity_id
        self.town = town
        self.name = name
        self.cash = cash
        self.housing_status = "owned"


def _bank(town=TOWN_IRON):
    return Institution(
        entity_id="bank_test", kind="bank", function="Credit",
        cause="Capital Shortage", town=town, name="Test Bank",
        status="operating", cash=5520.0, deposits=5000.0, equity=1000.0,
        loans_outstanding=480.0)


def test_mortgage_payment_reconciles():
    world = HousingWorld(seed=20261024)
    bank = _bank()
    world.inst.institutions.append(bank)
    fam = _StubFamily("fam_test", TOWN_IRON, "Test family", 100.0)
    mort = Mortgage(entity_id="mort_test", unit_id="unit_test",
                    town=TOWN_IRON, borrower_family_id="fam_test",
                    bank_id="bank_test", principal=480.0, balance=480.0,
                    rate=0.12, daily_payment=mortgage_daily_payment(480.0, 0.12))
    world.mortgages[mort.entity_id] = mort
    bank_cash_before, bank_equity_before = bank.cash, bank.equity
    world._step_family_mortgages(fam)
    assert mort.balance < 480.0
    assert fam.cash == 100.0 - mort.daily_payment
    assert bank.cash == bank_cash_before + mort.daily_payment
    assert bank.equity > bank_equity_before
    assert bank.balance_reconciles()


def test_foreclosure_after_grace():
    world = HousingWorld(seed=20261024)
    bank = _bank()
    world.inst.institutions.append(bank)
    fam = _StubFamily("fam_test", TOWN_IRON, "Test family", 0.0)
    stock = world.stocks[TOWN_IRON]
    stock.owner_family += 1.0
    stock.vacant -= 1.0
    from world_sim.housing import HousingUnit
    unit = HousingUnit(entity_id="unit_test", town=TOWN_IRON,
                       spec="standard", status="owned",
                       owner_family_id="fam_test")
    world.units[unit.entity_id] = unit
    mort = Mortgage(entity_id="mort_test", unit_id="unit_test",
                    town=TOWN_IRON, borrower_family_id="fam_test",
                    bank_id="bank_test", principal=480.0, balance=400.0,
                    rate=0.12, daily_payment=8.96, arrears_days=6)
    unit.mortgage_id = mort.entity_id
    world.mortgages[mort.entity_id] = mort
    bank.loans_outstanding = 400.0
    world._step_family_mortgages(fam)
    assert mort.status == "foreclosed"
    assert unit.owner_family_id == ""
    assert any("FORECLOSURE" in e for e in world.events)


def test_inheritance_keeps_family_ownership():
    world = HousingWorld(seed=20261024)
    for _ in range(3):
        world.step()
    assert world.families, "no family formed in 3 days"
    fam = next(iter(world.families.values()))
    from world_sim.housing import HousingUnit
    unit = HousingUnit(entity_id="unit_test", town=fam.town,
                       spec="standard", status="owned",
                       owner_family_id=fam.entity_id)
    world.units[unit.entity_id] = unit
    fam.succession_count = 1
    world.day = 10
    world._record_inheritance(fam)
    assert unit.owner_family_id == fam.entity_id
    assert any("HOUSING INHERITED" in e for e in world.events)


def test_distress_sale_reconciles():
    world = HousingWorld(seed=20261024)
    bank = _bank()
    world.inst.institutions.append(bank)
    fam = _StubFamily("fam_test", TOWN_IRON, "Test family", 10.0)
    stock = world.stocks[TOWN_IRON]
    stock.owner_family += 1.0
    stock.vacant -= 1.0
    from world_sim.housing import HousingUnit
    unit = HousingUnit(entity_id="unit_test", town=TOWN_IRON,
                       spec="standard", status="owned",
                       owner_family_id="fam_test")
    world.units[unit.entity_id] = unit
    mort = Mortgage(entity_id="mort_test", unit_id="unit_test",
                    town=TOWN_IRON, borrower_family_id="fam_test",
                    bank_id="bank_test", principal=240.0, balance=200.0,
                    rate=0.12, daily_payment=4.48)
    unit.mortgage_id = mort.entity_id
    world.mortgages[mort.entity_id] = mort
    bank.loans_outstanding = 200.0
    bank.cash = 5800.0  # 5,800 cash + 200 loans = 5,000 deposits + 1,000 equity
    landlord = world.landlords[TOWN_IRON]
    landlord.cash = 10000.0
    world.day = 10
    for _ in range(5):
        world._maybe_sell(fam)
    assert mort.status == "sold"
    assert unit.owner_family_id == ""
    assert fam.cash > 10.0  # market price minus mortgage balance
    assert bank.balance_reconciles()


def test_landlord_rent_is_taxed():
    world = HousingWorld(seed=20261024)
    landlord = world.landlords[TOWN_IRON]
    landlord.cash = 1000.0
    world._landlord_tax(landlord, 100.0)
    # 21% of $100 profit, capped at cash, paid to governments.
    assert landlord.taxes_total == 21.0
    assert landlord.tax_paid_total == 21.0
    assert landlord.cash == 979.0
