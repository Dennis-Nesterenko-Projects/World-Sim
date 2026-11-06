"""Clock-grace reader tests (SE-panel Q2 follow-up lane).

Grace is recorded on COperation.grace_until_day at opening. The
closure clock in food_chain.py must honour it: a site inside grace
never closes for starvation; closure fires once grace expires; an
operation whose instance state lacks the field (the pre-trio
checkpoint shape) closes as before. Day is advanced explicitly
between _food_step calls, the same direct-drive pattern as
test_processor_starvation_closure.
"""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from world_sim.construction import COperation
from world_sim.food_chain import FoodChainWorld


def _op(eid, town, output, kind, capacity, workforce, margin, sector="Food"):
    return COperation(
        entity_id=eid, name=f"{town} {output} test", town=town,
        output=output, inputs={}, capacity=capacity,
        workforce=workforce, labourers=workforce * 0.7,
        skilled=workforce * 0.3, price=1.0 if output == "grain" else 6.0,
        margin=margin, sector=sector, kind=kind, resource="grain" if kind == "farm" else "")


def _starving_world(grace_until_day):
    w = FoodChainWorld(seed=20261024)
    w.step()
    con = w._construction()
    # A zero-workforce farm exists (supply infrastructure present)
    # but harvests nothing, so the processor starves.
    farm = _op("grace_farm", TOWN_IRON, "grain", "farm", 10.0, 0.0, -1.1)
    food = _op("grace_food", TOWN_IRON, "food", "enterprise", 10.0, 10.0, 2.9)
    food.grace_until_day = grace_until_day
    con.operations[farm.entity_id] = farm
    con.operations[food.entity_id] = food
    return w, con, food


def _starve_day(w, day):
    w.day = day
    w.town_state[TOWN_IRON].grain_stock = 0.0
    w._food_step()


def test_site_within_grace_does_not_close_at_three_starved_days():
    w, con, food = _starving_world(grace_until_day=100)
    for day in (1, 2, 3):
        _starve_day(w, day)
    assert food.entity_id in con.operations
    assert not any(c["entity_id"] == food.entity_id for c in w.closures)
    # The clock keeps counting; only the closure firing is gated.
    assert w._starved[food.entity_id] == 3


def test_closure_fires_once_grace_expires():
    w, con, food = _starving_world(grace_until_day=4)
    for day in (1, 2, 3):
        _starve_day(w, day)
    assert food.entity_id in con.operations
    assert not any(c["entity_id"] == food.entity_id for c in w.closures)
    _starve_day(w, 4)
    assert food.entity_id not in con.operations
    recorded = [c for c in w.closures if c["entity_id"] == food.entity_id]
    assert len(recorded) == 1
    assert recorded[0]["day"] == 4


def test_operation_lacking_grace_field_closes_as_before():
    w, con, food = _starving_world(grace_until_day=0)
    del food.grace_until_day
    # Pre-trio checkpoint shape: the key is absent from instance state.
    assert "grace_until_day" not in food.__dict__
    for day in (1, 2, 3):
        _starve_day(w, day)
    assert food.entity_id not in con.operations
    assert any(c["entity_id"] == food.entity_id for c in w.closures)
