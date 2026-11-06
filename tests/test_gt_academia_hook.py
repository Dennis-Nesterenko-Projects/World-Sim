"""Tests for the ground-truth academia-start hook (construction.py).

The hook is the ONLY existing-module change in the ground-truth
pilot lane, main-agent approved conditional on the default proof:
with academia_start_stage = 0 (the default) every pre-existing run
is unchanged. A bare wrapper setattr to academia_stage = 4 is
UNSAFE and forbidden: it leaves students, faculty, town, and
university id at defaults, yielding 5.0 graduates from nothing.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
import unittest

from world_sim.bail_prison import BailPrisonWorld
from world_sim.construction import ACADEMIA_SITE, ConstructionWorld
from world_sim.emergent_generation import Town


def make_world(stage=0):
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
                             import_enabled=False, academia_start_stage=stage)


def overlay_entries(world):
    return [e for e in world.timeline if "start overlay" in e.reason]


class TestAcademiaStartHook(unittest.TestCase):
    def test_default_is_zero_and_changes_nothing_on_first_step(self):
        world = make_world()
        self.assertEqual(world.academia_start_stage, 0)
        world.step()
        self.assertEqual(world.academia_stage, 0)
        self.assertEqual(world.academia_students, 0.0)
        self.assertEqual(world.academia_faculty, 0.0)
        self.assertEqual(world.academia_town, "")
        self.assertEqual(world.academia_university_id, "")
        self.assertEqual(overlay_entries(world), [])

    def test_bail_chain_carries_the_default(self):
        # The 75-day byte-identical gate is proved by the gate pilot;
        # this pins the chain default that makes it hold.
        world = BailPrisonWorld(seed=20261024)
        self.assertEqual(world.cw.academia_start_stage, 0)

    def test_invalid_stage_rejected(self):
        for bad in (-1, 5, 99):
            with self.assertRaises(ValueError):
                make_world(stage=bad)

    def test_stage4_day1_state_is_a_real_site_state(self):
        world = make_world(stage=4)
        world.step()
        students, faculty = ACADEMIA_SITE[4][0], ACADEMIA_SITE[4][1]
        self.assertEqual(world.academia_stage, 4)
        self.assertEqual(world.academia_town, TOWN_IRON)  # largest town
        self.assertEqual(world.academia_students, students)
        self.assertEqual(world.academia_faculty, faculty)
        self.assertEqual(world.academia_university_id, f"uni_{TOWN_IRON.lower()}")
        self.assertTrue(world.academia_departments)
        self.assertEqual(len(world.academia_departments),
                         len(world.academia_research))
        self.assertAlmostEqual(
            sum(d.students for d in world.academia_departments), students)
        self.assertAlmostEqual(
            sum(d.faculty for d in world.academia_departments), faculty)
        self.assertTrue(all(r.funding == 5000.0
                            for r in world.academia_research))
        led = world.ledgers[TOWN_IRON]
        self.assertEqual(led.students, students)
        self.assertEqual(led.faculty, faculty)
        # Graduates from a real site state: 600 / 30 = 20.0, NOT the
        # 5.0 floor that a bare setattr would yield.
        self.assertEqual(world.graduates_total, 20.0)
        # Exactly one overlay entry, and no site was ever completed.
        self.assertEqual(len(overlay_entries(world)), 1)
        self.assertFalse(any(s.kind == "academia"
                             for s in world.sites.values()))
        self.assertFalse(any(e.kind == "academia_opened"
                             for e in world.timeline))

    def test_stage4_75_day_graduates_are_coherent(self):
        world = make_world(stage=4)
        for _ in range(75):
            world.step()
        self.assertEqual(world.academia_stage, 4)
        self.assertEqual(world.graduates_total, 20.0 * 75)
        passed = world.validate()
        self.assertTrue(passed.passed)
        self.assertEqual(passed.gaps, [])

    def test_stage1_is_tutoring_only(self):
        world = make_world(stage=1)
        world.step()
        self.assertEqual(world.academia_stage, 1)
        self.assertEqual(world.academia_town, TOWN_IRON)
        self.assertEqual(world.academia_students, 0.0)
        self.assertEqual(world.academia_faculty, 0.0)
        self.assertEqual(world.academia_university_id, "")
        self.assertEqual(world.academia_departments, [])
        self.assertEqual(len(overlay_entries(world)), 1)

    def test_stage2_has_no_university(self):
        world = make_world(stage=2)
        world.step()
        students, faculty = ACADEMIA_SITE[2][0], ACADEMIA_SITE[2][1]
        self.assertEqual(world.academia_stage, 2)
        self.assertEqual(world.academia_students, students)
        self.assertEqual(world.academia_faculty, faculty)
        # Site completion sets a university id only for stage 4.
        self.assertEqual(world.academia_university_id, "")
        self.assertEqual(world.academia_departments, [])

    def test_hook_applies_exactly_once(self):
        world = make_world(stage=4)
        world.step()
        world.step()
        self.assertEqual(world.academia_stage, 4)
        self.assertEqual(len(overlay_entries(world)), 1)
        self.assertEqual(world.graduates_total, 40.0)

    def test_bare_setattr_crashes_without_town(self):
        # Documents WHY the hook exists: this is the forbidden path.
        # With town still "" the graduate ledger lookup KeyErrors
        # and the whole step dies — worse than the proposal's
        # "5.0 graduates from nothing" shorthand.
        world = make_world()
        world.academia_stage = 4  # bare setattr, no state behind it
        with self.assertRaises(KeyError):
            world.step()

    def test_bare_setattr_with_town_yields_graduates_from_nothing(self):
        # Even with the town patched in, a bare setattr still
        # yields the 5.0/day floor from zero students and no
        # university state — the symptom the hook exists to avoid.
        world = make_world()
        world.academia_stage = 4
        world.academia_town = TOWN_IRON
        world.step()
        self.assertEqual(world.graduates_total, 5.0)
        self.assertEqual(world.academia_students, 0.0)
        self.assertEqual(world.academia_university_id, "")

    def test_pre_hook_checkpoint_loads_without_the_new_fields(self):
        # Simulate an old pickle: attributes missing, getattr fallback.
        world = make_world()
        del world.academia_start_stage
        del world._academia_start_applied
        world.step()  # must not crash, must not initialise anything
        self.assertEqual(world.academia_stage, 0)
        self.assertEqual(overlay_entries(world), [])


if __name__ == "__main__":
    unittest.main()
