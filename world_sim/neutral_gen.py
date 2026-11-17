"""Neutral name generation from seeded primitives.

This module is the single source of every invented name in the
simulation. Names are produced once, at import, from fixed
syllable fragments and deterministic draw streams, then cached
in the module-level constants below. No name literal lives
anywhere else in the codebase: code, tests, fixtures, and
runners derive every place, person, faction, and institution
name from these constants or from the registry entries built
from them.

Rules honoured here:
* Generation runs once at construction (module import), caches
  results, and never runs inside a simulation step.
* Every draw comes from ``random.Random(int(md5(...)))``, never
  from ``hash()`` (randomised per process) and never from a set
  iteration. The same seed gives the same names on any hash seed.
* Drawn names are checked for uniqueness inside the generated
  set (a colliding draw is redrawn from the same stream,
  deterministically). The fragment pools are chosen so no drawn
  name can equal a retired name by construction; the regression
  test proves that from outside this module.
* Numeric structure is NOT generated: populations, resource
  vectors, supplies, route distances, treasuries, tax rates,
  splits, and holder influence/approval values are fixed
  structural data, identical to the values the registry carried
  before, in the same order. Only the name strings are drawn.
  That keeps every numeric gate (timing, conservation,
  population, food) on the same values as before.

Roles: the first entry has three towns, in entry order an iron
town (largest, the capital), a grain town, and a timber town;
two counties (the iron county holds the iron and timber towns,
the grain county holds the grain town); one state; one country.
The second entry has two towns (a capital and a border town),
one county, one state. Holders, faction leaders, and directors
are drawn in a fixed role order, so a role's numeric values
stay attached to that role whatever name it draws.
"""

from __future__ import annotations

import hashlib
import math
import random
from typing import Dict, List, Tuple

SEED = 20261024

# Generic syllable fragments. These are primitives, not names:
# no fragment is a name on its own, and no combination of one
# stem plus one ending below can spell a retired name (verified
# by the regression test, which greps the generated names).
_FIRST_A = ("Al", "Bel", "Cor", "Dal", "El", "Fal", "Gal", "Hal", "Ka",
            "Lor", "Mal", "Nor", "Or", "Pal", "Ra", "Sel", "Tal", "Val",
            "Wil")
_FIRST_B = ("den", "ric", "win", "mar", "len", "thor", "gar", "vin", "dor",
            "lan")
_LAST_A = ("Ash", "Bren", "Cor", "Dun", "Ever", "Fen", "Gar", "Har", "Kel",
           "Mar", "Nor", "Ran", "Stone", "Thorn", "Val", "Wen")
_LAST_B = ("ford", "ley", "mont", "son", "wick", "shire", "land",
           "brook", "hart")
# NOTE: the ending "field" is deliberately absent: combined with
# the stem "Nor" it would spell a near-miss of a retired name,
# and "field" endings add nothing the other endings lack.

_RESOURCES = ("iron_ore", "coal", "timber", "grain", "herbs", "fibre")
_RESOURCE_MAX = {"iron_ore": 400, "coal": 300, "timber": 300,
                 "grain": 400, "herbs": 100, "fibre": 80}

# Fixed structural values for the first entry (same values and
# order as the registry carried before; only names are drawn).
_FIRST_POPULATIONS = (12000.0, 9000.0, 6000.0)
_FIRST_RESOURCES = (
    {"iron_ore": 400, "coal": 300, "timber": 50,
     "grain": 30, "herbs": 0, "fibre": 20},
    {"iron_ore": 20, "coal": 20, "timber": 100,
     "grain": 400, "herbs": 20, "fibre": 80},
    {"iron_ore": 50, "coal": 50, "timber": 300,
     "grain": 200, "herbs": 100, "fibre": 50},
)
_FIRST_WATER = (400.0, 600.0, 400.0)
_FIRST_ROUTES = ((0, 1, 120.0), (0, 2, 180.0), (1, 2, 90.0))
_FIRST_ABSTRACT = ((0, 1, 2.0), (0, 2, 3.0), (1, 2, 2.0))
_FIRST_TREASURY = {"country": 120000.0, "state": 30000.0,
                   "county": 15000.0, "town": 5000.0}
_FIRST_TAX = {"country": 0.05, "state": 0.03, "county": 0.02,
              "town": 0.01}
_FIRST_SPLIT = {"country": 5.0 / 11.0, "state": 3.0 / 11.0,
                "county": 2.0 / 11.0, "town": 1.0 / 11.0}
# Holder (influence, approval) by role, in draw order.
_FIRST_HOLDER_VALUES = {
    "chancellor": (0.90, 0.62),
    "governor": (0.68, 0.60),
    "exec_iron": (0.62, 0.58),
    "exec_grain": (0.60, 0.57),
    "mayor_iron": (0.65, 0.57),
    "mayor_grain": (0.65, 0.64),
    "mayor_timber": (0.62, 0.59),
}
_FIRST_TOWN_WEIGHTS = ((0.75, 0.50), (0.65, 0.60), (0.55, 0.70))
_FIRST_COUNTY_SAFETY = (0.55, 0.60)
# Faction-leader (influence, approval) by faction role.
_FACTION_LEADER_VALUES = {
    "industrial": (0.75, 0.58),
    "agrarian": (0.72, 0.61),
    "fiscal": (0.70, 0.55),
    "labour": (0.74, 0.66),
    "green": (0.68, 0.60),
}
# Director (influence, approval) by facility role.
_DIRECTOR_VALUES = {
    "steel": (0.70, 0.60),
    "bottling": (0.68, 0.58),
    "farm": (0.66, 0.63),
    "hospital": (0.66, 0.71),
    "school": (0.60, 0.68),
}
# Faction (influence, sectors, opposes_high_risk, supports_workforce).
_FACTION_DATA = {
    "industrial": (0.28, ("Metal", "Tools", "Energy", "Construction",
                          "Timber", "Mine"), False, False),
    "agrarian": (0.22, ("Food",), False, False),
    "fiscal": (0.18, (), False, False),
    "labour": (0.20, (), False, True),
    "green": (0.12, ("Health",), True, False),
}
_FACTION_ROLES = ("industrial", "agrarian", "fiscal", "labour", "green")


def _stream(seed: int, label: str) -> random.Random:
    digest = hashlib.md5(f"{seed}|neutral|{label}".encode()).hexdigest()
    return random.Random(int(digest, 16) % (2 ** 31))


def _draw_word(rng: random.Random) -> str:
    return rng.choice(_LAST_A) + rng.choice(_LAST_B)


def _draw_person(rng: random.Random) -> str:
    first = rng.choice(_FIRST_A) + rng.choice(_FIRST_B)
    last = rng.choice(_LAST_A) + rng.choice(_LAST_B)
    return f"{first} {last}"


def _unique_word(rng: random.Random, taken: set) -> str:
    for _ in range(100):
        word = _draw_word(rng)
        if word not in taken:
            taken.add(word)
            return word
    raise ValueError("word stream exhausted")


def _unique_person(rng: random.Random, taken: set) -> str:
    for _ in range(100):
        name = _draw_person(rng)
        if name not in taken:
            taken.add(name)
            return name
    raise ValueError("person stream exhausted")


def _person_id(name: str) -> str:
    return "person_" + name.lower().replace(" ", "_")


def _first_names(seed: int = SEED) -> Dict[str, str]:
    """Draw every first-entry name, in a fixed order, once."""
    taken_words: set = set()
    taken_people: set = set()
    rng_geo = _stream(seed, "first|geography")
    names: Dict[str, str] = {}
    names["continent"] = _unique_word(rng_geo, taken_words)
    names["region"] = _unique_word(rng_geo, taken_words)
    names["country"] = _unique_word(rng_geo, taken_words)
    names["state"] = _unique_word(rng_geo, taken_words)
    names["county_iron"] = _unique_word(rng_geo, taken_words)
    names["county_grain"] = _unique_word(rng_geo, taken_words)
    names["town_iron"] = _unique_word(rng_geo, taken_words)
    names["town_grain"] = _unique_word(rng_geo, taken_words)
    names["town_timber"] = _unique_word(rng_geo, taken_words)
    names["suburb_iron_a"] = _unique_word(rng_geo, taken_words)
    names["suburb_iron_b"] = _unique_word(rng_geo, taken_words)
    names["suburb_grain_a"] = _unique_word(rng_geo, taken_words)
    names["suburb_grain_b"] = _unique_word(rng_geo, taken_words)
    names["suburb_timber"] = _unique_word(rng_geo, taken_words)
    rng_fac = _stream(seed, "first|factions")
    for role in _FACTION_ROLES:
        names[f"faction_{role}"] = _unique_word(rng_fac, taken_words)
    rng_people = _stream(seed, "first|holders")
    for role in ("chancellor", "governor", "exec_iron", "exec_grain",
                 "mayor_iron", "mayor_grain", "mayor_timber",
                 "leader_industrial", "leader_agrarian", "leader_fiscal",
                 "leader_labour", "leader_green",
                 "director_steel", "director_bottling", "director_farm",
                 "director_hospital", "director_school", "seam_director"):
        names[role] = _unique_person(rng_people, taken_people)
    return names


def first_entry_kwargs(seed: int = SEED) -> Dict:
    """Keyword arguments for the first registry entry.

    Numeric structure is fixed (see module docstring); only the
    names are drawn, from the streams in _first_names.
    """
    n = _first_names(seed)
    towns = (n["town_iron"], n["town_grain"], n["town_timber"])
    county_iron = "county_" + n["county_iron"].lower()
    county_grain = "county_" + n["county_grain"].lower()
    country_id = n["country"].lower()
    state_id = "state_" + n["state"].lower() + "_province"
    state_name = n["state"] + " Province"

    def holder(role: str, entity_id: str, title: str) -> Tuple:
        infl, appr = _FIRST_HOLDER_VALUES[role]
        return (entity_id, n[role], title, infl, appr)

    town_holders = {
        towns[0]: holder("mayor_iron", _person_id(n["mayor_iron"]),
                         f"Mayor of {towns[0]}"),
        towns[1]: holder("mayor_grain", _person_id(n["mayor_grain"]),
                         f"Mayor of {towns[1]}"),
        towns[2]: holder("mayor_timber", _person_id(n["mayor_timber"]),
                         f"Mayor of {towns[2]}"),
    }
    return {
        "country_id": country_id,
        "name": n["country"],
        "government_id": "country_" + country_id,
        "state_id": state_id,
        "state_name": state_name,
        "towns": towns,
        "town_population": {t: p for t, p in
                            zip(towns, _FIRST_POPULATIONS)},
        "town_county": {towns[0]: county_iron, towns[2]: county_iron,
                        towns[1]: county_grain},
        "county_towns": {county_iron: [towns[0], towns[2]],
                         county_grain: [towns[1]]},
        "county_names": {county_iron: n["county_iron"] + " County",
                         county_grain: n["county_grain"] + " County"},
        "town_resources": {t: dict(r) for t, r in
                           zip(towns, _FIRST_RESOURCES)},
        "water_supply": {t: v for t, v in zip(towns, _FIRST_WATER)},
        "route_km": {(towns[a], towns[b]): km
                     for a, b, km in _FIRST_ROUTES},
        "treasury_starts": dict(_FIRST_TREASURY),
        "tax_rates": dict(_FIRST_TAX),
        "gov_split": dict(_FIRST_SPLIT),
        "abstract_distances": {(towns[a], towns[b]): v
                               for a, b, v in _FIRST_ABSTRACT},
        "country_holder": holder(
            "chancellor", _person_id(n["chancellor"]),
            f"Chancellor of {n['country']}"),
        "state_holder": holder(
            "governor", _person_id(n["governor"]),
            f"Governor of {state_name}"),
        "county_holders": {
            county_iron: holder(
                "exec_iron", _person_id(n["exec_iron"]),
                f"County Executive of {n['county_iron']} County"),
            county_grain: holder(
                "exec_grain", _person_id(n["exec_grain"]),
                f"County Executive of {n['county_grain']} County"),
        },
        "town_holders": town_holders,
        "town_weights": {t: w for t, w in
                         zip(towns, _FIRST_TOWN_WEIGHTS)},
        "county_safety": {county_iron: _FIRST_COUNTY_SAFETY[0],
                          county_grain: _FIRST_COUNTY_SAFETY[1]},
    }


def second_entry_kwargs(seed: int = SEED) -> Dict:
    """Keyword arguments for the second registry entry.

    Mirrors the old second-entry generator's structure and draw
    ranges (two towns, one county, one state, drawn resources
    that are never an exact copy of a first-entry town's vector,
    drawn supplies and route, drawn holders and weights), with
    neutral stream labels and drawn names. Drawn numbers differ
    from the retired generator's because the stream labels
    changed; ranges and structure are identical.
    """
    first = _first_names(seed)
    first_vectors = [
        tuple(_FIRST_RESOURCES[i][r] for r in _RESOURCES)
        for i in range(3)]
    forbidden_people = set(first.values())
    taken_words = {v for v in first.values() if " " not in v}
    rng_names = _stream(seed, "second|names")
    country = _unique_word(rng_names, taken_words)
    state_word = _unique_word(rng_names, taken_words)
    county_word = _unique_word(rng_names, taken_words)
    capital = _unique_word(rng_names, taken_words)
    border = _unique_word(rng_names, taken_words)
    towns = (capital, border)
    country_id = country.lower()
    county_id = "county_" + county_word.lower()
    state_id = "state_" + state_word.lower() + "_province"
    state_name = state_word + " Province"

    rng_towns = _stream(seed, "second|towns")
    capital_pop = 9500.0 + rng_towns.random() * 1000.0
    border_pop = 8500.0 + rng_towns.random() * 1000.0

    town_resources = {}
    for town in towns:
        rng = _stream(seed, f"second|resources|{town}")
        vec = tuple(rng.randint(0, _RESOURCE_MAX[r]) for r in _RESOURCES)
        if vec in first_vectors:
            vec = (vec[0] + 1,) + vec[1:]
        if sum(vec) == 0:
            vec = (vec[0], vec[1], vec[2], 100, vec[4], vec[5])
        town_resources[town] = dict(zip(_RESOURCES, vec))

    rng_sup = _stream(seed, "second|supplies")
    # TC14 Q3: the energy draw is deleted with the cap. Advance the
    # shared stream by exactly one draw per town -- the draws the
    # deleted energy dict used to consume -- so the water draws below
    # (Valmont 430, Thornson 412) and route_km/abstract after them
    # are bit-identical to before (stream-coupling condition).
    for _ in towns:
        rng_sup.randint(300, 600)
    water_supply = {t: float(rng_sup.randint(300, 600)) for t in towns}
    route_km = float(rng_sup.randint(60, 200))
    abstract = math.ceil(route_km / 60.0)

    rng_holders = _stream(seed, "second|holders")
    taken_people = set(forbidden_people)
    drawn: Dict[str, str] = {}
    for role in ("chancellor", "governor", "county", "mayor_capital",
                 "mayor_border"):
        drawn[role] = _unique_person(rng_holders, taken_people)

    def holder(role: str, entity_id: str, title: str) -> Tuple:
        return (entity_id, drawn[role], title,
                round(0.60 + rng_holders.random() * 0.08, 2),
                round(0.57 + rng_holders.random() * 0.07, 2))

    rng_w = _stream(seed, "second|weights")
    town_weights = {
        t: (round(0.55 + rng_w.random() * 0.20, 2),
            round(0.50 + rng_w.random() * 0.20, 2)) for t in towns}
    county_safety = {county_id: round(0.55 + rng_w.random() * 0.05, 2)}

    return {
        "country_id": country_id,
        "name": country,
        "government_id": "country_" + country_id,
        "state_id": state_id,
        "state_name": state_name,
        "towns": towns,
        "town_population": {capital: round(capital_pop, 2),
                            border: round(border_pop, 2)},
        "town_county": {capital: county_id, border: county_id},
        "county_towns": {county_id: [capital, border]},
        "county_names": {county_id: county_word + " County"},
        "town_resources": town_resources,
        "water_supply": water_supply,
        "route_km": {(capital, border): route_km},
        "treasury_starts": {"country": 120000.0, "state": 30000.0,
                            "county": 15000.0, "town": 5000.0},
        "tax_rates": {"country": 0.05, "state": 0.03, "county": 0.02,
                      "town": 0.01},
        "gov_split": {"country": 5.0 / 11.0, "state": 3.0 / 11.0,
                      "county": 2.0 / 11.0, "town": 1.0 / 11.0},
        "abstract_distances": {(capital, border): float(abstract)},
        "country_holder": holder(
            "chancellor", "person_second_chancellor",
            f"Chancellor of {country}"),
        "state_holder": holder(
            "governor", "person_second_governor",
            f"Governor of {state_name}"),
        "county_holders": {county_id: holder(
            "county", "person_second_county_exec",
            f"County Executive of {county_word} County")},
        "town_holders": {
            capital: holder(
                "mayor_capital", "person_second_mayor_capital",
                f"Mayor of {capital}"),
            border: holder(
                "mayor_border", "person_second_mayor_border",
                f"Mayor of {border}"),
        },
        "town_weights": town_weights,
        "county_safety": county_safety,
    }


# ------------------------------------------------------------------ cached
# Generated once at import, cached, never regenerated in a step.
_FIRST_NAMES = _first_names()
_SECOND_KWARGS = second_entry_kwargs()

# First-entry name constants.
CONTINENT_NAME = _FIRST_NAMES["continent"]
REGION_NAME = _FIRST_NAMES["region"]
COUNTRY_NAME = _FIRST_NAMES["country"]
COUNTRY_ID = COUNTRY_NAME.lower()
PRIMARY_COUNTRY_ID = COUNTRY_ID
GOVERNMENT_ID = "country_" + COUNTRY_ID
STATE_NAME = _FIRST_NAMES["state"] + " Province"
STATE_ID = "state_" + _FIRST_NAMES["state"].lower() + "_province"
COUNTY_IRON_NAME = _FIRST_NAMES["county_iron"] + " County"
COUNTY_IRON_ID = "county_" + _FIRST_NAMES["county_iron"].lower()
COUNTY_GRAIN_NAME = _FIRST_NAMES["county_grain"] + " County"
COUNTY_GRAIN_ID = "county_" + _FIRST_NAMES["county_grain"].lower()
TOWN_IRON = _FIRST_NAMES["town_iron"]
TOWN_GRAIN = _FIRST_NAMES["town_grain"]
TOWN_TIMBER = _FIRST_NAMES["town_timber"]
TOWN_NAMES = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)
CAPITAL_TOWN = TOWN_IRON
DIRECTOR_NAME = _FIRST_NAMES["seam_director"]

# Second-entry name constants.
SECOND_COUNTRY_NAME = _SECOND_KWARGS["name"]
SECOND_COUNTRY_ID = _SECOND_KWARGS["country_id"]
SECOND_GOVERNMENT_ID = _SECOND_KWARGS["government_id"]
SECOND_STATE_ID = _SECOND_KWARGS["state_id"]
SECOND_STATE_NAME = _SECOND_KWARGS["state_name"]
SECOND_COUNTY_ID = next(iter(_SECOND_KWARGS["county_names"]))
SECOND_COUNTY_NAME = _SECOND_KWARGS["county_names"][SECOND_COUNTY_ID]
SECOND_TOWNS = _SECOND_KWARGS["towns"]
SECOND_CAPITAL_TOWN = SECOND_TOWNS[0]
SECOND_BORDER_TOWN = SECOND_TOWNS[1]


def _town_id(town: str) -> str:
    return "town_" + town.lower()




# ------------------------------------------------------------------ tables
def first_geography() -> List[Tuple[str, str, str, object]]:
    """(entity_id, kind, display name, parent id) for the first entry."""
    n = _FIRST_NAMES
    return [
        ("continent_" + n["continent"].lower(), "continent",
         n["continent"], None),
        ("region_" + n["region"].lower(), "region",
         n["region"] + " Region", "continent_" + n["continent"].lower()),
        ("country_" + n["country"].lower(), "country",
         n["country"], "region_" + n["region"].lower()),
        (COUNTY_IRON_ID, "county", COUNTY_IRON_NAME,
         "country_" + n["country"].lower()),
        (COUNTY_GRAIN_ID, "county", COUNTY_GRAIN_NAME,
         "country_" + n["country"].lower()),
        (_town_id(TOWN_IRON), "town", TOWN_IRON, COUNTY_IRON_ID),
        (_town_id(TOWN_GRAIN), "town", TOWN_GRAIN, COUNTY_GRAIN_ID),
        (_town_id(TOWN_TIMBER), "town", TOWN_TIMBER, COUNTY_IRON_ID),
        ("suburb_" + n["suburb_iron_a"].lower(), "suburb",
         n["suburb_iron_a"] + " Suburb", _town_id(TOWN_IRON)),
        ("suburb_" + n["suburb_iron_b"].lower(), "suburb",
         n["suburb_iron_b"] + " Suburb", _town_id(TOWN_IRON)),
        ("suburb_" + n["suburb_grain_a"].lower(), "suburb",
         n["suburb_grain_a"] + " Suburb", _town_id(TOWN_GRAIN)),
        ("suburb_" + n["suburb_grain_b"].lower(), "suburb",
         n["suburb_grain_b"] + " Suburb", _town_id(TOWN_GRAIN)),
        ("suburb_" + n["suburb_timber"].lower(), "suburb",
         n["suburb_timber"] + " Suburb", _town_id(TOWN_TIMBER)),
    ]


def first_factions() -> List[Tuple]:
    """(entity_id, display name, influence, sectors,
    opposes_high_risk, supports_workforce) per faction role."""
    n = _FIRST_NAMES
    out = []
    for role in _FACTION_ROLES:
        infl, sectors, opposes, supports = _FACTION_DATA[role]
        out.append(("faction_" + role, n[f"faction_{role}"], infl,
                    sectors, opposes, supports))
    return out


def first_characters() -> List[Tuple]:
    """(entity_id, display name, parent id, influence, approval).

    Order matches the old table: chancellor, five faction
    leaders, three mayors, five directors.
    """
    n = _FIRST_NAMES
    fac_name = {role: n[f"faction_{role}"] for role in _FACTION_ROLES}
    chars: List[Tuple] = []
    chars.append((_person_id(n["chancellor"]),
                  f"Chancellor {n['chancellor']}",
                  "government_" + COUNTRY_ID,
                  *_FIRST_HOLDER_VALUES["chancellor"]))
    for role in _FACTION_ROLES:
        infl, appr = _FACTION_LEADER_VALUES[role]
        chars.append((_person_id(n[f"leader_{role}"]),
                      f"{n[f'leader_{role}']}, {fac_name[role]} Leader",
                      "faction_" + role, infl, appr))
    for town_key, mayor_role in (
            (TOWN_IRON, "mayor_iron"), (TOWN_GRAIN, "mayor_grain"),
            (TOWN_TIMBER, "mayor_timber")):
        infl, appr = _FIRST_HOLDER_VALUES[mayor_role]
        chars.append((_person_id(n[mayor_role]),
                      f"Mayor {n[mayor_role]} of {town_key}",
                      _town_id(town_key), infl, appr))
    directors = (
        ("director_steel", "steel_plant", "Steel Works Director", None),
        ("director_bottling", "bottling_plant",
         "Bottling Plant Director", None),
        ("director_farm", "farm_" + _FIRST_NAMES["county_iron"].lower(),
         "Farm Cooperative Director", None),
        ("director_hospital", "hospital_" + TOWN_IRON.lower(),
         "Hospital Director", "Dr. "),
        ("director_school", "school_" + TOWN_TIMBER.lower(),
         "High School Principal", None),
    )
    for role, parent, title, prefix in directors:
        infl, appr = _DIRECTOR_VALUES[role.split("_")[1]]
        if role == "director_school":
            display = f"Principal {n[role]}, {TOWN_TIMBER} High"
        elif prefix:
            display = f"{prefix}{n[role]}, {title}"
        else:
            display = f"{n[role]}, {title}"
        chars.append((_person_id(n[role]), display, parent, infl, appr))
    return chars


def first_places() -> List[Tuple[str, str, str, str]]:
    """(entity_id, kind, display name, parent town id) for the
    retained named facilities, in the old table's order."""
    return [
        ("reservoir_" + TOWN_GRAIN.lower(), "reservoir",
         f"{TOWN_GRAIN} Reservoir", _town_id(TOWN_GRAIN)),
        ("dam_" + TOWN_GRAIN.lower(), "facility",
         f"{TOWN_GRAIN} Hydro Dam", _town_id(TOWN_GRAIN)),
        ("grid_" + COUNTRY_ID, "infrastructure",
         f"{COUNTRY_NAME} Power Grid (unified grid)",
         "country_" + COUNTRY_ID),
        ("water_utility", "infrastructure",
         f"{REGION_NAME} Water Authority", "country_" + COUNTRY_ID),
        ("treatment_" + TOWN_GRAIN.lower(), "facility",
         f"{TOWN_GRAIN} Water Treatment Works", _town_id(TOWN_GRAIN)),
        ("steel_plant", "facility",
         f"{TOWN_IRON} Steel Works (unified: lantern steel supplier "
         f"+ metal works)", _town_id(TOWN_IRON)),
        ("bottling_plant", "facility",
         f"{TOWN_GRAIN} Bottling Plant", _town_id(TOWN_GRAIN)),
        ("farm_" + _FIRST_NAMES["county_iron"].lower(), "farm",
         f"{COUNTY_IRON_NAME} Grain Farm", _town_id(TOWN_TIMBER)),
        ("farm_" + TOWN_GRAIN.lower(), "farm",
         f"{TOWN_GRAIN} Vegetable Farm", _town_id(TOWN_GRAIN)),
        ("farm_" + TOWN_TIMBER.lower(), "farm",
         f"{TOWN_TIMBER} Dairy Farm", _town_id(TOWN_TIMBER)),
        ("hospital_" + TOWN_IRON.lower(), "facility",
         f"{TOWN_IRON} General Hospital", _town_id(TOWN_IRON)),
        ("school_" + TOWN_TIMBER.lower(), "facility",
         f"{TOWN_TIMBER} High School", _town_id(TOWN_TIMBER)),
        ("market_" + TOWN_GRAIN.lower(), "facility",
         f"{TOWN_GRAIN} Central Market", _town_id(TOWN_GRAIN)),
        ("rail_depot", "facility",
         f"{TOWN_IRON} Rail Depot", _town_id(TOWN_IRON)),
    ]


# Cached tables, built once at import from the cached names.
GEOGRAPHY = first_geography()
FACTIONS = first_factions()
CHARACTERS = first_characters()
PLACES = first_places()
MAYOR_OF_TOWN = {
    TOWN_IRON: _person_id(_FIRST_NAMES["mayor_iron"]),
    TOWN_GRAIN: _person_id(_FIRST_NAMES["mayor_grain"]),
    TOWN_TIMBER: _person_id(_FIRST_NAMES["mayor_timber"]),
}
NODE_TOWNS = {
    "node_steel": TOWN_IRON, "node_housing": TOWN_IRON,
    "node_spring": TOWN_IRON, "node_fastener": TOWN_IRON,
    "node_assembly": TOWN_IRON, "node_distribution": TOWN_IRON,
    "node_cardboard": TOWN_GRAIN, "node_packaging": TOWN_GRAIN,
    "node_store": TOWN_GRAIN,
}
DISTANCES = {(TOWN_IRON, TOWN_GRAIN): 2.0,
             (TOWN_IRON, TOWN_TIMBER): 3.0,
             (TOWN_GRAIN, TOWN_TIMBER): 2.0}
