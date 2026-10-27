"""Country-registry tests (D8 step 10).

Pins the Valdris entry to the pre-registry literals (these expected
values ARE the old literals, kept here as regression pins, not as
live copies), the uniqueness invariants, the cw publication, and
the Valdris-only behaviour that the bit-identical gate depends on.
"""
import copy

import pytest

from vespera.country_registry import (
    CountryEntry,
    CountryRegistry,
    VALDRIS_ENTRY,
    default_registry,
    get_registry,
)


def _aldenmark_like():
    """A minimal second entry with distinct names/ids (shape only;
    the smoke run's generator produces the real one)."""
    return CountryEntry(
        country_id="aldenmark",
        name="Aldenmark",
        government_id="country_aldenmark",
        state_id="state_aldenmark_province",
        state_name="Aldenmark Province",
        towns=("Aldenmark City", "Borderton"),
        town_population={"Aldenmark City": 10000.0, "Borderton": 9000.0},
        town_county={"Aldenmark City": "county_aldenmark",
                     "Borderton": "county_aldenmark"},
        county_towns={"county_aldenmark": ["Aldenmark City", "Borderton"]},
        county_names={"county_aldenmark": "Aldenmark County"},
        town_resources={"Aldenmark City": {"iron_ore": 10, "coal": 10},
                        "Borderton": {"iron_ore": 10, "coal": 10}},
        energy_supply={"Aldenmark City": 500, "Borderton": 400},
        water_supply={"Aldenmark City": 500, "Borderton": 400},
        route_km={("Aldenmark City", "Borderton"): 70.0},
        treasury_starts={"country": 120000.0, "state": 30000.0,
                         "county": 15000.0, "town": 5000.0},
        tax_rates={"country": 0.05, "state": 0.03, "county": 0.02,
                   "town": 0.01},
        gov_split={"country": 5.0 / 11.0, "state": 3.0 / 11.0,
                   "county": 2.0 / 11.0, "town": 1.0 / 11.0},
    )


def test_valdris_entry_matches_old_literals():
    e = VALDRIS_ENTRY
    assert e.towns == ("Ironbridge", "Lakeside", "Harrowfield")
    assert list(e.town_population) == ["Ironbridge", "Lakeside", "Harrowfield"]
    assert e.town_population == {"Ironbridge": 12000.0, "Lakeside": 9000.0,
                                 "Harrowfield": 6000.0}
    assert list(e.town_county) == ["Ironbridge", "Harrowfield", "Lakeside"]
    assert e.town_county == {"Ironbridge": "county_northfield",
                            "Harrowfield": "county_northfield",
                            "Lakeside": "county_southport"}
    assert e.county_towns == {"county_northfield": ["Ironbridge", "Harrowfield"],
                             "county_southport": ["Lakeside"]}
    assert e.route_km == {("Ironbridge", "Lakeside"): 120.0,
                          ("Ironbridge", "Harrowfield"): 180.0,
                          ("Lakeside", "Harrowfield"): 90.0}
    assert e.treasury_starts == {"country": 120000.0, "state": 30000.0,
                                "county": 15000.0, "town": 5000.0}
    assert e.tax_rates == {"country": 0.05, "state": 0.03, "county": 0.02,
                          "town": 0.01}
    assert e.government_ids() == ["country_valdris",
                                  "state_central_province",
                                  "county_northfield", "county_southport",
                                  "town_ironbridge", "town_lakeside",
                                  "town_harrowfield"]


def test_module_constants_are_entry_views():
    from vespera.companies import GOV_SPLIT, TOWN_COUNTY as cc
    from vespera.governments import (
        COUNTY_TOWNS, TAX_RATES, TOWN_COUNTY as gc, TOWN_POPULATION as gp,
    )
    from vespera.institutions import TOWN_POPULATION as ip
    from vespera.market import TOWNS_BACKBONE
    from vespera.services import TOWN_POPULATION as sp
    from vespera.transport import ROUTE_DISTANCE
    from vespera.unified_world import TOWN_OF_COUNTY
    assert gp is VALDRIS_ENTRY.town_population
    assert sp is VALDRIS_ENTRY.town_population
    assert ip is VALDRIS_ENTRY.town_population
    assert gc is VALDRIS_ENTRY.town_county
    assert cc is VALDRIS_ENTRY.town_county
    assert COUNTY_TOWNS is VALDRIS_ENTRY.county_towns
    assert TOWN_OF_COUNTY is VALDRIS_ENTRY.county_towns
    assert ROUTE_DISTANCE is VALDRIS_ENTRY.route_km
    assert GOV_SPLIT is VALDRIS_ENTRY.gov_split
    assert TAX_RATES is VALDRIS_ENTRY.tax_rates
    assert TOWNS_BACKBONE is VALDRIS_ENTRY.towns


def test_unified_towns_match_entry():
    from vespera.unified_world import TOWNS
    assert [t.name for t in TOWNS] == list(VALDRIS_ENTRY.towns)
    for t in TOWNS:
        assert t.population == VALDRIS_ENTRY.town_population[t.name]
        assert t.resources == VALDRIS_ENTRY.town_resources[t.name]
        assert t.energy_supply == VALDRIS_ENTRY.energy_supply[t.name]
        assert t.water_supply == VALDRIS_ENTRY.water_supply[t.name]


def test_registry_lookups_and_routes():
    reg = default_registry()
    assert reg.country_of_town("Ironbridge") == "valdris"
    assert reg.country_of_town("Nowhere") is None
    assert reg.country_of_county("county_southport") == "valdris"
    assert reg.population("valdris", "Lakeside") == 9000.0
    assert reg.county_of("valdris", "Harrowfield") == "county_northfield"
    assert reg.towns_of_county("valdris", "county_northfield") == [
        "Ironbridge", "Harrowfield"]
    assert reg.towns_in_order() == ["Ironbridge", "Lakeside", "Harrowfield"]
    assert reg.route_km("Lakeside", "Ironbridge") == 120.0  # unordered
    assert reg.route_km("Ironbridge", "Nowhere") is None
    assert reg.route_countries("Ironbridge", "Lakeside") == (
        "valdris", "valdris")
    assert reg.same_country("Ironbridge", "Harrowfield") is True
    assert reg.same_country("Ironbridge", "Nowhere") is False


def test_add_country_collisions_raise():
    reg = default_registry()
    with pytest.raises(ValueError, match="duplicate country_id"):
        reg.add_country(VALDRIS_ENTRY)
    clash_town = _aldenmark_like()
    clash_town = CountryEntry(**{**clash_town.__dict__,
                                 "towns": ("Ironbridge", "Borderton")})
    with pytest.raises(ValueError, match="town-name collision"):
        reg.add_country(clash_town)
    clash_county = _aldenmark_like()
    clash_county = CountryEntry(
        **{**clash_county.__dict__,
           "town_county": {"Aldenmark City": "county_northfield",
                           "Borderton": "county_northfield"},
           "county_towns": {"county_northfield": ["Aldenmark City",
                                                  "Borderton"]},
           "county_names": {"county_northfield": "Northfield County"}})
    with pytest.raises(ValueError, match="county-id collision"):
        reg.add_country(clash_county)


def test_add_country_owns_copies():
    reg = default_registry()
    reg.add_country(_aldenmark_like())
    assert reg.towns_in_order() == ["Ironbridge", "Lakeside", "Harrowfield",
                                    "Aldenmark City", "Borderton"]
    assert reg.route_km("Aldenmark City", "Borderton") == 70.0
    assert reg.same_country("Ironbridge", "Aldenmark City") is False
    # Mutating the registry copy must not corrupt the module entry.
    reg.entries["valdris"].town_population["Ironbridge"] = 1.0
    assert VALDRIS_ENTRY.town_population["Ironbridge"] == 12000.0


def test_get_registry_fallback():
    class OldWorld:
        pass
    reg = get_registry(OldWorld())
    assert list(reg.entries) == ["valdris"]
    assert reg.country_of_town("Lakeside") == "valdris"


def test_governments_world_publishes_registry():
    from vespera.governments import GovernmentsWorld
    govw = GovernmentsWorld(seed=20261024)
    reg = govw.unified.cw.country_registry
    assert list(reg.entries) == ["valdris"]
    assert reg.country_of_town("Harrowfield") == "valdris"
    assert list(govw.governments) == VALDRIS_ENTRY.government_ids()
    assert govw.governments["country_valdris"].treasury == 120000.0
    assert govw.governments["town_lakeside"].treasury == 5000.0


def test_route_permit_unchanged_for_valdris():
    from vespera.governments import GovernmentsWorld
    govw = GovernmentsWorld(seed=20261024)
    assert govw.route_permit(("Ironbridge",)) == ("town", "town_ironbridge")
    assert govw.route_permit(("Ironbridge", "Harrowfield")) == (
        "county", "county_northfield")
    assert govw.route_permit(("Ironbridge", "Lakeside")) == (
        "state", "state_central_province")
    assert govw.route_permit((), national=True) == (
        "country", "country_valdris")
