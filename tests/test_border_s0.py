"""Border-core S0 tests (D8 step 11): per-country construction pools
and the latent red-team fixes R2/R3/R7.

Nothing here touches production runs: these are unit-level gates
for the S0 code paths. The 75-day Valdris-only zero-diff gate and
the two-country smoke figures live in BorderCore_Vault/.
"""

from types import SimpleNamespace

from vespera.aldenmark_gen import generate_aldenmark_entry
from vespera.construction import CAPITAL_SEED, SEED_STOCK, ConstructionWorld
from vespera.country_registry import CountryRegistry, VALDRIS_ENTRY
from vespera.emergent_generation import Town


def _two_country_cw():
    """A ConstructionWorld with all five towns and a two-country
    registry published on it (the shape UnifiedWorld publishes)."""
    towns = [Town(t, VALDRIS_ENTRY.town_population[t],
                  dict(VALDRIS_ENTRY.town_resources[t]))
             for t in VALDRIS_ENTRY.towns]
    ald = generate_aldenmark_entry(20261024)
    towns += [Town(t, ald.town_population[t], dict(ald.town_resources[t]))
              for t in ald.towns]
    cw = ConstructionWorld(towns, seed=20261024)
    reg = CountryRegistry()
    reg.add_country(VALDRIS_ENTRY)
    reg.add_country(ald)
    cw.country_registry = reg
    return cw


def test_pools_seeded_per_country_full_seed():
    cw = _two_country_cw()
    assert cw.pool_capital("valdris") == CAPITAL_SEED
    assert cw.pool_capital("aldenmark") == CAPITAL_SEED
    assert cw.pool_stock("valdris") == dict(SEED_STOCK)
    assert cw.pool_stock("aldenmark") == dict(SEED_STOCK)
    # Legacy properties alias the Valdris pool, not a third pool.
    assert cw.capital == CAPITAL_SEED
    assert cw.materials_stock == dict(SEED_STOCK)


def test_charge_credit_routed_per_country():
    cw = _two_country_cw()
    cw.charge_capital("aldenmark", 500.0)
    assert cw.pool_capital("aldenmark") == CAPITAL_SEED - 500.0
    assert cw.pool_capital("valdris") == CAPITAL_SEED
    assert cw.capital_spent_by_country["aldenmark"] == 500.0
    assert cw.capital_spent_by_country["valdris"] == 0.0
    cw.credit_capital("aldenmark", 125.0)
    assert cw.pool_capital("aldenmark") == CAPITAL_SEED - 375.0
    assert cw.capital_earned_by_country["aldenmark"] == 125.0
    # Legacy alias writes land in Valdris only.
    cw.capital -= 10.0
    assert cw.pool_capital("valdris") == CAPITAL_SEED - 10.0
    assert cw.pool_capital("aldenmark") == CAPITAL_SEED - 375.0


def test_country_of_town_registry_and_settlement_fallback():
    cw = _two_country_cw()
    assert cw._country_of_town("Ironbridge") == "valdris"
    assert cw._country_of_town("Eastmarch") == "aldenmark"
    assert cw._country_of_town("Aldenmark City") == "aldenmark"
    # Settlement towns resolve through the settlement map.
    cw.settlement_country = {"Northfield County New Town 1": "valdris"}
    assert cw._country_of_town("Northfield County New Town 1") == "valdris"
    # Genuinely unattributed towns keep the legacy answer.
    assert cw._country_of_town("Nowhere") == "valdris"


def test_r2_borrow_rate_per_country():
    """R2 settling check at unit level: the rate function reads
    the government's own country's rate, with the legacy scalar
    as the fallback. A stub CB stands in for CentralBankWorld
    (the live chain check is the two-country run's interest
    series, where Valdris policy 0.12 vs Aldenmark 0.0335 makes
    a wrong rate visible)."""
    from vespera.economy import EconomyWorld
    econ = EconomyWorld.__new__(EconomyWorld)
    cb = SimpleNamespace(
        gov_borrowing_rate=0.14,
        gov_borrowing_by_country={"valdris": 0.14, "aldenmark": 0.0535})
    econ._cache = {}
    econ._find_obj = lambda name: cb if name == "CentralBankWorld" else None
    cw = _two_country_cw()
    econ.cw = cw
    assert econ._gov_borrow_rate("country_valdris") == 0.14
    assert econ._gov_borrow_rate("country_aldenmark") == 0.0535
    assert econ._gov_borrow_rate() == 0.14
    assert econ._gov_borrow_rate("country_unknown") == 0.14


def test_r3_bank_country_settlement_map_first():
    """R3 settling check: a settlement-town bank lands in its
    settlement's country, not the Valdris default."""
    from vespera.central_bank import CentralBankWorld
    cbw = CentralBankWorld.__new__(CentralBankWorld)
    cbw.day = 10
    cbw.unattributed_bank_fallbacks = {}
    cw = _two_country_cw()
    cw.settlement_country = {"Aldenmark New Town 1": "aldenmark"}
    cbw.cw = cw
    assert cbw._bank_country(SimpleNamespace(
        town="Aldenmark New Town 1", entity_id="bank_settle")) == "aldenmark"
    assert cbw._bank_country(SimpleNamespace(
        town="Eastmarch", entity_id="bank_east")) == "aldenmark"
    assert cbw._bank_country(SimpleNamespace(
        town="Ironbridge", entity_id="bank_iron")) == "valdris"
    # Genuinely unattributed: flagged fallback, not silent.
    assert cbw._bank_country(SimpleNamespace(
        town="Nowhere", entity_id="bank_none")) == "valdris"
    assert "bank_none" in cbw.unattributed_bank_fallbacks
    assert "bank_settle" not in cbw.unattributed_bank_fallbacks


def test_r7_settlement_transfer_no_crash_explicit_attribution():
    """R7 settling check: a settlement-town transfer does not
    crash on TOWN_COUNTY, attributes country/state shares to the
    settlement's country, and records the unresolvable shares
    (county without a settlement object, town government) as
    flagged skips instead of defaulting to Valdris."""
    from vespera.market import MarketWorld

    class Gov:
        def __init__(self, start):
            self.treasury = start
            self.start_treasury = start
            self.revenue_total = 0.0
            self.spending_total = 0.0

        def add_revenue(self, amount):
            self.treasury += amount
            self.revenue_total += amount

    mw = MarketWorld.__new__(MarketWorld)
    mw.day = 5
    mw.transfer_tax_skipped = []
    mw.transfer_log = []
    mw.mkt_paid_total = 0.0
    mw.mkt_received_net_total = 0.0
    mw.mkt_tax_total = 0.0
    mw._policy_snapshot = {"Valdris New Town 1": {
        "country": 0.05, "state": 0.03, "county": 0.02,
        "town_fee": 0.01, "road_factor": 1.0}}
    cw = _two_country_cw()
    cw.settlement_country = {"Valdris New Town 1": "valdris"}
    mw.cw = cw
    govs = {
        "country_valdris": Gov(1000.0),
        "state_central_province": Gov(1000.0),
        "county_northfield": Gov(1000.0),
        "town_valdris new town 1": Gov(1000.0),
    }
    mw._governments = lambda: SimpleNamespace(governments=govs)
    mw._find_obj = lambda name: None
    buyer = SimpleNamespace(cash=10000.0, name="buyer")
    seller = SimpleNamespace(cash=100.0, name="seller")
    tax = mw._transfer(buyer, seller, 1000.0, "Valdris New Town 1", "spot")
    assert tax == 1000.0 * 0.11
    assert buyer.cash == 9000.0
    assert seller.cash == 100.0 + 1000.0 - tax
    # Country + state shares landed in Valdris (the settlement's
    # country); no share landed anywhere else by default.
    assert govs["country_valdris"].revenue_total == 1000.0 * 0.05
    assert govs["state_central_province"].revenue_total == 1000.0 * 0.03
    # County share skipped (no settlement object to name the
    # county) and recorded, not paid to Valdris's county.
    assert govs["county_northfield"].revenue_total == 0.0
    assert any(s["level"] == "county"
               for s in mw.transfer_tax_skipped)
    # Town share paid (the settlement town government exists in
    # this fixture's govs).
    assert govs["town_valdris new town 1"].revenue_total == 1000.0 * 0.01
