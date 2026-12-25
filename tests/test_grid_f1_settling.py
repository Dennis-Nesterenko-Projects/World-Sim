"""Grid F1 settling scenarios (register 6275).

Delivered-arm formation gate: healthy/demand incl wf0 >
GRID_F1_DIAL AND delivered/demand >= 1-0.25 AND
shortfall/demand <= 0.25 (parent need dial 0.25 named).
Dial from post-D F0 surplus snapshots, recomputed below.
Cap-exclusion NOT in F1; F2 not queued. Towns from
Earth-Real dataset record. _grid_f1_off restores parent.
"""
import statistics

from world_sim.construction import (
    COperation, GRID_F1_DIAL, ConstructionWorld)
from world_sim.country_registry import FIRST_ENTRY
from world_sim.emergent_generation import Town


def _world():
    towns = [Town(x, FIRST_ENTRY.town_population[x],
                  dict(FIRST_ENTRY.town_resources[x]))
             for x in FIRST_ENTRY.towns]
    return ConstructionWorld(towns, seed=20261024), [t.name for t in towns]


def _op(cw, eid, town, kind, output, cap, workforce):
    op = COperation(
        entity_id=eid, name=eid, town=town, output=output, inputs={},
        capacity=cap, workforce=workforce,
        labourers=workforce, skilled=0.0,
        price=4.0, margin=0.0,
        sector="Energy" if kind == "generator" else "Mine",
        kind=kind, resource="coal" if kind == "mine" else "")
    if kind == "generator":
        op.generator_type = "hydro"
        op.condition = 1.0
        op._grid_output = cap * 0.75
    cw.operations[eid] = op
    return op


def _surplus_town(cw, town, delivered_ratio):
    """Healthy/demand 1.40 incl wf0, staffed 0.70 excl wf0,
    demand ~500 class so shortfall >10 at ratio 0.97."""
    _op(cw, "ent_big", town, "enterprise", "metal", 1000.0, 10.0)
    demand = cw.grid_demand(town)
    _op(cw, "gen_staffed", town, "generator", "energy",
        demand * 0.70, 10.0)
    _op(cw, "gen_wf0", town, "generator", "energy",
        demand * 0.70, 0.0)
    _op(cw, "mine_coal", town, "mine", "coal", 10000.0, 5.0)
    cw.grid_state[town] = {
        "delivered": demand * delivered_ratio, "demand": demand,
        "shortfall": demand * (1.0 - delivered_ratio),
        "power_factor": 0.5 + 0.5 * delivered_ratio}
    return demand


def test_closed_town_forms_zero_wf0_named():
    cw, towns = _world(); t = towns[0]
    demand = _surplus_town(cw, t, 0.97)
    assert demand * 0.03 > 10.0  # parent trigger would form
    healthy, staffed, delivered, wf0_share = cw._grid_f1_ratios(t)
    assert healthy > GRID_F1_DIAL
    assert staffed < GRID_F1_DIAL  # wf0 credited, named
    assert delivered >= 0.75
    assert wf0_share is not None and wf0_share > 0.4
    assert cw._grid_f1_gate_closed(t)
    assert cw.try_form_generator(t) is None


def test_stranded_town_forms_gate_ignores_nothing():
    # Tamper bars: gate-closes-short / ignores-delivered.
    # Healthy > dial but delivered/demand 0.45 (stranded
    # class, s25 t0 post-D 0.446-0.464): gate open, forms.
    cw, towns = _world(); t = towns[0]
    _surplus_town(cw, t, 0.45)
    healthy, _s, delivered, wf0_share = cw._grid_f1_ratios(t)
    assert healthy > GRID_F1_DIAL
    assert delivered < 0.75
    assert wf0_share is not None
    assert not cw._grid_f1_gate_closed(t)
    assert cw.try_form_generator(t) is not None


def test_wf0_vanish_reopens():
    cw, towns = _world(); t = towns[0]
    demand = _surplus_town(cw, t, 0.97)
    assert cw._grid_f1_gate_closed(t)
    assert cw.try_form_generator(t) is None
    # wf0 output vanishes: delivered falls by wf0 share class.
    cw.grid_state[t]["delivered"] = demand * 0.40
    cw.grid_state[t]["shortfall"] = demand * 0.60
    assert not cw._grid_f1_gate_closed(t)
    assert cw.try_form_generator(t) is not None


def test_off_flag_parent_forms():
    cw, towns = _world(); t = towns[0]
    _surplus_town(cw, t, 0.97)
    cw._grid_f1_off = True
    assert not cw._grid_f1_gate_closed(t)
    assert cw.try_form_generator(t) is not None


def test_dial_recomputation_and_tamper():
    # Post-D F0 surplus snapshots delivered/healthy_cap,
    # F5 both seeds 360+720 pooled (cells-evidence table).
    vals = [0.763522, 0.774558, 0.779606, 0.796065, 0.801404,
            0.810364, 0.817629, 0.824291, 0.828091, 0.829766]
    dial = 1.0 / statistics.median(vals)
    assert abs(dial - GRID_F1_DIAL) < 0.001
    assert GRID_F1_DIAL > 1.0
    # Tamper dial +-0.01 reds against recomputation.
    assert abs((GRID_F1_DIAL + 0.01) - dial) >= 0.001
    assert abs((GRID_F1_DIAL - 0.01) - dial) >= 0.001


def test_checkpoint_held_no_new_fields():
    cw, _towns = _world()
    assert not hasattr(cw, "_grid_f1_off")
