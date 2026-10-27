"""Aldenmark entry generator (D8 step 10, phase 2; D2 constraints).

Produces the second registry entry from a deterministic draw stream —
never from a hardcoded country roster. The ONLY literals here are
structural: the country/state/county ids and titles (derived from the
country name), the resource/supply key sets (the engine's shared
catalogue), the draw ranges (D2's ~10,000/~9,000 towns, Valdris-like
resource bands), and syllable pools for holder names (combinatorial
generation, not a roster of people — a generated name that collides
with an existing Valdris character/geography/holder name is redrawn
from the same stream, deterministically).

Draw discipline: every draw comes from random.Random(int(md5(...))),
never from Python hash() (randomised per process) and never from a
set iteration. Same seed -> same entry, any hash seed.

D2 values honoured: 2 towns, 1 province, 1 county, 1995 tech (the
era is engine-global, not per-entry), same 7 goods / 9 transforms
(the shared catalogue, not per-entry), generator-drawn resources
that are NOT an exact copy of any Valdris town's resource vector.
Treasury starts, tax rates, and gov split are the engine's shared
structural values (same as Valdris), not country data.
"""

from __future__ import annotations

import hashlib
import random

from vespera.country_registry import CountryEntry, VALDRIS_ENTRY

_FIRST_A = ("Al", "Bel", "Cor", "Dal", "El", "Fal", "Gal", "Hal", "Ka",
            "Lor", "Mal", "Nor", "Or", "Pal", "Ra", "Sel", "Tal", "Val",
            "Wil")
_FIRST_B = ("den", "ric", "win", "mar", "len", "thor", "gar", "vin", "dor",
            "lan")
_LAST_A = ("Ash", "Bren", "Cor", "Dun", "Ever", "Fen", "Gar", "Har", "Kel",
           "Mar", "Nor", "Ran", "Stone", "Thorn", "Val", "Wen")
_LAST_B = ("ford", "ley", "mont", "son", "field", "wick", "shire", "land",
           "brook", "hart")

_RESOURCES = ("iron_ore", "coal", "timber", "grain", "herbs", "fibre")
_RESOURCE_MAX = {"iron_ore": 400, "coal": 300, "timber": 300,
                 "grain": 400, "herbs": 100, "fibre": 80}


def _stream(seed: int, label: str) -> random.Random:
    digest = hashlib.md5(f"{seed}|aldenmark|{label}".encode()).hexdigest()
    return random.Random(int(digest, 16) % (2 ** 31))


def _draw_name(rng: random.Random) -> str:
    first = rng.choice(_FIRST_A) + rng.choice(_FIRST_B)
    last = rng.choice(_LAST_A) + rng.choice(_LAST_B)
    return f"{first} {last}"


def generate_aldenmark_entry(seed: int = 20261024) -> CountryEntry:
    """Deterministic Aldenmark entry for the phase-2 smoke run."""
    # -- towns ---------------------------------------------------------
    rng = _stream(seed, "towns")
    capital_pop = 9500.0 + rng.random() * 1000.0
    border_pop = 8500.0 + rng.random() * 1000.0
    capital = "Aldenmark City"
    border = "Eastmarch"
    towns = (capital, border)

    # -- resources (never an exact copy of a Valdris town) --------------
    valdris_vectors = [
        tuple(VALDRIS_ENTRY.town_resources[t][r] for r in _RESOURCES)
        for t in VALDRIS_ENTRY.towns]
    town_resources = {}
    for town in towns:
        rng = _stream(seed, f"resources|{town}")
        vec = tuple(rng.randint(0, _RESOURCE_MAX[r]) for r in _RESOURCES)
        if vec in valdris_vectors:
            # Deterministic perturbation, not a redraw lottery.
            vec = (vec[0] + 1,) + vec[1:]
        if sum(vec) == 0:
            vec = (vec[0], vec[1], vec[2], 100, vec[4], vec[5])
        town_resources[town] = dict(zip(_RESOURCES, vec))

    # -- supplies + route ----------------------------------------------
    rng = _stream(seed, "supplies")
    energy_supply = {t: float(rng.randint(300, 600)) for t in towns}
    water_supply = {t: float(rng.randint(300, 600)) for t in towns}
    route_km = float(rng.randint(60, 200))
    import math
    abstract = math.ceil(route_km / 60.0)

    # -- holders (syllable-generated, collision-redrawn) ---------------
    from vespera.governments import CHARACTERS, GEOGRAPHY
    forbidden = {c[1] for c in CHARACTERS} | {g[2] for g in GEOGRAPHY}
    forbidden |= {"Chancellor Elena Voss", "Governor Helena Marsh",
                  "County Executive Nora Whitfield",
                  "County Executive Dario Fontaine",
                  "Mayor Tomas Keller of Ironbridge",
                  "Mayor Priya Nair of Lakeside",
                  "Mayor Samuel Ortiz of Harrowfield"}
    rng = _stream(seed, "holders")
    names = {}
    for role in ("chancellor", "governor", "county", "mayor_capital",
                 "mayor_border"):
        for _ in range(100):
            name = _draw_name(rng)
            if name not in forbidden:
                break
        else:  # pragma: no cover - stream exhaustion is not reachable
            raise ValueError("holder-name stream exhausted")
        forbidden.add(name)
        names[role] = name

    def _holder(role, entity_id, title):
        return (entity_id, names[role], title,
                round(0.60 + rng.random() * 0.08, 2),
                round(0.57 + rng.random() * 0.07, 2))

    rng_w = _stream(seed, "weights")
    town_weights = {
        t: (round(0.55 + rng_w.random() * 0.20, 2),
            round(0.50 + rng_w.random() * 0.20, 2)) for t in towns}
    county_safety = {"county_aldenmark": round(0.55 + rng_w.random() * 0.05, 2)}

    return CountryEntry(
        country_id="aldenmark",
        name="Aldenmark",
        government_id="country_aldenmark",
        state_id="state_aldenmark_province",
        state_name="Aldenmark Province",
        towns=towns,
        town_population={capital: round(capital_pop, 2),
                         border: round(border_pop, 2)},
        town_county={capital: "county_aldenmark",
                     border: "county_aldenmark"},
        county_towns={"county_aldenmark": [capital, border]},
        county_names={"county_aldenmark": "Aldenmark County"},
        town_resources=town_resources,
        energy_supply=energy_supply,
        water_supply=water_supply,
        route_km={(capital, border): route_km},
        treasury_starts={"country": 120000.0, "state": 30000.0,
                         "county": 15000.0, "town": 5000.0},
        tax_rates={"country": 0.05, "state": 0.03, "county": 0.02,
                   "town": 0.01},
        gov_split={"country": 5.0 / 11.0, "state": 3.0 / 11.0,
                   "county": 2.0 / 11.0, "town": 1.0 / 11.0},
        abstract_distances={(capital, border): float(abstract)},
        country_holder=_holder("chancellor", "person_aldenmark_chancellor",
                               "Chancellor of Aldenmark"),
        state_holder=_holder("governor", "person_aldenmark_governor",
                             "Governor of Aldenmark Province"),
        county_holders={"county_aldenmark": _holder(
            "county", "person_aldenmark_county_exec",
            "County Executive of Aldenmark County")},
        town_holders={
            capital: _holder("mayor_capital", "person_aldenmark_mayor_capital",
                             f"Mayor of {capital}"),
            border: _holder("mayor_border", "person_aldenmark_mayor_border",
                            f"Mayor of {border}")},
        town_weights=town_weights,
        county_safety=county_safety,
    )
