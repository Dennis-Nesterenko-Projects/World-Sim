"""Remainders Lane B R5 remedy settling (register 6305/6306).
R5 ops wage credited: withholding levy is cash -> un-net ==
debit == net (gross - existing withholding), atomic after
levy, employer-town households workforce-share split
(weight = live household members, residual first weighted
household, no pool; whole-net one-family = concentration
tamper red, census 6306). R3/grid bars in R3 file. Identity /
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


def _fam(fid, town="town_x", home="", cash=0.0, members=1):
    return NS(entity_id=fid, name=fid, town=town,
              home_company_id=home, cash=cash,
              members=[NS()] * members)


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




def test_tamper_closed_company_debit():
    comp, leg = _leg(status="closed")
    assert leg["debit"] == 0.0 and leg["unnet"] == 0.0
    assert leg["net_credited"] == 0.0 and leg["unpaid"] == 90.0
    assert comp.cash == 1000.0
    fam = _fam("family_1")
    _credit(_bill(debit=0.0, unnet=0.0, unpaid=90.0), [fam])
    assert fam.cash == 0.0


def test_tamper_concentration_whole_net_one_family():
    # Remedy split (6306): net split workforce-share across
    # employer-town households by live members; whole-net to
    # home/first family (concentration locus) must fail here.
    fams = [_fam("family_1", members=1),
            _fam("family_2", home="company_1", members=2),
            _fam("family_3", members=1)]
    bill = _bill()
    assert bill["amount"] == bill["workforce"] * bill["wage_rate"]
    out = _credit(bill, fams)
    assert [f.cash for f in fams] == [22.5, 45.0, 22.5]
    assert sum(f.cash for f in fams) == 90.0
    pend = out["pending"][0]
    assert pend["credited_to_family"] == 90.0
    assert pend["split_recipients"] == 3
    assert pend["split_top_share"] == 0.5
    assert pend["split_weight"] == "household-members"
    assert pend["split_weight_total"] == 4.0
    assert pend["split_residual_family_id"] == "family_1"
    # per-employer sum: second employer net splits by same
    # weights, town total credited == sum of employer nets
    led = HouseholdCashLedger()
    out2 = led.apply_wage_payment_traces(
        1, [_bill(), _bill(employer_id="company_2",
                           workforce=25.0,
                           amount=50.0, withholding=5.0,
                           net_due=45.0, debit=45.0,
                           unnet=45.0)],
        {"town_x": fams}, credit_families=True)
    assert [f.cash for f in fams] == [56.25, 112.5, 56.25]
    assert sum(p["credited_to_family"]
               for p in out2["pending"]) == 135.0
    assert "zero-finding" in LANE_B_CLAIM
    assert "closed" not in LANE_B_CLAIM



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
    # no weighted households (members 0): credit 0, unpaid filed
    fam0 = _fam("family_1", members=0)
    out0 = _credit(_bill(), [fam0])
    assert fam0.cash == 0.0
    assert out0["pending"][0]["credited_to_family"] == 0.0
    assert out0["pending"][0]["unpaid"] == 90.0
    assert out0["pending"][0]["split_recipients"] == 0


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



