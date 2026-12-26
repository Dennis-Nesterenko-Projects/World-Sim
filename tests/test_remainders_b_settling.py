"""Remainders Lane B settling (register 6303).
R5 ops wage credited: withholding levy is cash -> un-net ==
debit == net (gross - existing withholding), atomic after
levy, employer-town family via existing proved-kind path.
R3 zero branch: absent/skipped identity bars + synthetic >0
fixtures, no flow. Grid bar-only zero-finding. Identity /
existence / materiality, no absolute pins. Checkpoint HELD.
Claim form: ops-wage-credited beside absent/skipped/grid
zero-finding; never unqualified wage/income/solvent."""
import math
from types import SimpleNamespace as NS

import pytest

from world_sim.companies import CompaniesWorld
from world_sim.f5_world import F5World
from world_sim.household_cash import (
    LANE_B_CLAIM, HouseholdCashLedger, HouseholdCashWorld,
    r3_identity)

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


def _leg(cash=1000.0, status="operating", gross=100.0, wh=10.0,
         off=False, fam_towns=None, town="town_x"):
    w = CompaniesWorld.__new__(CompaniesWorld)
    w._lane_b_off = off
    if fam_towns is not None:
        w._lane_b_family_towns = fam_towns
    comp = NS(cash=cash, status=status)
    return comp, w._lane_b_ops_leg(comp, town, gross, wh)


def _fam(fid, town="town_x", home="", cash=0.0):
    return NS(entity_id=fid, name=fid, town=town,
              home_company_id=home, cash=cash)


def _credit(bill, fams, off=False):
    led = HouseholdCashLedger()
    led.lane_b_off = off
    out = led.apply_wage_payment_traces(
        1, [bill], {"town_x": fams}, credit_families=True)
    return out


def _bill(**kw):
    b = {"day": 1, "employer_id": "company_1",
         "employer_name": "employer", "employer_kind": "ops",
         "town": "town_x", "workforce": 50.0, "wage_rate": 2.0,
         "amount": 100.0, "withholding": 10.0, "net_due": 90.0,
         "unpaid": 0.0, "debit": 90.0, "unnet": 90.0}
    b.update(kw)
    return b


# -- live bars ---------------------------------------------------
def test_live_ops_net_material_towns_identity(live):
    for seed, w in live.items():
        ops = w._companies.wage_trace_cum["ops"]
        assert len(ops) == 3, (seed, sorted(ops))
        gross = math.fsum(r["gross"] for r in ops.values())
        wh = math.fsum(r["withholding"] for r in ops.values())
        net = math.fsum(r["net_credited"] for r in ops.values())
        unpaid = math.fsum(r["unpaid"] for r in ops.values())
        debit = math.fsum(r["debit"] for r in ops.values())
        unnet = math.fsum(r["unnet"] for r in ops.values())
        assert gross > 0 and net > 0, seed
        # towns 3/3 net>0, material >=50% of gross-wh
        assert all(r["net_credited"] > 0 for r in ops.values()), seed
        assert net >= 0.5 * (gross - wh), (seed, net, gross, wh)
        # unpaid <=1% gross (STOP bar), identities 1e-6 rel
        assert unpaid <= 0.01 * gross, (seed, unpaid, gross)
        assert abs(gross - wh - net - unpaid) <= TOL * gross
        assert abs(debit - net) <= TOL * gross
        assert abs(unnet - debit) <= TOL * gross
        assert all(r["proved"] is True for r in ops.values())
        # ledger trace agrees with companies trace
        lops = w.ledger.wage_trace_cum["ops"]
        assert abs(math.fsum(r["net_credited"]
                             for r in lops.values())
                   - net) <= TOL * gross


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


def test_lane_b_off_parent_form():
    w = _run(days=120, _lane_b_off=True)
    ops = w._companies.wage_trace_cum["ops"]
    assert math.fsum(r["gross"] for r in ops.values()) > 0
    for rec in ops.values():
        assert rec["net_credited"] == 0.0
        assert rec["proved"] is False
        assert rec["debit"] == 0.0 and rec["unnet"] == 0.0
    assert HouseholdCashWorld._lane_b_off is False
    assert CompaniesWorld._lane_b_off is False


# -- tampers (seat2 14, each named node must fail) ---------------
def test_tamper_credit_without_debit():
    fam = _fam("family_1")
    out = _credit(_bill(debit=0.0, unnet=0.0, unpaid=90.0), [fam])
    assert fam.cash == 0.0
    assert out["pending"][0]["credited_to_family"] == 0.0


def test_tamper_double_debit():
    comp, leg = _leg()
    assert leg["debit"] == 90.0 and leg["unnet"] == 90.0
    assert comp.cash == 1000.0  # un-net - debit == 0, once


def test_tamper_debit_without_unnet():
    comp, leg = _leg()
    assert leg["unnet"] == leg["debit"] == leg["net_credited"]
    assert comp.cash == 1000.0


def test_tamper_unnet_without_debit():
    comp, leg = _leg()
    assert leg["debit"] == leg["unnet"] > 0
    assert comp.cash == 1000.0


def test_tamper_withholding_double_levy():
    _comp, leg = _leg(gross=100.0, wh=10.0)
    # net subtracts existing withholding once, never twice
    assert leg["net_credited"] == 90.0
    assert 100.0 - 10.0 - leg["net_credited"] - leg["unpaid"] == 0.0


def test_tamper_net_equals_gross():
    fam = _fam("family_1")
    _credit(_bill(), [fam])
    assert fam.cash == 90.0  # gross 100 - withholding 10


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


def test_tamper_closed_company_debit():
    comp, leg = _leg(status="closed")
    assert leg["debit"] == 0.0 and leg["unnet"] == 0.0
    assert leg["net_credited"] == 0.0 and leg["unpaid"] == 90.0
    assert comp.cash == 1000.0
    fam = _fam("family_1")
    _credit(_bill(debit=0.0, unnet=0.0, unpaid=90.0), [fam])
    assert fam.cash == 0.0


def test_tamper_placeholder_equal_split():
    # Existing proved path: whole employer net to ONE named
    # family (home-company match), never equal/placeholder
    # split; bill workforce is live headcount, amount exact.
    fams = [_fam("family_1"), _fam("family_2", home="company_1"),
            _fam("family_3")]
    bill = _bill()
    assert bill["amount"] == bill["workforce"] * bill["wage_rate"]
    _credit(bill, fams)
    assert [f.cash for f in fams] == [0.0, 90.0, 0.0]


def test_tamper_workforce_zero_town_credited():
    comp, leg = _leg(gross=0.0, wh=0.0)
    assert leg["net_credited"] == 0.0 and leg["debit"] == 0.0
    assert comp.cash == 1000.0
    fam = _fam("family_1")
    _credit(_bill(workforce=0.0, amount=0.0, withholding=0.0,
                  net_due=0.0, debit=0.0, unnet=0.0), [fam])
    assert fam.cash == 0.0
    # no households in town: unpaid, no legs
    comp2, leg2 = _leg(fam_towns={"other_town"})
    assert leg2["unpaid"] == 90.0 and leg2["debit"] == 0.0
    assert comp2.cash == 1000.0


def test_tamper_off_leakage():
    comp, leg = _leg(off=True)
    assert leg["proved"] is False
    assert leg["net_credited"] == 0.0 and leg["debit"] == 0.0
    assert comp.cash == 1000.0
    fam = _fam("family_1")
    _credit(_bill(), [fam], off=True)
    assert fam.cash == 0.0
    led = HouseholdCashLedger()
    led.lane_b_off = True
    assert led.apply_wage_trace_entry(
        "ops", "town_x", 100.0, 10.0, True, "proved",
        net_credited=90.0) == 0.0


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
    assert "zero-finding" in LANE_B_CLAIM
    assert "closed" not in LANE_B_CLAIM
    assert "ops-wage-credited" in LANE_B_CLAIM
