"""Tests for the F3 cash-debit reader (FT lane C2: pool_to_store).

The pool reimburses a store at retail for the food it bought for
the town's households; the reader recomputes the summed
pool_to_store rows against the market's published cumulative
household store purchases per town.
"""
from world_sim.cash_debit import (
    EDGE_POOL_TO_STORE,
    CashDebitReader,
)
from world_sim.household_cash import (
    HouseholdCashLedger,
    HouseholdCashWorld,
)


class _Market:
    def __init__(self, store_purchases_by_town):
        self.household_store_purchases_by_town = dict(
            store_purchases_by_town)
        self.day_records = []

    def household_shadow_by_town(self):
        return {}


def _reader(store_purchases_by_town):
    led = HouseholdCashLedger()
    mkt = _Market(store_purchases_by_town)
    reader = CashDebitReader(
        ledger=led, market=mkt, safety_net=None, governments=None)
    return led, mkt, reader


def test_pool_to_store_row_and_reader_identity():
    led, mkt, reader = _reader({"Fenley": 25.0})
    led.ensure_pool("Fenley")
    pool = led.pools["Fenley"]
    pool.credit("wages_net", 100.0)
    before = float(pool.balance)
    pool.debit("store_payment", 25.0)
    after = float(pool.balance)
    row = led.record_store_payment(1, "Fenley", "st_1", 25.0, before, after)
    assert row["edge"] == EDGE_POOL_TO_STORE
    reader.step(1)
    assert reader.maxima["pool_to_store_vs_store_sales"] == 0.0
    ok, checks, gaps = reader.validate()
    assert ok, gaps


def test_pool_to_store_mismatch_fails():
    # A store payment that does not match the market's published
    # cumulative store purchases fails the reader loud.
    led, mkt, reader = _reader({"Fenley": 25.0})
    led.ensure_pool("Fenley")
    pool = led.pools["Fenley"]
    pool.credit("wages_net", 100.0)
    before = float(pool.balance)
    pool.debit("store_payment", 26.0)
    after = float(pool.balance)
    led.record_store_payment(1, "Fenley", "st_1", 26.0, before, after)
    reader.step(1)
    assert reader.maxima["pool_to_store_vs_store_sales"] == 1.0
    ok, _checks, gaps = reader.validate()
    assert not ok
    assert gaps


def test_live_publish_wiring_pool_to_store_rows_and_reader_identity():
    # FT fix (b): LIVE wiring, not a fake market. A real
    # HouseholdCashWorld run (default FoodChainWorld base, seed
    # 20261024) publishes store food purchases from the live
    # Phase 3 + arrival + Phase 4 sites; the wrapper's step()
    # debits pool_to_store rows from the published diff; the live
    # reader's identity holds exactly. First pool_to_store row
    # lands day 277 (Fenley, probed live on the fix tree); the
    # run covers exactly that day. The Fenley first publish is
    # dust-quantity (1.99e-28) -- the town's stores acquire
    # ~nothing that early in permanent shortage -- so this test
    # proves the WIRING (rows + identity), not the magnitude;
    # magnitude is the probe's job (both seeds, 360d).
    world = HouseholdCashWorld(seed=20261024)
    world.run(277)
    rows = [r for r in world.ledger.debit_rows
            if r["edge"] == EDGE_POOL_TO_STORE]
    assert rows, "no pool_to_store rows on the live run"
    assert world._market.household_store_purchases
    by_town = dict(world._market.household_store_purchases_by_town)
    assert by_town
    # Independent recomputation: per-town row totals == published.
    for town, total in by_town.items():
        row_total = sum(float(r["amount"]) for r in rows
                        if r["town"] == town)
        assert row_total == total
    assert world.reader.maxima["pool_to_store_vs_store_sales"] == 0.0
    ok, _checks, gaps = world.reader.validate()
    assert ok, gaps
