"""Border-core S0 tests (D8 step 11): per-country construction pools
and the latent red-team fixes R2/R3/R7.

Nothing here touches production runs: these are unit-level gates
for the S0 code paths. The 75-day first-entry-only zero-diff gate and
the two-country smoke figures live in BorderCore_Vault/.
"""
from world_sim.neutral_gen import (
    COUNTY_IRON_ID,
    PRIMARY_COUNTRY_ID,
    SECOND_BORDER_TOWN,
    SECOND_COUNTRY_ID,
    STATE_ID,
    TOWN_IRON,
    COUNTRY_NAME,
    COUNTY_IRON_NAME,
    SECOND_CAPITAL_TOWN,
    SECOND_COUNTRY_NAME,
    SECOND_GOVERNMENT_ID,
)

from types import SimpleNamespace

from world_sim.country_registry import generate_second_entry
from world_sim.construction import ConstructionWorld
from world_sim.country_registry import CountryRegistry, FIRST_ENTRY
from world_sim.emergent_generation import Town


def _two_country_cw():
    """A ConstructionWorld with all five towns and a two-country
    registry published on it (the shape UnifiedWorld publishes)."""
    towns = [Town(t, FIRST_ENTRY.town_population[t],
                  dict(FIRST_ENTRY.town_resources[t]))
             for t in FIRST_ENTRY.towns]
    ald = generate_second_entry(20261024)
    towns += [Town(t, ald.town_population[t], dict(ald.town_resources[t]))
              for t in ald.towns]
    cw = ConstructionWorld(towns, seed=20261024)
    reg = CountryRegistry()
    reg.add_country(FIRST_ENTRY)
    reg.add_country(ald)
    cw.country_registry = reg
    return cw


def test_pools_seeded_per_country_full_seed():
    # Capital-pool replacement: no pool exists. The per-country
    # isolation the pool provided is now carried by the
    # SponsorDecision record (one row per payment, country_id on
    # every row) and by the migration "residual" rows (one per
    # country). Materials-pool replacement: the materials pool
    # is likewise DELETED -- absence asserts, no successor
    # aggregate; consumed accounting survives.
    cw = _two_country_cw()
    assert not hasattr(cw, "capital_by_country")
    assert not hasattr(cw, "materials_stock_by_country")
    assert not hasattr(cw, "materials_stock")
    assert not hasattr(cw, "pool_stock")
    assert not hasattr(cw, "materials_of")
    assert cw.materials_consumed_by_country == {}


def test_charge_credit_routed_per_country():
    # Capital-pool replacement: sponsor debits/credits route per
    # country through the SponsorDecision record. A legacy pool
    # injected into __dict__ (a pre-deletion checkpoint shape)
    # migrates once to the country treasuries ("residual" rows)
    # and the dict is deleted; the spent/earned history is
    # preserved in capital_migration_history, not spendable.
    cw = _two_country_cw()
    cw.__dict__["capital_by_country"] = {
        PRIMARY_COUNTRY_ID: 1000.0, SECOND_COUNTRY_ID: 500.0}
    cw.__dict__["capital_spent_by_country"] = {
        PRIMARY_COUNTRY_ID: 0.0, SECOND_COUNTRY_ID: 500.0}
    cw.__dict__["capital_earned_by_country"] = {
        PRIMARY_COUNTRY_ID: 0.0, SECOND_COUNTRY_ID: 125.0}
    cw._migrate_legacy_state()
    assert not hasattr(cw, "capital_by_country")
    residuals = [r for r in cw.sponsor_decisions
                 if r.decision_kind == "residual"]
    assert len(residuals) == 2
    by_country = {r.country_id: r.amount for r in residuals}
    assert by_country[PRIMARY_COUNTRY_ID] == 1000.0
    assert by_country[SECOND_COUNTRY_ID] == 500.0
    # Per-country isolation: each residual credits only its own
    # country's government treasury (fallback ledger, bare cw).
    from world_sim.country_registry import get_registry
    reg = get_registry(cw)
    assert cw._government_treasury(
        reg.entries[PRIMARY_COUNTRY_ID].government_id) == 1000.0
    assert cw._government_treasury(
        reg.entries[SECOND_COUNTRY_ID].government_id) == 500.0
    # Spent/earned history preserved, not spendable.
    assert cw.capital_migration_history[SECOND_COUNTRY_ID]["spent"] == 500.0
    assert cw.capital_migration_history[SECOND_COUNTRY_ID]["earned"] == 125.0


def test_country_of_town_registry_and_settlement_fallback():
    cw = _two_country_cw()
    assert cw._country_of_town(TOWN_IRON) == PRIMARY_COUNTRY_ID
    assert cw._country_of_town(SECOND_BORDER_TOWN) == SECOND_COUNTRY_ID
    assert cw._country_of_town(SECOND_CAPITAL_TOWN) == SECOND_COUNTRY_ID
    # Settlement towns resolve through the settlement map.
    cw.settlement_country = {f"{COUNTY_IRON_NAME} New Town 1": PRIMARY_COUNTRY_ID}
    assert cw._country_of_town(f"{COUNTY_IRON_NAME} New Town 1") == PRIMARY_COUNTRY_ID
    # Genuinely unattributed towns keep the legacy answer.
    assert cw._country_of_town("Nowhere") == PRIMARY_COUNTRY_ID


def test_r2_borrow_rate_per_country():
    """R2 settling check at unit level: the rate function reads
    the government's own country's rate, with the legacy scalar
    as the fallback. A stub CB stands in for CentralBankWorld
    (the live chain check is the two-country run's interest
    series, where the first entry policy 0.12 vs the second entry 0.0335 makes
    a wrong rate visible)."""
    from world_sim.economy import EconomyWorld
    econ = EconomyWorld.__new__(EconomyWorld)
    cb = SimpleNamespace(
        gov_borrowing_rate=0.14,
        gov_borrowing_by_country={PRIMARY_COUNTRY_ID: 0.14, SECOND_COUNTRY_ID: 0.0535})
    econ._cache = {}
    econ._find_obj = lambda name: cb if name == "CentralBankWorld" else None
    cw = _two_country_cw()
    econ.cw = cw
    assert econ._gov_borrow_rate(FIRST_ENTRY.government_id) == 0.14
    assert econ._gov_borrow_rate(SECOND_GOVERNMENT_ID) == 0.0535
    assert econ._gov_borrow_rate() == 0.14
    assert econ._gov_borrow_rate("country_unknown") == 0.14


def test_r3_bank_country_settlement_map_first():
    """R3 settling check: a settlement-town bank lands in its
    settlement's country, not the the first entry default."""
    from world_sim.central_bank import CentralBankWorld
    cbw = CentralBankWorld.__new__(CentralBankWorld)
    cbw.day = 10
    cbw.unattributed_bank_fallbacks = {}
    cw = _two_country_cw()
    cw.settlement_country = {f"{SECOND_COUNTRY_NAME} New Town 1": SECOND_COUNTRY_ID}
    cbw.cw = cw
    assert cbw._bank_country(SimpleNamespace(
        town=f"{SECOND_COUNTRY_NAME} New Town 1", entity_id="bank_settle")) == SECOND_COUNTRY_ID
    assert cbw._bank_country(SimpleNamespace(
        town=SECOND_BORDER_TOWN, entity_id="bank_east")) == SECOND_COUNTRY_ID
    assert cbw._bank_country(SimpleNamespace(
        town=TOWN_IRON, entity_id="bank_iron")) == PRIMARY_COUNTRY_ID
    # Genuinely unattributed: flagged fallback, not silent.
    assert cbw._bank_country(SimpleNamespace(
        town="Nowhere", entity_id="bank_none")) == PRIMARY_COUNTRY_ID
    assert "bank_none" in cbw.unattributed_bank_fallbacks
    assert "bank_settle" not in cbw.unattributed_bank_fallbacks


def test_r7_settlement_transfer_no_crash_explicit_attribution():
    """R7 settling check: a settlement-town transfer does not
    crash on TOWN_COUNTY, attributes country/state shares to the
    settlement's country, and records the unresolvable shares
    (county without a settlement object, town government) as
    flagged skips instead of defaulting to the first entry."""
    from world_sim.market import MarketWorld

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
    mw._policy_snapshot = {f"{COUNTRY_NAME} New Town 1": {
        "country": 0.05, "state": 0.03, "county": 0.02,
        "town_fee": 0.01, "road_factor": 1.0}}
    cw = _two_country_cw()
    cw.settlement_country = {f"{COUNTRY_NAME} New Town 1": PRIMARY_COUNTRY_ID}
    mw.cw = cw
    govs = {
        FIRST_ENTRY.government_id: Gov(1000.0),
        STATE_ID: Gov(1000.0),
        COUNTY_IRON_ID: Gov(1000.0),
        f"town_{PRIMARY_COUNTRY_ID} new town 1": Gov(1000.0),
    }
    mw._governments = lambda: SimpleNamespace(governments=govs)
    mw._find_obj = lambda name: None
    buyer = SimpleNamespace(cash=10000.0, name="buyer")
    seller = SimpleNamespace(cash=100.0, name="seller")
    paid, tax = mw._transfer(buyer, seller, 1000.0, f"{COUNTRY_NAME} New Town 1", "spot")
    assert paid == 1000.0
    assert tax == 1000.0 * 0.11
    assert buyer.cash == 9000.0
    assert seller.cash == 100.0 + 1000.0 - tax
    # Country + state shares landed in the first entry (the settlement's
    # country); no share landed anywhere else by default.
    assert govs[FIRST_ENTRY.government_id].revenue_total == 1000.0 * 0.05
    assert govs[STATE_ID].revenue_total == 1000.0 * 0.03
    # County share skipped (no settlement object to name the
    # county) and recorded, not paid to the first entry's county.
    assert govs[COUNTY_IRON_ID].revenue_total == 0.0
    assert any(s["level"] == "county"
               for s in mw.transfer_tax_skipped)
    # Town share paid (the settlement town government exists in
    # this fixture's govs).
    assert govs[f"town_{PRIMARY_COUNTRY_ID} new town 1"].revenue_total == 1000.0 * 0.01
