"""World-state access (studio Phase 1 pilot, P0 reads).

Single accessor path for reading town state, so layer modules stop
reaching directly into ``Town`` attributes.  This module is
deliberately duck-typed: it takes a town object (``emergent_generation.Town``:
``population``, ``resources`` dict, ``water_supply``) and does not
import the backbone, so no layer gains a backbone import by using it.

Pilot scope (studio Phase 1, branch studio-phase1):
  - READS migrated: one caller module only — ``food_chain.py``'s
    ``_place_population`` / ``_town_population`` helpers, via
    ``town_population``.  Every other direct town-attribute read in
    the tree is UNMIGRATED, listed in the contract test, and is not
    a failure.
  - WRITES: ``adjust_resource`` is implemented and unit-tested here,
    but NO live write caller is migrated in this pilot.  Reason,
    verified by grep: no runtime code mutates ``Town.resources``
    (the dict is seeded at world construction in ``unified_world.py``
    / ``neutral_gen.py`` and read thereafter; town population
    changes live in demographics/settlement objects, not on ``Town``).
    Migrating a write caller would mean inventing one or rerouting
    an unrelated write (e.g. capital) through a resource API, which
    would distort the API's meaning.  The write half of P0 therefore
    lands as interface + contract proof, and its staged-run gate
    waits for a real resource-writing caller to exist.
  - ``town_stock_cover`` semantics, stated plainly: the town object
    carries no daily-need rate, so a days-of-cover figure cannot be
    derived from town state alone.  This accessor returns per-capita
    stock (units of good per person); a caller needing days-of-cover
    must divide by its own daily-need rate.  No caller uses it yet.

``adjust_resource`` refusal rule (per the P0 sketch, with one honest
deviation): a delta that would drive a stock negative is refused
(``ValueError``) unless the caller passes ``allow_shortfall=True``,
in which case the negative is applied and the event is recorded in
``SHORTFALL_EVENTS`` (town, resource, delta, reason, actor) for the
identity check.  Deviation: unknown resources are NOT refused on
positive deltas — towns legitimately gain new resource keys over a
run, and no resource registry exists yet to define "unknown".
Refusing a novel key would change behaviour for future callers;
the refusal question is deferred to the registry work, not decided
silently here.
"""

from typing import Any, Dict, List, Tuple

# Shortfall events recorded by adjust_resource when a caller explicitly
# allows a negative stock.  Audit/identity readers only; never sim state.
SHORTFALL_EVENTS: List[Tuple[str, str, float, str, str]] = []


def town_population(town: Any) -> float:
    """Town population (read).  Missing town object -> 0.0."""
    if town is None:
        return 0.0
    return float(getattr(town, "population", 0.0))


def town_resource(town: Any, resource: str) -> float:
    """Per-day supply of ``resource`` held on the town (read)."""
    if town is None:
        return 0.0
    resources = getattr(town, "resources", {}) or {}
    return float(resources.get(resource, 0.0))


def town_water_supply(town: Any) -> float:
    """Town water supply (read)."""
    if town is None:
        return 0.0
    return float(getattr(town, "water_supply", 0.0))


def town_stock_cover(town: Any, good: str) -> float:
    """Per-capita stock of ``good`` (units per person).

    NOT days-of-cover: see module docstring.  Zero population -> 0.0.
    """
    pop = town_population(town)
    if pop <= 0.0:
        return 0.0
    return town_resource(town, good) / pop


def housing_stocks(housing: Any) -> Dict[str, Any]:
    """All housing stocks on a HousingWorld, as a dict (read).

    Duck-typed: ``housing`` is any object with a ``stocks`` dict
    (``HousingWorld.stocks``).  A missing world or missing dict
    reads as no stocks, exactly as the old
    ``getattr(housing, "stocks", {}) or {}`` expression did.
    """
    if housing is None:
        return {}
    return getattr(housing, "stocks", None) or {}


def housing_stock(housing: Any, town: str) -> Any:
    """The TownStock for ``town`` on a HousingWorld (read).

    Single shared accessor for the housing record: readers use this,
    never ``housing.stocks[town]`` directly.  Returns the live
    TownStock object (``housing.py`` TownStock); a town with no
    stock raises KeyError, so a caller's fallback triggers exactly
    as it did on the direct dict read.  No default is ever returned.
    """
    return housing_stocks(housing)[town]


def adjust_resource(town: Any, resource: str, delta: float,
                    reason: str, actor: str,
                    allow_shortfall: bool = False) -> None:
    """Apply ``delta`` to ``town.resources[resource]`` (write).

    Refuses a negative resulting stock unless ``allow_shortfall`` is
    set, in which case the negative is applied and recorded in
    ``SHORTFALL_EVENTS``.  ``reason`` and ``actor`` are required so
    every write is attributable; they are carried on the shortfall
    record, not on the town object (the town dict holds numbers only).
    """
    if town is None:
        raise ValueError("adjust_resource: town is None")
    resources = getattr(town, "resources", None)
    if resources is None:
        raise ValueError("adjust_resource: town has no resources dict")
    new_value = float(resources.get(resource, 0.0)) + float(delta)
    if new_value < 0.0 and not allow_shortfall:
        raise ValueError(
            f"adjust_resource refused: {resource} would go negative "
            f"({new_value}) for town {getattr(town, 'name', '?')}; "
            f"pass allow_shortfall=True with reason={reason!r} "
            f"actor={actor!r} to apply it explicitly")
    if new_value < 0.0:
        SHORTFALL_EVENTS.append(
            (str(getattr(town, "name", "?")), resource, float(delta),
             reason, actor))
    resources[resource] = new_value
