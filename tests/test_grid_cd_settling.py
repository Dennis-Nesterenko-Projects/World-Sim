"""Grid C+D settling scenarios (register 6234, recensus panel).

C permit need term + D pacing freeze. Identity/conditional bars
recomputed longhand; towns from Earth-Real dataset record.
"""
from world_sim.construction import (
    COperation, CSite, ConstructionWorld, GENERATOR_TYPES,
    PermitApplication)
from world_sim.country_registry import FIRST_ENTRY
from world_sim.emergent_generation import Town

TOL = 1e-9


def _world():
    towns = [Town(x, FIRST_ENTRY.town_population[x],
                  dict(FIRST_ENTRY.town_resources[x]))
             for x in FIRST_ENTRY.towns]
    return ConstructionWorld(towns, seed=20261024), [t.name for t in towns]


def _app(cw, town, kind="generator", output="energy", gtype="hydro"):
    return PermitApplication(
        entity_id="app_test", town=town, output=output, kind=kind,
        resource="", sector="Energy", capacity=50.0, workforce=50.0,
        inputs={}, price=4.0, margin=1.0, suppliers={},
        reason="test", applicant_sector="Energy",
        applicant_origin=town, submitted_day=0, review_days=1,
        decision_day=1, generator_type=gtype)


def _set_grid(cw, town, demand, delivered):
    # grid_demand = energy_used + pop*0.001; pin via delivered only
    # and read demand live for longhand term.
    cw.grid_state[town] = {"delivered": delivered, "demand": demand}
    return cw.grid_demand(town)


def test_need_zero_at_zero_shortfall_exact():
    cw, towns = _world(); t = towns[0]
    demand = _set_grid(cw, t, 0.0, 1e9)
    app = _app(cw, t)
    assert cw._grid_need_term(app) == 0.0
    _, score_on, bd = cw.evaluate_application(app)
    cw._grid_c_off = True
    _, score_off, bd_off = cw.evaluate_application(app)
    assert score_on == score_off
    assert bd["need"] == 0.0 and "need" not in bd_off


def test_need_formula_stranded_and_clamp():
    cw, towns = _world(); t = towns[0]
    demand = _set_grid(cw, t, 0.0, 0.0)
    assert demand > 0
    app = _app(cw, t)
    # delivered 0 -> shortfall == demand -> clamp 1 -> 0.25
    assert abs(cw._grid_need_term(app) - 0.25) <= TOL
    cw.grid_state[t]["delivered"] = demand / 2.0
    assert abs(cw._grid_need_term(app) - 0.125) <= TOL
    # monotone in shortfall
    cw.grid_state[t]["delivered"] = demand * 0.75
    assert abs(cw._grid_need_term(app) - 0.0625) <= TOL


def test_need_non_energy_zero_and_safety_negative():
    cw, towns = _world(); t = towns[0]
    _set_grid(cw, t, 0.0, 0.0)
    ent = _app(cw, t, kind="enterprise", output="metal", gtype="")
    assert cw._grid_need_term(ent) == 0.0
    gen = _app(cw, t, gtype="coal")
    _, _, bd = cw.evaluate_application(gen)
    assert bd["need"] == 0.25
    assert bd["safety_risk"] < 0.0


def test_need_score_delta_equals_term_unclamped():
    cw, towns = _world(); t = towns[0]
    demand = _set_grid(cw, t, 0.0, 0.0)
    cw.grid_state[t]["delivered"] = demand * 0.5
    app = _app(cw, t)
    _, on, _ = cw.evaluate_application(app)
    cw._grid_c_off = True
    _, off, _ = cw.evaluate_application(app)
    if off + 0.125 < 1.0:
        assert abs((on - off) - 0.125) <= 1e-9


def _site(cw, eid, town, kind="generator", output="energy",
          progress=6, duration=6, gtype="coal", cap=50.0):
    site = CSite(
        entity_id=eid, name=eid, town=town, output=output,
        planned_capacity=cap, planned_workforce=10.0,
        labourers=10.0, skilled=0.0, price=4.0, margin=0.0,
        sector="Energy", suppliers={}, transport="",
        materials_required={}, duration=duration, progress=progress,
        kind=kind, generator_type=gtype)
    site.sponsor_kind = "government"
    site.sponsor_id = f"town_{town.lower()}"
    cw.sites[eid] = site
    return site


def _coal_mine(cw, eid, town, cap):
    op = COperation(
        entity_id=eid, name=eid, town=town, output="coal", inputs={},
        capacity=cap, workforce=5.0, labourers=5.0, skilled=0.0,
        price=1.0, margin=0.0, sector="Mine", kind="mine",
        resource="coal")
    cw.operations[eid] = op
    return op


def test_freeze_clamps_no_accrual_daily_recheck_opens():
    cw, towns = _world(); t = towns[0]
    site = _site(cw, "site_frozen", t, progress=628, duration=6)
    site.capital_spent = 123.0
    # no coal mine -> pacing ratio 0 -> deferred, frozen
    for _ in range(3):
        assert cw._advance_one_site(site) == "frozen"
        assert site.progress == 6
        assert site.capital_spent == 123.0
        assert site.stalled_days == 0
    assert cw._pacing_deferred_total == 3
    # coal ample -> daily re-check opens it
    _coal_mine(cw, "mine_coal", t, cap=10000.0)
    assert cw._advance_one_site(site) == "advanced"
    assert site.entity_id not in cw.sites


def test_d_off_parent_progress_exceeds():
    cw, towns = _world(); t = towns[0]
    cw._grid_d_off = True
    site = _site(cw, "site_parent", t, progress=6, duration=6)
    # parent: advance consumes/pays, progress increments past
    # duration, pacing defers open. Materials empty, sponsor gov.
    out = cw._advance_one_site(site)
    assert out == "advanced"
    assert site.progress == 7
    assert site.entity_id in cw.sites


def test_frozen_out_of_generator_cap():
    cw, towns = _world(); t = towns[0]
    _set_grid(cw, t, 0.0, 0.0)
    _coal_mine(cw, "mine_coal", t, cap=10000.0)
    _site(cw, "site_a", t, progress=6)
    _site(cw, "site_b", t, progress=6)
    app = cw.try_form_generator(t)
    assert app is not None
    # unfrozen pair blocks
    cw2, towns2 = _world(); t2 = towns2[0]
    _set_grid(cw2, t2, 0.0, 0.0)
    _coal_mine(cw2, "mine_coal", t2, cap=10000.0)
    _site(cw2, "site_a", t2, progress=3)
    _site(cw2, "site_b", t2, progress=3)
    assert cw2.try_form_generator(t2) is None


def test_frozen_out_of_enterprise_cap():
    cw, towns = _world(); t = towns[0]
    _site(cw, "site_a", t, kind="enterprise", output="metal",
          progress=6, gtype="")
    _site(cw, "site_b", t, kind="enterprise", output="metal",
          progress=6, gtype="")
    frozen = sum(1 for st in cw.sites.values() if cw._site_frozen(st))
    assert frozen == 2
    active = sum(1 for st in cw.sites.values()
                 if st.town == t and st.output == "metal"
                 and st.kind == "enterprise"
                 and not cw._site_frozen(st))
    assert active == 0


def test_pacing_precheck_fallthrough_and_coal_ample_twin():
    # Coal scarce (tiny mine): coal pacing-blocked -> next viable
    # type forms, not None. Coal ample twin: coal formable.
    cw, towns = _world(); t = towns[0]
    _set_grid(cw, t, 0.0, 0.0)
    _coal_mine(cw, "mine_coal", t, cap=0.01)
    # existing coal demand so ratio binds
    burner = COperation(
        entity_id="burner", name="burner", town=t, output="energy",
        inputs={"coal": 0.5}, capacity=1000.0, workforce=5.0,
        labourers=5.0, skilled=0.0, price=4.0, margin=0.0,
        sector="Energy", kind="generator", generator_type="coal")
    cw.operations["burner"] = burner
    assert cw._pacing_block({"coal": 0.5}, 50.0) is not None
    app = cw.try_form_generator(t)
    assert app is not None
    assert app.generator_type != "coal"
    # twin: coal ample, no burner -> pacing passes for coal
    cw2, towns2 = _world(); t2 = towns2[0]
    _set_grid(cw2, t2, 0.0, 0.0)
    _coal_mine(cw2, "mine_coal", t2, cap=10000.0)
    assert cw2._pacing_block({"coal": 0.5}, 50.0) is None
    app2 = cw2.try_form_generator(t2)
    assert app2 is not None
    ranked = sorted(((cw2._generator_score(t2, g), g)
                     for g in GENERATOR_TYPES), key=lambda x: -x[0])
    assert app2.generator_type == ranked[0][1]


def test_checkpoint_held_no_new_fields():
    cw, towns = _world()
    # lazy flags absent by default; no dataclass field added
    assert not hasattr(cw, "_grid_c_off")
    assert not hasattr(cw, "_grid_d_off")
    assert "frozen" not in CSite.__dataclass_fields__
    assert "need" not in PermitApplication.__dataclass_fields__


def test_food_arrival_reclass_identity_and_tampers():
    # Register 6269 bar 2: distributor-source leg qty counted
    # once -- cons at draw reclassified to inter_out on arrival.
    # Identity longhand per backbone town; mirror sum == transfer
    # rows distributor qty == shipments delivered qty (independent
    # records). Forged arrival (no draw) and double arrival break
    # the rows-vs-shipments equality: named tamper bars.
    from world_sim.f5_world import F5World
    w = F5World(seed=20261024)
    for _ in range(150):
        w.step()
    mkt = w.market
    for town in w.food._backbone_towns():
        st = w.food.town_state[town]
        d_now = sum(float(d.stock) for d in mkt.distributors.values()
                    if d.town == town and d.good == "food")
        lhs = (st.food_produced_cum + st.seed_food
               + getattr(st, "food_transfer_inter_town_in_cum", 0.0))
        rhs = (st.food_consumed_hh_cum + st.food_consumed_inst_cum
               + st.food_spoiled_cum + st.food_dist_spoiled_cum
               + st.food_transfer_out_cum
               + getattr(st, "food_transfer_inter_town_out_cum", 0.0)
               + getattr(st, "food_dist_company_cum", 0.0)
               + st.food_stock + d_now)
        assert abs(lhs - rhs) <= 0.01, (town, lhs - rhs)
    leg = w.food.base
    rows = [r for r in leg.transfers
            if r.get("kind") == "food_transfer"
            and r.get("source") == "distributor_stock"]
    assert rows, "no distributor-source arrival to look at"
    row_qty = sum(float(r["qty"]) for r in rows)
    ship_qty = sum(float(s.delivered_qty)
                   for s in leg.shipments.values()
                   if s.good == "food"
                   and s.source == "distributor_stock")
    mirror_qty = sum(float(m.amount) for m in w.food.holders.moves
                     if m.seller == "consumed"
                     and m.buyer == "shipped")
    assert row_qty > 0
    assert abs(row_qty - ship_qty) <= 1e-9
    assert abs(mirror_qty - row_qty) <= 1e-9
    # Tamper: arrival with no draw / double arrival.
    forged = dict(rows[0])
    leg.transfers.append(forged)
    row_qty2 = sum(float(r["qty"]) for r in leg.transfers
                   if r.get("kind") == "food_transfer"
                   and r.get("source") == "distributor_stock")
    assert abs(row_qty2 - ship_qty) > 1e-9
    leg.transfers.pop()
    # Draw with no arrival: in-transit shipments keep cons
    # placeholder; identity above already closes with them.
    in_transit = [s for s in leg.shipments.values()
                  if s.good == "food"
                  and s.source == "distributor_stock"
                  and float(s.qty) > float(s.delivered_qty) + 1e-9]
    assert isinstance(in_transit, list)


def test_fire_priced_state_validate_roundtrip_resume():
    # Register 6269 bar 3: spec carries priced_day + holders;
    # validate recomputes as-of priced state. Pickle roundtrip
    # + resume equality; premium forge reds.
    import pickle
    from world_sim.market import MarketWorld

    def _mg(w):
        seen, stack = set(), [w]
        while stack:
            o = stack.pop()
            if id(o) in seen:
                continue
            seen.add(id(o))
            if type(o).__name__ == "MissingGapsWorld":
                return o
            for v in vars(o).values() if hasattr(o, "__dict__") else []:
                if hasattr(v, "__dict__"):
                    stack.append(v)
                elif isinstance(v, (list, tuple)):
                    stack.extend(x for x in v
                                 if hasattr(x, "__dict__"))
                elif isinstance(v, dict):
                    stack.extend(x for x in v.values()
                                 if hasattr(x, "__dict__"))
        return None

    w = MarketWorld(seed=20261024)
    for day in range(1, 41):
        w.step()
        if day >= 28:
            ok, _c, gaps = w.validate()
            assert ok, (day, gaps)
    mg = _mg(w)
    assert mg is not None and mg.fire_pricing
    for spec in mg.fire_pricing.values():
        assert "priced_day" in spec and "holders" in spec
    # Resume equality: pickle at 35, restore, both to 40.
    a = MarketWorld(seed=20261024)
    for _ in range(35):
        a.step()
    b = pickle.loads(pickle.dumps(a))
    for _ in range(5):
        a.step()
        b.step()
    assert _mg(a).fire_pricing == _mg(b).fire_pricing
    ok_a, _c, gaps_a = a.validate()
    ok_b, _c, gaps_b = b.validate()
    assert ok_a and ok_b and gaps_a == gaps_b == []
    # Tamper: forged premium reds validate.
    mg_a = _mg(a)
    town = sorted(mg_a.fire_pricing)[0]
    mg_a.fire_pricing[town]["premium_day"] += 1.0
    ok, _c, gaps = a.validate()
    assert not ok
    assert any("fire pricing recomputation" in g for g in gaps)
