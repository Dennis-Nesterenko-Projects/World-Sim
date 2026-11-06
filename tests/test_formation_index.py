"""Tests for the optimisation Tier A item 4 formation-phase index
and grid-allocation fusion (world_sim/construction.py).

Pure engineering: the phase-scoped index and the fused passes must
return exactly what the live scans returned.  The 75-day gate pilot
(full JSON diff vs a clean pre-index worktree) is the end-to-end
proof; these tests pin the pieces: index == live scan, the index is
discarded at phase end and rebuilt identically next phase, grid
demand from the fused pass == live grid_demand, allocation ratios
from the fused pass == ratios from the live helpers, and worlds
unpickled from pre-index checkpoints (no _formation_ctx attribute)
fall back to the live scans.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
import pickle
import unittest

from world_sim.construction import ConstructionWorld
from world_sim.emergent_generation import RESOURCE_PRICES, TRANSFORMS, Town


def make_world():
    towns = [
        Town(TOWN_IRON, 12000,
             {"iron_ore": 400, "coal": 300, "timber": 50, "grain": 30,
              "herbs": 0, "fibre": 20}, energy_supply=600, water_supply=400),
        Town(TOWN_GRAIN, 9000,
             {"iron_ore": 20, "coal": 20, "timber": 100, "grain": 400,
              "herbs": 20, "fibre": 80}, energy_supply=500, water_supply=600),
        Town(TOWN_TIMBER, 6000,
             {"iron_ore": 50, "coal": 50, "timber": 300, "grain": 200,
              "herbs": 100, "fibre": 50}, energy_supply=400, water_supply=400),
    ]
    distances = {(TOWN_IRON, TOWN_GRAIN): 2.0,
                 (TOWN_IRON, TOWN_TIMBER): 3.0,
                 (TOWN_GRAIN, TOWN_TIMBER): 2.0}
    return ConstructionWorld(towns, seed=20261024, distances=distances,
                             import_enabled=False)


def live_snapshot(w):
    """Every value the formation helpers read, via the live scans
    (index absent)."""
    snap = {"supplier": {}, "demand": {}, "supply": {}, "mine": {},
            "energy": {}, "water": {}, "grid": {}}
    items = set(RESOURCE_PRICES)
    for out, (inputs, _p, _s) in TRANSFORMS.items():
        items.update(inputs)
    for town in w.towns:
        for item in sorted(items):
            snap["supplier"][(item, town)] = w.find_supplier(item, town)
        snap["energy"][town] = w.energy_used(town)
        snap["water"][town] = w.water_used(town)
        snap["grid"][town] = w.grid_demand(town)
    for r in RESOURCE_PRICES:
        snap["demand"][r] = w._resource_demand(r)
        snap["supply"][r] = w._resource_supply(r)
        snap["mine"][r] = w._mine_supply(r)
    return snap


def ctx_snapshot(w):
    snap = {"supplier": {}, "demand": {}, "supply": {}, "mine": {},
            "energy": {}, "water": {}, "grid": {}}
    items = set(RESOURCE_PRICES)
    for out, (inputs, _p, _s) in TRANSFORMS.items():
        items.update(inputs)
    for town in w.towns:
        for item in sorted(items):
            snap["supplier"][(item, town)] = w.find_supplier(item, town)
        snap["energy"][town] = w.energy_used(town)
        snap["water"][town] = w.water_used(town)
        snap["grid"][town] = w.grid_demand(town)
    for r in RESOURCE_PRICES:
        snap["demand"][r] = w._resource_demand(r)
        snap["supply"][r] = w._resource_supply(r)
        snap["mine"][r] = w._mine_supply(r)
    return snap


class TestFormationIndex(unittest.TestCase):
    def test_ctx_matches_live_scans(self):
        w = make_world()
        w.run(30)
        self.assertIsNone(w._formation_ctx)
        live = live_snapshot(w)
        w._build_formation_ctx()
        try:
            self.assertEqual(ctx_snapshot(w), live)
        finally:
            w._formation_ctx = None

    def test_ctx_discarded_after_step_and_rebuilt_identical(self):
        w = make_world()
        w.run(10)
        w.step()
        self.assertIsNone(w._formation_ctx)
        w._build_formation_ctx()
        try:
            # Two builds with no step in between must agree.
            second = ctx_snapshot(w)
        finally:
            w._formation_ctx = None
        w._build_formation_ctx()
        try:
            self.assertEqual(ctx_snapshot(w), second)
        finally:
            w._formation_ctx = None

    def test_grid_allocate_demand_matches_live_grid_demand(self):
        w = make_world()
        w.run(30)
        # _grid_allocate writes grid_state from its fused pass;
        # live grid_demand (ctx is None here) is the independent
        # computation it must match exactly.
        w._grid_allocate()
        for town in w.towns:
            self.assertEqual(w.grid_state[town]["demand"], w.grid_demand(town))

    def test_allocation_ratios_match_live_helpers(self):
        from world_sim.construction import STARVED_RATIO
        w = make_world()
        w.run(20)
        # Brute-force ratios from the live helpers, before the call.
        expected = {}
        for r in RESOURCE_PRICES:
            demand = w._resource_demand(r)
            supply = w._resource_supply(r)
            expected[r] = 1.0 if demand <= 0 else min(1.0, supply / demand)
        before = {oid: op.starved_days for oid, op in w.operations.items()}
        w._allocation_and_closures()
        for oid, days in before.items():
            if oid not in w.operations:
                continue  # closed by the call; ratio path not observable
            op = w.operations[oid]
            direct = [r for r in op.inputs if r in RESOURCE_PRICES]
            if not direct:
                self.assertEqual(op.starved_days, days)
                continue
            ratio = min(expected[r] for r in direct)
            if ratio < STARVED_RATIO:
                self.assertEqual(op.starved_days, days + 1)
            else:
                self.assertEqual(op.starved_days, 0)

    def test_pre_index_checkpoint_fallback(self):
        w = make_world()
        w.run(5)
        blob = pickle.dumps(w)
        w2 = pickle.loads(blob)
        del w2._formation_ctx  # simulate a pre-index checkpoint
        # Live scans work without the attribute, and a step
        # rebuilds/discards the index normally.
        self.assertIsNotNone(w2.find_supplier("iron_ore", TOWN_IRON))
        w2.step()
        self.assertIsNone(getattr(w2, "_formation_ctx", None))
        self.assertEqual(w2.validate().passed, True)

    def test_validate_flags_leaked_formation_ctx(self):
        w = make_world()
        w.run(5)
        w._build_formation_ctx()
        gaps = w.validate().gaps
        self.assertIn("formation index leaked outside formation phase", gaps)
        w._formation_ctx = None
        self.assertEqual(w.validate().passed, True)


if __name__ == "__main__":
    unittest.main()
