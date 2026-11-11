"""F4 tests: the production reader bus and its live read.

``read_production`` is one pure function: it republishes stepped
production actuals per town per good per day, valued at the live
clearing price, never at the fixed REF_PRICE table. Grain has no
clearing price (it is a raw input, not a marketed good), so its
value is None, never invented. No new production, no stock, no
step, no firm system is tested here: the bus reads only.
"""

import pytest

from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.market import REF_PRICE
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
from world_sim.production_bus import GOODS, read_production

SEED = 20261024
FIXTURE_DAYS = 150  # grain starts day 47, food day 138
TOWNS = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)


def _snap(grain=0.0, food=0.0):
    return {
        t: {"grain_produced_cum": float(grain),
            "food_produced_cum": float(food)}
        for t in TOWNS
    }


def _prices(food_price=6.0):
    return {(t, "food"): float(food_price) for t in TOWNS}


# -- pure function -------------------------------------------------


def test_bus_returns_per_day_delta_and_live_price_value():
    rows = read_production(
        3, TOWNS, _snap(grain=30.0, food=25.0),
        _snap(grain=20.0, food=15.0), _prices(food_price=4.5))
    assert len(rows) == 6
    assert {(r["town"], r["good"]) for r in rows} == {
        (t, g) for t in TOWNS for g in GOODS}
    for row in rows:
        assert row["day"] == 3
        if row["good"] == "grain":
            assert row["quantity"] == 10.0
            # Grain is not a marketed good: no clearing price exists.
            assert row["clearing_price"] is None
            assert row["value"] is None
        else:
            assert row["quantity"] == 10.0
            assert row["clearing_price"] == 4.5
            assert row["value"] == 45.0


def test_bus_values_at_live_price_never_ref_price():
    # Live clearing price differs from the fixed table price.
    assert REF_PRICE["food"] != 4.5
    rows = read_production(
        1, TOWNS, _snap(food=10.0), _snap(), _prices(food_price=4.5))
    food_rows = [r for r in rows if r["good"] == "food"]
    assert all(r["value"] == 10.0 * 4.5 for r in food_rows)
    assert all(r["value"] != 10.0 * REF_PRICE["food"] for r in food_rows)


def test_bus_zero_actual_day_reports_zero():
    rows = read_production(5, TOWNS, _snap(7.0, 9.0), _snap(7.0, 9.0), _prices())
    assert all(r["quantity"] == 0.0 for r in rows)
    assert all(r["value"] == 0.0 for r in rows if r["good"] == "food")


def test_bus_raises_never_defaults_on_missing_town_or_key():
    with pytest.raises(KeyError):
        read_production(1, TOWNS, {"a": {}}, _snap(), _prices())
    bad = _snap()
    del bad[TOWN_IRON]["food_produced_cum"]
    with pytest.raises(KeyError):
        read_production(1, TOWNS, bad, _snap(), _prices())
    bad_prev = _snap()
    del bad_prev[TOWN_IRON]["grain_produced_cum"]
    with pytest.raises(KeyError):
        read_production(1, TOWNS, _snap(), bad_prev, _prices())
    with pytest.raises(ValueError):
        read_production(0, TOWNS, _snap(), _snap(), _prices())
    with pytest.raises(ValueError):
        read_production(1, (), _snap(), _snap(), _prices())


def test_bus_raises_on_falling_cumulative_and_negative_price():
    with pytest.raises(ValueError):
        read_production(2, TOWNS, _snap(5.0, 5.0), _snap(9.0, 9.0), _prices())
    with pytest.raises(ValueError):
        read_production(1, TOWNS, _snap(food=5.0), _snap(), _prices(-1.0))


# -- falsifiers ----------------------------------------------------


def test_falsifier_perturbed_production_moves_bus():
    base = read_production(1, TOWNS, _snap(10.0, 10.0), _snap(), _prices())
    moved = _snap(10.0, 10.0)
    moved[TOWN_GRAIN]["food_produced_cum"] = 20.0
    pert = read_production(1, TOWNS, moved, _snap(), _prices())
    by_key = {(r["town"], r["good"]): r["quantity"] for r in pert}
    base_by_key = {(r["town"], r["good"]): r["quantity"] for r in base}
    assert by_key[(TOWN_GRAIN, "food")] - base_by_key[(TOWN_GRAIN, "food")] == 10.0
    assert by_key[(TOWN_GRAIN, "grain")] == base_by_key[(TOWN_GRAIN, "grain")]


def test_falsifier_identical_bus_requires_identical_actuals():
    day_a = read_production(1, TOWNS, _snap(10.0, 10.0), _snap(), _prices())
    day_b = read_production(
        2, TOWNS, _snap(13.0, 10.0), _snap(10.0, 10.0), _prices())
    assert [r["quantity"] for r in day_a] != [r["quantity"] for r in day_b]


def test_falsifier_disabled_layer_refuses_base_only_totals():
    # Base-only totals carry no production keys: the bus must raise,
    # never pass on them.
    with pytest.raises(KeyError):
        read_production(1, TOWNS, {"x": {}}, {"x": {}}, _prices())


def test_falsifier_duplicated_leg_breaks_identity():
    rows = read_production(1, TOWNS, _snap(10.0, 12.0), _snap(), _prices())
    source_total = sum(10.0 for _ in TOWNS) + sum(12.0 for _ in TOWNS)
    bus_total = sum(r["quantity"] for r in rows)
    assert abs(bus_total - source_total) <= 1e-6
    assert abs(2.0 * bus_total - source_total) > 1e-6


# -- live read -----------------------------------------------------


@pytest.fixture(scope="module")
def f4_10():
    """Composite world, 150 days, bus read daily from live state."""
    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    food = f5.spine.food
    market = f5.market
    prev = {t: {"grain_produced_cum": 0.0, "food_produced_cum": 0.0}
            for t in TOWNS}
    rows = []
    max_diff = 0.0
    for day in range(1, FIXTURE_DAYS + 1):
        world.step()
        cur = {
            t: {"grain_produced_cum": float(food.town_state[t].grain_produced_cum),
                "food_produced_cum": float(food.town_state[t].food_produced_cum)}
            for t in TOWNS
        }
        prices = {}
        for rec in market.day_records:
            if rec.day == day and rec.clearing_price is not None:
                prices[(rec.town, rec.good)] = float(rec.clearing_price)
        day_rows = read_production(day, TOWNS, cur, prev, prices)
        for row in day_rows:
            expect = cur[row["town"]][
                "grain_produced_cum" if row["good"] == "grain"
                else "food_produced_cum"] - prev[row["town"]][
                "grain_produced_cum" if row["good"] == "grain"
                else "food_produced_cum"]
            max_diff = max(max_diff, abs(row["quantity"] - expect))
        rows.extend(day_rows)
        prev = cur
    return world, f5, rows, max_diff


def test_live_bus_equals_source_layer_value(f4_10):
    _world, _f5, rows, max_diff = f4_10
    assert len(rows) == FIXTURE_DAYS * len(TOWNS) * len(GOODS)
    assert max_diff <= 1e-6
    # Grain never carries a value: no clearing price exists for it.
    assert all(r["value"] is None for r in rows if r["good"] == "grain")
    # Food values use the live clearing price when a record exists.
    priced = [r for r in rows if r["good"] == "food"
              and r["clearing_price"] is not None]
    assert priced
    assert all(r["value"] == r["quantity"] * r["clearing_price"]
               for r in priced)


def test_live_coverage_and_nonzero_production(f4_10):
    _world, _f5, rows, _max_diff = f4_10
    for good in GOODS:
        days = {(r["town"], r["day"]) for r in rows if r["good"] == good}
        assert len(days) == FIXTURE_DAYS * len(TOWNS)
        assert any(r["quantity"] > 0.0 for r in rows if r["good"] == good)


def test_live_validate_shapes(f4_10):
    world, f5, _rows, _max_diff = f4_10
    passed, _checks, gaps = world.validate()
    assert passed is True
    assert gaps == []
    border = f5.spine.border.validate()
    assert isinstance(border, tuple) and len(border) == 3
    assert border[0] is True
    food = f5.spine.food.validate()
    assert isinstance(food, tuple) and len(food) == 3
    assert food[0] is True


def _context():
    return {
        "leg": {"shipped_qty": 10.0},
        "border": {"cb_tariff_moves": 2.0},
        "market": {"market_market_days": 6.0},
    }


def test_bus_requires_movement_context_keys():
    rows = read_production(
        1, TOWNS, _snap(1.0, 1.0), _snap(), _prices(), _context())
    assert len(rows) == 6
    base_only = {
        "leg": {},
        "border": {"cb_tariff_moves": 2.0},
        "market": {"market_market_days": 6.0},
    }
    with pytest.raises(KeyError):
        read_production(1, TOWNS, _snap(1.0, 1.0), _snap(), _prices(), base_only)
    no_market = _context()
    del no_market["market"]
    with pytest.raises(KeyError):
        read_production(1, TOWNS, _snap(1.0, 1.0), _snap(), _prices(), no_market)
    bad_integration = _context()
    bad_integration["integration"] = {"labour_claims_total": 1.0}
    with pytest.raises(KeyError):
        read_production(
            1, TOWNS, _snap(1.0, 1.0), _snap(), _prices(), bad_integration)
    good_integration = _context()
    good_integration["integration"] = {"labour_supply_total": 5.0}
    rows = read_production(
        1, TOWNS, _snap(1.0, 1.0), _snap(), _prices(), good_integration)
    assert len(rows) == 6
