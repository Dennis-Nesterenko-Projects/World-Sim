"""Tests for the FOOD :14894 lane (food double-count, Step 1).

The market sold food from processor capacity, not physical stock,
while the food layer separately consumed the same household need
from the town food stock: one meal counted twice.  The lane adds:

- record: per-town filled-minus-physical food in
  FoodChainWorld.totals() (fc_food_filled_minus_physical[_max]);
- live reader: validate() alarms "food market fill exceeds physical
  in {town}" when a town's worst figure exceeds 0.01;
- chain step: household market fills draw from the town food stock
  (spot-flow debit in section 4, capped at the stock on hand after
  the distributor-buy debit; distributor sales were already debited
  at buy time and are not debited again), and the market caps food
  spot fills at realizable physical stock before Phase 3;
- closing measurement: on a grain-short day the market fill no
  longer exceeds physical production; the figure is 0.0 within
  1e-6 and nonzero exactly when the two ledgers diverge.

Two brief deviations are implemented, with the proof in the build
report: the brief's section 2.3 literal debit (flow + sold) would
double-debit distributor sales and break the food identity, so
only the spot flow is debited; section 2.4's conservation clause
as literally written is unsatisfiable for the sold leg (its stock
movement happens at buy time, on a different day than the sale),
so the coherent reading is implemented (the flow leg's stock
change equals minus the flow debit; the food identity holds).
"""
import sys
from pathlib import Path
from tests.helpers import TOWNS

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from world_sim.construction import COperation
from world_sim.f5_world import F5World
from world_sim.food_chain import FoodChainWorld
from world_sim.market import MarketDayRecord, MarketWorld
from world_sim.neutral_gen import TOWN_IRON

SEED = 20261024
FIXTURE_DAYS = 90


def _op(eid, town, output, kind, capacity, workforce, margin, sector="Food"):
    return COperation(
        entity_id=eid, name=f"{town} {output} test", town=town,
        output=output, inputs={}, capacity=capacity,
        workforce=workforce, labourers=workforce * 0.7,
        skilled=workforce * 0.3, price=1.0 if output == "grain" else 6.0,
        margin=margin, sector=sector, kind=kind, resource="grain" if kind == "farm" else "")


def _rig_with_record(flow, sold, stock):
    """Standalone FoodChainWorld with one synthetic market record.

    Steps day 1, sets the iron-town food stock, appends a food
    MarketDayRecord for the current day, then steps the food layer
    once so sections 1 and 4 read the record.
    """
    w = FoodChainWorld(seed=SEED)
    w.step()  # day 1: base chain stepped, no farms/food ops yet
    mkt = w._market()
    assert mkt is not None
    st = w.town_state[TOWN_IRON]
    st.food_stock = float(stock)
    mkt.day_records.append(MarketDayRecord(
        day=w.day, town=TOWN_IRON, good="food",
        flow_to_buyers=float(flow), sold_from_stock=float(sold)))
    w._food_step()
    return w


def test_record_zero_when_stock_covers_fill():
    w = _rig_with_record(flow=50.0, sold=0.0, stock=100.0)
    by_town = w.filled_minus_physical_by_town()
    assert by_town.get(TOWN_IRON, 0.0) == pytest.approx(0.0, abs=1e-6)
    totals = w.totals()
    assert totals["fc_food_filled_minus_physical"] == pytest.approx(0.0, abs=1e-6)
    assert totals["fc_food_filled_minus_physical_max"] == pytest.approx(0.0, abs=1e-6)
    _, _, gaps = w.validate()
    assert not any("food market fill exceeds physical" in g for g in gaps)


def test_record_and_alarm_when_stock_short():
    w = _rig_with_record(flow=50.0, sold=0.0, stock=10.0)
    assert w.filled_minus_physical_by_town()[TOWN_IRON] == pytest.approx(40.0, abs=1e-6)
    _, _, gaps = w.validate()
    assert any("food market fill exceeds physical in" in g
               and TOWN_IRON in g for g in gaps)
    assert any("filled 50.00 vs physical 10.00" in g for g in gaps)


def test_pre_fix_control_shows_nonzero_figure_and_no_debit():
    w = FoodChainWorld(seed=SEED)
    w._fill_debit_off = True
    mkt = w._market()
    assert mkt is not None
    mkt._fill_cap_off = True
    w.step()  # day 1, control flags already set
    st = w.town_state[TOWN_IRON]
    st.food_stock = 10.0
    mkt.day_records.append(MarketDayRecord(
        day=w.day, town=TOWN_IRON, good="food",
        flow_to_buyers=50.0, sold_from_stock=0.0))
    w._food_step()
    assert w.filled_minus_physical_by_town()[TOWN_IRON] == pytest.approx(50.0, abs=1e-6)
    assert st.food_market_fill_debit_cum == 0.0


@pytest.fixture(scope="module")
def f5_90():
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    return world


def test_market_fill_never_exceeds_physical_on_f5_stack():
    # 6457 live-branch: BA5 earner basis delays food flow
    # (max0.0@90 -> 14.027@150); own 150-day world, same
    # asserts, shared f5_90 fixture untouched.
    f5_90 = F5World(seed=SEED)
    for _ in range(150):
        f5_90.step()
    # Worst figure over the whole 150-day run, per town.
    worst = f5_90.food._filled_minus_physical_worst
    assert worst, "no market-fill record seen in 150 days"
    assert max(v[0] for v in worst.values()) == pytest.approx(0.0, abs=1e-6)
    totals = f5_90.food.totals()
    assert totals["fc_food_filled_minus_physical"] == pytest.approx(0.0, abs=1e-6)
    assert totals["fc_food_filled_minus_physical_max"] == pytest.approx(0.0, abs=1e-6)
    _, _, gaps = f5_90.food.validate()
    assert not any("food market fill exceeds physical" in g for g in gaps)
    # Non-vacuous: at least one food market record actually filled.
    flows = [r.flow_to_buyers + r.sold_from_stock
             for r in f5_90.market.day_records if r.good == "food"]
    assert flows and max(flows) > 0.0


def test_food_stock_cap_reads_derived_view():
    mkt = MarketWorld(seed=SEED)
    mkt.cw.food_derived = {"TestTown": {"stock": 100.0, "grain_stock": 50.0}}
    # No producers in TestTown: capacity 0, room 0, production 0.
    assert mkt._food_stock_cap("TestTown") == pytest.approx(100.0, abs=1e-9)
    assert mkt._food_stock_cap("Nowhere") == pytest.approx(0.0, abs=1e-9)


def test_pre_fix_flags_default_off():
    w = FoodChainWorld(seed=SEED)
    assert w._fill_debit_off is False
    w.step()
    mkt = w._market()
    assert mkt is not None
    assert mkt._fill_cap_off is False
