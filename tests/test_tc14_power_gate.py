"""TC14 closing tests: hard formation gate on grid shortfall.

Panel ruling register 4020-4036 (RULED 2026-11-15 ~18:47 PST):
Q0(a) hard gate in try_form_site on grid delivered/shortfall; Q1 block
iff grid_state[town].shortfall > 0, same-day grid_state, exemptions
mirror the power-factor set; Q2 lantern throttled-only (no demand
term); Q3 cap deleted; Q6 farms gated via the shared helper, Step 6
keeps precedence; Q8 settling check at canonical scale (test 4). Fix-first ruling
register 4037-4049 Q1(a): output "tools" is exempt from the gate
(tool-circularity deadlock break); test 4 asserts the new predicate.
"""
import unittest

from world_sim.construction import (
    CLine, COperation, ConstructionWorld,
)
from world_sim.emergent_generation import Town
from world_sim.neutral_gen import TOWN_GRAIN, TOWN_IRON, TOWN_TIMBER


def make_world():
    towns = [
        Town(TOWN_IRON, 12000,
             {"iron_ore": 400, "coal": 300, "timber": 50, "grain": 30,
              "herbs": 0, "fibre": 20}, water_supply=400),
        Town(TOWN_GRAIN, 9000,
             {"iron_ore": 20, "coal": 20, "timber": 100, "grain": 400,
              "herbs": 20, "fibre": 80}, water_supply=600),
        Town(TOWN_TIMBER, 6000,
             {"iron_ore": 50, "coal": 50, "timber": 300, "grain": 200,
              "herbs": 100, "fibre": 50}, water_supply=400),
    ]
    distances = {(TOWN_IRON, TOWN_GRAIN): 2.0,
                 (TOWN_IRON, TOWN_TIMBER): 3.0,
                 (TOWN_GRAIN, TOWN_TIMBER): 2.0}
    return ConstructionWorld(towns, seed=20261024, distances=distances,
                             import_enabled=False)


def _gen(town, gtype="coal", capacity=20.0):
    return COperation(
        entity_id=f"gen_{town}", name=f"{town} Generator", town=town,
        output="energy", inputs={}, capacity=capacity, workforce=capacity,
        labourers=capacity * 0.7, skilled=capacity * 0.3, price=4.0,
        margin=1.0, sector="Energy", tool_stock=capacity * 0.5,
        tool_required=capacity * 0.5, kind="generator",
        generator_type=gtype, training_factor=1.0, condition=1.0, cash=1000.0)


def _ent(town, capacity=20.0, output="food"):
    return COperation(
        entity_id=f"ent_{town}", name=f"{town} Works", town=town,
        output=output, inputs={"grain": 1.0}, capacity=capacity,
        workforce=capacity, labourers=capacity * 0.7, skilled=capacity * 0.3,
        price=6.0, margin=2.8, sector="Food", tool_stock=capacity * 0.5,
        tool_required=capacity * 0.5, training_factor=1.0)


def _metal(town, capacity=20.0):
    return COperation(
        entity_id=f"metal_{town}", name=f"{town} Metal Works", town=town,
        output="metal", inputs={"iron_ore": 1.0}, capacity=capacity,
        workforce=capacity, labourers=capacity * 0.7, skilled=capacity * 0.3,
        price=10.0, margin=2.0, sector="Metal", tool_stock=capacity * 0.5,
        tool_required=capacity * 0.5, training_factor=1.0)


def shortfall_world():
    """Iron town surplus (hydro gen), grain town in shortfall (ent, no gen)."""
    w = make_world()
    w.operations["gen"] = _gen(TOWN_IRON, gtype="hydro", capacity=25.0)
    w.operations["ent_l"] = _ent(TOWN_GRAIN)
    w._grid_allocate()
    return w


def _energy_lines(w, town=None):
    return [ln for ln in w._blocked_log
            if "energy shortfall" in ln and (town is None or f"in {town} " in ln)]


class TestShortfallGate(unittest.TestCase):
    def test_shortfall_blocks_site_formation(self):
        # (1) shortfall-block fixture pair.
        w = shortfall_world()
        self.assertGreater(w.grid_state[TOWN_GRAIN]["shortfall"], 0.0)
        self.assertEqual(w.grid_state[TOWN_IRON]["shortfall"], 0.0)
        # Surplus town: passes the energy gate (no energy-shortfall line).
        app_iron = w.try_form_site(TOWN_IRON, "food", "test")
        self.assertIsNotNone(app_iron)
        self.assertEqual(_energy_lines(w, TOWN_IRON), [])
        self.assertEqual(w._energy_blocks_total.get(TOWN_IRON, 0), 0)
        # Shortfall town: blocked by the gate, counted once.
        app_grain = w.try_form_site(TOWN_GRAIN, "food", "test")
        self.assertIsNone(app_grain)
        self.assertEqual(len(_energy_lines(w, TOWN_GRAIN)), 1)
        self.assertEqual(w._energy_blocks_total.get(TOWN_GRAIN, 0), 0 + 1)
        self.assertEqual(w._energy_blocks_today.get(TOWN_GRAIN, 0), 1)

    def test_generator_exempt_in_shortfall_town(self):
        # (2) relief path stays ungated: a generator forms in a shortfall town.
        w = shortfall_world()
        self.assertGreater(w.grid_state[TOWN_GRAIN]["shortfall"], 10.0)
        app = w.try_form_generator(TOWN_GRAIN)
        self.assertIsNotNone(app)
        self.assertEqual(_energy_lines(w), [])

    def test_mine_and_distributor_exempt_in_shortfall_town(self):
        # (3) mine + distributor are exempt (power-factor set); no energy block logged.
        w = shortfall_world()
        mine = w.try_form_mine(TOWN_IRON, "iron_ore")
        self.assertIsNotNone(mine)
        dist = w.try_form_distributor(TOWN_GRAIN)
        self.assertIsNotNone(dist)
        self.assertEqual(_energy_lines(w), [])
        self.assertEqual(w._energy_blocks_total, {})

    def test_lantern_no_demand_term(self):
        # (6) demand pins enterprise x 0.5 + pop x 0.001 only: adding a
        # generator (an excluded kind) does not move grid demand, and
        # grid_demand equals the pinned formula exactly.
        from world_sim.construction import ENERGY_PER_UNIT, POP_POWER_PER_CAPITA
        w = make_world()
        w.operations["ent_l"] = _ent(TOWN_GRAIN)
        before = w.grid_demand(TOWN_GRAIN)
        self.assertEqual(before, w.energy_used(TOWN_GRAIN)
                         + w.towns[TOWN_GRAIN].population * POP_POWER_PER_CAPITA)
        w.operations["gen"] = _gen(TOWN_GRAIN, gtype="hydro", capacity=100.0)
        self.assertEqual(w.grid_demand(TOWN_GRAIN), before)
        self.assertEqual(w.energy_used(TOWN_GRAIN), 20.0 * ENERGY_PER_UNIT)

    def test_crossing_day_logged(self):
        # (7) the blocked line carries the day: first-bind day is recorded.
        w = make_world()
        w.day = 61
        w.grid_state[TOWN_GRAIN] = {"shortfall": 5.0, "demand": 10.0,
                                     "delivered": 5.0, "power_factor": 0.75}
        blocked = w._energy_shortfall_block(TOWN_GRAIN, "food")
        self.assertTrue(blocked)
        self.assertTrue(any("day 61:" in ln and "energy shortfall" in ln
                            for ln in w._blocked_log))
        self.assertEqual(w._energy_blocks_today.get(TOWN_GRAIN, 0), 1)

    def test_gate_bite_evidence(self):
        # (9) gate-bite evidence at fixture scale: blocks counted per town,
        # surplus town zero, shortfall town positive.
        w = shortfall_world()
        w.try_form_site(TOWN_GRAIN, "food", "test")
        w.try_form_site(TOWN_GRAIN, "metal", "test")
        w.try_form_site(TOWN_IRON, "food", "test")
        self.assertEqual(w._energy_blocks_total.get(TOWN_GRAIN, 0), 2)
        self.assertEqual(w._energy_blocks_total.get(TOWN_IRON, 0), 0)
        self.assertEqual(len(_energy_lines(w)), 2)

    def test_tools_exempt_in_shortfall_town(self):
        # Fix-first Q1(a) closer: a toolmaker forms in a shortfall
        # town -- the gate exempts output "tools"; food still blocks.
        w = shortfall_world()
        self.assertGreater(w.grid_state[TOWN_GRAIN]["shortfall"], 0.0)
        # A metal supplier must exist for the toolmaker's input (the
        # supplier check runs before the energy gate); seed one in
        # the surplus iron town, as the canonical run has.
        w.operations["metal_iron"] = _metal(TOWN_IRON)
        self.assertFalse(w._energy_shortfall_block(TOWN_GRAIN, "tools"))
        self.assertTrue(w._energy_shortfall_block(TOWN_GRAIN, "food"))
        self.assertEqual(len(_energy_lines(w, TOWN_GRAIN)), 1)
        app = w.try_form_site(TOWN_GRAIN, "tools", "test")
        self.assertIsNotNone(app)
        self.assertEqual(app.output, "tools")
        self.assertEqual([ln for ln in _energy_lines(w, TOWN_GRAIN)
                          if "tools" in ln], [])

    def test_farm_blocked_in_shortfall(self):
        # (10) farms are gated by the same shortfall>0 check (shared helper).
        w = shortfall_world()
        farm_grain = w.try_form_farm(TOWN_GRAIN)
        self.assertIsNone(farm_grain)
        self.assertEqual(len(_energy_lines(w, TOWN_GRAIN)), 1)
        farm_iron = w.try_form_farm(TOWN_IRON)
        self.assertIsNotNone(farm_iron)
        self.assertEqual(_energy_lines(w, TOWN_IRON), [])


class TestCanonicalSettlingCheck(unittest.TestCase):
    def test_canonical_360d_settling_check(self):
        # (4) canonical-scale 360d twin: F5World seed 20261024 +
        # HouseholdCashWorld, day-22 coal event, same shape as
        # runners/run_dist_contracts.py. Q8: no energy-hungry
        # formation on any shortfall day; formation happens on
        # surplus days (gate does not strand everything); generators
        # recover in every town (no deadlock).
        from world_sim.f5_world import F5World
        from world_sim.household_cash import HouseholdCashWorld
        from world_sim.neutral_gen import TOWN_IRON as _IRON
        f5 = F5World(seed=20261024)
        world = HouseholdCashWorld(base=f5)
        # Same pre-loop reads as runners/run_dist_contracts.py, so the
        # run twins the canonical shape exactly.
        fert = f5.fertility
        spine = f5.spine
        _food = spine.food
        _border = spine.border
        _leg = spine.base
        _market = f5.market
        _comp_world = fert._find_obj("CompaniesWorld")
        cw = f5.fertility.cw
        shortfall_days = {t: set() for t in cw.towns}
        first_delivered_day = {}
        for day in range(1, 361):
            if day == 22:
                world.base.fertility.cw.towns[_IRON].resources["coal"] = 100
            world.step()
            for town, st in cw.grid_state.items():
                if st.get("shortfall", 0.0) > 0:
                    shortfall_days[town].add(day)
                if st.get("delivered", 0.0) > 0 and town not in first_delivered_day:
                    first_delivered_day[town] = day
        # No NON-TOOLS enterprise/farm permit was submitted on a
        # shortfall day (fix-first Q1(a): "tools" output is exempt).
        gated = [p for p in cw.permits if p.kind in ("enterprise", "farm")]
        self.assertGreater(len(gated), 0)
        bad = [p for p in gated if p.output != "tools"
               and p.submitted_day in shortfall_days[p.town]]
        self.assertEqual(bad, [])
        # Formation happened on surplus days (not stranded).
        surplus_forms = [p for p in gated
                         if p.submitted_day not in shortfall_days[p.town]]
        self.assertGreater(len(surplus_forms), 0)
        # Gate bit: blocks were logged in at least one town.
        self.assertGreater(sum(cw._energy_blocks_total.values()), 0)
        # Generator recovery: every town has a generator operating.
        for town in cw.towns:
            gens = [o for o in cw.operations.values()
                    if o.town == town and o.kind == "generator"]
            self.assertGreater(len(gens), 0, msg=f"no generator in {town}")
        # Fix-first Q1 settling measurement: delivered > 0 in every
        # town by day 180, pf above the 0.50 floor everywhere at day
        # 360, and tools actually produced (the deadlock break).
        for town in cw.towns:
            self.assertIn(town, first_delivered_day,
                          msg=f"no delivery in {town} by day 360")
            self.assertLessEqual(first_delivered_day[town], 180,
                                 msg=f"first delivery in {town} day "
                                     f"{first_delivered_day[town]}")
            self.assertGreater(cw.grid_state[town].get("power_factor", 0.0),
                               0.50, msg=f"pf not recovered in {town}")
        self.assertGreater(cw.tools_produced_total, 0.0)


if __name__ == "__main__":
    unittest.main()
