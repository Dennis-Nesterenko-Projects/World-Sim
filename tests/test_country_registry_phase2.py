"""Country-registry phase-2 tests (D8 step 10).

Aldenmark entry, two-country construction, cross-country refusal,
per-country central-bank/exchange/policy-rate shape, staff
partition, and the buyer-attribution fallbacks that the
Valdris-only gate depends on. The 75-day smoke run itself is
evidence in Registry_Vault_Smoke/, not a unit test.
"""
from types import SimpleNamespace

import pytest

from vespera.aldenmark_gen import generate_aldenmark_entry
from vespera.country_registry import (
    VALDRIS_ENTRY,
    default_registry,
    get_registry,
)


def test_generator_deterministic_and_shaped():
    a = generate_aldenmark_entry(20261024)
    b = generate_aldenmark_entry(20261024)
    assert a == b
    assert a.country_id == "aldenmark"
    assert list(a.towns) == ["Aldenmark City", "Eastmarch"]
    total = sum(a.town_population.values())
    assert 18000.0 <= total <= 20000.0
    assert list(a.county_towns) == ["county_aldenmark"]
    assert a.state_id == "state_aldenmark_province"
    assert a.route_km[("Aldenmark City", "Eastmarch")] == 87.0
    assert a.abstract_distances[("Aldenmark City", "Eastmarch")] == 2.0
    # Generator-drawn resources: neither town equals any Valdris vector.
    valdris_vectors = [set(v.items())
                       for v in VALDRIS_ENTRY.town_resources.values()]
    for town in a.towns:
        assert set(a.town_resources[town].items()) not in valdris_vectors
    # Holders present for every government (a non-Valdris entry
    # missing any holder must refuse loudly at build time).
    assert a.country_holder[0] and a.state_holder[0]
    assert set(a.county_holders) == {"county_aldenmark"}
    assert set(a.town_holders) == set(a.towns)
    assert set(a.town_weights) == set(a.towns)


def test_two_country_construction():
    from vespera.governments import GovernmentsWorld
    govw = GovernmentsWorld(seed=20261024,
                            countries=[generate_aldenmark_entry(20261024)])
    reg = govw.unified.cw.country_registry
    assert list(reg.entries) == ["valdris", "aldenmark"]
    assert len(govw.governments) == 12
    assert govw.governments["country_aldenmark"].treasury == 120000.0
    # Town government ids are town_<lowercase name>, spaces kept
    # (the same rule as Valdris town_ironbridge etc.).
    assert "town_aldenmark city" in govw.governments
    assert govw.governments["town_aldenmark city"].treasury == 5000.0
    assert list(govw.unified.cw.towns) == [
        "Ironbridge", "Lakeside", "Harrowfield",
        "Aldenmark City", "Eastmarch"]
    # Per-country tax rates and the 0% tariff slot (a policy, not
    # an attribute).
    assert govw.governments["country_aldenmark"].policies[
        "tariff_schedule"] == 0.0
    rates = govw._effective_tax_rates("aldenmark")
    assert rates == {"country": 0.05, "state": 0.03, "county": 0.02,
                     "town_Aldenmark City": 0.01, "town_Eastmarch": 0.01}


def test_route_permit_refuses_cross_country():
    from vespera.governments import GovernmentsWorld
    govw = GovernmentsWorld(seed=20261024,
                            countries=[generate_aldenmark_entry(20261024)])
    with pytest.raises(ValueError, match="spanning countries"):
        govw.route_permit(("Ironbridge", "Eastmarch"))
    # Same-country pairs still route.
    assert govw.route_permit(("Aldenmark City", "Eastmarch")) == (
        "county", "county_aldenmark")
    assert govw.route_permit(("Aldenmark City",), national=True) == (
        "country", "country_aldenmark")
    # Unattributed national applications keep the legacy default.
    assert govw.route_permit((), national=True) == (
        "country", "country_valdris")


def test_entries_in_order_and_government_country():
    reg = default_registry()
    reg.add_country(generate_aldenmark_entry(20261024))
    assert [e.country_id for e in reg.entries_in_order()] == [
        "valdris", "aldenmark"]
    assert reg.government_country("country_aldenmark") == "aldenmark"
    assert reg.government_country("town_eastmarch") == "aldenmark"
    assert reg.government_country("nope") is None


def test_staff_partition_with_settlement_towns():
    from vespera.transport_leg import StaffRegister
    reg = default_registry()
    reg.add_country(generate_aldenmark_entry(20261024))
    cw = SimpleNamespace(country_registry=reg,
                         settlement_country={
                             "Northfield County New Town 1": "valdris"})
    sr = StaffRegister()
    sr.ledger_moves = {"Ironbridge": {"lab": 0.0, "skilled": 5.0},
                       "Northfield County New Town 1": {"lab": 0.0,
                                                         "skilled": 2.0}}
    sr.entries = {
        ("h1", "Ironbridge"): {"lab": 0.0, "skilled": 5.0,
                               "ledger_move": True},
        ("h2", "Northfield County New Town 1"): {"lab": 0.0,
                                                  "skilled": 2.0,
                                                  "ledger_move": True},
        ("h3", "Eastmarch"): {"lab": 1.0, "skilled": 0.0,
                              "ledger_move": False},
    }
    checks, gaps = sr.validate(cw=cw, country_of=lambda t: (
        cw.settlement_country.get(t)))
    assert gaps == []
    assert any("staff register country valdris: moves == entries" in c
               for c in checks)
    assert any("staff register country aldenmark: 1 entries total" in c
               for c in checks)


def test_buyer_attribution_fallbacks():
    from vespera.exchange import ExchangeWorld
    # _town_country without a full world: bind the registry +
    # settlement map lookups the method uses.
    reg = default_registry()
    reg.add_country(generate_aldenmark_entry(20261024))
    ex = ExchangeWorld.__new__(ExchangeWorld)
    ex.cw = SimpleNamespace(
        country_registry=reg,
        settlement_country={"Northfield County New Town 1": "valdris"})
    ex._country_registry = lambda: get_registry(ex.cw)
    assert ex._town_country("Eastmarch") == "aldenmark"
    assert ex._town_country("Northfield County New Town 1") == "valdris"
    assert ex._town_country("") == "valdris"  # legacy region companies
    assert ex._town_country("Nowhere") is None
    assert ex._listing_country(SimpleNamespace(town="Eastmarch")) \
        == "aldenmark"
