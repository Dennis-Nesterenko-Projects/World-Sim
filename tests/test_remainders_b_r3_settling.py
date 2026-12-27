"""Remainders Lane B R3-zero + grid settling (register 6305 Q2).

Extraction from stopped candidate 2a7e406d: R3 identity bars
+ synthetic absent/skipped fixtures + grid bar only, zero R5
ops wage flow (ops stays unproved, net credited 0.0).
Record-only absent_due/unpaid_present naming; _r3_off =
parent (merge145) exact record form. Identity / existence,
no absolute pins. Claim form: absent_due, skipped-tax and
grid zero-finding; never R3/grid closed.
"""
import math

import pytest

from world_sim.f5_world import F5World
from world_sim.household_cash import (
    R3_CLAIM, HouseholdCashWorld, r3_identity)

TOL = 1e-6


def _run(days=360, seed=20261024, **flags):
    w = HouseholdCashWorld(base=F5World(seed=seed))
    for k, v in flags.items():
        setattr(w, k, v)
    for _ in range(days):
        w.step()
    return w


@pytest.fixture(scope="module")
def live():
    return {seed: _run(seed=seed) for seed in (20261024, 20261025)}


def test_live_r3_zero_identity_grid_bar(live):
    for seed, w in live.items():
        rows = w.ledger.money_rows_cum
        assert rows, seed
        ident = r3_identity(rows)
        assert ident["due"] > 0 and ident["paid"] > 0, seed
        assert abs(ident["due_gap"]) <= TOL * ident["due"]
        assert abs(ident["paid_gap"]) <= TOL * ident["paid"]
        # zero branch live: >0 is STOP+panel, never flow here
        assert ident["absent_due"] == 0.0, (seed, ident)
        assert ident["tax_skipped"] == 0.0, (seed, ident)
        slot = w.ledger.shadow_settlement_cum["market_household"]
        assert slot["absent_due"] == 0.0
        assert abs(slot["due"] - slot["paid"]
                   - slot["unpaid_present"]
                   - slot["absent_due"]) <= TOL * slot["due"]
        # grid bar-only zero-finding, never paid/proved
        for town, rec in w._companies.wage_trace_cum.get(
                "grid", {}).items():
            assert rec["gross"] == 0.0, (seed, town, rec)
            assert rec["net_credited"] == 0.0
            assert rec["proved"] is False
        # R5 landed (merge147 lane): ops proved live beside
        # absent/skipped/grid zero-finding above; identity per town
        ops = w._companies.wage_trace_cum["ops"]
        assert math.fsum(r["gross"] for r in ops.values()) > 0
        assert math.fsum(r["net_credited"]
                         for r in ops.values()) > 0
        for rec in ops.values():
            assert rec["proved"] is True, (seed, rec)
            assert abs(rec["gross"] - rec["withholding"]
                       - rec["net_credited"] - rec["unpaid"]
                       ) <= TOL * max(rec["gross"], 1.0)


def test_r3_off_parent_record_form():
    w = _run(days=120, _r3_off=True)
    slot = w.ledger.shadow_settlement_cum["market_household"]
    assert slot.get("absent_due", 0.0) == 0.0
    assert "absent_due" not in slot
    assert "unpaid_present" not in slot
    rows = w.ledger.money_rows_cum
    assert rows
    assert all("absent_due" not in r for r in rows)
    assert all("unpaid_present" not in r for r in rows)
    # identity still closes on parent-form rows (defaults)
    ident = r3_identity(rows)
    assert ident["absent_due"] == 0.0
    assert ident["tax_skipped"] == 0.0
    assert abs(ident["due_gap"]) <= TOL * ident["due"]
    assert abs(ident["paid_gap"]) <= TOL * ident["paid"]
    assert HouseholdCashWorld._r3_off is False


def test_tamper_absent_pooled():
    rows = [
        {"due": 100.0, "paid": 60.0, "seller_net": 54.0,
         "tax_credits": {"town": 6.0}, "tax_skipped": {},
         "absent_due": 0.0, "unpaid_present": 40.0,
         "unpaid": 40.0},
        {"due": 50.0, "paid": 0.0, "seller_net": 0.0,
         "tax_credits": {}, "tax_skipped": {},
         "absent_due": 50.0, "unpaid_present": 0.0,
         "unpaid": 50.0},
    ]
    ident = r3_identity(rows)
    assert ident["absent_due"] == 50.0 > 0  # synthetic >0
    assert ident["due_gap"] == 0.0 and ident["paid_gap"] == 0.0
    assert rows[1]["paid"] == 0.0  # absent never pooled into paid


def test_tamper_skipped_first_entry():
    from world_sim.market import MarketWorld
    m = MarketWorld.__new__(MarketWorld)
    m._find_obj = lambda name: None  # bare: no governments
    credits, skipped = m._pay_tax_split(
        "town_x", "household_market_tax", 100.0,
        {"country": 0.05, "state": 0.03, "county": 0.01,
         "town": 0.01})
    assert credits == {}  # never defaulted to first entry
    assert sum(skipped.values()) == pytest.approx(10.0)
    assert sum(skipped.values()) > 0  # synthetic >0


def test_tamper_grid_services_zero_claimed_paid(live):
    for seed, w in live.items():
        for rec in w._companies.wage_trace_cum.get(
                "grid", {}).values():
            assert rec["proved"] is False
            assert rec["net_credited"] == 0.0
        # services: 0 live rows at census; if present, identity
        # only, no existence claim asserted here
        for rec in w._companies.wage_trace_cum.get(
                "services", {}).values():
            assert abs(rec["gross"] - rec["withholding"]
                       - rec["net_credited"]
                       - rec.get("unpaid", 0.0)) <= 1e-6


def test_tamper_absent_skipped_zero_claimed_closed():
    assert "zero-finding" in R3_CLAIM
    assert "closed" not in R3_CLAIM
    assert "ops-wage-credited" not in R3_CLAIM
