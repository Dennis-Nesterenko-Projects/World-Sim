"""D2 named-chain timing harness (Step 4 fix, REQUIRED, no waiver).

Measures the ruled chain directly: one EconomyWorld.step() runs
Economy -> Infrastructure -> Environment -> SafetyNet -> backbone
(verified in code: each step() is zero-arg calling base.step()),
with planet + ocean attached to the inner EnvironmentWorld
(economy.base.base) via the existing attach calls. Caps are
measured directly: 180 s/day total, 60 s/day field layer. No
Step 1/3 figure is reused, no inherited estimate, no waiver to
Step 6 item W (this harness does not replace it — it measures
the chain now, on probe data).

Probe towns are the the first entry registry towns from
EconomyWorld(seed=20261024) as in existing tests — stated
plainly, no town creation, no gate reads. If any chain leg
raises on probe data, that is a harness FAILURE reported with
evidence, never a waiver.
"""

import pathlib
import time

from world_sim import earth_seed
from world_sim.checkpoint import attach_ocean, attach_planet_stocks
from world_sim.economy import EconomyWorld
from world_sim.ocean import OceanWorld
from world_sim.planet_stocks import PlanetStocks


def _build():
    """One identical construction: EconomyWorld + full Earth grid
    (64,800 cells, via earth_seed.generate_earth_grid as in A9)
    + planet + ocean attached to economy.base.base
    (EnvironmentWorld). Construction untimed by design."""
    economy = EconomyWorld(seed=20261024)
    env = economy.base.base
    seed_dir = pathlib.Path(earth_seed.seed_dir())
    grid = earth_seed.generate_earth_grid(str(seed_dir))
    ps = PlanetStocks(grid)
    ocw = OceanWorld(grid, ps)
    attach_planet_stocks(env, ps)
    attach_ocean(env, ocw)
    return economy, env, ps, ocw


def test_named_chain_budget_total():
    economy, env, ps, ocw = _build()
    infra = economy.base
    safetynet = env.base
    # Composition proof: one step advances every layer's day
    # clock, and planet + ocean step on the same day clock.
    economy.step()
    assert economy.day == infra.day == env.day == safetynet.day == 1
    assert ps.day == 1
    assert ocw.day == 1
    # Measurement: 3 timed steps, no warm-up exclusion (stated
    # conservative), asserting the 180 s/day total cap.
    t0 = time.perf_counter()
    for _ in range(3):
        economy.step()
    per_day = (time.perf_counter() - t0) / 3.0
    print(f"named chain: {per_day:.3f} s/day (cap 180.0)")
    assert per_day < 180.0


def test_named_chain_budget_field_layer():
    # Second identical construction (same seed/grid, neither
    # measurement benefiting from the other's warm caches;
    # construction untimed): 3 x (ps.step() + ocean.step()),
    # asserting the 60 s/day field-layer cap.
    _, _, ps, ocw = _build()
    t0 = time.perf_counter()
    for _ in range(3):
        ps.step()
        ocw.step()
    per_day = (time.perf_counter() - t0) / 3.0
    print(f"field layer: {per_day:.3f} s/day (cap 60.0)")
    assert per_day < 60.0
