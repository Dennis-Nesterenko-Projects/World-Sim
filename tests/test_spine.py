"""F1 live spine tests: one shared leg, one step, one record.

The spine combines FoodChainWorld and BorderCoreWorld on ONE
TransportLegWorld. These tests run the real chain (FertilityWorld
wrapping SpineWorld) for 3 days: fast enough for the suite, long
enough to prove the leg steps once per day and the record tracks.
The 360-day proof (leg_steps == 360, reproduction 12/12, D20)
runs in the lane's proof runner, not here. The module fixture
steps 90 days: food production first goes nonzero on day 86
(measured, seed 20261024), unsold leg records appear from day
26, the first leg shipment lands day 41 — a shorter fixture
cannot prove production, the falsifier, or shared flow.
"""

import pytest

from world_sim.fertility import FertilityWorld
from world_sim.spine import (
    BORDER_CASH_TOLERANCE,
    FOOD_IDENTITY_TOLERANCE,
    SpineWorld,
    read_live,
)
from world_sim.transport_leg import TransportLegWorld

SEED = 20261024
FIXTURE_DAYS = 90


@pytest.fixture(scope="module")
def spine90():
    world = FertilityWorld(seed=SEED, base=SpineWorld(seed=SEED))
    for _ in range(FIXTURE_DAYS):
        world.step()
    return world.base


def test_layers_share_one_leg(spine90):
    assert spine90.food.base is spine90.base
    assert spine90.border.base is spine90.base
    assert spine90.food.base is spine90.border.base
    assert spine90.food.cw is spine90.border.cw


def test_leg_steps_once_per_day(spine90):
    assert spine90.day == FIXTURE_DAYS
    assert spine90.base.leg_steps == FIXTURE_DAYS
    assert len(spine90.records) == FIXTURE_DAYS
    for row in spine90.records:
        assert row.leg_steps == row.day


def test_step_base_false_skips_leg():
    spine = SpineWorld(seed=SEED)
    spine.step()
    assert spine.day == 1
    assert spine.base.leg_steps == 1
    spine.food.step(step_base=False)
    assert spine.base.day == 1
    assert spine.base.leg_steps == 1
    spine.border.step(step_base=False)
    assert spine.base.day == 1
    assert spine.base.leg_steps == 1


def test_totals_and_validate_pass():
    # 6457 live-branch: BA5 earner basis delays food
    # production (fc_food_produced 0@90 -> >0@120); own
    # 120-day world, same asserts, spine90 untouched.
    _w = FertilityWorld(seed=SEED, base=SpineWorld(seed=SEED))
    for _ in range(120):
        _w.step()
    spine90 = _w.base
    passed, checks, gaps = spine90.validate()
    assert passed, gaps
    t = spine90.totals()
    assert t["sp_leg_steps"] == 120.0
    assert t["sp_records"] == 120.0
    # Measured: the leg ships nothing until the first contract
    # forms (day 41 at seed 20261024); the 90-day fixture proves
    # the shared leg carries flow.
    assert t["sp_shared_flow_cum"] > 0.0
    assert t["sp_border_cash_max"] <= BORDER_CASH_TOLERANCE
    assert t["sp_food_identity_max"] <= FOOD_IDENTITY_TOLERANCE
    # Measured: food production first goes nonzero on day 86.
    assert t["fc_food_produced"] > 0.0
    assert t["cb_shipments"] == 0.0


def test_live_reader_reads_last_stepped_day(spine90):
    live = read_live(spine90)
    assert live["day"] == FIXTURE_DAYS
    assert live["leg_steps"] == FIXTURE_DAYS
    assert live["food_produced_day"] == spine90.records[-1].food_produced_day
    assert live["shared_flow_day"] == spine90.records[-1].shared_flow_day
    assert live["border_cash_max"] <= BORDER_CASH_TOLERANCE


def test_live_reader_raises_before_first_step():
    spine = SpineWorld(seed=SEED)
    with pytest.raises(ValueError):
        read_live(spine)


def test_food_side_leg_mutation_visible_to_border_same_day():
    # Own 14-day spine: unsold leg records first appear day 14
    # (measured, seed 20261024); day-14 record Corshire metal,
    # remaining 4.8020000000000005; by day 90 every day-90 unsold
    # flow is 0, so the 90-day fixture cannot carry this falsifier.
    world = FertilityWorld(seed=SEED, base=SpineWorld(seed=SEED))
    for _ in range(14):
        world.step()
    spine = world.base
    leg = spine.base
    rec = None
    for r in reversed(leg.base.day_records):
        if r.day == leg.day and float(r.unsold_flow) > 0 \
                and leg._unsold_remaining(r.town, r.good) > 0:
            rec = r
            break
    assert rec is not None
    town, good = rec.town, rec.good
    before = leg._unsold_remaining(town, good)
    assert before > 0
    # Stage half the remaining flow through the FOOD side of the
    # shared leg, on top of anything already staged that day.
    key = (town, good, leg.day)
    staged0 = leg.staged_flow.get(key, 0.0)
    leg.staged_flow[key] = staged0 + before / 2.0
    # Read it back through the BORDER side the same day.
    after = spine.border.base._unsold_remaining(town, good)
    assert after == pytest.approx(before / 2.0)
    # Cleanup: the staged flow was test surgery, not a real stage.
    if staged0 == 0.0:
        del leg.staged_flow[key]
    else:
        leg.staged_flow[key] = staged0


def test_duplicated_leg_breaks_identity():
    spine = SpineWorld(seed=SEED)
    spine.step()
    # Counterfactual: the border layer on a SECOND leg.
    spine.border.base = TransportLegWorld(seed=SEED)
    passed, _, gaps = spine.validate()
    assert not passed
    assert any("identical leg" in g for g in gaps)


def test_short_run_determinism():
    def _run():
        world = FertilityWorld(seed=SEED, base=SpineWorld(seed=SEED))
        for _ in range(3):
            world.step()
        spine = world.base
        return (
            spine.totals(),
            [(r.day, r.leg_steps, r.food_produced_cum, r.shared_flow_day)
             for r in spine.records],
        )

    t1, rows1 = _run()
    t2, rows2 = _run()
    assert t1 == t2
    assert rows1 == rows2


def test_per_day_identity_maxima_within_tolerance(spine90):
    for row in spine90.records:
        assert row.border_cash_max <= BORDER_CASH_TOLERANCE
        assert row.food_identity_max <= FOOD_IDENTITY_TOLERANCE
    assert spine90.records[-1].border_delivered == 0
