"""Country-registry phase-2 tests (D8 step 10).

the second entry entry, two-country construction, cross-country refusal,
per-country central-bank/exchange/policy-rate shape, staff
partition, and the buyer-attribution fallbacks that the
first-entry-only gate depends on. The 75-day smoke run itself is
evidence in evidence/vaults/Registry_Vault_Smoke/, not a unit test.
"""
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    SECOND_BORDER_TOWN,
    SECOND_COUNTRY_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
    COUNTY_IRON_NAME,
    SECOND_CAPITAL_TOWN,
    SECOND_COUNTY_ID,
    SECOND_GOVERNMENT_ID,
    SECOND_STATE_ID,
)
from types import SimpleNamespace

import pytest

from world_sim.country_registry import generate_second_entry, FIRST_ENTRY
from world_sim.country_registry import (
    FIRST_ENTRY,
    default_registry,
    get_registry,
)


def test_generator_deterministic_and_shaped():
    a = generate_second_entry(20261024)
    b = generate_second_entry(20261024)
    assert a == b
    assert a.country_id == SECOND_COUNTRY_ID
    assert list(a.towns) == [SECOND_CAPITAL_TOWN, SECOND_BORDER_TOWN]
    total = sum(a.town_population.values())
    assert 18000.0 <= total <= 20000.0
    assert list(a.county_towns) == [SECOND_COUNTY_ID]
    assert a.state_id == SECOND_STATE_ID
    assert a.route_km[(SECOND_CAPITAL_TOWN, SECOND_BORDER_TOWN)] == 185.0
    assert a.abstract_distances[(SECOND_CAPITAL_TOWN, SECOND_BORDER_TOWN)] == 4.0
    # Generator-drawn resources: neither town equals any the first entry vector.
    first_entry_vectors = [set(v.items())
                       for v in FIRST_ENTRY.town_resources.values()]
    for town in a.towns:
        assert set(a.town_resources[town].items()) not in first_entry_vectors
    # Holders present for every government (a non-the first entry entry
    # missing any holder must refuse loudly at build time).
    assert a.country_holder[0] and a.state_holder[0]
    assert set(a.county_holders) == {SECOND_COUNTY_ID}
    assert set(a.town_holders) == set(a.towns)
    assert set(a.town_weights) == set(a.towns)


def test_two_country_construction():
    from world_sim.governments import GovernmentsWorld
    govw = GovernmentsWorld(seed=20261024,
                            countries=[generate_second_entry(20261024)])
    reg = govw.unified.cw.country_registry
    assert list(reg.entries) == [PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID]
    assert len(govw.governments) == 12
    assert govw.governments[SECOND_GOVERNMENT_ID].treasury == 120000.0
    # Town government ids are town_<lowercase name>, spaces kept
    # (the same rule as the first entry the iron town etc.).
    assert f"town_{SECOND_CAPITAL_TOWN.lower()}" in govw.governments
    assert govw.governments[f"town_{SECOND_CAPITAL_TOWN.lower()}"].treasury == 5000.0
    assert list(govw.unified.cw.towns) == [
        TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER,
        SECOND_CAPITAL_TOWN, SECOND_BORDER_TOWN]
    # Per-country tax rates and the 0% tariff slot (a policy, not
    # an attribute).
    assert govw.governments[SECOND_GOVERNMENT_ID].policies[
        "tariff_schedule"] == 0.0
    rates = govw._effective_tax_rates(SECOND_COUNTRY_ID)
    assert rates == {"country": 0.05, "state": 0.03, "county": 0.02,
                     f"town_{SECOND_CAPITAL_TOWN}": 0.01, f"town_{SECOND_BORDER_TOWN}": 0.01}


def test_route_permit_refuses_cross_country():
    from world_sim.governments import GovernmentsWorld
    govw = GovernmentsWorld(seed=20261024,
                            countries=[generate_second_entry(20261024)])
    with pytest.raises(ValueError, match="spanning countries"):
        govw.route_permit((TOWN_IRON, SECOND_BORDER_TOWN))
    # Same-country pairs still route.
    assert govw.route_permit((SECOND_CAPITAL_TOWN, SECOND_BORDER_TOWN)) == (
        "county", SECOND_COUNTY_ID)
    assert govw.route_permit((SECOND_CAPITAL_TOWN,), national=True) == (
        "country", SECOND_GOVERNMENT_ID)
    # Unattributed national applications keep the legacy default.
    assert govw.route_permit((), national=True) == (
        "country", FIRST_ENTRY.government_id)


def test_entries_in_order_and_government_country():
    reg = default_registry()
    reg.add_country(generate_second_entry(20261024))
    assert [e.country_id for e in reg.entries_in_order()] == [
        PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID]
    assert reg.government_country(SECOND_GOVERNMENT_ID) == SECOND_COUNTRY_ID
    assert reg.government_country(f"town_{SECOND_BORDER_TOWN.lower()}") == SECOND_COUNTRY_ID
    assert reg.government_country("nope") is None


def test_staff_partition_with_settlement_towns():
    from world_sim.transport_leg import StaffRegister
    reg = default_registry()
    reg.add_country(generate_second_entry(20261024))
    cw = SimpleNamespace(country_registry=reg,
                         settlement_country={
                             f"{COUNTY_IRON_NAME} New Town 1": PRIMARY_COUNTRY_ID})
    sr = StaffRegister()
    sr.ledger_moves = {TOWN_IRON: {"lab": 0.0, "skilled": 5.0},
                       f"{COUNTY_IRON_NAME} New Town 1": {"lab": 0.0,
                                                         "skilled": 2.0}}
    sr.entries = {
        ("h1", TOWN_IRON): {"lab": 0.0, "skilled": 5.0,
                               "ledger_move": True},
        ("h2", f"{COUNTY_IRON_NAME} New Town 1"): {"lab": 0.0,
                                                  "skilled": 2.0,
                                                  "ledger_move": True},
        ("h3", SECOND_BORDER_TOWN): {"lab": 1.0, "skilled": 0.0,
                              "ledger_move": False},
    }
    checks, gaps = sr.validate(cw=cw, country_of=lambda t: (
        cw.settlement_country.get(t)))
    assert gaps == []
    assert any(f"staff register country {PRIMARY_COUNTRY_ID}: moves == entries" in c
               for c in checks)
    assert any(f"staff register country {SECOND_COUNTRY_ID}: 1 entries total" in c
               for c in checks)


def test_buyer_attribution_fallbacks():
    from world_sim.exchange import ExchangeWorld
    # _town_country without a full world: bind the registry +
    # settlement map lookups the method uses.
    reg = default_registry()
    reg.add_country(generate_second_entry(20261024))
    ex = ExchangeWorld.__new__(ExchangeWorld)
    ex.cw = SimpleNamespace(
        country_registry=reg,
        settlement_country={f"{COUNTY_IRON_NAME} New Town 1": PRIMARY_COUNTRY_ID})
    ex._country_registry = lambda: get_registry(ex.cw)
    assert ex._town_country(SECOND_BORDER_TOWN) == SECOND_COUNTRY_ID
    assert ex._town_country(f"{COUNTY_IRON_NAME} New Town 1") == PRIMARY_COUNTRY_ID
    assert ex._town_country("") == PRIMARY_COUNTRY_ID  # legacy region companies
    assert ex._town_country("Nowhere") is None
    assert ex._listing_country(SimpleNamespace(town=SECOND_BORDER_TOWN)) \
        == SECOND_COUNTRY_ID
