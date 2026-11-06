"""Targeted tests for the F1 land-ice attach (SE panel D20 harness
design Q2, 6-0).

Serial only, no xdist: the builder reads the shared seed
directory and steps the named chain. Run with
PYTHONHASHSEED=0. No full-suite run belongs to this step.
The daily invariant assert below is the exact expression the
D20 harness reuses verbatim, after each step and outside
timed time; this file asserts it after each stepped day with
no timing involved.
"""

from pathlib import Path

from world_sim.earth_chain import build_earth_chain
from world_sim.land_ice import LandIceWorld


def _invariant_gap(ocean) -> float:
    """Sea-level invariant gap: sea_level_m minus thermal + melt."""
    return abs(
        ocean.sea_level_m
        - (ocean.thermal_sea_level_m + ocean.melt_sea_level_m)
    )


def test_land_ice_attached_before_day_1():
    """LandIceWorld attached to env and planet before day 1."""
    economy, env, _, _, demo = build_earth_chain()
    assert economy.day == 0
    assert isinstance(env.land_ice, LandIceWorld)
    assert env.planet_stocks.land_ice is env.land_ice
    assert env.land_ice.day == 0
    assert len(demo.fixture_cohorts) == 32


def test_stepping_three_days_invariant_within_1e_12():
    """3 days stepped; invariant holds within 1e-12 after each step."""
    economy, env, _, _, _ = build_earth_chain()
    for _ in range(3):
        economy.step()
        assert _invariant_gap(env.ocean) < 1e-12
    assert economy.day == 3
    assert env.land_ice.day == 3


def test_no_commented_out_attach_remains():
    """F1 insertion point holds live code, no commented-out attach."""
    here = Path(__file__).parent.parent / "world_sim"
    src = (here / "earth_chain.py").read_text()
    assert "land_ice = LandIceWorld(grid, planet)" in src
    assert "attach_land_ice(env, land_ice)" in src
    assert "#   land_ice = LandIceWorld(grid, planet)" not in src
    assert "#   attach_land_ice(env, land_ice)" not in src
