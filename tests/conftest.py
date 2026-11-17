"""Shared fixtures for the TC14 seventh-fix re-scoped tests.

canonical360: the 360-day canonical world -- F5World(seed=20261024)
over HouseholdCashWorld, day-22 iron-town coal event -- the same
construction as runners/run_dist_contracts.py and t14-settling7.py.
Session-scoped: built once per pytest invocation and shared read-only
by the contracts, netting and pin-2 re-scopes (seventh fix-first
Q1(c)/(d), register 4145-4160). Tests using it must not mutate the
world.
"""
import pytest

from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.neutral_gen import TOWN_IRON


@pytest.fixture(scope="session")
def canonical360():
    f5 = F5World(seed=20261024)
    world = HouseholdCashWorld(base=f5)
    for day in range(1, 361):
        if day == 22:
            world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
        world.step()
    # Return f5, not world: the re-scoped tests read canonical360.market
    # and canonical360.fertility, which the HouseholdCashWorld does not
    # expose (it holds the market as ._market). f5 IS the stepped base
    # (world steps f5), so f5.market is the live canonical market.
    return f5
