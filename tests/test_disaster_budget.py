"""Step 5 named-chain budget test (draft A4, RQ-8 caps).

Mirrors test_named_chain_budget.py (D2 harness) with the
disaster layer attached: total chain < 180 s/day, field layer
(ps.step() + ocean.step() + disasters.step()) < 60 s/day.
Construction untimed; no warm-cache benefit across the two
measurements (separate constructions, as in D2).
"""

import pathlib
import time

from vespera import earth_seed
from vespera.checkpoint import (
    attach_ocean, attach_planet_stocks)
from vespera.disasters import DisasterWorld, disasters_of
from vespera.economy import EconomyWorld
from vespera.ocean import OceanWorld
from vespera.planet_stocks import PlanetStocks


def _build():
    """EconomyWorld + full Earth grid + planet + ocean +
    disasters attached to economy.base.base (EnvironmentWorld).
    Construction untimed by design."""
    economy = EconomyWorld(seed=20261024)
    env = economy.base.base
    seed_dir = pathlib.Path(earth_seed.seed_dir())
    grid = earth_seed.generate_earth_grid(str(seed_dir))
    ps = PlanetStocks(grid)
    ocw = OceanWorld(grid, ps)
    dis = DisasterWorld(grid, ps, ocean=ocw)
    attach_planet_stocks(env, ps)
    attach_ocean(env, ocw)
    env.disasters = dis
    return economy, env, ps, ocw, dis


def test_disaster_chain_budget_total():
    economy, env, ps, ocw, dis = _build()
    infra = economy.base
    safetynet = env.base
    economy.step()
    assert economy.day == infra.day == env.day == safetynet.day == 1
    assert ps.day == 1
    assert ocw.day == 1
    assert dis.day == 1
    assert disasters_of(env) is dis
    t0 = time.perf_counter()
    for _ in range(3):
        economy.step()
    per_day = (time.perf_counter() - t0) / 3.0
    print(f"named chain with disasters: {per_day:.3f} s/day (cap 180.0)")
    assert per_day < 180.0


def test_disaster_chain_budget_field_layer():
    _, _, ps, ocw, dis = _build()
    t0 = time.perf_counter()
    for _ in range(3):
        ps.step()
        ocw.step()
        dis.step()
    per_day = (time.perf_counter() - t0) / 3.0
    print(f"field layer with disasters: {per_day:.3f} s/day (cap 60.0)")
    assert per_day < 60.0
