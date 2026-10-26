"""Tests for the Canada ground-truth standalone pilot.

New tests only; no existing test is modified. Short runs (<= 20
days) keep the suite fast; the 75-day gates are proved by
run_gt_canada.py, not by these tests.
"""

import unittest

from vespera.gt_canada import (
    CALIB_PROVENANCE,
    CANADA_CALIB_REFS,
    PAYER_SHARES,
    ROLE_TOWNS,
    GT_Canada_World,
)
from vespera.ground_truth_pilot import (
    CountyActivity,
    route_payer_bill,
    validate_shares,
)


class TestCanadaProfile(unittest.TestCase):
    def test_thin_shell_profile(self):
        w = GT_Canada_World(seed=20261024)
        self.assertEqual(w.profile.country_code, "CAN")
        self.assertEqual(w.profile.county_shape, "thin_shell")
        self.assertEqual(w.profile.live_county_functions,
                         ("water", "waste", "transit"))
        self.assertFalse(w.profile.county_function_live("courts"))
        self.assertFalse(w.profile.county_function_live("jails"))
        self.assertFalse(w.profile.county_function_live("police"))
        self.assertEqual(w.profile.coastal_town, "coastal")

    def test_role_towns_and_coastal_flag(self):
        w = GT_Canada_World(seed=20261024)
        self.assertEqual(ROLE_TOWNS["capital"], "Ironbridge")
        self.assertEqual(ROLE_TOWNS["coastal"], "Lakeside")
        self.assertEqual(ROLE_TOWNS["agricultural"], "Harrowfield")
        self.assertTrue(w.coastal.is_coastal("Lakeside"))
        self.assertFalse(w.coastal.is_coastal("Ironbridge"))
        self.assertFalse(w.coastal.is_coastal("Harrowfield"))

    def test_calib_refs_cover_spec_placeholders(self):
        # Every Canada placeholder in spec §8 is referenced, and
        # every provenance entry names a real placeholder.
        self.assertIn("CALIB:CA-payer-shares", CANADA_CALIB_REFS)
        self.assertIn("CALIB:CA-deposit-cap", CANADA_CALIB_REFS)
        self.assertIn("CALIB:CA-connected-share", CANADA_CALIB_REFS)
        self.assertIn("CALIB:telecom-rebase-formula", CANADA_CALIB_REFS)
        self.assertEqual(len(CANADA_CALIB_REFS), len(CALIB_PROVENANCE))
        unfilled = {e["placeholder"] for e in CALIB_PROVENANCE
                    if e["status"].startswith("UNFILLED")}
        # Unfilled on purpose, never silently dropped.
        self.assertIn("CALIB:CA-deposit-cap", unfilled)
        self.assertIn("CALIB:CA-connected-share", unfilled)
        self.assertIn("CALIB:telecom-rebase-formula", unfilled)

    def test_payer_shares_balance(self):
        validate_shares(PAYER_SHARES)
        amounts, gap = route_payer_bill(1000.0, PAYER_SHARES)
        self.assertAlmostEqual(amounts["provincial_plan"], 896.0, places=6)
        self.assertAlmostEqual(amounts["residual_other"], 104.0, places=6)
        self.assertAlmostEqual(gap, 0.0, places=6)


class TestCanadaLayer(unittest.TestCase):
    def test_hook_applies_stage_4_not_bare_setattr(self):
        w = GT_Canada_World(seed=20261024)
        self.assertEqual(w.base.cw.academia_start_stage, 4)
        w.step()
        self.assertEqual(w.cw.academia_stage, 4)
        self.assertEqual(w.cw.academia_town, "Ironbridge")
        self.assertEqual(w.cw.academia_students, 600.0)
        self.assertEqual(w.cw.academia_faculty, 60.0)
        self.assertEqual(w.cw.academia_university_id, "uni_ironbridge")

    def test_layer_disabled_is_bail_prison(self):
        w = GT_Canada_World(seed=20261024, layer_enabled=False,
                            overlay_enabled=False)
        self.assertEqual(w.base.cw.academia_start_stage, 0)
        w.step()
        self.assertEqual(w.cw.academia_stage, 0)
        self.assertEqual(w.ledger.entries, [])

    def test_shadow_off_control_exact_short_run(self):
        # Shadow off, overlay ON: backbone must match exactly.
        # The overlay is a stated backbone change, tested
        # separately (see the 75-day gate script), not hidden
        # behind the shadow control.
        on = GT_Canada_World(seed=20261024, layer_enabled=True,
                             overlay_enabled=True)
        off = GT_Canada_World(seed=20261024, layer_enabled=False,
                              overlay_enabled=True)
        for _ in range(20):
            on.step()
            off.step()
        on_tot, off_tot = on.totals(), off.totals()
        for key in off_tot:
            if key.startswith("gtca_"):
                continue
            self.assertEqual(on_tot[key], off_tot[key],
                             f"backbone key moved by shadow layer: {key}")
        self.assertEqual(off.ledger.entries, [])

    def test_shadow_balances_after_steps(self):
        w = GT_Canada_World(seed=20261024)
        for _ in range(20):
            w.step()
        self.assertEqual(w.ledger.balance_gaps(), [])
        tot = w.totals()
        self.assertAlmostEqual(
            tot["gtca_payer_provincial"] + tot["gtca_payer_residual"],
            tot["gtca_payer_billed"], places=6)

    def test_county_audit_records_county_scoped_only(self):
        w = GT_Canada_World(seed=20261024)
        # A synthetic county-scoped court IS a divergence; a
        # town-scoped one is never recorded by the audit.
        w.audit.record(CountyActivity(
            day=1, town="Ironbridge", function="courts", value=1.0,
            note="synthetic county-scoped court"))
        count, _total, by = w.audit.summary()
        self.assertEqual(count, 1)
        self.assertEqual(by["courts"], 1.0)
        for _ in range(5):
            w.step()
        # The live scan found no further county-scoped activity.
        count2, _, _ = w.audit.summary()
        self.assertEqual(count2, 1)

    def test_repeat_run_reproduces(self):
        a = GT_Canada_World(seed=20261024)
        b = GT_Canada_World(seed=20261024)
        for _ in range(10):
            a.step()
            b.step()
        self.assertEqual(a.totals(), b.totals())


if __name__ == "__main__":
    unittest.main()
