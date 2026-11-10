"""Sale-backing lane tests (F5 follow-on, mechanism 2).

Distributor food trading with cash movement (cash-neutral for the
household leg, which is shadow by design): an intermediation-shortage
food distributor forms in a pure-shortage world, buys the day's flow
up to the day's demand capped by realizable physical stock, and sells
it from stock to households.  The food layer nets the sale against
the household draw so total consumption is unchanged, the masking
term is removed so the unbacked term must vanish, and the shared
record publishes filled-minus-physical per day with an alarm.

The module fixture steps 150 days: food production first goes nonzero
on day 86 (seed 20261024), the first intermediation distributor forms
on day 100 (Wenland), and all three towns have one by day 119, so 150
days covers formation and nonzero sales in every town.
"""

import pytest

from world_sim.f5_world import F5World
from world_sim.shared_stock import SharedStockRecord

SEED = 20261024
FIXTURE_DAYS = 150
TOWNS = ("Corshire", "Fenley", "Wenland")


@pytest.fixture(scope="module")
def sb_150():
    world = F5World(seed=SEED)
    for _ in range(FIXTURE_DAYS):
        world.step()
    return world


def _food_distributors(world):
    return [d for d in world.market.distributors.values()
            if d.good == "food"]


def test_intermediation_distributor_forms(sb_150):
    """A food distributor forms via the intermediation-shortage path."""
    dists = _food_distributors(sb_150)
    assert len(dists) >= 1
    paths = {d.formation_path for d in dists}
    assert "intermediation-shortage" in paths
    # The niche scan records the path.
    scans = [s for s in sb_150.market.niche_scans
             if s["good"] == "food"
             and s.get("formation_path") == "intermediation-shortage"]
    assert len(scans) >= 1


def test_distributor_food_sales_nonzero(sb_150):
    """Distributor sales and the shared sold total are nonzero."""
    t = sb_150.totals()
    assert t["fc_food_dist_sales"] > 0.0
    assert t["shared_sold_total"] > 0.0
    assert t["fc_food_dist_buys"] > 0.0


def test_unbacked_buys_within_tolerance(sb_150):
    """Unbacked buys vanish (within |1e-9|), not cancel."""
    t = sb_150.totals()
    assert abs(t["fc_food_dist_buys_unbacked"]) <= 1e-9
    assert abs(t["shared_unbacked_buys_food"]) <= 1e-9


def test_sale_backed_by_shared_stock_decrement(sb_150):
    """Per town, the distributor's sold total equals the food-stock
    decrement from its buys, within its closing stock + spoilage."""
    for town in TOWNS:
        st = sb_150.food.town_state[town]
        sold = sum(d.sold_total for d in _food_distributors(sb_150)
                   if d.town == town)
        bought_drawn = float(st.food_dist_buys_cum)
        stock_now = sum(d.stock for d in _food_distributors(sb_150)
                        if d.town == town)
        spoiled = sum(d.spoiled_total for d in _food_distributors(sb_150)
                      if d.town == town)
        # bought == drawn + unbacked; sold == bought - stock - spoiled.
        assert abs(sold - (bought_drawn - stock_now - spoiled)) <= 1e-6


def test_food_identity_after_masking_removal(sb_150):
    """Food identity holds without the masking term; validation passes."""
    t = sb_150.totals()
    assert t["shared_identity_gap_max_food"] <= 0.01
    assert t["f5_identity_gap_max_food"] <= 0.01
    passed, _checks, gaps = sb_150.validate()
    assert passed
    assert gaps == []


def test_masking_term_removed_from_source():
    """The unbacked masking subtraction is gone from both identities."""
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    food = (root / "world_sim" / "food_chain.py").read_text()
    shared = (root / "world_sim" / "shared_stock.py").read_text()
    assert "- st.food_dist_buys_unbacked_cum" not in food
    assert "- float(st.food_dist_buys_unbacked_cum)" not in shared


def test_settling_publishes_per_day(sb_150):
    """Settling check publishes filled-minus-physical per town per day."""
    t = sb_150.totals()
    assert "shared_settling_max_food" in t
    assert "shared_settling_alarms_food" in t
    for town in TOWNS:
        rec = sb_150.book.records[(town, "food")]
        assert len(rec.settling_days) == FIXTURE_DAYS
        for (day, filled, physical, settling) in rec.settling_days:
            assert settling == pytest.approx(filled - physical)


def test_settling_alarm_fires_on_forced_overfill():
    """The alarm fires when filled exceeds physical stock."""
    rec = SharedStockRecord(town="Corshire", good="food")
    assert rec.record_settling(day=1, filled=100.0, physical=50.0) is True
    assert rec.settling_alarms == 1
    assert rec.settling_max == pytest.approx(50.0)
    assert rec.record_settling(day=2, filled=40.0, physical=50.0) is False
    assert rec.settling_alarms == 1
    assert rec.settling_max == pytest.approx(50.0)


def test_food_stock_cap_bounded(sb_150):
    """The buy cap is nonnegative and never exceeds leftover + capacity."""
    for town in TOWNS:
        cap = sb_150.market._food_stock_cap(town)
        assert cap >= 0.0
        eff = sum(float(op.effective_capacity)
                  for op in sb_150.market._producers(town, "food"))
        st = sb_150.food.town_state[town]
        assert cap <= float(st.food_stock) + eff + 1e-9


def test_g1_reader_still_passes(sb_150):
    """G1 reads every day with zero defaults after the lane."""
    assert sb_150.g1.read_days == FIXTURE_DAYS
    assert sb_150.g1.defaults_emitted == 0
