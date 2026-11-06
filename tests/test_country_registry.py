"""Country-registry tests (D8 step 10).

Pins the first entry to the generated structure (towns, populations,
routes, treasuries, tax rates), the uniqueness invariants, the cw
publication, and the first-entry-only behaviour that the bit-identical
gate depends on.
"""
from world_sim.neutral_gen import (
    COUNTY_GRAIN_ID,
    COUNTY_IRON_ID,
    COUNTY_IRON_NAME,
    PRIMARY_COUNTRY_ID,
    SECOND_BORDER_TOWN,
    SECOND_CAPITAL_TOWN,
    SECOND_COUNTRY_ID,
    STATE_ID,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
import copy

import pytest

from world_sim.country_registry import (
    CountryEntry,
    CountryRegistry,
    FIRST_ENTRY,
    default_registry,
    generate_second_entry,
    get_registry,
)


def _second_entry_like():
    """The real second entry from the neutral generator (seed 20261024)."""
    return generate_second_entry()


def test_first_entry_matches_generated_structure():
    e = FIRST_ENTRY
    assert e.towns == (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)
    assert list(e.town_population) == [TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER]
    assert e.town_population == {TOWN_IRON: 12000.0, TOWN_GRAIN: 9000.0,
                                 TOWN_TIMBER: 6000.0}
    assert list(e.town_county) == [TOWN_IRON, TOWN_TIMBER, TOWN_GRAIN]
    assert e.town_county == {TOWN_IRON: COUNTY_IRON_ID,
                            TOWN_TIMBER: COUNTY_IRON_ID,
                            TOWN_GRAIN: COUNTY_GRAIN_ID}
    assert e.county_towns == {COUNTY_IRON_ID: [TOWN_IRON, TOWN_TIMBER],
                             COUNTY_GRAIN_ID: [TOWN_GRAIN]}
    assert e.route_km == {(TOWN_IRON, TOWN_GRAIN): 120.0,
                          (TOWN_IRON, TOWN_TIMBER): 180.0,
                          (TOWN_GRAIN, TOWN_TIMBER): 90.0}
    assert e.treasury_starts == {"country": 120000.0, "state": 30000.0,
                                "county": 15000.0, "town": 5000.0}
    assert e.tax_rates == {"country": 0.05, "state": 0.03, "county": 0.02,
                          "town": 0.01}
    assert e.government_ids() == [FIRST_ENTRY.government_id,
                                  STATE_ID,
                                  COUNTY_IRON_ID, COUNTY_GRAIN_ID,
                                  f"town_{TOWN_IRON.lower()}",
                                  f"town_{TOWN_GRAIN.lower()}",
                                  f"town_{TOWN_TIMBER.lower()}"]


def test_module_constants_are_entry_views():
    from world_sim.companies import GOV_SPLIT, TOWN_COUNTY as cc
    from world_sim.governments import (
        COUNTY_TOWNS, TAX_RATES, TOWN_COUNTY as gc, TOWN_POPULATION as gp,
    )
    from world_sim.institutions import TOWN_POPULATION as ip
    from world_sim.market import TOWNS_BACKBONE
    from world_sim.services import TOWN_POPULATION as sp
    from world_sim.transport import ROUTE_DISTANCE
    from world_sim.unified_world import TOWN_OF_COUNTY
    assert gp is FIRST_ENTRY.town_population
    assert sp is FIRST_ENTRY.town_population
    assert ip is FIRST_ENTRY.town_population
    assert gc is FIRST_ENTRY.town_county
    assert cc is FIRST_ENTRY.town_county
    assert COUNTY_TOWNS is FIRST_ENTRY.county_towns
    assert TOWN_OF_COUNTY is FIRST_ENTRY.county_towns
    assert ROUTE_DISTANCE is FIRST_ENTRY.route_km
    assert GOV_SPLIT is FIRST_ENTRY.gov_split
    assert TAX_RATES is FIRST_ENTRY.tax_rates
    assert TOWNS_BACKBONE is FIRST_ENTRY.towns


def test_unified_towns_match_entry():
    from world_sim.unified_world import TOWNS
    assert [t.name for t in TOWNS] == list(FIRST_ENTRY.towns)
    for t in TOWNS:
        assert t.population == FIRST_ENTRY.town_population[t.name]
        assert t.resources == FIRST_ENTRY.town_resources[t.name]
        assert t.energy_supply == FIRST_ENTRY.energy_supply[t.name]
        assert t.water_supply == FIRST_ENTRY.water_supply[t.name]


def test_registry_lookups_and_routes():
    reg = default_registry()
    assert reg.country_of_town(TOWN_IRON) == PRIMARY_COUNTRY_ID
    assert reg.country_of_town("Nowhere") is None
    assert reg.country_of_county(COUNTY_GRAIN_ID) == PRIMARY_COUNTRY_ID
    assert reg.population(PRIMARY_COUNTRY_ID, TOWN_GRAIN) == 9000.0
    assert reg.county_of(PRIMARY_COUNTRY_ID, TOWN_TIMBER) == COUNTY_IRON_ID
    assert reg.towns_of_county(PRIMARY_COUNTRY_ID, COUNTY_IRON_ID) == [
        TOWN_IRON, TOWN_TIMBER]
    assert reg.towns_in_order() == [TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER]
    assert reg.route_km(TOWN_GRAIN, TOWN_IRON) == 120.0  # unordered
    assert reg.route_km(TOWN_IRON, "Nowhere") is None
    assert reg.route_countries(TOWN_IRON, TOWN_GRAIN) == (
        PRIMARY_COUNTRY_ID, PRIMARY_COUNTRY_ID)
    assert reg.same_country(TOWN_IRON, TOWN_TIMBER) is True
    assert reg.same_country(TOWN_IRON, "Nowhere") is False


def test_add_country_collisions_raise():
    reg = default_registry()
    with pytest.raises(ValueError, match="duplicate country_id"):
        reg.add_country(FIRST_ENTRY)
    clash_town = _second_entry_like()
    clash_town = CountryEntry(**{**clash_town.__dict__,
                                 "towns": (TOWN_IRON, SECOND_BORDER_TOWN)})
    with pytest.raises(ValueError, match="town-name collision"):
        reg.add_country(clash_town)
    clash_county = _second_entry_like()
    clash_county = CountryEntry(
        **{**clash_county.__dict__,
           "town_county": {SECOND_CAPITAL_TOWN: COUNTY_IRON_ID,
                           SECOND_BORDER_TOWN: COUNTY_IRON_ID},
           "county_towns": {COUNTY_IRON_ID: [SECOND_CAPITAL_TOWN,
                                                  SECOND_BORDER_TOWN]},
           "county_names": {COUNTY_IRON_ID: COUNTY_IRON_NAME}})
    with pytest.raises(ValueError, match="county-id collision"):
        reg.add_country(clash_county)


def test_add_country_owns_copies():
    reg = default_registry()
    reg.add_country(_second_entry_like())
    assert reg.towns_in_order() == [TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER,
                                    SECOND_CAPITAL_TOWN, SECOND_BORDER_TOWN]
    assert reg.route_km(SECOND_CAPITAL_TOWN, SECOND_BORDER_TOWN) == 185.0
    assert reg.same_country(TOWN_IRON, SECOND_CAPITAL_TOWN) is False
    # Mutating the registry copy must not corrupt the module entry.
    reg.entries[PRIMARY_COUNTRY_ID].town_population[TOWN_IRON] = 1.0
    assert FIRST_ENTRY.town_population[TOWN_IRON] == 12000.0


def test_get_registry_fallback():
    class OldWorld:
        pass
    reg = get_registry(OldWorld())
    assert list(reg.entries) == [PRIMARY_COUNTRY_ID]
    assert reg.country_of_town(TOWN_GRAIN) == PRIMARY_COUNTRY_ID


def test_governments_world_publishes_registry():
    from world_sim.governments import GovernmentsWorld
    govw = GovernmentsWorld(seed=20261024)
    reg = govw.unified.cw.country_registry
    assert list(reg.entries) == [PRIMARY_COUNTRY_ID]
    assert reg.country_of_town(TOWN_TIMBER) == PRIMARY_COUNTRY_ID
    assert list(govw.governments) == FIRST_ENTRY.government_ids()
    assert govw.governments[FIRST_ENTRY.government_id].treasury == 120000.0
    assert govw.governments[f"town_{TOWN_GRAIN.lower()}"].treasury == 5000.0


def test_route_permit_unchanged_for_first_entry():
    from world_sim.governments import GovernmentsWorld
    govw = GovernmentsWorld(seed=20261024)
    assert govw.route_permit((TOWN_IRON,)) == ("town", f"town_{TOWN_IRON.lower()}")
    assert govw.route_permit((TOWN_IRON, TOWN_TIMBER)) == (
        "county", COUNTY_IRON_ID)
    assert govw.route_permit((TOWN_IRON, TOWN_GRAIN)) == (
        "state", STATE_ID)
    assert govw.route_permit((), national=True) == (
        "country", FIRST_ENTRY.government_id)
