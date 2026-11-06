"""Tests for the optimisation Tier A permits index (construction.py).

Pure-engineering gate: the index must return exactly what the old
full scans returned, including the review formula
review = 1 + pending_town // 4 that sets decision_day, at every
pending-count boundary (multiples of 4).  No rule, price, or
decision is changed by the index.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
import pickle
import unittest

from world_sim.construction import ConstructionWorld
from world_sim.emergent_generation import Town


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


def full_scan(w):
    """Recompute every indexed count from the permits list."""
    town, tok, tk, kind, trk, line = {}, {}, {}, {}, {}, {}
    for a in w.permits:
        if a.status in ("pending", "delayed"):
            town[a.town] = town.get(a.town, 0) + 1
            tok[(a.town, a.output, a.kind)] = tok.get((a.town, a.output, a.kind), 0) + 1
            tk[(a.town, a.kind)] = tk.get((a.town, a.kind), 0) + 1
            kind[a.kind] = kind.get(a.kind, 0) + 1
            trk[(a.town, a.resource, a.kind)] = trk.get((a.town, a.resource, a.kind), 0) + 1
            if a.kind == "power_line":
                line[(a.source_town, a.dest_town)] = line.get((a.source_town, a.dest_town), 0) + 1
    return town, tok, tk, kind, trk, line


def indexed(w):
    strip = lambda d: {k: v for k, v in d.items() if v != 0}
    w._permits_sync()
    return (strip(w._permit_pending_town),
            strip(w._permit_pending_town_output_kind),
            strip(w._permit_pending_town_kind),
            strip(w._permit_pending_kind),
            strip(w._permit_pending_town_resource_kind),
            strip(w._permit_pending_line))


class TestPermitsIndex(unittest.TestCase):
    def test_review_formula_at_every_boundary(self):
        """Apply 13 permits (pending 0..12, crossing //4 boundaries
        at 4, 8, 12): each review must be 1 + pending_before // 4,
        each decision_day day + review, and every index count must
        equal the full scan after every application."""
        w = make_world()
        for i in range(13):
            pending_before = sum(1 for a in w.permits
                                 if a.town == TOWN_IRON
                                 and a.status in ("pending", "delayed"))
            app = w._apply_for_permit(
                TOWN_IRON, f"good{i}", {}, 6.0, 2.0, "Food", {},
                10.0, 10.0, "enterprise", "", "boundary test")
            self.assertIsNotNone(app)
            self.assertEqual(app.review_days, 1 + pending_before // 4)
            self.assertEqual(app.decision_day, w.day + app.review_days)
            self.assertEqual(indexed(w), full_scan(w))

    def test_counts_by_kind_resource_and_line(self):
        w = make_world()
        w._apply_for_permit(TOWN_IRON, "energy", {}, 6.0, 2.0, "Energy", {},
                            20.0, 20.0, "generator", "coal", "gen test")
        w._apply_for_permit(TOWN_GRAIN, "iron_ore", {}, 2.0, -0.2, "Mine", {},
                            10.0, 10.0, "mine", "iron_ore", "mine test")
        w._apply_for_permit(TOWN_GRAIN, "power_line", {}, 6.0, 2.0, "Energy", {},
                            10.0, 10.0, "power_line", "", "line test",
                            source_town=TOWN_IRON, dest_town=TOWN_GRAIN)
        w._apply_for_permit(TOWN_TIMBER, "academia", {}, 0.0, 0.0, "Academia", {},
                            10.0, 10.0, "academia", "", "academia test")
        self.assertEqual(indexed(w), full_scan(w))
        self.assertEqual(w._pending_town_kind(TOWN_IRON, "generator"), 1)
        self.assertEqual(w._pending_town_resource_kind(TOWN_GRAIN, "iron_ore", "mine"), 1)
        self.assertEqual(w._pending_line(TOWN_IRON, TOWN_GRAIN), 1)
        self.assertEqual(w._pending_line(TOWN_GRAIN, TOWN_IRON), 0)
        self.assertEqual(w._pending_kind("academia"), 1)

    def test_status_transitions_and_reversal(self):
        """A decision leaves the pending counts; a court-style
        reinstatement (denied -> pending via the setter) re-enters
        them.  Pending <-> delayed moves no count."""
        w = make_world()
        app = w._apply_for_permit(TOWN_IRON, "food", {"grain": 1.0}, 6.0, 2.8,
                                  "Food", {}, 25.0, 25.0, "enterprise", "", "test")
        self.assertEqual(w._pending_town(TOWN_IRON), 1)
        w._set_permit_status(app, "delayed")
        self.assertEqual(w._pending_town(TOWN_IRON), 1)
        w._set_permit_status(app, "denied")
        self.assertEqual(w._pending_town(TOWN_IRON), 0)
        self.assertEqual(indexed(w), full_scan(w))
        w._set_permit_status(app, "pending")
        self.assertEqual(w._pending_town(TOWN_IRON), 1)
        self.assertEqual(w._permit_by_id_lookup(app.entity_id), app)
        self.assertEqual(indexed(w), full_scan(w))

    def test_direct_append_sync_and_by_id(self):
        """Tests append directly to permits (as existing tests do):
        the next guard call must rebuild from the length change,
        including an app whose status was set before appending."""
        from world_sim.construction import PermitApplication
        w = make_world()
        app = PermitApplication(
            entity_id="permit_direct", town=TOWN_GRAIN, output="food", kind="enterprise",
            resource="", sector="Food", capacity=25.0, workforce=25.0,
            inputs={}, price=6.0, margin=2.8, suppliers={}, reason="direct",
            applicant_sector="Food", applicant_origin=TOWN_GRAIN,
            submitted_day=0, review_days=2, decision_day=2, status="denied",
            denied_day=0)
        w.permits.append(app)
        self.assertEqual(w._pending_town(TOWN_GRAIN), 0)
        self.assertEqual(w._permit_by_id_lookup("permit_direct"), app)
        self.assertIsNone(w._permit_by_id_lookup("permit_nope"))
        self.assertEqual(indexed(w), full_scan(w))

    def test_preindex_checkpoint_rebuild(self):
        """A world whose index attributes are missing (as after
        unpickling a pre-index checkpoint) rebuilds on first use."""
        w = make_world()
        for i in range(5):
            w._apply_for_permit(TOWN_IRON, f"good{i}", {}, 6.0, 2.0, "Food", {},
                                10.0, 10.0, "enterprise", "", "preindex test")
        blob = pickle.dumps(w)
        w2 = pickle.loads(blob)
        for attr in ("_permit_by_id", "_permit_pending_town",
                     "_permit_pending_town_output_kind", "_permit_pending_town_kind",
                     "_permit_pending_kind", "_permit_pending_town_resource_kind",
                     "_permit_pending_line", "_permit_index_len"):
            delattr(w2, attr)
        self.assertEqual(w2._pending_town(TOWN_IRON), 5)
        self.assertEqual(indexed(w2), full_scan(w2))
        self.assertEqual(w2._permit_index_len, len(w2.permits))

    def test_validate_self_check_and_short_run(self):
        """Direct ConstructionWorld validate() runs the index
        self-check: no divergence gap after a short live run."""
        w = make_world()
        w.materials_stock = {"lumber": 10000.0, "metal": 10000.0,
                             "housing_material": 10000.0, "tools": 10000.0}
        w.capital = 1000000.0
        for _ in range(30):
            w.step()
        self.assertEqual(indexed(w), full_scan(w))
        report = w.validate()
        self.assertNotIn("permits index diverged from full-scan recomputation", report.gaps)
        self.assertNotIn("permits by-id index diverged from permits list", report.gaps)
        self.assertTrue(any(c.startswith("permits index:") for c in report.checks))


if __name__ == "__main__":
    unittest.main()
