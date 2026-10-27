"""Country registry: index + attribution layer (D8 step 10).

The registry answers, for any town, county, government, ledger,
market, or route, *which country it belongs to*, and it holds the
per-country tables those answers come from. It is NOT a second
simulation and it holds no cash: treasuries live in Government
objects, policy rates in the central bank, listings in the exchange.

Central choice (design §0, not re-litigated here): the registry does
NOT re-key the engine by (country, town) tuples. It enforces
globally unique town names and county ids across all registered
countries (checked at add_country, raising on collision), and bare
town keys keep working exactly as today. Country attribution is a
lookup, not a key change. That is what makes the bit-identical
Valdris-only gate achievable: in a one-entry registry every lookup
returns the same value today's module literals return, in the same
order.

Single source: the Valdris entry below is the ONE place the
Valdris literals live. The old module constants (governments
TOWN_COUNTY / COUNTY_TOWNS / TOWN_POPULATION / TAX_RATES,
services + institutions TOWN_POPULATION, companies TOWN_COUNTY /
GOV_SPLIT, transport ROUTE_DISTANCE, market TOWNS_BACKBONE) are
views onto this entry's dicts — same objects, same values, same
insertion order — not second copies. Readers that import those
names keep working byte-for-byte.

Per-world isolation: add_country deep-copies the entry's mappings
into the registry instance, so a world's registry owns its data and
no world can mutate the module-level VALDRIS_ENTRY (or another
world's registry) through a view. The module views keep pointing at
VALDRIS_ENTRY's own dicts; registry lookups read the per-world
copies. Values and order are identical by construction, and the
test suite asserts it.

This module imports nothing from vespera (no import cycles, no
wrapper-world dependency). It pickles cleanly: frozen dataclasses
plus plain dicts/tuples, so a checkpointed world carries its
registry and old checkpoints (which lack cw.country_registry)
load with readers falling back to a default one-entry registry.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class RouteLeg:
    """One route-table leg. Towns today; crossing nodes arrive with
    the border core (same table, same key shape, node ids instead of
    town names on the crossing legs). Tags say which countries the
    leg connects; intra-country legs carry (X, X)."""

    a: str
    b: str
    km: float
    country_a: str
    country_b: str


@dataclass(frozen=True)
class CountryEntry:
    """Everything one country contributes to the registry. All
    mappings are plain dicts/tuples in today's literal order; the
    registry deep-copies them per world (see module docstring)."""

    country_id: str            # e.g. "valdris"
    name: str                  # e.g. "Valdris"
    government_id: str         # e.g. "country_valdris"
    state_id: str
    state_name: str
    towns: Tuple[str, ...]     # insertion order = today's literal order
    town_population: Dict[str, float]
    town_county: Dict[str, str]
    county_towns: Dict[str, List[str]]
    county_names: Dict[str, str]
    town_resources: Dict[str, Dict[str, float]]
    energy_supply: Dict[str, float]
    water_supply: Dict[str, float]
    route_km: Dict[Tuple[str, str], float]  # intra-country legs only
    treasury_starts: Dict[str, float]       # country/state/county/town
    tax_rates: Dict[str, float]
    gov_split: Dict[str, float]             # 5/3/2/1 shares
    abstract_distances: Dict[Tuple[str, str], float] = field(
        default_factory=dict)  # cw DISTANCES weights (Valdris:
        # 120km->2.0, 180km->3.0, 90km->2.0, i.e. ceil(km/60))
    # Holder data for non-Valdris entries (Valdris holders stay
    # inline in governments._build_governments; a non-Valdris
    # entry MUST supply all of these or its governments refuse
    # to build). Tuples: (entity_id, name, title, influence,
    # approval). Weights are structural defaults shared across
    # countries except town econ/safety + county safety, which
    # the generator draws per town/county.
    country_holder: Tuple[str, str, str, float, float] = (
        "", "", "", 0.0, 0.0)
    state_holder: Tuple[str, str, str, float, float] = (
        "", "", "", 0.0, 0.0)
    county_holders: Dict[str, Tuple[str, str, str, float, float]] = (
        field(default_factory=dict))
    town_holders: Dict[str, Tuple[str, str, str, float, float]] = (
        field(default_factory=dict))
    town_weights: Dict[str, Tuple[float, float]] = field(
        default_factory=dict)  # town -> (econ, safety)
    county_safety: Dict[str, float] = field(default_factory=dict)

    def town_government_id(self, town: str) -> str:
        return f"town_{town.lower()}"

    def government_ids(self) -> List[str]:
        """Country, state, counties, towns — in _build_governments
        order (country, state, counties in entry order, towns in
        town order)."""
        ids = [self.government_id, self.state_id]
        ids.extend(self.county_towns.keys())
        ids.extend(self.town_government_id(t) for t in self.towns)
        return ids


# ---------------------------------------------------------------- Valdris
# Values copied exactly from the pre-registry literals:
# unified_world.py TOWNS (populations, resources, supplies),
# governments.py TOWN_COUNTY / COUNTY_TOWNS / COUNTY_NAME /
# STATE_ID / STATE_NAME / treasury starts / TAX_RATES,
# transport.py ROUTE_DISTANCE, companies.py GOV_SPLIT.
VALDRIS_ENTRY = CountryEntry(
    country_id="valdris",
    name="Valdris",
    government_id="country_valdris",
    state_id="state_central_province",
    state_name="Central Province",
    towns=("Ironbridge", "Lakeside", "Harrowfield"),
    town_population={"Ironbridge": 12000.0, "Lakeside": 9000.0,
                     "Harrowfield": 6000.0},
    town_county={"Ironbridge": "county_northfield",
                 "Harrowfield": "county_northfield",
                 "Lakeside": "county_southport"},
    county_towns={"county_northfield": ["Ironbridge", "Harrowfield"],
                  "county_southport": ["Lakeside"]},
    county_names={"county_northfield": "Northfield County",
                  "county_southport": "Southport County"},
    town_resources={
        "Ironbridge": {"iron_ore": 400, "coal": 300, "timber": 50,
                       "grain": 30, "herbs": 0, "fibre": 20},
        "Lakeside": {"iron_ore": 20, "coal": 20, "timber": 100,
                     "grain": 400, "herbs": 20, "fibre": 80},
        "Harrowfield": {"iron_ore": 50, "coal": 50, "timber": 300,
                        "grain": 200, "herbs": 100, "fibre": 50},
    },
    energy_supply={"Ironbridge": 600, "Lakeside": 500, "Harrowfield": 400},
    water_supply={"Ironbridge": 400, "Lakeside": 600, "Harrowfield": 400},
    route_km={("Ironbridge", "Lakeside"): 120.0,
              ("Ironbridge", "Harrowfield"): 180.0,
              ("Lakeside", "Harrowfield"): 90.0},
    treasury_starts={"country": 120000.0, "state": 30000.0,
                     "county": 15000.0, "town": 5000.0},
    tax_rates={"country": 0.05, "state": 0.03, "county": 0.02,
               "town": 0.01},
    gov_split={"country": 5.0 / 11.0, "state": 3.0 / 11.0,
               "county": 2.0 / 11.0, "town": 1.0 / 11.0},
    abstract_distances={("Ironbridge", "Lakeside"): 2.0,
                        ("Ironbridge", "Harrowfield"): 3.0,
                        ("Lakeside", "Harrowfield"): 2.0},
)


class CountryRegistry:
    """Insertion-ordered registry of country entries. Dicts are
    insertion-ordered, never set-iterated: iteration order is
    load-bearing for float summation (design §2.3)."""

    def __init__(self) -> None:
        self.entries: Dict[str, CountryEntry] = {}
        self.town_country: Dict[str, str] = {}
        self.county_country: Dict[str, str] = {}
        self.routes: Dict[Tuple[str, str], RouteLeg] = {}

    # -- construction -------------------------------------------------
    def add_country(self, entry: CountryEntry) -> None:
        """Register one country, enforcing the §0 uniqueness
        invariants. Raises ValueError on any collision — it never
        silently renames. The entry's mappings are deep-copied, so
        the registry owns its data."""
        if entry.country_id in self.entries:
            raise ValueError(f"duplicate country_id: {entry.country_id}")
        for town in entry.towns:
            if town in self.town_country:
                raise ValueError(
                    f"town-name collision: {town!r} already in "
                    f"country {self.town_country[town]!r}")
        for county in entry.county_towns:
            if county in self.county_country:
                raise ValueError(
                    f"county-id collision: {county!r} already in "
                    f"country {self.county_country[county]!r}")
        for gid in entry.government_ids():
            for other in self.entries.values():
                if gid in other.government_ids():
                    raise ValueError(
                        f"government-id collision: {gid!r} already in "
                        f"country {other.country_id!r}")
        owned = copy.deepcopy(entry)
        self.entries[entry.country_id] = owned
        for town in owned.towns:
            self.town_country[town] = owned.country_id
        for county in owned.county_towns:
            self.county_country[county] = owned.country_id
        for (a, b), km in owned.route_km.items():
            self.routes[(a, b)] = RouteLeg(a, b, float(km),
                                           owned.country_id,
                                           owned.country_id)

    # -- lookups ------------------------------------------------------
    def country_of_town(self, town: str) -> Optional[str]:
        return self.town_country.get(town)

    def country_of_county(self, county_id: str) -> Optional[str]:
        return self.county_country.get(county_id)

    def entry_for_town(self, town: str) -> Optional[CountryEntry]:
        cid = self.town_country.get(town)
        return self.entries.get(cid) if cid else None

    def entry_for_county(self, county_id: str) -> Optional[CountryEntry]:
        cid = self.county_country.get(county_id)
        return self.entries.get(cid) if cid else None


    def counties_in_order(self) -> List[str]:
        return [c for e in self.entries.values()
                for c in e.county_towns]

    def town_county(self, town: str) -> Optional[str]:
        entry = self.entry_for_town(town)
        return entry.town_county.get(town) if entry else None

    def county_towns(self, county_id: str) -> Optional[List[str]]:
        entry = self.entry_for_county(county_id)
        return entry.county_towns.get(county_id) if entry else None

    def government_country(self, gov_id: str) -> Optional[str]:
        for e in self.entries.values():
            if gov_id in e.government_ids():
                return e.country_id
        return None

    def population(self, country_id: str, town: str) -> float:
        return self.entries[country_id].town_population[town]

    def county_of(self, country_id: str, town: str) -> str:
        return self.entries[country_id].town_county[town]

    def towns_of_county(self, country_id: str,
                        county_id: str) -> List[str]:
        return list(self.entries[country_id].county_towns[county_id])

    def governments_of(self, country_id: str) -> List[str]:
        return self.entries[country_id].government_ids()

    def entries_in_order(self) -> List[CountryEntry]:
        return list(self.entries.values())

    def towns_in_order(self) -> List[str]:
        """All registered towns, entry order then town order
        (Valdris towns first, in today's literal order)."""
        out: List[str] = []
        for entry in self.entries.values():
            out.extend(entry.towns)
        return out

    def route_km(self, a: str, b: str) -> Optional[float]:
        """Km for an unordered pair, or None when no leg exists.
        A cross-country pair before the border core gets None (the
        same answer today's table gives for an unlisted pair), never
        a fabricated distance and never a same-country fallback."""
        leg = self.routes.get((a, b)) or self.routes.get((b, a))
        return leg.km if leg is not None else None

    def route_countries(self, a: str, b: str) -> Optional[Tuple[str, str]]:
        leg = self.routes.get((a, b)) or self.routes.get((b, a))
        return (leg.country_a, leg.country_b) if leg is not None else None

    def same_country(self, a: str, b: str) -> bool:
        """True only when both towns resolve to one country. Unknown
        towns (settlements are not registry towns) return False."""
        ca, cb = self.town_country.get(a), self.town_country.get(b)
        return ca is not None and ca == cb


def default_registry() -> CountryRegistry:
    """A fresh one-entry (Valdris-only) registry. Used for
    old-checkpoint fallback and for readers that find no published
    registry on cw."""
    reg = CountryRegistry()
    reg.add_country(VALDRIS_ENTRY)
    return reg


def get_registry(cw) -> CountryRegistry:
    """The registry published on cw, or a fresh default when the
    world predates the registry (old checkpoints, standalone
    ConstructionWorld tests). Never returns None, so callers need
    no None branch — but note the fallback is Valdris-only by
    construction and must never be used to attribute a
    second country's towns."""
    reg = getattr(cw, "country_registry", None)
    return reg if reg is not None else default_registry()
