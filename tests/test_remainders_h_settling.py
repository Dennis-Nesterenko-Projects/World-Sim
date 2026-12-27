"""Remainders Lane H settling (register 6323): disasters attach
earth chain only. Census @dd640584: canonical layers absent both
seeds; earth probe-attach events 188/188 cells-only loss 0.
Serial, PYTHONHASHSEED=0."""
import pytest

from world_sim.checkpoint import attach_disasters
from world_sim.disasters import KNOWN_KINDS, DisasterWorld, disasters_of
from world_sim.earth_chain import build_earth_chain
from world_sim.environment import EnvironmentWorld


def test_attach_disasters_accessor_and_identity():
    class W:
        pass
    w = W()
    assert disasters_of(w) is None
    sentinel = object()
    assert attach_disasters(w, sentinel) is w
    assert disasters_of(w) is sentinel


def test_earth_chain_attaches_disasters_before_day_1():
    world, env, _grid, _cells, _demo = build_earth_chain()
    assert world.day == 0
    assert isinstance(env.disasters, DisasterWorld)
    assert env.planet_stocks.disasters is env.disasters
    assert env.disasters.day == 0
    assert env.disasters.events == []


def test_lane_h_off_parent_exact_absent():
    world, env, _grid, _cells, _demo = build_earth_chain(lane_h_off=True)
    assert world.day == 0
    assert disasters_of(env) is None
    assert not hasattr(env, "disasters")
    assert getattr(env.planet_stocks, "disasters", None) is None
    # Parent layers still attached.
    assert env.planet_stocks is not None
    assert env.ocean is not None
    assert env.land_ice is not None


def test_earth_chain_steps_disasters_with_layers():
    world, env, _grid, _cells, _demo = build_earth_chain()
    for _ in range(3):
        world.step()
    assert world.day == 3
    assert env.disasters.day == 3
    assert env.planet_stocks.day == 3
    assert env.ocean.day == 3
    assert env.land_ice.day == 3
    assert all(e.kind in KNOWN_KINDS for e in env.disasters.events)
    # Census form: damage cells-only, no town loss leg live.
    assert env.disasters.loss_events == []
    assert env.disasters.output_penalty_by_town == {}


def test_canonical_fixture_env_absent():
    env = EnvironmentWorld(seed=20261024)
    assert disasters_of(env) is None
    assert getattr(env, "planet_stocks", None) is None
    env.step()
    assert disasters_of(env) is None


def test_invented_kind_tamper_rejected():
    _world, env, _grid, _cells, _demo = build_earth_chain()
    before = len(env.disasters.events)
    with pytest.raises(ValueError):
        env.disasters._new_event("invented_kind", day=1)
    assert len(env.disasters.events) == before
