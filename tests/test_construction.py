"""Tests for the construction loop + permit layer (world_sim/construction.py).

The old generator (emergent_generation) is left intact.  NOTE on
updated tests: try_form_site() no longer returns a site directly --
since the permit layer, it returns a PermitApplication, and no site
starts until approval.  The tests below were updated deliberately
for that semantics change: they approve pending permits first,
then check construction.  Permit-required-before-building is
itself tested in test_permit_required_before_building.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
import unittest

from world_sim.construction import (
    CFacility, CFaction, CLine, COperation, ConstructionWorld, PermitApplication,
    _duration_for, facility_can_hold,
)
from world_sim.emergent_generation import Town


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


def stock_up(world):
    # Capital-pool replacement: no pool to seed (the government
    # backstop is uncapped).
    # Lumber+metal warehouse lane: the site draw for lumber/metal
    # buys from a warehouse facility, not the pool. A bare
    # ConstructionWorld has no market/companies, so stock the
    # facility directly (ample stock + capacity); the pending sale
    # never settles here, which is fine -- the tests assert site
    # progress / opening, i.e. the draw itself.
    for _town in list(world.towns):
        _fac = CFacility(
            entity_id=f"test_wh_{_town}", town=_town, kind="warehouse",
            owner_id="company_test", owner_kind="company",
            # Panel #3 Q2: seed tools too -- the site stall check
            # reads warehouse tools stock (construction.py:4178-4179)
            # and the pool path is deleted, so a tools-less facility
            # stalls every site forever. TC7: seed housing_material
            # too -- sites draw housing from the warehouse like
            # lumber/metal/tools, and the pool path is deleted.
            capacity={"lumber": 10000.0, "metal": 10000.0, "tools": 10000.0,
                      "housing_material": 10000.0},
            stock={"lumber": 10000.0, "metal": 10000.0, "tools": 10000.0,
                   "housing_material": 10000.0},
            provisions={"covered", "dry"}, formed_day=0,
            status="operating")
        world.facilities[_fac.entity_id] = _fac


def approve_pending(world):
    """Advance the world day to each pending permit's decision day
    and process it, following delays (max 2) through to a decision.
    Returns the first site created, if any."""
    for app in list(world.permits):
        while app.status in ("pending", "delayed"):
            world.day = max(world.day, app.decision_day)
            world._process_permits()
            if app.delay_count > 2:
                break
    sites = list(world.sites.values())
    return sites[0] if sites else None


def make_app(world, output="food", sector="Food", town=TOWN_IRON,
             margin=2.8, capacity=25.0, workforce=25.0, kind="enterprise"):
    return PermitApplication(
        entity_id="permit_test", town=town, output=output, kind=kind,
        resource="", sector=sector, capacity=capacity, workforce=workforce,
        inputs={"grain": 1.0} if output == "food" else {},
        price=6.0, margin=margin, suppliers={}, reason="test",
        applicant_sector=sector, applicant_origin=town,
        submitted_day=world.day, review_days=2, decision_day=world.day + 2)


class TestConstruction(unittest.TestCase):
    def test_site_first_no_instant_open(self):
        w = make_world()
        app = w.try_form_site(TOWN_IRON, "food", "test")
        self.assertIsNotNone(app)
        # Permit first: no site, no operation yet.
        self.assertEqual(len(w.sites), 0)
        self.assertEqual(len(w.operations), 0)
        site = approve_pending(w)
        self.assertIsNotNone(site)
        self.assertGreater(site.duration, 0)
        self.assertGreater(sum(site.materials_required.values()), 0)
        self.assertGreater(site.capital_cost, 0)

    def test_open_only_after_inputs_labour_capital_duration(self):
        w = make_world()
        w.try_form_site(TOWN_IRON, "food", "test")
        site = approve_pending(w)
        self.assertIsNotNone(site)
        stock_up(w)
        for _ in range(site.duration):
            w._advance_sites()
        self.assertEqual(len(w.sites), 0)
        self.assertEqual(len(w.operations), 1)
        op = next(iter(w.operations.values()))
        self.assertEqual(op.town, TOWN_IRON)
        self.assertGreater(op.tool_stock, 0)

    def test_stall_and_resume(self):
        w = make_world()
        w.try_form_site(TOWN_IRON, "food", "test")
        site = approve_pending(w)
        self.assertIsNotNone(site)
        w._advance_sites()
        self.assertEqual(site.progress, 0)
        self.assertGreaterEqual(site.stalled_days, 1)
        self.assertEqual(len(w.operations), 0)
        stock_up(w)
        w._advance_sites()
        self.assertEqual(site.progress, 1)

    def test_tool_stock_zero_falls_and_replenishment_recovers(self):
        w = make_world()
        op = COperation(
            entity_id="ent_test", name="Test Works", town=TOWN_IRON,
            output="food", inputs={"grain": 1.0}, capacity=25.0,
            workforce=25.0, labourers=17.5, skilled=7.5, price=6.0,
            margin=2.8, sector="Food", tool_stock=0.0, tool_required=12.5)
        self.assertEqual(op.tool_factor, 0.50)
        op.tool_stock = 12.5
        self.assertEqual(op.tool_factor, 1.0)
        w.operations[op.entity_id] = op
        w.ledgers[TOWN_IRON].employed_lab = 17.5
        w.ledgers[TOWN_IRON].employed_skilled = 7.5
        op.tool_stock = 0.0
        w.step()
        self.assertEqual(op.tool_factor, 0.50)
        # TC1: post-fix the pool draw is deleted -- replenishment
        # routes through the market, so a bare construction world
        # (no market attached) does NOT replenish.
        w.step()
        self.assertEqual(op.tool_stock, 0.0)
        self.assertEqual(op.tool_factor, 0.50)
        self.assertEqual(w.tools_replenished_total, 0.0)
        self.assertFalse(hasattr(w, "tools_pool_draw_total"))
        # Capital-pool replacement: under the pre-fix control the
        # old pool draw cannot run (the pool is deleted), so the
        # operation does NOT replenish and the factor stays down.
        w._tc1_pre_fix_control = True
        w.step()
        self.assertEqual(op.tool_stock, 0.0)
        self.assertEqual(op.tool_factor, 0.50)

    def test_bootstrap_first_toolmaker(self):
        w = make_world()
        metal = COperation(
            entity_id="ent_metal", name="Metal Works", town=TOWN_IRON,
            output="metal", inputs={"iron_ore": 1.0, "coal": 1.0},
            capacity=25.0, workforce=25.0, labourers=17.5, skilled=7.5,
            price=8.0, margin=2.0, sector="Metal", tool_stock=12.5,
            tool_required=12.5)
        w.operations[metal.entity_id] = metal
        w.try_form_site(TOWN_IRON, "tools", "test")
        site = approve_pending(w)
        self.assertIsNotNone(site)
        self.assertEqual(site.tools_required, 0.0)
        stock_up(w)
        for _ in range(site.duration):
            w._advance_sites()
        self.assertEqual(len(w.operations), 2)
        toolmaker = [o for o in w.operations.values() if o.output == "tools"][0]
        self.assertEqual(toolmaker.tool_stock, 5.0)
        self.assertEqual(toolmaker.training_factor, 0.75)

    def test_workers_drawn_from_pool_displaced_first(self):
        w = make_world()
        led = w.ledgers[TOWN_IRON]
        led.displaced_lab = 10.0
        led.displaced_skilled = 5.0
        w.try_form_site(TOWN_IRON, "food", "test")
        approve_pending(w)
        self.assertEqual(led.displaced_lab, 0.0)
        self.assertEqual(led.displaced_skilled, 0.0)
        self.assertGreater(led.construction_lab, 0)
        self.assertGreater(led.construction_skilled, 0)
        total = (led.employed_lab + led.employed_skilled
                 + led.construction_lab + led.construction_skilled)
        self.assertLessEqual(total, led.labour_pool + 1e-9)

    def test_academia_site_consumes_and_draws_population(self):
        w = make_world()
        w.academia_stage = 1
        w.academia_stage_age = 10
        w.academia_town = TOWN_IRON
        stock_up(w)
        w._advance_academia()
        # Permit, not site yet.
        self.assertEqual(len([s for s in w.sites.values() if s.kind == "academia"]), 0)
        site = approve_pending(w)
        self.assertIsNotNone(site)
        self.assertEqual(site.academia_stage, 2)
        self.assertGreater(sum(site.materials_required.values()), 0)
        # Capital-pool replacement: the academia site opens
        # under the build (government sponsor never stalls on
        # balance), so it leaves cw.sites; its final capital_spent
        # is kept in _site_spent_closed. Sum both.
        def _spent():
            return (sum(s.capital_spent for s in w.sites.values())
                    + sum(getattr(w, "_site_spent_closed", {}).values()))
        spent_before = _spent()
        for _ in range(site.duration):
            w._advance_sites()
        self.assertEqual(w.academia_stage, 2)
        self.assertEqual(w.academia_students, 100.0)
        self.assertEqual(w.academia_faculty, 10.0)
        led = w.ledgers[TOWN_IRON]
        self.assertEqual(led.students, 100.0)
        self.assertLessEqual(led.students, led.population - led.labour_pool + 1e-9)
        self.assertGreater(_spent(), spent_before)

    def test_mine_closure_reduces_supply(self):
        w = make_world()
        mine = COperation(
            entity_id="ent_mine", name="Iron Mine", town=TOWN_IRON,
            output="iron_ore", inputs={}, capacity=20.0, workforce=20.0,
            labourers=14.0, skilled=6.0, price=2.0, margin=0.0,
            sector="Mine", kind="mine", resource="iron_ore",
            tool_stock=10.0, tool_required=10.0)
        w.operations[mine.entity_id] = mine
        self.assertEqual(w._mine_supply("iron_ore"), 20.0)
        w._close_operation(mine, "test closure")
        self.assertEqual(w._mine_supply("iron_ore"), 0.0)
        self.assertGreater(w.ledgers[TOWN_IRON].displaced_lab, 0)

    def test_capital_is_spent_not_just_a_threshold(self):
        # Capital-pool replacement: the sponsor-paid total rises and
        # the site's capital_spent rises (no pool balance to read).
        w = make_world()
        w.try_form_site(TOWN_IRON, "food", "test")
        site = approve_pending(w)
        stock_up(w)
        def _paid(world):
            return sum(float(r.amount) for r in world.sponsor_decisions
                       if r.decision_kind in ("daily", "seed", "premises",
                                              "subsidy", "topup"))
        before = _paid(w)
        w._advance_sites()
        self.assertGreater(_paid(w), before)
        self.assertGreater(site.capital_spent, 0)

    def test_duration_by_size(self):
        self.assertEqual(_duration_for(8.0), 2)
        self.assertEqual(_duration_for(15.0), 4)
        self.assertEqual(_duration_for(25.0), 6)


class TestWarehouseFacilities(unittest.TestCase):
    """Lumber+metal warehouse lane (register 4441-4451 Q1 rules
    2/4/5/7): the facility record is the ONLY stock-holding
    entity; a yard holds a good only when its provisions meet
    the good's row; capacity binds; the site draw is a real
    sale from the town's operating facilities."""

    def _facility(self, eid, town, good, kind="warehouse",
                  provisions=None, capacity=100.0, stock=0.0,
                  status="operating"):
        return CFacility(
            entity_id=eid, town=town, kind=kind,
            owner_id=eid, owner_kind="company",
            capacity={good: capacity},
            stock={good: stock} if stock else {},
            provisions=set(provisions if provisions is not None
                           else {"covered", "dry"}),
            formed_day=0, status=status)

    def test_yard_without_provisions_holds_zero(self):
        # A yard records only {"fenced"} at formation: it meets no
        # lumber/metal row, so it holds zero of the good.
        for _g in ("lumber", "metal"):
            yard = self._facility("yard_1", TOWN_IRON, _g,
                                  kind="yard", provisions={"fenced"})
            assert not facility_can_hold(yard, _g)
            wh = self._facility("wh_1", TOWN_IRON, _g)
            assert facility_can_hold(wh, _g)
            # A store without "dry" does not meet the row either.
            store = self._facility("store_1", TOWN_IRON, _g,
                                   kind="store",
                                   provisions={"covered"})
            assert not facility_can_hold(store, _g)
            # A good with no table row holds zero everywhere.
            assert not facility_can_hold(wh, "unobtainium")

    def test_food_row_holds_for_warehouse_and_store(self):
        # Chain build (food): covered+dry holds food in a
        # warehouse and in a store; a yard or a store without
        # "dry" does not.
        for kind in ("warehouse", "store"):
            fac = self._facility("f1", TOWN_IRON, "food", kind=kind)
            assert facility_can_hold(fac, "food")
        yard = self._facility("yard_1", TOWN_IRON, "food",
                              kind="yard", provisions={"fenced"})
        assert not facility_can_hold(yard, "food")
        store = self._facility("store_1", TOWN_IRON, "food",
                               kind="store", provisions={"covered"})
        assert not facility_can_hold(store, "food")

    def test_capacity_remaining_binds(self):
        w = make_world()
        for _g in ("lumber", "metal"):
            fac = self._facility("wh_1", TOWN_IRON, _g,
                                 capacity=100.0, stock=30.0)
            assert w.warehouse_capacity_remaining(fac, _g) == 70.0
            fac.stock[_g] = 100.0
            assert w.warehouse_capacity_remaining(fac, _g) == 0.0
            fac.stock[_g] = 150.0
            assert w.warehouse_capacity_remaining(fac, _g) == 0.0
            yard = self._facility("yard_1", TOWN_IRON, _g,
                                  kind="yard",
                                  provisions={"fenced"})
            assert w.warehouse_capacity_remaining(yard, _g) == 0.0

    def test_draw_from_warehouses_in_entity_order(self):
        w = make_world()
        for _g in ("lumber", "metal"):
            a = self._facility("wh_a", TOWN_IRON, _g, stock=10.0)
            b = self._facility("wh_b", TOWN_IRON, _g, stock=10.0)
            w.facilities["wh_b"] = b
            w.facilities["wh_a"] = a
            drawn = w.draw_from_warehouses(TOWN_IRON, _g,
                                           15.0, "government", "town_fenley")
            assert drawn == 15.0
            assert a.stock[_g] == 0.0
            assert a.sold[_g] == 10.0
            assert b.stock[_g] == 5.0
            assert b.sold[_g] == 5.0
            assert len(w._warehouse_sales_pending) == 2
            assert w._warehouse_sales_pending[0]["facility_id"] == "wh_a"
            assert w._warehouse_sales_pending[0]["payer_kind"] == "government"
            del w.facilities["wh_a"]
            del w.facilities["wh_b"]
            w._warehouse_sales_pending = []

    def test_draw_caps_at_available_stock(self):
        w = make_world()
        for _g in ("lumber", "metal"):
            a = self._facility("wh_a", TOWN_IRON, _g, stock=4.0)
            w.facilities["wh_a"] = a
            assert w.draw_from_warehouses(TOWN_IRON, _g,
                                          10.0, "government", "town_fenley") == 4.0
            assert a.stock[_g] == 0.0
            # No facility in town, and a building facility, draw nothing.
            assert w.draw_from_warehouses(TOWN_GRAIN, _g,
                                          5.0, "government", "town_fenley") == 0.0
            building = self._facility("wh_c", TOWN_IRON, _g, stock=9.0,
                                      status="building")
            w.facilities["wh_c"] = building
            assert w.draw_from_warehouses(TOWN_IRON, _g,
                                          5.0, "government", "town_fenley") == 0.0
            del w.facilities["wh_a"]
            del w.facilities["wh_c"]

    def test_facilities_in_town_operating_only(self):
        w = make_world()
        for _g in ("lumber", "metal"):
            w.facilities["wh_a"] = self._facility("wh_a", TOWN_IRON, _g)
            w.facilities["wh_b"] = self._facility(
                "wh_b", TOWN_IRON, _g, status="building")
            w.facilities["wh_c"] = self._facility("wh_c", TOWN_GRAIN, _g)
            assert [f.entity_id for f in
                    w.facilities_in_town(TOWN_IRON, _g)] == ["wh_a"]
            assert w.warehouse_stock_in_town(TOWN_IRON, _g) == 0.0
            del w.facilities["wh_a"]
            del w.facilities["wh_b"]
            del w.facilities["wh_c"]


class TestPermits(unittest.TestCase):
    def test_permit_required_before_building(self):
        w = make_world()
        app = w.try_form_site(TOWN_IRON, "food", "test")
        self.assertIsNotNone(app)
        self.assertEqual(app.status, "pending")
        self.assertEqual(len(w.sites), 0)
        self.assertEqual(len(w.operations), 0)
        # Advancing construction with no site does nothing.
        w._advance_sites()
        self.assertEqual(len(w.operations), 0)

    def test_approval_score_shifts(self):
        # Baseline.
        w = make_world()
        _, base, _ = w.evaluate_application(make_app(w))
        # Applicant influence: a large same-sector workforce raises it.
        w2 = make_world()
        w2.operations["op_food"] = COperation(
            entity_id="op_food", name="Food Works", town=TOWN_IRON,
            output="food", inputs={"grain": 1.0}, capacity=400.0,
            workforce=400.0, labourers=280.0, skilled=120.0, price=6.0,
            margin=2.8, sector="Food", tool_stock=200.0, tool_required=200.0)
        _, with_influence, _ = w2.evaluate_application(make_app(w2))
        self.assertGreater(with_influence, base)
        # Authority motivation: higher economic weight raises it.
        w3 = make_world()
        w3.authorities[TOWN_IRON].economic_weight = 1.0
        _, high_econ, _ = w3.evaluate_application(make_app(w3))
        w4 = make_world()
        w4.authorities[TOWN_IRON].economic_weight = 0.0
        _, low_econ, _ = w4.evaluate_application(make_app(w4))
        self.assertGreater(high_econ, low_econ)
        # Interested parties both ways: downstream support vs
        # same-sector opposition.
        w5 = make_world()
        w5.operations["op_down"] = COperation(
            entity_id="op_down", name="Furniture Works", town=TOWN_IRON,
            output="furniture", inputs={"lumber": 1.0}, capacity=400.0,
            workforce=400.0, labourers=280.0, skilled=120.0, price=16.0,
            margin=2.0, sector="Furniture", tool_stock=200.0, tool_required=200.0)
        # Use a lumber application so the furniture plant is a buyer.
        app_lumber = make_app(w5, output="lumber", sector="Timber")
        app_lumber.inputs = {"timber": 1.0}
        _, with_support, _ = w5.evaluate_application(app_lumber)
        w6 = make_world()
        w6.operations["op_same"] = COperation(
            entity_id="op_same", name="Timber Works", town=TOWN_IRON,
            output="lumber", inputs={"timber": 1.0}, capacity=400.0,
            workforce=400.0, labourers=280.0, skilled=120.0, price=7.0,
            margin=2.0, sector="Timber", tool_stock=200.0, tool_required=200.0)
        _, with_opposition, _ = w6.evaluate_application(make_app(w6, output="lumber", sector="Timber"))
        self.assertGreater(with_support, with_opposition)

    def test_denial_ripple(self):
        w = make_world()
        auth = w.authorities[TOWN_IRON]
        auth.economic_weight = 0.0
        auth.safety_weight = 1.0
        auth.political_weight = 1.0
        auth.trust = 0.0
        w.applicant_reputation[(TOWN_IRON, "Metal")] = 0.0
        # Same-sector faction (influence will rise on denial) and a
        # different-sector faction (identity distance).
        w.factions.append(CFaction(
            entity_id="fac_metal", name=f"Metal — {TOWN_IRON} — Shortage",
            sector="Metal", town=TOWN_IRON, cause="Shortage",
            constituency_size=200.0, share=0.04, influence=0.50,
            demands=["Secure supply"], formed_day=0))
        w.factions.append(CFaction(
            entity_id="fac_food", name=f"Food — {TOWN_IRON} — Shortage",
            sector="Food", town=TOWN_IRON, cause="Shortage",
            constituency_size=200.0, share=0.04, influence=1.0,
            demands=["Secure supply"], formed_day=0))
        w.operations["op_metal"] = COperation(
            entity_id="op_metal", name="Metal Works", town=TOWN_IRON,
            output="metal", inputs={"iron_ore": 1.0, "coal": 1.0},
            capacity=400.0, workforce=400.0, labourers=280.0, skilled=120.0,
            price=8.0, margin=2.0, sector="Metal", tool_stock=200.0,
            tool_required=200.0)
        app = make_app(w, output="metal", sector="Metal", margin=2.0)
        app.inputs = {"iron_ore": 1.0, "coal": 1.0}
        w.permits.append(app)
        w.day = app.decision_day
        w._process_permits()
        self.assertEqual(app.status, "denied")
        gr, res = w.applicant_grievance[(TOWN_IRON, "Metal")]
        self.assertGreaterEqual(gr, 0.25)
        self.assertGreaterEqual(res, 0.15)
        fac = next(f for f in w.factions if f.entity_id == "fac_metal")
        self.assertGreater(fac.influence, 0.50)

    def test_backlog_delay(self):
        w = make_world()
        apps = []
        for i in range(6):
            app = w._apply_for_permit(
                TOWN_IRON, f"good{i}", {}, 6.0, 2.0, "Food", {},
                10.0, 10.0, "enterprise", "", "backlog test")
            apps.append(app)
        self.assertIsNotNone(apps[0])
        self.assertIsNotNone(apps[-1])
        self.assertGreater(apps[-1].review_days, apps[0].review_days)
        self.assertGreater(apps[-1].decision_day - apps[-1].submitted_day,
                           apps[0].decision_day - apps[0].submitted_day)

    def test_appeal_reapply_after_cooldown(self):
        w = make_world()
        app = make_app(w)
        app.status = "denied"
        app.denied_day = 10
        w.permits.append(app)
        w.day = 12
        self.assertIsNone(w.reapply_permit(app.entity_id))
        w.day = 15
        new = w.reapply_permit(app.entity_id)
        self.assertIsNotNone(new)
        self.assertEqual(new.status, "pending")
        self.assertEqual(new.appeal_bonus, 0.05)


if __name__ == "__main__":
    unittest.main()


class TestGrid(unittest.TestCase):
    def _gen(self, town, gtype="coal", capacity=20.0):
        return COperation(
            entity_id=f"gen_{town}", name=f"{town} Generator", town=town,
            output="energy", inputs={}, capacity=capacity, workforce=capacity,
            labourers=capacity * 0.7, skilled=capacity * 0.3, price=4.0,
            margin=1.0, sector="Energy", tool_stock=capacity * 0.5,
            tool_required=capacity * 0.5, kind="generator",
            generator_type=gtype, training_factor=1.0, condition=1.0, cash=1000.0)

    def _ent(self, town, capacity=20.0):
        return COperation(
            entity_id=f"ent_{town}", name=f"{town} Works", town=town,
            output="food", inputs={"grain": 1.0}, capacity=capacity,
            workforce=capacity, labourers=capacity * 0.7, skilled=capacity * 0.3,
            price=6.0, margin=2.8, sector="Food", tool_stock=capacity * 0.5,
            tool_required=capacity * 0.5, training_factor=1.0)

    def test_no_line_no_power(self):
        w = make_world()
        w.operations["gen"] = self._gen(TOWN_IRON)
        w.operations["ent_l"] = self._ent(TOWN_GRAIN)
        w._grid_allocate()
        self.assertEqual(w.grid_state[TOWN_GRAIN]["delivered"], 0.0)
        self.assertGreater(w.grid_state[TOWN_GRAIN]["shortfall"], 0.0)
        self.assertEqual(w.operations["ent_l"].power_factor, 0.5)

    def test_line_delivers_power(self):
        w = make_world()
        # Hydro (no fuel) so output is not fuel-limited: 25 * 0.9 = 22.5.
        w.operations["gen"] = self._gen(TOWN_IRON, gtype="hydro", capacity=25.0)
        w.operations["ent_l"] = self._ent(TOWN_GRAIN)
        w.lines["line1"] = CLine(
            entity_id="line1", name=f"{TOWN_IRON} -> {TOWN_GRAIN} Line",
            source_town=TOWN_IRON, dest_town=TOWN_GRAIN, capacity=20.0,
            length=2.0, loss=0.10, condition=1.0)
        w._grid_allocate()
        # Pro-rata: the iron town generation 22.5 shared 12 demand vs
        # 20 line capacity => local 8.44, export pool 14.06,
        # line delivers 14.06 * 0.9 = 12.66 to the grain town.
        self.assertAlmostEqual(w.grid_state[TOWN_GRAIN]["delivered"], 12.66, places=1)
        self.assertGreater(w.operations["ent_l"].power_factor, 0.5)

    def test_distributor_cash_flow(self):
        w = make_world()
        w.operations["gen"] = self._gen(TOWN_IRON, gtype="hydro", capacity=25.0)
        w.operations["ent_l"] = self._ent(TOWN_GRAIN)
        w.lines["line1"] = CLine(
            entity_id="line1", name=f"{TOWN_IRON} -> {TOWN_GRAIN} Line",
            source_town=TOWN_IRON, dest_town=TOWN_GRAIN, capacity=20.0,
            length=2.0, loss=0.10, condition=1.0)
        dist = COperation(
            entity_id="dist_l", name=f"{TOWN_GRAIN} Distributor", town=TOWN_GRAIN,
            output="power_distribution", inputs={}, capacity=19.0, workforce=5.0,
            labourers=3.5, skilled=1.5, price=6.0, margin=2.0, sector="Energy",
            kind="distributor", cash=1000.0, training_factor=1.0)
        w.operations["dist_l"] = dist
        w._grid_allocate()
        # Retail 12.66*6=75.9, wholesale 14.06*4=56.25, wages 5*2=10 => +9.69.
        self.assertAlmostEqual(dist.cash, 1009.7, places=1)
        self.assertGreater(w.operations["ent_l"].power_cost, 0.0)

    def test_maintenance_falls_and_recovers(self):
        # Materials-pool replacement: maintenance buys tools/metal
        # from the town warehouse (facility-stock fixture); the
        # sale settles in the market step, so op cash is gated
        # for affordability but not debited here.
        w = make_world()
        gen = self._gen(TOWN_IRON, capacity=10.0)
        gen.condition = 0.4
        w.operations["gen"] = gen
        fac = CFacility(
            entity_id="test_wh_maint", town=TOWN_IRON, kind="warehouse",
            owner_id="company_test", owner_kind="company",
            capacity={"tools": 100.0, "metal": 100.0},
            stock={"tools": 100.0, "metal": 100.0},
            provisions={"covered", "dry"}, formed_day=0,
            status="operating")
        w.facilities[fac.entity_id] = fac
        before_output = 10.0 * (0.5 + 0.5 * 0.4)
        self.assertAlmostEqual(before_output, 7.0)
        tools_before = fac.stock["tools"]
        cash_before = gen.cash
        self.assertTrue(w._maintain("generator", gen))
        self.assertEqual(gen.condition, 1.0)
        self.assertLess(fac.stock["tools"], tools_before)
        self.assertEqual(gen.cash, cash_before)
        self.assertTrue(w._warehouse_sales_pending)
        self.assertTrue(all(
            r["payer_kind"] == "government"
            for r in w._warehouse_sales_pending))
        # Maintenance fails without tools.
        gen.condition = 0.4
        fac.stock["tools"] = 0.0
        self.assertFalse(w._maintain("generator", gen))
        self.assertEqual(gen.condition, 0.4)

    def test_renewable_variability_and_fuel_limit(self):
        w = make_world()
        solar = self._gen(TOWN_IRON, gtype="solar", capacity=20.0)
        w.day = 1
        cf1 = w.generator_cf(solar)
        w.day = 5
        cf2 = w.generator_cf(solar)
        self.assertNotEqual(cf1, cf2)
        # Q4 R1: 0.30 solar floor removed; daily cf = 0.75 x base, range [0.225, 0.60].
        self.assertTrue(0.225 <= cf1 <= 0.60)
        # Q4 R1: 0.30 solar floor removed; daily cf = 0.75 x base, range [0.225, 0.60].
        self.assertTrue(0.225 <= cf2 <= 0.60)
        # Coal with no coal mine supply produces nothing.
        w2 = make_world()
        coal = self._gen(TOWN_IRON, gtype="coal", capacity=20.0)
        w2.operations["coal"] = coal
        w2._grid_allocate()
        self.assertEqual(coal._grid_output, 0.0)
        # With a coal mine, it produces.
        mine = COperation(
            entity_id="mine_coal", name="Coal Mine", town=TOWN_IRON,
            output="coal", inputs={}, capacity=20.0, workforce=20.0,
            labourers=14.0, skilled=6.0, price=1.0, margin=-1.2,
            sector="Mine", kind="mine", resource="coal",
            tool_stock=10.0, tool_required=10.0, training_factor=1.0)
        w2.operations["mine_coal"] = mine
        w2.grid_last_day = -1
        w2._grid_allocate()
        self.assertGreater(coal._grid_output, 0.0)

    def test_generator_and_line_require_permit(self):
        w = make_world()
        app = w.try_form_generator(TOWN_IRON)
        self.assertIsNotNone(app)
        self.assertEqual(app.status, "pending")
        self.assertEqual(len([s for s in w.sites.values() if s.kind == "generator"]), 0)
        w.operations["gen"] = self._gen(TOWN_IRON)
        w.operations["ent_l"] = self._ent(TOWN_GRAIN)
        line_app = w.try_form_line(TOWN_IRON, TOWN_GRAIN)
        self.assertIsNotNone(line_app)
        self.assertEqual(line_app.kind, "power_line")
        self.assertEqual(len([s for s in w.sites.values() if s.kind == "power_line"]), 0)


class TestTransformInputDraw(unittest.TestCase):
    """Transform-16020: input-stock draw + supplier credit (panel Q1(b)/Q2(a)).

    Canonical 360d twin (seed A), same shape as
    TestCanonicalSettlingCheck: F5World + HouseholdCashWorld,
    day-22 coal event. Verifies the draw/credit identity via
    runners/lane_figures/transform_settlement.py: every recorded
    draw is credited to the supplier company at exactly the drawn
    cost, the stock never goes negative, and draws never exceed
    production. Which inputs exhaust their stock depends on the
    trajectory and the seed, so no input carries a categorical
    exhaustion pin beyond metal/lumber (register 6157).
    """

    def test_canonical_360d_draw_eq_credit(self):
        from world_sim.f5_world import F5World
        from world_sim.household_cash import HouseholdCashWorld
        from world_sim.neutral_gen import TOWN_IRON as _IRON
        from runners.lane_figures.transform_settlement import (
            verify_transform_settlement)
        f5 = F5World(seed=20261024)
        world = HouseholdCashWorld(base=f5)
        cw = f5.fertility.cw
        for day in range(1, 361):
            if day == 22:
                world.base.fertility.cw.towns[_IRON].resources["coal"] = 100
            world.step()
        res = verify_transform_settlement(cw)
        print(f"[t16] draws={ {k: round(v, 2) for k, v in res['per_input_draw'].items()} } "
              f"credits={ {k: round(v, 2) for k, v in res['per_input_credit'].items()} } "
              f"shortfall={ {k: round(v, 2) for k, v in res['per_input_shortfall'].items()} }")
        self.assertTrue(res["draw_eq_credit"],
                        msg=f"draw/credit mismatches: {res['mismatches'][:5]} "
                            f"total_gap={res['total_gap']}")
        self.assertTrue(res["stock_nonnegative"],
                        msg=f"negative stock: {res['stock_negative']}")
        self.assertTrue(res["draws_le_production"],
                        msg=f"overdrawn: {res['overdrawn']}")
        for item in ("grain", "coal", "iron_ore", "timber", "metal", "lumber"):
            self.assertTrue(res["draws_present"][item],
                            msg=f"no draws for {item}")
            self.assertGreater(res["per_input_draw"][item], 0.0)
        # Gate-630 panel (register 6157): exhaustion is a trajectory
        # state, not a structural category. The strict < that stood
        # here for grain/coal/iron_ore/timber failed on float dust --
        # timber already sat at 100% on the parent with closing stock
        # 0.0, and the pin passed because summation landed -4.4e-11
        # on the friendly side. Seed 20261025 draws timber at 46%, so
        # moving timber into an exhausting bucket would be a seed-24
        # literal in costume. What holds is the identity: a stock
        # starts at 0 and is fed only by production, so draw never
        # exceeds production beyond the verifier's own 1e-6. That
        # bound duplicates draws_le_production above, said plainly;
        # draw==credit, nonnegative stock and the derate recomputation
        # are the real bars. Measured seed 24 at the panel: timber,
        # metal and lumber 100%, grain 68%, iron_ore 17%, coal 10%
        # (the old "only 6-30%" comment was long stale). Ratios print
        # and file, never barred.
        ratios = {item: res["per_input_draw_qty"][item]
                  / res["per_input_production"][item]
                  for item in res["per_input_production"]}
        print(f"[t16] draw/production={ {k: round(v, 4) for k, v in sorted(ratios.items())} }")
        for item in ("grain", "coal", "iron_ore", "timber",
                     "metal", "lumber"):
            self.assertLessEqual(
                res["per_input_draw_qty"][item],
                res["per_input_production"][item] + 1e-6,
                msg=f"{item} draw exceeds production beyond dust")
        # Discrimination without naming an input: the world has both
        # exhausted inputs (shortfall is nonzero from timing/location
        # capping) and slack ones, on both trees and both seeds at
        # the probe.
        self.assertTrue(any(
            ratios[i] >= 0.90
            and res["per_input_shortfall"].get(i, 0.0) > 0.0
            for i in ratios), msg="no input exhausts production")
        self.assertTrue(any(r < 0.90 for r in ratios.values()),
                        msg="every input saturated -- file, don't fit")
        # Metal/lumber >=90% stays because it passed; a fix lane
        # doesn't rewrite passing asserts opportunistically. It is
        # the same category of trajectory pin, owed the same
        # treatment the first time one moves (6157).
        for item in ("metal", "lumber"):
            self.assertGreater(res["per_input_shortfall"].get(item, 0.0), 0.0)
            self.assertGreaterEqual(
                res["per_input_draw_qty"][item],
                0.90 * res["per_input_production"][item],
                msg=f"{item} draw qty not exhausting production")
        # Gate stock term (metal/lumber only): the gate reads the
        # shared stock for metal/lumber (no flow supply there);
        # coal/iron_ore/timber keep parent 0.0 (their flow supply
        # is already counted -- adding the stock double-counts and
        # collapses formation, bisect 2026-11-16). Metal/lumber
        # stock is drained ~0 by the draw, so their cover is >= 0
        # (possibly 0.0), never negative. Herbs/fibre still 0.0.
        for item in ("coal", "iron_ore", "timber"):
            self.assertEqual(cw._resource_stock_cover(item), 0.0,
                             msg=f"cover nonzero for {item}")
        for item in ("metal", "lumber"):
            self.assertGreaterEqual(cw._resource_stock_cover(item), 0.0)
        self.assertEqual(cw._resource_stock_cover("herbs"), 0.0)
        self.assertEqual(cw._resource_stock_cover("fibre"), 0.0)
        # Grid C gate 679: grain stock drained to exactly 0.0 at
        # day 360 C trajectory (draw/production 0.884, draw ==
        # credit exact above) -- >0 was a trajectory pin, same
        # class 6157 owed treatment. Identity form: cover ==
        # summed grain stock estimate / COVER_DAYS longhand,
        # nonnegative; grain draw > 0 look-counter above.
        from world_sim.construction import COVER_DAYS
        _grain_stock = sum(cw.grain_stock_estimate(t) for t in cw.towns)
        self.assertGreaterEqual(_grain_stock, 0.0)
        self.assertAlmostEqual(
            cw._resource_stock_cover("grain"),
            _grain_stock / COVER_DAYS, places=9)


class TestGeneratorFuelSale(unittest.TestCase):
    """TC2: generator fuel payment reaches a coal mine + the coal
    stock falls by the amount burned (gaps-log:14707, panel Q3).
    Micro-tests pin the draw + payment + credit exactly; the
    canonical twin pins the identities end to end over 360d.
    """

    def _fuel_world(self, stock_coal=100.0):
        w = make_world()
        w.operations["gen_iron"] = TestGrid()._gen(TOWN_IRON)
        mine = COperation(
            entity_id="mine_coal", name="Coal Mine", town=TOWN_IRON,
            output="coal", inputs={}, capacity=20.0, workforce=20.0,
            labourers=14.0, skilled=6.0, price=1.0, margin=-1.2,
            sector="Mine", kind="mine", resource="coal",
            tool_stock=10.0, tool_required=10.0, training_factor=1.0)
        w.operations["mine_coal"] = mine
        # Seed the input stock directly (the feed loop would fill
        # it from mine output; the draw is what this test pins).
        w._input_stock_by_town = {(TOWN_IRON, "coal"): float(stock_coal)}
        w.day = 1
        return w

    def test_fuel_draw_pays_mine_and_decrements_stock(self):
        w = self._fuel_world(stock_coal=100.0)
        gen = w.operations["gen_iron"]
        w._grid_allocate()
        # Single coal gen, capacity 20, cf 1.0, no lines: desired
        # 20, town demand 12 (12000 pop x 0.001), used 12, burned
        # 12 x 0.5 = 6.0 coal at $1.00.
        rec = w._tc2_fuel_day()[1]
        self.assertEqual(rec["tc2_coal_burned"], 6.0)
        self.assertEqual(rec["tc2_fuel_paid"], 6.0)
        ent = rec["draws"][gen.entity_id]
        self.assertEqual(ent["draws"]["coal"]["qty"], 6.0)
        self.assertEqual(ent["draws"]["coal"]["cost"], 6.0)
        self.assertEqual(ent["draws"]["coal"]["supplier_eid"], "mine_coal")
        self.assertEqual(ent["draws"]["coal"]["supplier_town"], TOWN_IRON)
        self.assertEqual(w._input_stock_by_town[(TOWN_IRON, "coal")], 94.0)
        # Generator cash: 1000 + wholesale 12x4 - fuel 6 - wage 20x2.
        self.assertAlmostEqual(gen.cash, 1002.0, places=9)
        self.assertEqual(rec["shortfall"], {})

    def test_fuel_draw_shortfall_pays_nothing(self):
        w = self._fuel_world(stock_coal=0.0)
        gen = w.operations["gen_iron"]
        w._grid_allocate()
        rec = w._tc2_fuel_day()[1]
        self.assertEqual(rec["tc2_coal_burned"], 0.0)
        self.assertEqual(rec["tc2_fuel_paid"], 0.0)
        self.assertEqual(rec["draws"], {})
        self.assertEqual(rec["shortfall"][TOWN_IRON], 6.0)
        # No fuel bought: 1000 + 48 - 0 - 40.
        self.assertAlmostEqual(gen.cash, 1008.0, places=9)

    def test_merge_day_credits_supplier_mine_cash(self):
        from world_sim.companies import CompaniesWorld, Company
        w = CompaniesWorld(seed=20261024)
        cw = w.cw
        mine = COperation(
            entity_id="mine_coal", name="Coal Mine", town=TOWN_IRON,
            output="coal", inputs={}, capacity=20.0, workforce=20.0,
            labourers=14.0, skilled=6.0, price=1.0, margin=0.0,
            sector="Mine", kind="mine", resource="coal",
            tool_stock=10.0, tool_required=10.0, training_factor=1.0)
        cw.operations["mine_coal"] = mine
        gen = TestGrid()._gen(TOWN_IRON)
        cw.operations["gen_iron"] = gen
        w._sync_companies_from_backbone()
        sup = w.registry.company_for_source("mine_coal")
        self.assertIsNotNone(sup)
        # Margin 0.0 isolates the credit: the mine's own booking
        # moves its cash by exactly 0.
        self.assertEqual(sup.cash, 0.0)
        w.day = 1
        cw._tc2_fuel_day()[1] = {
            "draws": {gen.entity_id: {
                "town": TOWN_IRON,
                "draws": {"coal": {"qty": 6.0, "cost": 6.0,
                                   "supplier_town": TOWN_IRON,
                                   "supplier_eid": "mine_coal"}},
                "cost_total": 6.0}},
            "tc2_fuel_paid": 6.0, "tc2_coal_burned": 6.0,
            "shortfall": {}, "stock_before": {}, "stock_after": {}}
        before = sup.cash
        w._merge_day()
        self.assertAlmostEqual(sup.cash - before, 6.0, places=9)
        rows = getattr(cw, "tc2_credit_rows", [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["supplier_eid"], "mine_coal")
        self.assertEqual(rows[0]["cost"], 6.0)
        self.assertEqual(rows[0]["qty"], 6.0)

    def test_canonical_360d_fuel_sale(self):
        from world_sim.f5_world import F5World
        from world_sim.household_cash import HouseholdCashWorld
        f5 = F5World(seed=20261024)
        world = HouseholdCashWorld(base=f5)
        cw = f5.fertility.cw
        for day in range(1, 361):
            if day == 22:
                world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
            world.step()
        # Keys exist on the build tree (parent: absent -> FAIL).
        recs = cw._tc2_fuel_day()
        self.assertTrue(len(recs) > 0, msg="no tc2 day records")
        paid = sum(r.get("tc2_fuel_paid", 0.0) for r in recs.values())
        burned = sum(r.get("tc2_coal_burned", 0.0) for r in recs.values())
        self.assertGreater(paid, 0.0)
        self.assertGreater(burned, 0.0)
        days = {d for d, r in recs.items() if r.get("tc2_fuel_paid", 0.0) > 1e-9}
        self.assertGreaterEqual(len(days), 10)
        # Identities, 1e-6: money (paid == burned x $1.00), stock
        # (before - after == burned per key), credit (rows == paid).
        max_money = 0.0
        max_stock = 0.0
        for d, r in recs.items():
            max_money = max(max_money, abs(
                r.get("tc2_fuel_paid", 0.0) - r.get("tc2_coal_burned", 0.0) * 1.0))
            drawn = {}
            for ent in (r.get("draws", {}) or {}).values():
                for item, dd in (ent.get("draws", {}) or {}).items():
                    if item != "coal":
                        continue
                    k = "%s|%s" % (dd["supplier_town"], "coal")
                    drawn[k] = drawn.get(k, 0.0) + float(dd["qty"])
            for k, q in drawn.items():
                before = float((r.get("stock_before", {}) or {}).get(k, 0.0))
                after = float((r.get("stock_after", {}) or {}).get(k, 0.0))
                max_stock = max(max_stock, abs((before - after) - q))
        self.assertLessEqual(max_money, 1e-6)
        self.assertLessEqual(max_stock, 1e-6)
        credit = {}
        for row in getattr(cw, "tc2_credit_rows", []) or []:
            credit[int(row["day"])] = credit.get(int(row["day"]), 0.0) + float(row["cost"])
        max_credit = 0.0
        for d, r in recs.items():
            max_credit = max(max_credit, abs(
                credit.get(d, 0.0) - r.get("tc2_fuel_paid", 0.0)))
        self.assertLessEqual(max_credit, 1e-6)
        # TC2 re-rule panel #2 (register 4522-4526): resolved-supplier
        # clause -- every town with fuel draws buys from exactly one
        # supplier mine (T16 single-supplier-per-town); assert each
        # resolved supplier sold > 0. Resolution is computed from the
        # live sim, not from the credit rows.
        sold = {}
        for row in getattr(cw, "tc2_credit_rows", []) or []:
            sold[row["supplier_eid"]] = sold.get(row["supplier_eid"], 0.0) + float(row["qty"])
        _draw_towns = set()
        for _r in recs.values():
            for _g in (_r.get("draws", {}) or {}).values():
                _draw_towns.add(_g.get("town"))
        _draw_towns.discard(None)
        _suppliers = set()
        for _t in sorted(_draw_towns):
            _sup = cw._t16_resolve_supplier("coal", _t, {})
            if _sup is not None:
                _suppliers.add(_sup[1])
        self.assertGreater(len(_suppliers), 0, msg="no resolved coal supplier")
        self.assertEqual(len(_suppliers), len(_draw_towns),
                         msg="one seller per selling town")
        self.assertLessEqual(len(_suppliers), 3)
        for _eid in sorted(_suppliers):
            self.assertGreater(sold.get(_eid, 0.0), 0.0,
                               msg=f"resolved coal supplier {_eid} never sold fuel")
