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
from world_sim.household_cash import HouseholdCashLedger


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
