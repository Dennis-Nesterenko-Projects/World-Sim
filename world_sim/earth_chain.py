"""Shared Earth chain builder (SE panel D20 harness design Q1, 2026-10-31).

One construction path for the A9 probe runner and the D20 harness.
the D20 harness is a separate runner reusing this builder. The
builder is harness, not a simulation system: it creates no World,
no registry entry, no Town object, no county, holder, or
government, and it changes no threshold, constant, or schema.

Construction order, fixed (panel Q1/Q2):
verify_manifest passes, grid construction, PlanetStocks and
OceanWorld construction and attach, attach_land_ice,
seed_fixture_cohorts once, assert_cohorts_seeded, day 1 ready.
A second seeding attempt voids loudly instead of re-seeding.
LandIceWorld is attached before day 1 (F1, panel Q2), so the
sea-level invariant is measured on the attached chain, never
ABSENT. The invariant is asserted daily by the harness, after
each step and outside timed time, within 1e-12; this builder
only attaches, it never asserts per-step itself.
"""

from __future__ import annotations

from typing import Any, List, Tuple

from world_sim import earth_seed
from world_sim import earth_world
from world_sim.checkpoint import (
    attach_disasters, attach_land_ice, attach_ocean,
    attach_planet_stocks)
from world_sim.economy import EconomyWorld
from world_sim.disasters import DisasterWorld
from world_sim.land_ice import LandIceWorld
from world_sim.market import MarketWorld
from world_sim.ocean import OceanWorld
from world_sim.planet_stocks import PlanetStocks


class EarthChainError(Exception):
    """The Earth chain could not be built; construction voids loudly."""


class DoubleSeedError(EarthChainError):
    """fixture_cohorts was already seeded; a second seed voids loudly."""


def _find_in_chain(world: Any, name: str) -> Any:
    """Named layer found by walking .base links, read-only."""
    seen = set()
    current: Any = world
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if type(current).__name__ == name:
            return current
        current = getattr(current, "base", None)
    raise EarthChainError(
        f"{name} not found in the chain; "
        "the earth chain cannot be built"
    )


def _find_demographics(world: Any) -> Any:
    """DemographicsWorld found by walking .base links, read-only."""
    return _find_in_chain(world, "DemographicsWorld")


def _seed_fixture_cohorts_once(demo: Any) -> None:
    """Seed fixture cohorts exactly once; a second attempt voids loudly.

    seed_fixture_cohorts itself replaces the store on a repeat
    call, so the guard lives here: a non-empty fixture_cohorts
    store means the chain was already seeded, and seeding again
    would silently discard stepped cohorts. Never skip, never
    re-seed.
    """
    if getattr(demo, "fixture_cohorts", None):
        raise DoubleSeedError(
            "fixture_cohorts is already seeded; a second "
            "seed_fixture_cohorts call voids the run"
        )
    demo.seed_fixture_cohorts()


def build_earth_chain(
    seed: int = 20261024,
    with_market: bool = True,
    lane_h_off: bool = False,
) -> Tuple[Any, Any, Any, List[Any], Any]:
    """Grid, fixture town cells, named chain, DemographicsWorld.

    Mirrors the A9 probe build chain exactly: the grid is
    generated through the seed reader, fixture towns attach to
    grid cells by rule, PlanetStocks and OceanWorld attach to
    the EnvironmentWorld leg. The frozen manifest is verified
    first; only after it passes does the chain seed fixture
    cohorts, via demo.seed_fixture_cohorts() with no arguments,
    before day 1. Seeding writes demo.fixture_cohorts only:
    no registry entry, Town object, county, holder, or
    government is invented, and _union_towns and cw.towns
    stay untouched. assert_cohorts_seeded then asserts on the
    fixture store; the assert stays check-only. Returns
    (world, env, grid, cells, demo) with day 1 ready.

    Earth MarketWorld lane (register 6264/6273): the outer
    world is MarketWorld, whose chain is a strict superset of
    the old EconomyWorld chain, so warehouses stock only via
    market sales; stock creation without a sale is refused.
    Fixture towns are measurement-only; wiring is not
    grandfathering towns; no earth magnitude comes from F5.
    The food layer is named-out: no FoodChainWorld, hunger
    files present=False reason no_food_layer, never 0.0.
    with_market=False builds the parent EconomyWorld chain
    exact (the market-off anchor, restored whole).
    """
    earth_world.verify_manifest(earth_world.manifest())
    grid = earth_seed.generate_earth_grid(str(earth_seed.seed_dir()))
    cells = earth_world.town_cells(grid)
    world: Any = (
        MarketWorld(seed=seed) if with_market
        else EconomyWorld(seed=seed)
    )
    env = _find_in_chain(world, "EnvironmentWorld")
    planet = PlanetStocks(grid)
    ocean = OceanWorld(grid, planet)
    attach_planet_stocks(env, planet)
    attach_ocean(env, ocean)
    # F1 (SE panel D20 harness design Q2): land ice attaches
    # here, between the ocean attach and the fixture-cohort
    # seed, before day 1. Construction also sets
    # planet.land_ice, so OC-2 reads same-day meltwater.
    land_ice = LandIceWorld(grid, planet)
    attach_land_ice(env, land_ice)
    # Lane H (register 6323): disasters attach here, after land
    # ice and before day 1, earth chain only — canonical fixture
    # worlds never attach it. Construction also sets
    # planet.disasters, so formation gates read stress/surge.
    # lane_h_off restores the parent form exact (no attach, no
    # planet.disasters). Events are generated by the layer from
    # grid/planet state; no event or name is preset here.
    if lane_h_off:
        # Lane H2 (register 6325): also suppress the daily
        # summary series, restoring the pre-H parent form exact.
        env._lane_h_off = True
    else:
        disasters = DisasterWorld(grid, planet, ocean=ocean)
        attach_disasters(env, disasters)
    demo = _find_demographics(world)
    _seed_fixture_cohorts_once(demo)
    earth_world.assert_cohorts_seeded(demo.fixture_cohorts)
    return world, env, grid, cells, demo
