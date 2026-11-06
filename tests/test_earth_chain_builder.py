"""Targeted tests for the shared Earth chain builder (F2).

Serial only, no xdist: the builder reads the shared seed
directory and steps the named chain. Run with
PYTHONHASHSEED=0. No full-suite run belongs to this step.
"""

import pytest

from world_sim import earth_world
from world_sim.demographics import INITIAL_SHARES
from world_sim.earth_chain import (
    DoubleSeedError,
    _seed_fixture_cohorts_once,
    build_earth_chain,
)
from world_sim.land_ice import LandIceWorld
from world_sim.ocean import OceanWorld
from world_sim.planet_stocks import PlanetStocks


def test_build_order_manifest_attach_seed_assert():
    """Order: manifest, grid/cells, attach, seed, assert, day 1 ready."""
    earth_world.verify_manifest(earth_world.manifest())
    economy, env, grid, cells, demo = build_earth_chain()
    assert len(cells) == 32
    assert sorted(c.town_name for c in cells) == sorted(earth_world.town_names())
    assert isinstance(env.planet_stocks, PlanetStocks)
    assert isinstance(env.ocean, OceanWorld)
    assert len(demo.fixture_cohorts) == 32
    assert demo._fixture_pinned
    earth_world.assert_cohorts_seeded(demo.fixture_cohorts)
    assert economy.day == 0
    assert economy.seed == 20261024


def test_single_seed_guard_second_attempt_raises_loudly():
    """A second seeding attempt raises DoubleSeedError, never re-seeds."""
    _, _, _, _, demo = build_earth_chain()
    before = {name: tc.total for name, tc in demo.fixture_cohorts.items()}
    with pytest.raises(DoubleSeedError):
        _seed_fixture_cohorts_once(demo)
    after = {name: tc.total for name, tc in demo.fixture_cohorts.items()}
    assert after == before
    with pytest.raises(DoubleSeedError):
        _seed_fixture_cohorts_once(demo)


def test_assert_reads_fixture_store_only():
    """Assert passes on fixture_cohorts, voids on an emptied store."""
    _, _, _, _, demo = build_earth_chain()
    assert len(demo.cohorts) > 0
    assert not any(name in demo.cohorts for name in earth_world.town_names())
    earth_world.assert_cohorts_seeded(demo.fixture_cohorts)
    saved = demo.fixture_cohorts
    demo.fixture_cohorts = {}
    try:
        with pytest.raises(ValueError, match="without seeded cohorts"):
            earth_world.assert_cohorts_seeded(demo.fixture_cohorts)
    finally:
        demo.fixture_cohorts = saved
    earth_world.assert_cohorts_seeded(demo.fixture_cohorts)


def test_land_ice_attached_before_day_1_f2_file():
    """F1 supersedes the F2 thermal-only test: land ice IS attached.

    Deviation for verifier adjudication: this test replaces
    test_thermal_only_no_land_ice_attached in this file, which
    asserted no LandIceWorld anywhere in the chain. F1 attaches
    one before day 1, so the old assertion contradicts the
    build. No other assertion in this file changed.
    """
    economy, env, _, _, demo = build_earth_chain()
    assert isinstance(env.land_ice, LandIceWorld)
    assert economy.day == 0
    assert demo.fixture_cohorts


def test_stepping_smoke_three_days_cohorts_conserve():
    """3 days stepped; fixture totals conserve pinned + births - deaths."""
    economy, _, _, _, demo = build_earth_chain()
    pinned = earth_world.pinned_populations()
    for _ in range(3):
        economy.step()
    assert economy.day == 3
    assert len(demo.fixture_cohorts) == 32
    for name in earth_world.town_names():
        tc = demo.fixture_cohorts[name]
        expected = (
            float(pinned[name]) + tc.births_total - tc.deaths_total
        )
        assert abs(tc.total - expected) <= 1e-6
        assert tc.total > 0
        assert abs(sum(tc.counts.values()) - tc.total) <= 1e-6
    for cohort in INITIAL_SHARES:
        assert all(cohort in tc.counts for tc in demo.fixture_cohorts.values())
