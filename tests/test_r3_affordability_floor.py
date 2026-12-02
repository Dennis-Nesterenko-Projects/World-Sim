"""Tests for the R3 affordability floor (register 4617-4621).

Ruled mechanism (fork 1(a), take-cap + backstop): fill sites cap
take by buyer.cash / clearing; _transfer pays min(amount, cash)
and taxes ONLY the paid amount; the +10000 distributor allowance
is RULED AN ACCIDENT and removed; the pool takes the SAME floor.
A shortfall (paid < amount) routes to mkt_backstop_unpaid and
fails validate() loud, never silent. :7917 stays open (_penalty
shortfall fees are a separate debit outside _transfer).

Unit tests use a small MarketWorld built by __new__ (same shape as
test_border_s0) plus short live F5World runs for validate()/tamper.
The 360-day floor-hold proof lives in the lane's profile probe,
not here.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from world_sim.f5_world import F5World
from world_sim.market import (
    _GovernmentBuyer,
    MarketWorld,
)

SEED = 20261024
TOL = 1e-6


def _bare_market():
    """MarketWorld via __new__ with the stubs _transfer needs."""
    mw = MarketWorld.__new__(MarketWorld)
    mw.day = 5
    mw.transfer_tax_skipped = []
    mw.transfer_log = []
    mw.mkt_paid_total = 0.0
    mw.mkt_received_net_total = 0.0
    mw.mkt_tax_total = 0.0
    mw._policy_snapshot = {"Fenley": {
        "country": 0.05, "state": 0.03, "county": 0.02,
        "town_fee": 0.01, "road_factor": 1.0}}
    mw._governments = lambda: None
    mw._find_obj = lambda name: None
    return mw


def _buyer(cash, name="buyer"):
    return SimpleNamespace(cash=cash, name=name, entity_id=name)


def _seller(cash=0.0, name="seller"):
    return SimpleNamespace(cash=cash, name=name, entity_id=name)


def test_transfer_pays_min_of_amount_and_cash():
    mw = _bare_market()
    buyer = _buyer(100.0)
    seller = _seller()
    paid, tax = mw._transfer(buyer, seller, 1000.0, "Fenley", "spot_sale")
    assert paid == 100.0
    assert tax == pytest.approx(100.0 * 0.11)
    assert buyer.cash == 0.0
    assert seller.cash == pytest.approx(100.0 - tax)
    assert mw.mkt_paid_total == 100.0
    assert mw.mkt_received_net_total == pytest.approx(100.0 - tax)
    assert mw.mkt_tax_total == pytest.approx(tax)


def test_transfer_full_payment_when_affordable():
    mw = _bare_market()
    buyer = _buyer(10000.0)
    seller = _seller(100.0)
    paid, tax = mw._transfer(buyer, seller, 1000.0, "Fenley", "spot_sale")
    assert paid == 1000.0
    assert tax == pytest.approx(1000.0 * 0.11)
    assert buyer.cash == 9000.0
    assert seller.cash == pytest.approx(100.0 + 1000.0 - tax)
    assert getattr(mw, "mkt_backstop_unpaid", []) == []
    assert float(getattr(mw, "mkt_backstop_shortfall_total", 0.0)) == 0.0


def test_transfer_broke_buyer_pays_zero_and_records_backstop():
    mw = _bare_market()
    buyer = _buyer(0.0)
    seller = _seller()
    paid, tax = mw._transfer(buyer, seller, 250.0, "Fenley", "spot_sale")
    assert paid == 0.0
    assert tax == 0.0
    assert buyer.cash == 0.0
    assert seller.cash == 0.0
    assert len(mw.mkt_backstop_unpaid) == 1
    rec = mw.mkt_backstop_unpaid[0]
    assert rec["requested"] == 250.0
    assert rec["paid"] == 0.0
    assert rec["shortfall"] == 250.0
    assert rec["kind"] == "spot_sale"
    assert mw.mkt_backstop_shortfall_total == 250.0


def test_transfer_negative_cash_buyer_pays_zero():
    mw = _bare_market()
    buyer = _buyer(-50.0)
    seller = _seller()
    paid, tax = mw._transfer(buyer, seller, 250.0, "Fenley", "spot_sale")
    assert paid == 0.0
    assert tax == 0.0
    assert buyer.cash == -50.0


def test_transfer_government_buyer_settles_in_full():
    mw = _bare_market()

    class Gov:
        def __init__(self, start):
            self.treasury = start
            self.revenue_total = 0.0
            self.spending_total = 0.0

        def add_revenue(self, amount):
            self.treasury += amount
            self.revenue_total += amount

        def add_spending(self, amount):
            self.treasury -= amount
            self.spending_total += amount

    gov = Gov(50.0)
    mw._governments = lambda: SimpleNamespace(governments={"g1": gov})
    mw.cw = SimpleNamespace()
    buyer = _GovernmentBuyer(mw, "g1")
    seller = _seller()
    paid, tax = mw._transfer(buyer, seller, 1000.0, "Fenley", "spot_sale")
    assert paid == 1000.0
    assert gov.treasury == pytest.approx(50.0 - 1000.0)
    assert getattr(mw, "mkt_backstop_unpaid", []) == []


def test_transfer_government_buyer_settles_in_full():
    # Capital-pool replacement: the pool buyer is deleted. The
    # government buyer (the replacement adapter for government
    # payers) settles in full -- treasuries run deficits by design,
    # so the R3 affordability floor does not apply to it.
    mw = _bare_market()
    treasury = {"town_fenley": 60.0}

    class FakeCW:
        def _government_treasury(self, gov_id):
            return treasury[gov_id]

        def _debit_sponsor(self, kind, gov_id, town, amount):
            before = treasury[gov_id]
            treasury[gov_id] -= amount
            return before, treasury[gov_id]

        def _credit_government(self, gov_id, amount):
            treasury[gov_id] += amount

    mw.cw = FakeCW()
    buyer = _GovernmentBuyer(mw, "town_fenley")
    seller = _seller()
    paid, tax = mw._transfer(buyer, seller, 1000.0, "Fenley", "spot_sale")
    assert paid == 1000.0
    assert treasury["town_fenley"] == pytest.approx(60.0 - 1000.0)
    assert len(getattr(mw, "mkt_backstop_unpaid", [])) == 0


def test_transfer_log_records_paid_and_requested():
    mw = _bare_market()
    buyer = _buyer(100.0)
    seller = _seller()
    mw._transfer(buyer, seller, 1000.0, "Fenley", "spot_sale")
    assert len(mw.transfer_log) == 1
    row = mw.transfer_log[0]
    assert row["amount"] == 100.0
    assert row["requested"] == 1000.0
    assert row["kind"] == "spot_sale"


def test_per_kind_totals_decompose():
    mw = _bare_market()
    mw._transfer(_buyer(10000.0), _seller(), 1000.0, "Fenley", "spot_sale")
    mw._transfer(_buyer(10000.0), _seller(), 500.0, "Fenley",
                 "distributor_buy")
    assert mw.mkt_paid_by_kind["spot_sale"] == 1000.0
    assert mw.mkt_paid_by_kind["distributor_buy"] == 500.0
    for kind in ("spot_sale", "distributor_buy"):
        assert abs(mw.mkt_paid_by_kind[kind] - (
            mw.mkt_received_by_kind[kind] + mw.mkt_tax_by_kind[kind])) <= TOL


@pytest.fixture(scope="module")
def f5_5():
    world = F5World(seed=SEED)
    for _ in range(5):
        world.step()
    return world


def test_live_market_validates_clean(f5_5):
    passed, _checks, gaps = f5_5.market.validate()
    assert passed, f"validate gaps: {gaps}"
    totals = f5_5.market.totals()
    assert totals["market_backstop_firings"] == 0.0
    assert totals["market_backstop_shortfall_total"] == 0.0
    # Per-kind aggregates live on the market object, not in totals()
    # (totals() stays scalar-only so the checkpoint roundtrip test
    # can diff every key arithmetically).
    paid = getattr(f5_5.market, "mkt_paid_by_kind", {})
    received = getattr(f5_5.market, "mkt_received_by_kind", {})
    tax = getattr(f5_5.market, "mkt_tax_by_kind", {})
    for kind in paid:
        assert abs(paid[kind] - (received[kind] + tax[kind])) <= TOL


def test_tamper_paid_total_plus_one_caught(f5_5):
    mkt = f5_5.market
    mkt.mkt_paid_total += 1.0
    try:
        passed, _checks, gaps = mkt.validate()
        assert not passed
        assert any("transfer identity" in g for g in gaps)
    finally:
        mkt.mkt_paid_total -= 1.0


def test_tamper_forged_backstop_record_caught(f5_5):
    mkt = f5_5.market
    if getattr(mkt, "mkt_backstop_unpaid", None) is None:
        mkt.mkt_backstop_unpaid = []
    mkt.mkt_backstop_unpaid.append({
        "day": mkt.day, "kind": "spot_sale", "town": "Fenley",
        "buyer": "forged", "seller": "forged",
        "requested": 10.0, "paid": 0.0, "shortfall": 10.0})
    mkt.mkt_backstop_shortfall_total = 10.0
    try:
        passed, _checks, gaps = mkt.validate()
        assert not passed
        assert any("backstop fired" in g for g in gaps)
    finally:
        mkt.mkt_backstop_unpaid.pop()
        mkt.mkt_backstop_shortfall_total = 0.0


def test_tamper_spot_settled_cash_plus_one_caught(f5_5):
    mkt = f5_5.market
    rec = mkt.day_records[0]
    rec.spot_settled_cash += 1.0
    try:
        passed, _checks, gaps = mkt.validate()
        assert not passed
        assert any("spot settlement" in g for g in gaps)
    finally:
        rec.spot_settled_cash -= 1.0


def test_backstop_record_fails_validate_live(f5_5):
    mkt = f5_5.market
    buyer = _buyer(0.0)
    seller = _seller()
    paid, _tax = mkt._transfer(buyer, seller, 10.0, "Fenley", "spot_sale")
    assert paid == 0.0
    passed, _checks, gaps = mkt.validate()
    assert not passed
    assert any("backstop fired" in g for g in gaps)
    # Clean up so the shared fixture stays valid for later tests.
    mkt.mkt_backstop_unpaid.clear()
    mkt.mkt_backstop_shortfall_total = 0.0
    mkt.mkt_paid_total -= 0.0
