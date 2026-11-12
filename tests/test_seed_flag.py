"""Q8 seed flag: regeneration runs pin seed 20261024.

The demo runner and the canonical world factory previously defaulted to
seed 20260909, so the demo vault regenerated at the wrong seed. The flag
lets a regeneration run pin 20261024 explicitly; the default is the pin.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from runners import run_demo_weather_vault
from world_sim.world_factory import WorldFactory

PINNED_SEED = 20261024
OLD_SEED = 20260909


def test_pinned_seed_is_20261024():
    assert run_demo_weather_vault.WORLD_SEED == PINNED_SEED
    assert WorldFactory().world_seed == PINNED_SEED


def test_seed_flag_defaults_to_pinned_seed():
    assert run_demo_weather_vault.parse_args([]).seed == PINNED_SEED


def test_seed_flag_overrides_default():
    assert run_demo_weather_vault.parse_args(["--seed", str(OLD_SEED)]).seed == OLD_SEED


def test_moving_cloud_cover_is_deterministic_and_seed_dependent():
    region = (4.0, 7.0)
    assert run_demo_weather_vault.moving_cloud_cover(*region, 0, PINNED_SEED) == (
        run_demo_weather_vault.moving_cloud_cover(*region, 0, PINNED_SEED)
    )
    assert run_demo_weather_vault.moving_cloud_cover(*region, 0, PINNED_SEED) != (
        run_demo_weather_vault.moving_cloud_cover(*region, 0, OLD_SEED)
    )


def test_factory_honours_given_seed():
    world = WorldFactory(world_seed=PINNED_SEED).build_demo_world()
    assert world.world_seed == PINNED_SEED
