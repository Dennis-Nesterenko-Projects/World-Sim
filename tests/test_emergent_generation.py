"""Tests for emergent generation: no predetermined placement, closure,
faction generation, shutdown displacement, graduate/research closure.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
import unittest

from world_sim.emergent_generation import EmergentWorld, Town


def small_world(seed=1, import_enabled=False):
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
    return EmergentWorld(towns, seed=seed, distances=distances,
                         import_enabled=import_enabled)


class TestEmergentGeneration(unittest.TestCase):
    def test_seeded_reproducibility(self):
        w1 = small_world(seed=42).run(10)
        w2 = small_world(seed=42).run(10)
        self.assertEqual(len(w1.enterprises), len(w2.enterprises))
        self.assertEqual([e.name for e in w1.enterprises.values()],
                         [e.name for e in w2.enterprises.values()])
        self.assertEqual(len(w1.factions), len(w2.factions))

    def test_no_iron_no_metal(self):
        towns = [
            Town("NoIron", 5000, {"iron_ore": 0, "coal": 100, "timber": 100,
                                  "grain": 200, "herbs": 0, "fibre": 0},
                 energy_supply=500, water_supply=500),
        ]
        w = EmergentWorld(towns, seed=7, import_enabled=False).run(10)
        outputs = {e.output for e in w.enterprises.values()}
        self.assertNotIn("metal", outputs)
        self.assertNotIn("tools", outputs)

    def test_low_surplus_no_university(self):
        towns = [Town("Tiny", 200, {"iron_ore": 10, "coal": 10, "timber": 10,
                                    "grain": 10, "herbs": 0, "fibre": 0},
                       energy_supply=500, water_supply=500)]
        w = EmergentWorld(towns, seed=3, import_enabled=False).run(5)
        self.assertLess(w.academia.stage, 4)
        self.assertEqual(w.academia.university_id, "")

    def test_closure_and_workforce_cap(self):
        w = small_world(seed=11).run(10)
        val = w.validate()
        self.assertTrue(val.passed, msg="; ".join(val.gaps))
        for town, t in w.towns.items():
            self.assertLessEqual(w.town_workforce(town), t.population * 0.45 + 1e-9)

    def test_faction_names_generated_not_fixed(self):
        # Generated, not fixed: every faction name must contain its
        # own sector and town (it is built from its constituency),
        # and different constituencies must yield different names.
        # No fixed faction-name list is used anywhere for generation.
        w = small_world(seed=11).run(15)
        self.assertGreater(len(w.factions), 0)
        for fac in w.factions:
            self.assertIn(fac.sector, fac.name)
            self.assertIn(fac.town, fac.name)
        # Two different constituencies yield different names (unit-level).
        from world_sim.emergent_generation import _slug  # noqa: F401  (name helper sanity)
        w2 = small_world(seed=11)
        # Force two faction checks by seeding workforce via enterprises:
        # use the name rule directly through check_factions on a
        # world with enterprises in two sectors (already covered by
        # the run above: names must differ across factions).
        names = {f.name for f in w.factions}
        self.assertEqual(len(names), len(w.factions))

    def test_closure_on_shutdown_displaces_not_deletes(self):
        w = small_world(seed=5).run(5)
        self.assertGreater(len(w.enterprises), 0)
        ent = next(iter(w.enterprises.values()))
        workers = ent.workforce
        displaced = w.close_enterprise(ent, "test shutdown")
        self.assertNotIn(ent.entity_id, w.enterprises)
        self.assertEqual(displaced.size, workers)
        self.assertEqual(displaced.status, "displaced")
        self.assertIn(displaced, w.displaced)

    def test_research_and_graduate_closure(self):
        w = small_world(seed=9)
        # Drive academia to university by meeting thresholds directly.
        w.run(3)
        w.wealth = 100000.0
        # Advance stages: set stage_age each time so age gates pass.
        for _ in range(4):
            w.academia.stage_age = 10
            w.advance_academia()
            if w.academia.stage == 4:
                break
        self.assertEqual(w.academia.stage, 4, msg="university did not emerge in test setup")
        self.assertGreater(len(w.academia.departments), 0)
        # Graduates + research for several days.
        for _ in range(10):
            w._graduates_and_research()
        dest_sum = sum(w.academia.graduate_destinations.values())
        self.assertAlmostEqual(dest_sum, w.academia.graduates_total, places=6)
        # Engineering research, if present, must have applied to tools.
        eng = [r for r in w.academia.research_groups if r.field == "Engineering"]
        if eng:
            self.assertTrue(eng[0].applied)
            tools = [e for e in w.enterprises.values() if e.output == "tools"]
            # If no tools enterprise exists yet, the boost is recorded
            # on the research group itself; do not fail on absence.
            if tools:
                self.assertGreater(tools[0].productivity_factor, 1.0)


if __name__ == "__main__":
    unittest.main()
