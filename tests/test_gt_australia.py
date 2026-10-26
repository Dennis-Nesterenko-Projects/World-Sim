"""Tests for the Australia ground-truth standalone pilot.

Scope discipline: no existing test is modified; no backbone module
is edited by this pilot; CALIB values here are the library-verified
values in vespera/gt_australia.py (their provenance is in the vault,
not re-derived from memory here). Short runs only (15 days) for
suite speed; the 75-day gate is run_gt_australia.py + the gate pilot.
"""

import math
import unittest

from vespera.gt_australia import (
    AU_PAYER_SHARES,
    AU_PROFILE,
    ROLE_TOWNS,
    TOWN_ROLES,
    GT_Australia_World,
)
from vespera.ground_truth_pilot import (
    CountyActivity,
    CountyAudit,
    route_payer_bill,
)


class TestAustraliaProfile(unittest.TestCase):
    def test_local_only_shape_and_disabled_functions(self):
        self.assertEqual(AU_PROFILE.country_code, "AUS")
        self.assertEqual(AU_PROFILE.county_shape, "local_only")
        # Rates (Australian local levy) is live; US property_tax is not.
        self.assertTrue(AU_PROFILE.county_function_live("rates"))
        self.assertFalse(AU_PROFILE.county_function_live("property_tax"))
        # County courts, jails, police are DISABLED at the county layer.
        self.assertFalse(AU_PROFILE.county_function_live("courts"))
        self.assertFalse(AU_PROFILE.county_function_live("jails"))
        self.assertFalse(AU_PROFILE.county_function_live("police"))
        # Roads, waste, libraries, community services are live.
        for fn in ("roads", "waste", "libraries", "community_services"):
            self.assertTrue(AU_PROFILE.county_function_live(fn))

    def test_role_mapping_and_coastal_flag(self):
        self.assertEqual(ROLE_TOWNS["capital"], "Ironbridge")
        self.assertEqual(ROLE_TOWNS["coastal"], "Lakeside")
        self.assertEqual(ROLE_TOWNS["agricultural"], "Harrowfield")
        self.assertEqual(TOWN_ROLES["Lakeside"], "coastal")
        world = GT_Australia_World(seed=20261024)
        self.assertTrue(world.coastal.is_coastal("Lakeside"))
        self.assertFalse(world.coastal.is_coastal("Ironbridge"))
        self.assertFalse(world.coastal.is_coastal("Harrowfield"))
        # The coastal flag is a profile attribute: no port key exists
        # in totals, and no port is claimed anywhere in the pilot.
        self.assertFalse(any("port" in k for k in world.totals()))

    def test_payer_shares_sum_to_one_from_library_components(self):
        total = math.fsum(AU_PAYER_SHARES.values())
        self.assertAlmostEqual(total, 1.0, places=9)
        # Medicare/public (commonwealth + states) dominates private
        # insurance — the structural fact the pilot must exhibit.
        public = AU_PAYER_SHARES["commonwealth"] + AU_PAYER_SHARES["states"]
        self.assertGreater(public, 0.5)
        self.assertLess(AU_PAYER_SHARES["private_insurance"], public)

    def test_payer_routing_balances(self):
        amounts, gap = route_payer_bill(1000.0, AU_PAYER_SHARES)
        self.assertAlmostEqual(math.fsum(amounts.values()), 1000.0, places=6)
        self.assertAlmostEqual(gap, 0.0, places=6)

    def test_county_audit_detects_police_and_permits_roads(self):
        audit = CountyAudit(AU_PROFILE)
        audit.record(CountyActivity(day=1, town="Ironbridge",
                                     function="police", value=10.0))
        audit.record(CountyActivity(day=1, town="Ironbridge",
                                     function="roads", value=20.0))
        divs = audit.divergences()
        self.assertEqual(len(divs), 1)
        self.assertEqual(divs[0].function, "police")


class TestAustraliaPilotRun(unittest.TestCase):
    def test_stage4_hook_state_on_day_1(self):
        world = GT_Australia_World(seed=20261024)
        # The hook field is set before the first step; academia_stage
        # itself is still 0 until the first step applies the hook.
        self.assertEqual(world.cw.academia_start_stage, 4)
        self.assertEqual(world.cw.academia_stage, 0)
        world.step()
        self.assertEqual(world.cw.academia_stage, 4)
        self.assertEqual(world.cw.academia_town, "Ironbridge")
        self.assertEqual(world.cw.academia_students, 600.0)
        self.assertEqual(world.cw.academia_faculty, 60.0)
        self.assertEqual(world.cw.academia_university_id, "uni_ironbridge")

    def test_layer_off_control_15_days(self):
        """Gate §6.3.4 (short-run form): the shadow layer never moves
        a backbone figure. Enabled vs disabled (same stage-4 hook)
        must agree on every base.totals() figure at day 15."""
        on = GT_Australia_World(seed=20261024, layer_enabled=True)
        off = GT_Australia_World(seed=20261024, layer_enabled=False)
        for _ in range(15):
            on.step()
            off.step()
        a, b = on.base.totals(), off.base.totals()
        self.assertEqual(set(a.keys()), set(b.keys()))
        for key in a:
            self.assertEqual(a[key], b[key], f"backbone figure moved: {key}")

    def test_validate_and_shadow_balance_15_days(self):
        world = GT_Australia_World(seed=20261024)
        world.run(15)
        passed, _checks, gaps = world.validate()
        self.assertTrue(passed, f"validation gaps: {gaps}")
        self.assertEqual(world.ledger.balance_gaps(), [])
        # Payer routing covered real bills (hospitals form day 3).
        self.assertGreater(world.payer_billed_total, 0.0)
        self.assertEqual(world.telecom_rebase_status,
                         "NOT_REBASED_CALIB_UNFILLED")

    def test_unfilled_shadows_are_not_computed(self):
        """Superannuation and award-floor shadows have no library
        rate, so no super/award keys or entries may appear."""
        world = GT_Australia_World(seed=20261024)
        world.run(15)
        keys = world.totals().keys()
        self.assertFalse(any("super" in k for k in keys))
        self.assertFalse(any("award" in k for k in keys))
        kinds = {e.kind for e in world.ledger.entries}
        self.assertNotIn("super", kinds)
        self.assertNotIn("award", kinds)

    def test_no_scope_keys(self):
        """No FX, customs, tariff, port, or cross-border key may
        appear in pilot totals."""
        world = GT_Australia_World(seed=20261024)
        world.run(5)
        keys = " ".join(world.totals().keys())
        for forbidden in ("fx", "customs", "tariff", "port",
                          "cross_border", "diplomacy", "smuggling"):
            self.assertNotIn(forbidden, keys)


if __name__ == "__main__":
    unittest.main()
