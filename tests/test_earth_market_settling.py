"""Earth MarketWorld settling (register 6264/6273).

Fixture towns measurement-only; wiring != grandfathering;
no earth magnitude from F5; stock only via sales. Food
named-out absent-not-zero. Serial, PYTHONHASHSEED=0.
"""

from world_sim.earth_chain import build_earth_chain
from world_sim.economy import EconomyWorld
from world_sim.market import MarketWorld


def _chain(world):
    out, seen, cur = [], set(), world
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        out.append(type(cur).__name__)
        cur = getattr(cur, "base", None)
    return out


def test_market_outer_superset_food_named_out():
    world, env, _grid, cells, demo = build_earth_chain()
    assert isinstance(world, MarketWorld)
    chain = _chain(world)
    for name in ("MarketWorld", "EconomyWorld",
                 "EnvironmentWorld", "DemographicsWorld"):
        assert name in chain
    assert "FoodChainWorld" not in chain
    assert "TransportLegWorld" not in chain
    assert world.cw._tc1_market_present is True
    assert not getattr(world.cw, "food_layer_active", False)
    assert len(cells) == 32
    assert len(demo.fixture_cohorts) == 32
    assert world.day == 0 and env.land_ice.day == 0


def test_market_off_parent_form_exact():
    world, env, _grid, _cells, demo = build_earth_chain(
        with_market=False)
    assert isinstance(world, EconomyWorld)
    assert not isinstance(world, MarketWorld)
    assert "MarketWorld" not in _chain(world)
    assert world.cw._tc1_market_present is False
    assert not getattr(world.cw, "food_layer_active", False)
    assert len(demo.fixture_cohorts) == 32
    assert env.land_ice.day == 0


def test_stepping_smoke_market_steps_with_chain():
    world, env, _grid, _cells, _demo = build_earth_chain()
    for _ in range(3):
        world.step()
    assert world.day == 3
    assert env.land_ice.day == 3
    gap = abs(env.ocean.sea_level_m - (
        env.ocean.thermal_sea_level_m
        + env.ocean.melt_sea_level_m))
    assert gap < 1e-12
