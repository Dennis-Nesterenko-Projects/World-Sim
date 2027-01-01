"""Remainders Lane A settling (register 6300).
R2 food free draw paid household->named store, R4 interface
named-transfer-live paid=due, R18 store seed sponsor debit
==credit + write-off filed identity, R19 successor food rows
already live (drops). Identity/existence, no absolute pins.
Checkpoint HELD."""
import math
from types import SimpleNamespace as NS

import pytest

from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld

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


def _leg(due=100.0, cash=(30.0, 30.0), persons=(1, 1),
         sellers=None):
    w = HouseholdCashWorld.__new__(HouseholdCashWorld)
    w.day = 1
    from world_sim.household_cash import HouseholdCashLedger
    w.ledger = HouseholdCashLedger()
    hh = [NS(cash=c, persons=p) for c, p in zip(cash, persons)]
    if sellers is None:
        sellers = [("store_a", NS(cash=0.0), 3.0),
                   ("store_b", NS(cash=0.0), 1.0)]
    row = w._lane_a_food_leg("town_x", due, hh, sum(persons),
                             sellers)
    return w, hh, sellers, row


def test_live_identity_existence_materiality(live):
    for seed, w in live.items():
        agg = w.ledger.shadow_settlement_cum
        s = agg["food_free_draw_priced"]
        assert s["due"] > 1000.0, (seed, s)  # material, not epsilon
        assert s["paid"] > 0.0, (seed, s)
        assert abs(s["due"] - s["paid"] - s["unpaid"]) <= \
            TOL * s["due"], (seed, s)
        rows = w.ledger.lane_a_food_rows_cum
        assert rows and all(r["due"] > 0 for r in rows)
        assert abs(math.fsum(r["due"] for r in rows)
                   - s["due"]) <= TOL * s["due"]
        assert abs(math.fsum(r["paid"] for r in rows)
                   - s["paid"]) <= TOL * max(1.0, s["paid"])
        assert abs(math.fsum(r["unpaid"] for r in rows)
                   - s["unpaid"]) <= TOL * max(1.0, s["unpaid"])
        # unpaid only cash-exhausted or absent seller
        for r in rows:
            assert abs(r["due"] - r["paid"] - r["unpaid"]) <= \
                TOL * max(1.0, r["due"])
            if r["unpaid"] > TOL and not r["absent_seller"]:
                assert r["blocked_by_cash"] > 0, r
            assert r["payer_cash_after"] >= -1e-9
            assert abs((r["payer_cash_before"]
                        - r["payer_cash_after"]) - r["paid"]) <= \
                TOL * max(1.0, r["paid"])
            assert abs(math.fsum(c["credit"] for c in
                                 r["seller_credits"])
                       - r["paid"]) <= TOL * max(1.0, r["paid"])
        # R4 interface named transfer live
        iface = agg["power_interface_minted"]
        assert iface["due"] > 1000.0, (seed, iface)
        assert abs(iface["due"] - iface["paid"]) <= \
            TOL * iface["due"]
        assert iface.get("unpaid", 0.0) == 0.0


def test_payer_debit_equals_paid():
    _w, hh, _s, row = _leg()
    assert row["paid"] == 60.0
    assert all(h.cash == 0.0 for h in hh)
    assert row["payer_cash_before"] - row["payer_cash_after"] \
        == row["paid"]


def test_seller_credit_equals_paid_prorata_stock():
    _w, _hh, sellers, row = _leg(cash=(1000.0, 1000.0))
    assert row["paid"] == 100.0 and row["unpaid"] == 0.0
    assert sellers[0][1].cash == 75.0
    assert sellers[1][1].cash == 25.0
    assert all(c["seller_id"] for c in row["seller_credits"])


def test_seller_stock_decrement_live(live):
    # Drawn stock already debited facility->sold in food_chain;
    # seller facilities carry sold food > 0 and stock identity.
    for seed, w in live.items():
        facs = [f for f in w._companies.cw.facilities.values()
                if f.kind == "store"]
        assert facs, seed
        assert math.fsum((f.sold or {}).get("food", 0.0)
                         for f in facs) > 0, seed
        for f in facs:
            assert (f.stock or {}).get("food", 0.0) >= -1e-9


def test_unpaid_filed_cash_exhausted():
    _w, hh, _s, row = _leg(due=100.0, cash=(10.0, 0.0))
    assert row["paid"] == 10.0 and row["unpaid"] == 90.0
    assert row["blocked_by_cash"] == 2
    assert all(h.cash == 0.0 for h in hh)


def test_absent_seller_unpaid_filed_no_debit():
    _w, hh, _s, row = _leg(sellers=[])
    assert row["paid"] == 0.0 and row["unpaid"] == row["due"]
    assert row["absent_seller"] is True
    assert [h.cash for h in hh] == [30.0, 30.0]


def test_paid_unpaid_identity_no_inflation():
    for due, cash in ((100.0, (30.0, 30.0)),
                      (50.0, (1000.0, 1000.0)),
                      (100.0, (0.0, 0.0))):
        _w, _hh, _s, row = _leg(due=due, cash=cash)
        assert row["due"] == due
        assert row["paid"] + row["unpaid"] == due
        assert row["paid"] == min(
            due, sum(min(c, due / 2) for c in cash))


def test_store_seed_funder_debit_equals_credit(live):
    for seed, w in live.items():
        rows = [r for r in w._companies.cw.sponsor_decisions
                if getattr(r, "site_kind", "") == "store"
                and getattr(r, "decision_kind", "") == "seed"]
        assert rows, seed
        for r in rows:
            assert r.amount == 1000.0
            assert abs((r.sponsor_cash_before
                        - r.sponsor_cash_after)
                       - r.amount) <= 1e-9, r


def test_writeoff_identity_filed(live):
    for seed, w in live.items():
        agg = w.ledger.shadow_settlement_cum
        arr = agg["store_payroll_arrears"]
        wo = agg["store_arrears_writeoff"]
        # due accrued = repaid + live balance(unpaid) + writeoff
        assert abs(arr["due"] - arr["paid"] - arr["unpaid"]
                   - wo["due"]) <= TOL * max(1.0, arr["due"]), \
            (seed, arr, wo)
        for crow in getattr(w.ledger, "h3_closure_rows_cum", []):
            assert abs(crow["arrears_at_closure"]
                       - crow["estate_paid"]
                       - crow["writeoff"]) <= TOL * max(
                           1.0, crow["arrears_at_closure"])


def test_successor_food_rows_live_r19_drops(live):
    for seed, w in live.items():
        sales = [r for r in w._market.food_sale_rows
                 if r["buyer_kind"] == "store"]
        assert sales and math.fsum(r["qty"] for r in sales) > 0, \
            seed
        towns = {r["town"] for r in sales}
        # 6443 re-anchor: assignment identity (6442 remedy)
        # moves existence; exact towns/rows/qty/paid per
        # seed, stronger than prior materiality thresholds.
        # Census parent qty 101.7/466.4, remedy 635.4/4986.4.
        if seed == 20261024:
            assert towns == {"Corshire", "Wenland"} \
                and len(sales) == 51, (seed, towns, len(sales))
            assert math.fsum(r["qty"] for r in sales) == \
                635.3986198219246
            assert math.fsum(r.get("paid", 0.0) for r in sales) == \
                6088.399389630442
        else:
            assert towns == {"Corshire", "Fenley", "Wenland"} \
                and len(sales) == 240, (seed, towns, len(sales))
            assert math.fsum(r["qty"] for r in sales) == \
                4986.414331116156
            assert math.fsum(r.get("paid", 0.0) for r in sales) == \
                40036.28606367848


def test_lane_a_off_parent_form():
    w = _run(days=120, _lane_a_off=True)
    agg = w.ledger.shadow_settlement_cum
    assert agg["food_free_draw_priced"]["due"] > 0
    assert agg["food_free_draw_priced"]["paid"] == 0.0
    assert agg["power_interface_minted"]["due"] > 0
    assert agg["power_interface_minted"]["paid"] == 0.0
    assert not getattr(w.ledger, "lane_a_food_rows_cum", [])


def test_lane_a_default_on():
    assert HouseholdCashWorld._lane_a_off is False
    w = _run(days=60)
    agg = w.ledger.shadow_settlement_cum
    assert agg["power_interface_minted"]["paid"] == \
        agg["power_interface_minted"]["due"]


def test_seller_stock_debit_synthetic():
    from world_sim.holders import HolderBook
    fac = NS(entity_id="store_a", town="town_x", kind="store",
             stock={"food": 10.0}, sold={}, loss={},
             capacity={"food": 100.0}, status="operating")
    cw = NS(facilities={"store_a": fac})
    debited = HolderBook._store_debit(cw, "town_x", "food", 4.0)
    assert debited == 4.0
    assert fac.stock["food"] == 6.0
    assert fac.sold["food"] == 4.0
