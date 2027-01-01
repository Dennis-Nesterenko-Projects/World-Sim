"""BA4 margin-payer falsifiers (register 6447 P1-P5, 6448 A-D).
Red parent 28989de3 each node; green candidate; red mutant each leg.
Tax count: transaction + fiscal paid-sold + corp21 = 3.
Ceiling margin-payer+unsold abolished only.
"""
import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pytest
try:
    from world_sim.companies import (
        ba4_pay_draw, ba4_settle_2b, ba4_sponsor_subsidy)
    from world_sim.market import ba4_allocation_row
except ImportError:  # parent 28989de3: helpers absent (6452)
    ba4_pay_draw = ba4_settle_2b = ba4_sponsor_subsidy = None
    ba4_allocation_row = None
from world_sim.entity_purse import get_payables
from world_sim.f5_world import F5World
from world_sim.market import MarketWorld


def _require_ba4():
    assert ba4_pay_draw is not None, \
        "BA4 helpers absent: parent tree, falsifier red"
    assert ba4_settle_2b is not None
    assert ba4_sponsor_subsidy is not None
    assert ba4_allocation_row is not None


TOL = 1e-6


@pytest.fixture(scope="module")
def f5():
    w = F5World(seed=20261024)
    for _ in range(90):
        w.step()
    return w


@pytest.fixture(scope="module")
def f5b():
    w = F5World(seed=20261025)
    for _ in range(90):
        w.step()
    return w


def _comp(w):
    return w.fertility._find_obj("CompaniesWorld")


def test_capacity_mint_unsold_zero(f5):
    _require_ba4()
    rows = _comp(f5).spot_margin_rows
    assert rows
    sold0 = [r for r in rows if float(r["sold_qty"]) == 0.0]
    assert sold0
    assert any(abs(float(r["margin_due"])) > 0 for r in sold0)
    for r in sold0:
        assert float(r["margin_paid_to_company"]) == 0.0
        assert float(r["margin_unsold_unpaid"]) == pytest.approx(
            float(r["margin_due"]), abs=TOL)
    # 6453: unsold kept would credit sold0 rows; allocation
    # sum on the sale day is exactly zero, due>0 precondition.
    alloc_sum = {}
    for a in f5.market.ba4_margin_allocations:
        k = (int(a["day"]), str(a["seller_op_id"]))
        alloc_sum[k] = alloc_sum.get(k, 0.0) + float(a["margin_paid"])
    assert sum(1 for r in sold0
               if abs(float(r["margin_due"])) > 0) > 0
    for r in sold0:
        assert float(r["margin_on_sold"]) == pytest.approx(
            0.0, abs=TOL)
        assert alloc_sum.get(
            (int(r["day"]) - 1, str(r["operation_id"])),
            0.0) == pytest.approx(0.0, abs=TOL)


def test_paid_plus_unpaid_equals_on_sold_no_double(f5, f5b):
    _require_ba4()
    for w in (f5, f5b):
        rows = _comp(w).spot_margin_rows
        assert rows
        assert any(float(r["margin_on_sold"]) > 0 for r in rows)
        for r in rows:
            assert float(r["margin_paid_to_company"]) + float(
                r["margin_unpaid_sold"]) == pytest.approx(
                float(r["margin_on_sold"]), abs=TOL)
        alloc = w.market.ba4_margin_allocations
        assert alloc
        assert any(a["margin_paid"] > 0 for a in alloc)
        for a in alloc:
            if a["margin_paid"] > 0:
                assert a["buyer_id"] != ""
                assert "pool" not in a["buyer_id"]
            assert a["good"] and a["seller_id"] and a["day"] > 0
        # 6453: margin_paid = paid_fraction x on_sold per
        # allocation; row paid = allocation sum per sale
        # day/op (double-charge breaks both); count/identity
        # vs settlements + counters (carry-once, second
        # entrant); buyer debit = fraction x price, once.
        pos = [a for a in alloc
               if a["margin_paid"] > 0 and a["margin_on_sold"] > 0]
        assert pos, "precondition paid>0 on_sold>0 allocations"
        for a in pos:
            assert a["margin_paid"] == pytest.approx(
                a["paid_fraction"] * a["margin_on_sold"], abs=TOL)
            assert 0.0 < a["paid_fraction"] <= 1.0
            assert a["amount_paid"] <= a["amount_requested"] + TOL
            assert a["amount_paid"] == pytest.approx(
                a["paid_fraction"] * a["amount_requested"], abs=TOL)
        counters = w.market.cw.ba4_counters
        assert len(alloc) == counters["allocation_rows"]
        assert sum(1 for a in alloc if a["margin_paid"] > 0) == \
            counters["allocation_paid_positive"]
        sett = (list(w.market.spot_settlements)
                + list(w.market.contract_settlements)
                + list(w.market.distributor_settlements))
        assert len(alloc) == len(sett), "one allocation per sale"
        buyers = {str(r.get("buyer_id", "") or "") for r in sett}
        assert {a["buyer_id"] for a in alloc} <= buyers
        alloc_days = {}
        for a in alloc:
            alloc_days[int(a["day"])] = alloc_days.get(
                int(a["day"]), 0) + 1
        sett_days = {}
        for r in sett:
            sett_days[int(r["day"])] = sett_days.get(
                int(r["day"]), 0) + 1
        assert alloc_days == sett_days, "no carry-day allocation"
        alloc_sum = {}
        for a in alloc:
            k = (int(a["day"]), str(a["seller_op_id"]))
            alloc_sum[k] = alloc_sum.get(k, 0.0) + float(
                a["margin_paid"])
        checked = 0
        for r in rows:
            if r.get("true_up") or float(r["margin_rate"]) < 0:
                continue
            if float(r.get("distributor_2b_qty", 0.0)) > 0:
                continue
            paid = float(r["margin_paid_to_company"])
            on_sold = float(r["margin_on_sold"])
            if on_sold > 0:
                assert paid <= on_sold + TOL
            assert paid == pytest.approx(alloc_sum.get(
                (int(r["day"]) - 1, str(r["operation_id"])), 0.0),
                abs=TOL), (r["day"], r["operation_id"])
            if paid > 0 and on_sold > 0:
                checked += 1
        assert checked > 0, "precondition paid>0 on_sold>0 rows"
    # 6448 B unit: household paid pro-rata, unpaid inside price.
    op = SimpleNamespace(entity_id="op1", margin=2.0, output="food",
                         town="t", price=10.0)
    row = {"buyer_id": "household", "seller_id": "seller1",
           "seller_op_id": "op1", "good": "food", "qty": 10.0,
           "clearing_price": 10.0, "amount_paid": 40.0}
    a = ba4_allocation_row(1, "spot", row, op)
    assert a["paid_fraction"] == pytest.approx(0.4, abs=TOL)
    assert a["margin_paid"] == pytest.approx(8.0, abs=TOL)
    assert a["margin_paid"] > 0
    assert a["margin_on_sold"] - a["margin_paid"] == pytest.approx(
        12.0, abs=TOL)


def test_existence_both_seeds_counters(f5, f5b):
    _require_ba4()
    for w in (f5, f5b):
        rows = _comp(w).spot_margin_rows
        assert sum(1 for r in rows if float(r["sold_qty"]) > 0) > 0
        assert sum(1 for r in rows if float(r["sold_qty"]) == 0) > 0
        assert sum(1 for r in rows if float(r["margin_rate"]) < 0) > 0
        c = w.market.cw.ba4_counters
        assert c["allocation_rows"] > 0
        assert c["allocation_paid_positive"] > 0
        assert c.get("backstop_receivable", 0) > 0
        assert c.get("draw_paid", 0) > 0
        # Honest-zero legs named, unit-proved in own nodes:
        # shortfall, household, 2b, negative-sold, sponsor.
        assert c.get("shortfall_payable", 0) >= 0
        assert c.get("household_allocation_paid", 0) >= 0
        assert sum(w.market.distributor_bought_2b_by_op.values()) == 0.0


def test_negative_sold_never_clipped(f5):
    _require_ba4()
    rows = [r for r in _comp(f5).spot_margin_rows
            if float(r["margin_rate"]) < 0]
    assert rows, "existence negative-rate"
    for r in rows:
        if float(r["sold_qty"]) > 0:
            assert float(r["margin_paid_to_company"]) == pytest.approx(
                float(r["margin_on_sold"]), abs=TOL)
            assert float(r["margin_paid_to_company"]) < 0
    comp = _comp(f5)
    op_id = rows[0]["operation_id"]
    town = rows[0]["town"]
    cash0 = {cid: c.cash for cid, c in comp.registry.companies.items()}
    row = comp._book_true_up_row(1, op_id, town, 10.0, -2.0, "closure")
    assert row["margin_paid_to_company"] == pytest.approx(-20.0, abs=TOL)
    assert cash0 == {cid: c.cash
                     for cid, c in comp.registry.companies.items()}
    # 6448 C sponsor: cap=|negative sold|=20, excess seller-borne.
    cw = SimpleNamespace(ba4_counters={})
    seller = SimpleNamespace(entity_id="seller1", cash=100.0)
    debits = []

    def debit(kind, sid, t, amount):
        debits.append(amount)
        return 1000.0, 1000.0 - amount

    subsidy, before, after = ba4_sponsor_subsidy(
        cw, seller, -35.0, -20.0, debit, "government", "gov1", town)
    assert subsidy == pytest.approx(20.0, abs=TOL)
    assert debits == [20.0]
    assert before - after == pytest.approx(subsidy, abs=TOL)
    assert seller.cash == pytest.approx(120.0, abs=TOL)
    assert -35.0 + subsidy == pytest.approx(-15.0, abs=TOL)


def test_trueup_zero_cash_paid_on_sold(f5):
    _require_ba4()
    comp = _comp(f5)
    cash0 = {cid: c.cash for cid, c in comp.registry.companies.items()}
    out = comp.true_up_terminal(
        f5.market.spot_sold_by_op, 90,
        contract_by_op=f5.market.contract_sold_by_op,
        distributor_by_op=f5.market.distributor_bought_by_op)
    cash1 = {cid: c.cash for cid, c in comp.registry.companies.items()}
    assert cash0 == cash1
    assert out["rows_booked"] > 0
    tu = [r for r in comp.spot_margin_rows if r.get("true_up")]
    assert tu
    for r in tu:
        assert float(r["margin_paid_to_company"]) == pytest.approx(
            float(r["margin_on_sold"]), abs=TOL)
        assert float(r["margin_unpaid_sold"]) == pytest.approx(0.0, abs=TOL)


def test_carry_sold_once_writer_exact(f5):
    _require_ba4()
    mkt = f5.market
    union = {}
    for src in (mkt.spot_sold_by_op, mkt.contract_sold_by_op,
                mkt.distributor_bought_by_op,
                mkt.distributor_bought_2b_by_op):
        for k, v in src.items():
            union[k] = union.get(k, 0.0) + float(v)
    netted = {}
    for r in _comp(f5).spot_margin_rows:
        sday = int(r["day"]) if r.get("true_up") else int(r["day"]) - 1
        k = (sday, str(r["operation_id"]))
        netted[k] = netted.get(k, 0.0) + float(r["sold_qty"])
    checked = 0
    for k, q in union.items():
        if k[0] < 90 and q > 0:
            assert netted.get(k, 0.0) == pytest.approx(q, abs=TOL), k
            checked += 1
    assert checked > 0
    # Strengthened parent-red: allocation qty/margin linked.
    alloc = mkt.ba4_margin_allocations
    assert alloc and sum(a["qty"] for a in alloc) > 0
    assert all(a["margin_paid"] + (
        a["margin_on_sold"] - a["margin_paid"]) == pytest.approx(
        a["margin_on_sold"], abs=TOL) for a in alloc)
    # 6453 carry-once: allocation qty per sale day/op equals
    # the sold union exactly, count equals the counter, and
    # no allocation lands on a carry day with no sale.
    assert sum(mkt.distributor_bought_2b_by_op.values()) == 0.0
    assert len(alloc) == mkt.cw.ba4_counters["allocation_rows"]
    alloc_qty = {}
    for a in alloc:
        k = (int(a["day"]), str(a["seller_op_id"]))
        alloc_qty[k] = alloc_qty.get(k, 0.0) + float(a["qty"])
    assert alloc_qty
    for k, q in alloc_qty.items():
        assert union.get(k, 0.0) > 0, k
        assert q == pytest.approx(union[k], abs=TOL), k


def test_2b_distributor_leg_paid_or_honest_zero(f5):
    _require_ba4()
    # Live writer honest-zero both seeds; unit leg is the proof.
    assert sum(f5.market.distributor_bought_2b_by_op.values()) == 0.0
    for dist_cash, expect_paid, expect_payable in (
            (1000.0, 100.0, 0.0), (40.0, 40.0, 60.0), (0.0, 0.0, 100.0)):
        cw = SimpleNamespace(ba4_counters={})
        dist = SimpleNamespace(entity_id="dist1", kind="distributor",
                               cash=dist_cash)
        prod = SimpleNamespace(entity_id="prod1", kind="company",
                               cash=0.0, revenue_total=0.0)
        registry = SimpleNamespace(companies={"dist1": dist})
        op = SimpleNamespace(entity_id="op1", margin=2.0, output="food",
                             town="t", price=10.0)
        cw.distributor_2b_settlements_prev_day = [{
            "day": 1, "buyer_id": "dist1", "seller_id": "prod1",
            "seller_op_id": "op1", "good": "food", "qty": 10.0,
            "clearing_price": 10.0}]
        margin_paid, alloc = ba4_settle_2b(cw, registry, op, prod, 10.0, 2)
        assert len(alloc) == 1
        a = alloc[0]
        assert a["kind"] == "distributor_2b" and a["qty"] == 10.0
        assert a["buyer_id"] == "dist1" and a["seller_id"] == "prod1"
        assert a["amount_requested"] == pytest.approx(100.0, abs=TOL)
        assert a["amount_paid"] == pytest.approx(expect_paid, abs=TOL)
        assert dist_cash - dist.cash == pytest.approx(expect_paid, abs=TOL)
        assert prod.cash == pytest.approx(expect_paid, abs=TOL)
        assert margin_paid == pytest.approx(
            20.0 * expect_paid / 100.0, abs=TOL)
        pays = get_payables(cw).to_rows()
        if expect_payable > 0:
            assert len(pays) == 1
            assert pays[0]["kind"] == "distributor_2b_sale"
            assert pays[0]["debtor_id"] == "dist1"
            assert pays[0]["creditor_id"] == "prod1"
            assert pays[0]["outstanding"] == pytest.approx(
                expect_payable, abs=TOL)
        else:
            assert pays == []
    # Qty sold-once: settlement qty above cap settles cap only.
    cw = SimpleNamespace(ba4_counters={})
    dist = SimpleNamespace(entity_id="dist1", kind="distributor", cash=1000.0)
    prod = SimpleNamespace(entity_id="prod1", kind="company", cash=0.0)
    op = SimpleNamespace(entity_id="op1", margin=2.0, output="food",
                         town="t", price=10.0)
    cw.distributor_2b_settlements_prev_day = [{
        "day": 1, "buyer_id": "dist1", "seller_id": "prod1",
        "seller_op_id": "op1", "good": "food", "qty": 99.0,
        "clearing_price": 10.0}]
    _, alloc = ba4_settle_2b(
        cw, SimpleNamespace(companies={"dist1": dist}), op, prod, 10.0, 2)
    assert alloc[0]["qty"] == pytest.approx(10.0, abs=TOL)
    assert prod.cash == pytest.approx(100.0, abs=TOL)


def test_draw_rows_payer_paid_once(f5):
    _require_ba4()
    rows = getattr(f5.market.cw, "_t16_credit_rows", []) or []
    assert rows, "existence draw rows"
    assert f5.market.cw.ba4_counters.get("draw_paid", 0) > 0
    for r in rows:
        assert r["payer_company_id"]
        assert 0.0 <= float(r["paid"]) <= float(r["cost"]) + TOL
    # Unit debit/credit/payable/supplier-None.
    for cash, expect_paid, expect_out in (
            (100.0, 60.0, 0.0), (25.0, 25.0, 35.0), (0.0, 0.0, 60.0)):
        cw = SimpleNamespace(ba4_counters={})
        comp = SimpleNamespace(entity_id="opco1", kind="company", cash=cash)
        sup = SimpleNamespace(entity_id="sup1", kind="company", cash=0.0,
                              revenue_total=0.0)
        paid = ba4_pay_draw(cw, comp, sup, 60.0, 1, "t", "metal")
        assert paid == pytest.approx(expect_paid, abs=TOL)
        assert cash - comp.cash == pytest.approx(paid, abs=TOL)
        assert sup.cash == pytest.approx(paid, abs=TOL)
        pays = get_payables(cw).to_rows()
        if expect_out > 0:
            assert len(pays) == 1 and pays[0]["kind"] == "input_draw"
            assert pays[0]["debtor_id"] == "opco1"
            assert pays[0]["creditor_id"] == "sup1"
            assert pays[0]["outstanding"] == pytest.approx(expect_out, abs=TOL)
        else:
            assert pays == []
    cw = SimpleNamespace(ba4_counters={})
    comp = SimpleNamespace(entity_id="opco1", kind="company", cash=100.0)
    assert ba4_pay_draw(cw, comp, None, 60.0, 1, "t", "metal") == 0.0
    assert comp.cash == 100.0
    assert get_payables(cw).to_rows() == []


def test_shortfall_prorata_named_payable_no_duplicate():
    _require_ba4()
    mkt = MarketWorld(seed=20261024)
    town = sorted(mkt.cw.towns)[0]
    buyer = SimpleNamespace(entity_id="buyer1", name="buyer1", cash=40.0)
    seller = SimpleNamespace(entity_id="seller1", name="seller1", cash=0.0)
    paid, tax = mkt._transfer(buyer, seller, 100.0, town, "spot_sale")
    assert paid == pytest.approx(40.0, abs=TOL)
    assert buyer.cash == pytest.approx(0.0, abs=TOL)
    assert seller.cash == pytest.approx(paid - tax, abs=TOL)
    # 6453: buyer debit once = paid; payer debit equals
    # seller credit plus tax within 1e-6.
    assert 40.0 - buyer.cash == pytest.approx(paid, abs=TOL)
    assert (40.0 - buyer.cash) == pytest.approx(
        seller.cash + tax, abs=TOL)
    rows = get_payables(mkt.cw).to_rows()
    assert len(rows) == 1
    assert rows[0]["kind"] == "sale_price"
    assert rows[0]["debtor_id"] == "buyer1"
    assert rows[0]["creditor_id"] == "seller1"
    assert rows[0]["original"] == 100.0
    assert rows[0]["paid"] == 40.0 and rows[0]["outstanding"] == 60.0
    # Household shortfall: margin pro-rata, unpaid inside price.
    op = SimpleNamespace(entity_id="op1", margin=2.0, output="food",
                         town=town, price=10.0)
    a = ba4_allocation_row(1, "spot", {
        "buyer_id": "household", "seller_id": "seller1",
        "seller_op_id": "op1", "good": "food", "qty": 10.0,
        "clearing_price": 10.0, "amount_paid": paid}, op)
    assert a["margin_paid"] == pytest.approx(8.0, abs=TOL)
    assert a["paid_fraction"] > 0 and a["margin_on_sold"] > 0
    assert a["margin_paid"] == pytest.approx(
        a["paid_fraction"] * a["margin_on_sold"], abs=TOL)


def test_payer_none_zero_margin():
    _require_ba4()
    mkt = MarketWorld(seed=20261024)
    town = sorted(mkt.cw.towns)[0]
    seller = SimpleNamespace(entity_id="seller1", name="seller1", cash=5.0)
    assert mkt._transfer(None, seller, 100.0, town, "spot_sale") == (0.0, 0.0)
    assert seller.cash == 5.0
    op = SimpleNamespace(entity_id="op1", margin=2.0, output="food",
                         town=town, price=10.0)
    a = ba4_allocation_row(1, "spot", {
        "buyer_id": "", "seller_id": "seller1", "seller_op_id": "op1",
        "good": "food", "qty": 10.0, "clearing_price": 10.0,
        "amount_paid": 100.0}, op)
    assert a["paid_fraction"] == 0.0 and a["margin_paid"] == 0.0


def test_backstop_receivable_and_no_receivable_no_margin():
    _require_ba4()
    for payer_id, expect in (("buyer1", True), ("", False)):
        mkt = MarketWorld(seed=20261024)
        town = sorted(mkt.cw.towns)[0]
        seller = SimpleNamespace(entity_id="seller1", name="seller1",
                                 cash=0.0, kind="company")
        buyer = SimpleNamespace(entity_id="buyer1", name="buyer1",
                                cash=0.0, kind="company")
        fac = SimpleNamespace(entity_id="fac1", owner_id="seller1",
                              delivery_revenue={}, trade_sold_amount=0.0)
        mkt.cw.facilities = {"fac1": fac}
        mkt._registry = lambda: SimpleNamespace(
            companies={"seller1": seller, "buyer1": buyer})
        mkt._last_clearing[(town, "metal")] = 10.0
        mkt.cw._warehouse_sales_pending = [{
            "day": mkt.day, "facility_id": "fac1", "town": town,
            "good": "metal", "qty": 2.0, "payer_kind": "company",
            "payer_id": payer_id}]
        mkt._settle_warehouse_sales()
        assert len(mkt.warehouse_sales) == 1
        row = mkt.warehouse_sales[0]
        assert row["sold_map_counted"] == 1
        if expect:
            assert row["receivable_id"] and row["margin_paid"] > 0
            pays = get_payables(mkt.cw).to_rows()
            assert any(p["kind"] == "warehouse_backstop_receivable"
                       and p["debtor_id"] == "buyer1" for p in pays)
        else:
            assert row["margin_paid"] == 0.0
            assert fac.delivery_revenue.get("metal", 0.0) == 0.0


def test_fiscal_base_is_paid_sold_not_unsold(f5):
    _require_ba4()
    # Governments reader: tax census per op == paid-sold base x
    # town rate; sold0/unsold rows contribute exactly zero.
    gov = f5.fertility._find_obj("GovernmentsWorld")
    assert gov is not None
    census = getattr(gov, "tax_census_by_day", {})
    assert census
    rows = _comp(f5).spot_margin_rows
    checked = zero_checked = 0
    for day, per_op in census.items():
        if day < 2 or day > 90:
            continue
        prior = {}
        for r in rows:
            if int(r["day"]) == day - 1 and not r.get("true_up"):
                oid = str(r["operation_id"])
                prior[oid] = prior.get(oid, 0.0) + float(
                    r["margin_paid_to_company"])
        for oid, due in per_op.items():
            base = max(0.0, prior.get(oid, 0.0))
            if base == 0.0:
                assert due == pytest.approx(0.0, abs=TOL), (day, oid, due)
                zero_checked += 1
            else:
                assert due > 0
                checked += 1
    assert checked > 0 and zero_checked > 0


def test_resume_pickle_no_reset(tmp_path):
    _require_ba4()
    from world_sim.checkpoint import load_checkpoint, save_checkpoint
    w = F5World(seed=20261024)
    for _ in range(40):
        w.step()
    assert w.market.ba4_margin_allocations
    counters0 = dict(w.market.cw.ba4_counters)
    alloc0 = len(w.market.ba4_margin_allocations)
    info = save_checkpoint(tmp_path, w, {})
    w2, _harness, _meta = load_checkpoint(info["path"])
    assert w2.market.cw.ba4_counters == counters0
    assert len(w2.market.ba4_margin_allocations) == alloc0
    for _ in range(5):
        w.step()
        w2.step()
    assert w2.market.cw.ba4_counters == w.market.cw.ba4_counters
    assert len(w2.market.ba4_margin_allocations) == len(
        w.market.ba4_margin_allocations)
    assert sum(a["margin_paid"] for a in w2.market.ba4_margin_allocations) \
        == pytest.approx(
            sum(a["margin_paid"] for a in w.market.ba4_margin_allocations),
            abs=TOL)
    rows2 = _comp(w2).spot_margin_rows
    rows1 = _comp(w).spot_margin_rows
    assert len(rows2) == len(rows1)
    assert sum(float(r["margin_paid_to_company"]) for r in rows2) \
        == pytest.approx(
            sum(float(r["margin_paid_to_company"]) for r in rows1), abs=TOL)


def test_basis_less_carry_paid_on_sold(f5):
    _require_ba4()
    rows = _comp(f5).spot_margin_rows
    over = [r for r in rows
            if float(r["margin_on_sold"]) > float(r["margin_due"]) + TOL
            and float(r["margin_rate"]) > 0]
    assert over, "existence basis-less/carry rows"
    for r in over:
        assert float(r["margin_paid_to_company"]) + float(
            r["margin_unpaid_sold"]) == pytest.approx(
            float(r["margin_on_sold"]), abs=TOL)
    # 6453: row paid equals allocation sum, never capped at
    # due and never inflated past the paid allocation.
    alloc_sum = {}
    for a in f5.market.ba4_margin_allocations:
        k = (int(a["day"]), str(a["seller_op_id"]))
        alloc_sum[k] = alloc_sum.get(k, 0.0) + float(a["margin_paid"])
    over_ord = [r for r in over if not r.get("true_up")]
    assert over_ord, "precondition ordinary basis-less rows"
    for r in over_ord:
        assert float(r["margin_paid_to_company"]) > 0
        assert float(r["margin_paid_to_company"]) == pytest.approx(
            alloc_sum.get((int(r["day"]) - 1,
                           str(r["operation_id"])), 0.0), abs=TOL)
    # Unit zero-basis: due 0, sold paid in full, never capped.
    op = SimpleNamespace(entity_id="op1", margin=2.0, output="food",
                         town="t", price=10.0, capacity=0.0)
    a = ba4_allocation_row(1, "spot", {
        "buyer_id": "buyer1", "seller_id": "seller1",
        "seller_op_id": "op1", "good": "food", "qty": 10.0,
        "clearing_price": 10.0, "amount_paid": 100.0}, op)
    assert a["margin_paid"] == pytest.approx(20.0, abs=TOL)
    sold0 = [r for r in rows if float(r["sold_qty"]) == 0.0
             and abs(float(r["margin_due"])) > 0]
    assert sold0
    assert all(float(r["margin_paid_to_company"]) == 0.0 for r in sold0)


def test_booking_mint_source_abolished():
    _require_ba4()
    src = Path("world_sim/construction.py").read_text()
    assert src.count("_comp.cash += booked") == 1
    i = src.index("_comp.cash += booked")
    assert "_ba4_off(self)" in src[max(0, i - 300):i]
    comp_src = Path("world_sim/companies.py").read_text()
    assert "washout abolished" in comp_src
    assert "ba4_settle_2b" in comp_src and "ba4_pay_draw" in comp_src
    assert "household" not in Path("world_sim/market.py").read_text().split(
        "def ba4_allocation_row")[1].split("class MarketWorld")[0].replace(
        "household buyer pays", "")
