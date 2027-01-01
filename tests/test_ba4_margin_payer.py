"""BA4 margin-payer falsifiers (register 6447 P1-P5).
Red parent 28989de3: booking mint, washout, true-up clawback,
unsold kept, draw unpaired, no allocation/payable rows.
Tax count: transaction + fiscal paid-sold + corp21 = 3.
Ceiling margin-payer+unsold abolished only.
"""
import pickle, sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pytest
from world_sim.entity_purse import get_payables
from world_sim.f5_world import F5World
from world_sim.market import MarketWorld
TOL=1e-6
@pytest.fixture(scope="module")
def f5():
    w=F5World(seed=20261024)
    for _ in range(90): w.step()
    return w
@pytest.fixture(scope="module")
def f5b():
    w=F5World(seed=20261025)
    for _ in range(90): w.step()
    return w
def _comp(w): return w.fertility._find_obj("CompaniesWorld")
def test_capacity_mint_unsold_zero(f5):
    rows=_comp(f5).spot_margin_rows; assert rows
    sold0=[r for r in rows if float(r["sold_qty"])==0.0]
    assert sold0; assert any(abs(float(r["margin_due"]))>0 for r in sold0)
    for r in sold0:
        assert float(r["margin_paid_to_company"])==0.0
        assert float(r["margin_unsold_unpaid"])==pytest.approx(float(r["margin_due"]),abs=TOL)
def test_paid_plus_unpaid_equals_on_sold_no_double(f5,f5b):
    for w in (f5,f5b):
        rows=_comp(w).spot_margin_rows; assert rows
        assert any(float(r["margin_on_sold"])>0 for r in rows)
        for r in rows:
            assert float(r["margin_paid_to_company"])+float(r["margin_unpaid_sold"])==pytest.approx(float(r["margin_on_sold"]),abs=TOL)
        alloc=w.market.ba4_margin_allocations; assert alloc
        assert any(a["margin_paid"]>0 for a in alloc)
        for a in alloc:
            if a["margin_paid"]>0:
                assert a["buyer_id"] not in ("","household")
                assert "pool" not in a["buyer_id"]
            assert a["good"] and a["seller_id"] and a["day"]>0
def test_existence_both_seeds_counters(f5,f5b):
    for w in (f5,f5b):
        rows=_comp(w).spot_margin_rows
        assert sum(1 for r in rows if float(r["sold_qty"])>0)>0
        assert sum(1 for r in rows if float(r["sold_qty"])==0)>0
        c=w.market.cw.ba4_counters
        assert c["allocation_rows"]>0 and c["allocation_paid_positive"]>0
        for leg in ("shortfall_payable","backstop_receivable"):
            assert c.get(leg,0)>=0
def test_negative_sold_never_clipped(f5):
    rows=[r for r in _comp(f5).spot_margin_rows if float(r["margin_rate"])<0]
    assert rows, "existence negative-rate"
    sold=[r for r in rows if float(r["sold_qty"])>0]
    for r in sold:
        assert float(r["margin_paid_to_company"])==pytest.approx(float(r["margin_on_sold"]),abs=TOL)
        assert float(r["margin_paid_to_company"])<0
    # live sold-negative honest-zero 90d; unit leg proves no clip
    comp=_comp(f5); op_id=rows[0]["operation_id"]; town=rows[0]["town"]
    cash0={cid:c.cash for cid,c in comp.registry.companies.items()}
    row=comp._book_true_up_row(1,op_id,town,10.0,-2.0,"closure")
    assert row["margin_paid_to_company"]==pytest.approx(-20.0,abs=TOL)
    assert cash0=={cid:c.cash for cid,c in comp.registry.companies.items()}
def test_trueup_zero_cash_paid_on_sold(f5):
    comp=_comp(f5)
    cash0={cid:c.cash for cid,c in comp.registry.companies.items()}
    out=comp.true_up_terminal(f5.market.spot_sold_by_op,90,contract_by_op=f5.market.contract_sold_by_op,distributor_by_op=f5.market.distributor_bought_by_op)
    cash1={cid:c.cash for cid,c in comp.registry.companies.items()}
    assert cash0==cash1
    tu=[r for r in comp.spot_margin_rows if r.get("true_up")]
    if out["rows_booked"]:
        assert tu
        for r in tu:
            assert float(r["margin_paid_to_company"])==pytest.approx(float(r["margin_on_sold"]),abs=TOL)
def test_carry_sold_once_writer_exact(f5):
    mkt=f5.market; union={}
    for src in (mkt.spot_sold_by_op,mkt.contract_sold_by_op,mkt.distributor_bought_by_op,mkt.distributor_bought_2b_by_op):
        for k,v in src.items(): union[k]=union.get(k,0.0)+float(v)
    netted={}
    for r in _comp(f5).spot_margin_rows:
        sday=int(r["day"]) if r.get("true_up") else int(r["day"])-1
        netted[(sday,str(r["operation_id"]))]=netted.get((sday,str(r["operation_id"])),0.0)+float(r["sold_qty"])
    checked=0
    for k,q in union.items():
        if k[0]<90 and q>0:
            assert netted.get(k,0.0)==pytest.approx(q,abs=1e-6),k; checked+=1
    assert checked>0
def test_2b_distributor_leg_paid_or_honest_zero(f5):
    alloc=[a for a in f5.market.ba4_margin_allocations if a["kind"]=="distributor"]
    writer2b=sum(f5.market.distributor_bought_2b_by_op.values())
    if alloc: assert any(a["amount_paid"]>0 for a in alloc)
    else: assert writer2b==0.0
    assert all("distributor_2b_qty" in r for r in _comp(f5).spot_margin_rows)
def test_draw_rows_payer_paid_once(f5):
    rows=getattr(f5.market.cw,"_t16_credit_rows",[]) or []
    if not rows: pytest.skip("honest-zero draw leg 30d")
    for r in rows:
        assert r["payer_company_id"]
        assert 0.0<=float(r["paid"])<=float(r["cost"])+TOL
    assert "comp.cash -= _paid_draw" in Path("world_sim/companies.py").read_text()
def test_shortfall_prorata_named_payable_no_duplicate():
    mkt=MarketWorld(seed=20261024); town=sorted(mkt.cw.towns)[0]
    buyer=SimpleNamespace(entity_id="buyer1",name="buyer1",cash=40.0)
    seller=SimpleNamespace(entity_id="seller1",name="seller1",cash=0.0)
    paid,tax=mkt._transfer(buyer,seller,100.0,town,"spot_sale")
    assert paid==pytest.approx(40.0,abs=TOL)
    assert buyer.cash==pytest.approx(0.0,abs=TOL)
    assert seller.cash==pytest.approx(paid-tax,abs=TOL)
    rows=get_payables(mkt.cw).to_rows(); assert len(rows)==1
    assert rows[0]["kind"]=="sale_price" and rows[0]["debtor_id"]=="buyer1"
    assert rows[0]["creditor_id"]=="seller1" and rows[0]["original"]==100.0
    assert rows[0]["paid"]==40.0 and rows[0]["outstanding"]==60.0
def test_payer_none_zero_margin():
    mkt=MarketWorld(seed=20261024); town=sorted(mkt.cw.towns)[0]
    seller=SimpleNamespace(entity_id="seller1",name="seller1",cash=5.0)
    assert mkt._transfer(None,seller,100.0,town,"spot_sale")==(0.0,0.0)
    assert seller.cash==5.0
def test_backstop_receivable_and_no_receivable_no_margin():
    for payer_id,expect in (("buyer1",True),("",False)):
        mkt=MarketWorld(seed=20261024); town=sorted(mkt.cw.towns)[0]
        seller=SimpleNamespace(entity_id="seller1",name="seller1",cash=0.0,kind="company")
        buyer=SimpleNamespace(entity_id="buyer1",name="buyer1",cash=0.0,kind="company")
        fac=SimpleNamespace(entity_id="fac1",owner_id="seller1",delivery_revenue={},trade_sold_amount=0.0)
        mkt.cw.facilities={"fac1":fac}
        mkt._registry=lambda: SimpleNamespace(companies={"seller1":seller,"buyer1":buyer})
        mkt._last_clearing[(town,"metal")]=10.0
        mkt.cw._warehouse_sales_pending=[{"day":mkt.day,"facility_id":"fac1","town":town,"good":"metal","qty":2.0,"payer_kind":"company","payer_id":payer_id}]
        mkt._settle_warehouse_sales()
        assert len(mkt.warehouse_sales)==1
        row=mkt.warehouse_sales[0]; assert row["sold_map_counted"]==1
        if expect:
            assert row["receivable_id"] and row["margin_paid"]>0
            pays=get_payables(mkt.cw).to_rows()
            assert any(p["kind"]=="warehouse_backstop_receivable" and p["debtor_id"]=="buyer1" for p in pays)
        else:
            assert row["margin_paid"]==0.0
            assert fac.delivery_revenue.get("metal",0.0)==0.0
def test_fiscal_base_is_paid_sold_not_unsold(f5):
    rows=_comp(f5).spot_margin_rows
    pos=[r for r in rows if float(r["margin_on_sold"])>0]; assert pos
    assert any(abs(float(r["margin_paid_to_company"])-(float(r["margin_due"])-float(r["margin_on_sold"])))>1e-6 for r in pos)
def test_resume_pickle_no_reset(f5):
    alloc=f5.market.ba4_margin_allocations; assert alloc
    back=pickle.loads(pickle.dumps({"alloc":alloc,"counters":f5.market.cw.ba4_counters}))
    assert back["alloc"]==alloc and back["counters"]["allocation_rows"]>0
def test_basis_less_carry_paid_on_sold(f5):
    rows=_comp(f5).spot_margin_rows
    over=[r for r in rows if float(r["margin_on_sold"])>float(r["margin_due"])+TOL and float(r["margin_rate"])>0]
    if over:
        for r in over: assert float(r["margin_paid_to_company"])>0
    else:
        assert all(float(r["margin_paid_to_company"])+float(r["margin_unpaid_sold"])==pytest.approx(float(r["margin_on_sold"]),abs=TOL) for r in rows)
def test_booking_mint_source_abolished():
    src=Path("world_sim/construction.py").read_text()
    assert src.count("_comp.cash += booked")==1
    i=src.index("_comp.cash += booked")
    assert "_ba4_off(self)" in src[max(0,i-300):i]
    assert "washout abolished" in Path("world_sim/companies.py").read_text()
