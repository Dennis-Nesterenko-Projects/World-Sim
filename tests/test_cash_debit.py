"""Tests for the F3 cash-debit reader (FT lane C2: pool_to_store).

The pool reimburses a store at retail for the food it bought for
the town's households; the reader recomputes the summed
pool_to_store rows against the market's published cumulative
household store purchases per town.
"""
from world_sim.cash_debit import (
    EDGE_FAMILY_TO_STORE,
    EDGE_POOL_TO_STORE,
    CashDebitReader,
    DebitRow,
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
    # T3: the pool writer is deleted; the row is appended
    # directly (test_f3.py re-scope pattern). The reader leg
    # is proved without resurrecting the deleted writer.
    led, mkt, reader = _reader({"Fenley": 25.0})
    row = DebitRow(day=1, town="Fenley", kind="store_payment",
                   amount=25.0, payer="pool:Fenley", payee="store:st_1",
                   balance_before=100.0, balance_after=75.0,
                   source_counterpart="pool_to_store", identity_gap=0.0,
                   edge=EDGE_POOL_TO_STORE).to_dict()
    led.debit_rows.append(row)
    assert row["edge"] == EDGE_POOL_TO_STORE
    reader.step(1)
    assert reader.maxima["pool_to_store_vs_store_sales"] == 0.0
    ok, checks, gaps = reader.validate()
    assert ok, gaps


def test_pool_to_store_mismatch_fails():
    # A store payment that does not match the market's published
    # cumulative store purchases fails the reader loud.
    led, mkt, reader = _reader({"Fenley": 25.0})
    led.debit_rows.append(DebitRow(
        day=1, town="Fenley", kind="store_payment", amount=26.0,
        payer="pool:Fenley", payee="store:st_1",
        balance_before=100.0, balance_after=74.0,
        source_counterpart="pool_to_store", identity_gap=0.0,
        edge=EDGE_POOL_TO_STORE).to_dict())
    reader.step(1)
    assert reader.maxima["pool_to_store_vs_store_sales"] == 1.0
    ok, _checks, gaps = reader.validate()
    assert not ok
    assert gaps


def test_live_publish_wiring_family_to_store_rows_and_reader_identity():
    # G6 re-scope (family-cash re-rule Q2, 2026-11-28): LIVE wiring,
    # not a fake market. A real HouseholdCashWorld run (default
    # FoodChainWorld base, seed 20261024) publishes store food
    # purchases from the live Phase 3 + arrival + Phase 4 sites;
    # the wrapper's step() debits family_to_store rows from the
    # published diff (ruled G6 move: named families pay the store,
    # never the pool); the live reader's identity holds exactly.
    # First family_to_store row lands day 281 on the fix tip
    # (probe: 102 rows / $48,626.50 by day 360, ZERO
    # pool_to_store rows) -- so this test proves the WIRING
    # (rows + identity), not the magnitude; magnitude is the
    # probe's job (both seeds, 360d).
    world = HouseholdCashWorld(seed=20261024)
    world.run(360)
    rows = [r for r in world.ledger.debit_rows
            if r["edge"] == EDGE_FAMILY_TO_STORE]
    assert rows, "no family_to_store rows on the live run"
    # G6: the pool edge is gone on the live run -- no pool pays a store.
    assert not [r for r in world.ledger.debit_rows
                if r["edge"] == EDGE_POOL_TO_STORE]
    assert world._market.household_store_purchases
    by_town = dict(world._market.household_store_purchases_by_town)
    assert by_town
    # Independent recomputation (Grid C+D 6267): per-town
    # paid + funded-partial base shortfall == published. The
    # shortfall is recorded production state
    # (food_reimbursement_rows base_shortfall, store bears it,
    # 6151), filed with look-count, never netted silently.
    _reimb = getattr(world._market, "food_reimbursement_rows", []) or []
    _short_by_town = {}
    _short_rows = 0
    for _r in _reimb:
        if float(_r["base_shortfall"]) > 1e-9:
            _short_rows += 1
            _short_by_town[_r["town"]] = (
                _short_by_town.get(_r["town"], 0.0)
                + float(_r["base_shortfall"]))
    for town, total in by_town.items():
        row_total = sum(float(r["amount"]) for r in rows
                        if r["town"] == town)
        # H3: household food store_credit third term.
        _hh = sum(float(_r.get("store_credit", 0.0))
                  for _r in _reimb if _r["town"] == town)
        assert abs(row_total + _hh + _short_by_town.get(town, 0.0)
                   - total) <= 1e-6, (town, row_total, _hh, total)
    if sum(_short_by_town.values()) > 1e-9:
        assert _short_rows > 0
        assert world.ledger.anomalies
    assert world.reader.maxima["family_to_store_vs_store_sales"] <= 1e-6
    ok, _checks, gaps = world.reader.validate()
    assert ok, gaps
