"""Grid C settling scenarios (register 6234, recensus panel;
C+D auto-split panel2 2026-12-23, D to own design lane).

C permit need term. Identity/conditional bars
recomputed longhand; towns from Earth-Real dataset record.
"""
from world_sim.construction import (
    CSite, ConstructionWorld, GENERATOR_TYPES,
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


def test_checkpoint_held_no_new_fields():
    cw, towns = _world()
    # lazy flags absent by default; no dataclass field added
    assert not hasattr(cw, "_grid_c_off")
    assert "frozen" not in CSite.__dataclass_fields__
    assert "need" not in PermitApplication.__dataclass_fields__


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
