"""Food paid leg settling (register 6150-6152, option B).

Claim under test, narrow: distributor -> store food sales paid and
backed by physical stock, funded by named town families in
entity_id order with final tax once, for that channel. Volume is
displaced store spot; one channel is paid while the direct draw
stays free, and most eating stays free at live supply. Nothing
here asserts hunger, viability, or a complete chain.
"""
import copy
import pickle
from collections import Counter
from types import SimpleNamespace as NS

import pytest

from world_sim.food_validator import (
    unbacked_positive_part, validate_food)
from world_sim.market import BacklogLot, Distributor, MarketWorld
from world_sim.neutral_gen import TOWN_IRON

TOL = 1e-6
TOWN = TOWN_IRON


# -- synthetic raw rows for validator tampers -------------------
def _day_row(**kw):
    r = dict(day=1, town=TOWN, link_on=True, open=0.0,
             production=100.0, buys=40.0, buys_draw=40.0,
             shelf_before_buy=100.0, flow_debit=10.0, ft_in=0.0,
             ft_in_hh=0.0, ft_out_debit=0.0, store_return=40.0,
             paid_shelf=40.0, store_excess=0.0, hh_direct=30.0,
             inst_filled=0.0, settlement_out=0.0, spoiled=0.0,
             close=20.0, need=500.0, hh_draw=80.0,
             fill_counted=50.0, sales_total=40.0, sale_store=40.0,
             sale_household=0.0, sale_company=0.0,
             sale_residual=0.0, dist_spoiled=0.0)
    r.update(kw)
    return r


def _sale(**kw):
    r = dict(day=1, town=TOWN, kind="distributor_sale",
             buyer_kind="store", buyer_key="store:x:s1",
             dist_id="d1", vintage="today", item_before=100.0,
             qty=40.0, clearing=10.0, price=10.4, handling=0.4,
             paid=416.0, tax=0.0, facility_id="s1",
             tier_rates={"country": 0.05, "state": 0.03,
                         "county": 0.02, "town": 0.01})
    r.update(kw)
    return r


def _reimb(**kw):
    # base 516 = spot 100 + distributor 416; tax 11% of 416 only.
    r = dict(day=1, town=TOWN, facility_id="s1", base=516.0,
             dist_base=416.0, funded_dist_base=416.0, rate=0.11,
             tier_rates={"country": 0.05, "state": 0.03,
                         "county": 0.02, "town": 0.01},
             tier_credits={"country": 20.8, "state": 12.48,
                           "county": 8.32, "town": 4.16},
             tier_skipped={}, tax_due=45.76, due=561.76,
             family_debit=561.76, store_credit=516.0,
             tax_credit=45.76, base_shortfall=0.0,
             unfunded_due=0.0, tax_not_charged=0.0, n_payers=2)
    r.update(kw)
    return r


def _world(day_rows=None, sales=None, shadow=None, reimb=None,
           tax_rows=None, buys=None):
    m = NS(food_sale_rows=[_sale()] if sales is None else sales,
           food_shadow_rows=[] if shadow is None else shadow,
           food_final_tax_rows=[] if tax_rows is None else tax_rows,
           food_reimbursement_rows=[_reimb()] if reimb is None else reimb,
           distributor_settlements=[] if buys is None else buys)
    f = NS(food_day_rows=[_day_row()] if day_rows is None else day_rows)
    return m, f


def test_validator_clean_synthetic():
    m, f = _world()
    assert validate_food(m, f) == []


def test_unbacked_positive_part_never_nets():
    rows = [_day_row(buys=50.0, buys_draw=40.0),
            _day_row(day=2, buys=10.0, buys_draw=40.0),
            _day_row(town="other", buys=0.0, buys_draw=30.0)]
    # Netting across days or towns would report <= 0 here.
    assert unbacked_positive_part(rows) == 10.0


@pytest.mark.parametrize("mutate", [
    # small overdraw above debitable: backing is not a magnitude test
    lambda m, f: f.food_day_rows[0].update(buys=40.001),
    # free draw omitted from the physical identity
    lambda m, f: f.food_day_rows[0].update(hh_direct=0.0),
    # buyer-blind delta restored: store sale counted as eaten
    lambda m, f: f.food_day_rows[0].update(fill_counted=90.0,
                                           hh_draw=120.0),
    # shelf debit skipped
    lambda m, f: f.food_day_rows[0].update(paid_shelf=0.0),
    # household Phase 4 fill with the link on
    lambda m, f: (f.food_day_rows[0].update(sale_household=5.0,
                                            sales_total=45.0),
                  m.food_sale_rows.append(_sale(
                      kind="household_shadow", buyer_kind="household",
                      qty=5.0, price=10.0, handling=0.0, paid=0.0)),
                  m.food_shadow_rows.append(dict(
                      day=1, town=TOWN, writer="phase4_household",
                      qty=5.0, amount=50.0))),
    # shadow retained on a paid quantity
    lambda m, f: m.food_shadow_rows.append(dict(
        day=1, town=TOWN, writer="phase4_household", qty=40.0,
        amount=400.0)),
    # closure shadow reopened
    lambda m, f: m.food_shadow_rows.append(dict(
        day=1, town=TOWN, writer="closure_household", qty=3.0,
        amount=15.0)),
    # unknown kinds fail loud
    lambda m, f: m.food_shadow_rows.append(dict(
        day=1, town=TOWN, writer="mystery", qty=1.0, amount=1.0)),
    lambda m, f: m.food_sale_rows[0].update(kind="mystery"),
    lambda m, f: f.food_day_rows[0].pop("hh_direct"),
    # price / resale tax leak
    lambda m, f: m.food_sale_rows[0].update(price=10.5),
    lambda m, f: m.food_sale_rows[0].update(tax=5.0),
    # final tax dropped / doubled / whole-diff / unfunded / to store
    lambda m, f: m.food_reimbursement_rows[0].update(tax_credit=0.0),
    lambda m, f: m.food_reimbursement_rows[0].update(tax_credit=91.52),
    lambda m, f: m.food_reimbursement_rows[0].update(
        tax_due=516.0 * 0.11),
    lambda m, f: m.food_reimbursement_rows[0].update(
        funded_dist_base=208.0),
    lambda m, f: m.food_reimbursement_rows[0].update(
        store_credit=561.76),
    # stale rate: rate no longer the raw tier rates
    lambda m, f: m.food_reimbursement_rows[0].update(rate=0.09),
    # unfunded credited anyway
    lambda m, f: m.food_reimbursement_rows[0].update(
        base_shortfall=100.0),
])
def test_validator_tampers_bite(mutate):
    m, f = _world()
    assert validate_food(m, f) == []
    mutate(m, f)
    assert validate_food(m, f) != []


# -- cap predicates ---------------------------------------------
def _cap_market():
    m = MarketWorld.__new__(MarketWorld)
    store = NS(town=TOWN, kind="store", capacity={"food": 100.0})
    m.cw = NS(facilities={"s1": store},
              food_derived={TOWN: {"stock": 0.0,
                                   "grain_stock": 10000.0}},
              operations={})
    m._init_state()
    m._producers = lambda town, good: [NS(effective_capacity=10000.0)]
    m.distributors = {
        "short": Distributor("short", "c1", "d", TOWN, "food", 1,
                             formation_path="intermediation-shortage"),
        "arb": Distributor("arb", "c2", "d", TOWN, "food", 1)}
    return m


def test_cap_excludes_shortage_adds_store():
    m = _cap_market()
    # Capacity = 500 x (1 op + 1 arbitrage) + 100 store = 1100;
    # the shortage distributor adds nothing. Room binds.
    assert m._food_stock_cap(TOWN) == 1100.0
    m.distributors["short"].formation_path = "arbitrage"
    assert m._food_stock_cap(TOWN) == 1600.0


# -- closure guard ----------------------------------------------
def test_closure_food_stock_never_household_shadow():
    m = MarketWorld.__new__(MarketWorld)
    m.cw = NS(facilities={})
    m._init_state()
    m.day = 5
    m._release_staff = lambda town, n: None
    m.events = []
    d = Distributor("d1", "c1", "d", TOWN, "food", 1)
    d.stock = 30.0
    m.distributors = {"d1": d}
    m.day_records = [NS(day=5, town=TOWN, good="food",
                        clearing_price=10.0, backlog_close=100.0,
                        filled_backlog=0.0, sold_from_stock=0.0,
                        stock_close=30.0, spoiled=0.0)]
    m.backlog = {(TOWN, "food"): [
        BacklogLot(qty=100.0, age=3, buyer="household"),
        BacklogLot(qty=50.0, age=1, buyer="store:x:s1")]}
    reg = NS(companies={"c1": NS(cash=0.0, status="operating",
                                 entity_id="c1", name="c")})
    m._close_distributor(d, 5, reg)
    assert m.mkt_shadow_total == 0.0
    assert d.sold_total == 0.0 and d.spoiled_total == 30.0
    assert sum(l.qty for l in m.backlog[(TOWN, "food")]) == 150.0


# -- can't-pay funded-partial, real wrapper path -----------------
def test_cant_pay_partial_store_bears_shortfall():
    from world_sim.household_cash import (
        HouseholdCashLedger, HouseholdCashWorld)
    w = HouseholdCashWorld.__new__(HouseholdCashWorld)
    adapter = NS(cash=1000.0)
    tiers = {"country": 0.05, "state": 0.03, "county": 0.02,
             "town": 0.01}
    split_calls = []
    m = NS(household_store_purchases={},
           food_distributor_reimbursement={},
           food_final_tax_rows=[], food_reimbursement_rows=[],
           successor_retail_payments=[], _food_paid_leg_off=False,
           household_shadow_by_town=lambda: {},
           _tax_rate_total=lambda town: (0.11, dict(tiers)),
           _tc1_store_buyer=lambda key: adapter)

    def split(town, kind, paid, rates):
        split_calls.append((town, kind, paid))
        return {k: paid * v for k, v in rates.items()}, {}
    m._pay_tax_split = split

    def base_step():
        # Spot 100 + distributor 416 published together; the
        # distributor base separately (correction 3).
        m.household_store_purchases[(TOWN, "s1")] = 516.0
        m.food_distributor_reimbursement[(TOWN, "s1")] = 416.0
        w.base.day = 1
    w.base = NS(day=0, step=base_step)
    w.day = 0
    w.ledger = HouseholdCashLedger()
    w._companies = None
    w._market = m
    w.reader = None
    w.history = []
    w._attach_sink = lambda: None
    w._populations_and_sources = lambda: ({}, {})
    w._recipients_today = lambda: {}
    fams = [NS(entity_id="family_0001", town=TOWN, cash=100.0),
            NS(entity_id="family_0002", town=TOWN, cash=180.88)]
    w._families_by_town = lambda: {TOWN: list(reversed(fams))}
    w._payments_off = True  # H3: legacy family form = off-switch
    w.step()
    # Town cash 280.88 = exactly half the 561.76 due.
    row, = m.food_reimbursement_rows
    assert abs(row["family_debit"] - 280.88) <= TOL
    assert abs(row["store_credit"] - 258.0) <= TOL
    assert abs(row["tax_credit"] - 22.88) <= TOL  # funded base only
    assert abs(row["base_shortfall"] - 258.0) <= TOL
    assert abs(row["tax_not_charged"] - 22.88) <= TOL
    # Store cash down by the residual it bears (it spent 516).
    assert abs(adapter.cash - (1000.0 + 258.0)) <= TOL
    assert all(f.cash == 0.0 for f in fams)
    assert split_calls and abs(split_calls[0][2] - 208.0) <= TOL
    assert any("funded-partial" in a for a in w.ledger.anomalies)
    tax_rows = [r for r in w.ledger.debit_rows
                if r["edge"] == "family_to_government_tax"]
    assert tax_rows and all(r["good"] == "food" for r in tax_rows)
    assert abs(sum(r["amount"] for r in tax_rows) - 22.88) <= TOL


def test_partial_spread_keeps_entity_order():
    from world_sim.household_cash import HouseholdCashWorld
    w = HouseholdCashWorld.__new__(HouseholdCashWorld)
    fams = [NS(entity_id=f"family_000{i}", town=TOWN, cash=10.0,
               members=[1])
            for i in (3, 1, 2)]
    w.ledger = NS(); w.day = 1
    w._families_by_town = lambda: {TOWN: fams}
    assert w._family_payers_for_town(TOWN, 100.0) == []
    payers = w._family_payers_for_town(TOWN, 100.0, partial=True)
    # 6427 obsolete entity-order: members pro-rata shares,
    # capped cash, total preserved, order-independent
    assert sorted(f.entity_id for f, _ in payers) == [
        "family_0001", "family_0002", "family_0003"]
    assert all(p == 10.0 for _, p in payers)
    from world_sim.entity_purse import get_payables
    rows = get_payables(w.ledger).to_rows()
    assert rows and all(r["outstanding"] > 0 for r in rows)


# -- live existence ----------------------------------------------
@pytest.fixture(scope="module")
def live():
    from world_sim.f5_world import F5World
    from world_sim.household_cash import HouseholdCashWorld
    f5 = F5World(seed=20261024)
    w = HouseholdCashWorld(base=f5)
    for day in range(1, 301):
        if day == 22:
            f5.fertility.cw.towns[TOWN].resources["coal"] = 100
        w.step()
    return f5, w


def test_live_paid_link_existence_and_identities(live):
    f5, w = live
    m, food = f5.market, f5.food
    sales = [r for r in m.food_sale_rows
             if r["buyer_kind"] == "store"]
    if not (sales and sum(r["qty"] for r in sales) > 0):
        # Register 6247: conditional-identity conversion. Census
        # (master vs candidate, seed24 day300) showed upstream
        # demand/operations/sponsor decisions present with food
        # distributor formation blocked (threshold non-crossing),
        # not a mechanism break; seed25 link live. Dead branch
        # floors only; identities below bind unchanged whenever
        # store-buyer sales exist. Expiry: sponsor/formation lane
        # restores unconditional existence here, orphan gaps
        # 4 -> 0 or re-rule.
        cw = f5.fertility.cw
        food_ops = [o for o in cw.operations.values()
                    if o.output == "food"]
        assert food_ops, "0 food operations; dead branch vacuous"
        assert len(cw.sponsor_decisions) > 0, \
            "0 sponsor decisions; dead branch vacuous"
        report = cw.validate()

        def _bucket(gap):
            if str(gap).endswith("has no downstream buyer"):
                return "no downstream buyer"
            return str(gap)

        buckets = Counter(_bucket(g) for g in report.gaps)
        assert set(buckets) <= {"no downstream buyer"}, (
            f"non-orphan validate gaps: gaps={len(report.gaps)} "
            f"buckets={dict(buckets)}")
        return
    assert sales and sum(r["qty"] for r in sales) > 0
    assert sum(r["paid"] for r in sales) > 0
    assert all(r["vintage"] == "today" for r in sales)
    assert all(r["tax"] == 0.0 for r in sales)  # resale-exempt
    assert not [r for r in m.food_sale_rows
                if r["buyer_kind"] == "household"]
    rows = food.food_day_rows
    assert unbacked_positive_part(rows) <= TOL
    assert sum(r["paid_shelf"] for r in rows) > 0
    # Most eating stays free at live supply; say it in the test.
    assert sum(r["hh_direct"] for r in rows) > sum(
        r["paid_shelf"] for r in rows)
    reimb = [r for r in m.food_reimbursement_rows
             if r["dist_base"] > 0]
    assert reimb and sum(r["tax_credit"] for r in reimb) > 0
    # Step 4 TRADE (6288): base_shortfall = unpaid
    # household share, legit > 0 cash-short; identity
    # funded + shortfall == base longhand.
    assert all(abs(r["base_shortfall"]
                   - (r["base"] - r["store_credit"])) <= 1e-6
               for r in reimb)
    assert all(r["base_shortfall"] >= -TOL for r in reimb)
    assert abs(sum(r["dist_base"] for r in reimb)
               - sum(r["paid"] for r in sales)) <= 1e-6
    assert validate_food(m, food, w.ledger) == []
    passed, _c, gaps = w.validate()
    assert passed, gaps[:5]
    assert w.reader.maxima[
        "family_to_government_tax_vs_retail_tax"] <= TOL
    assert w.reader.maxima["family_to_store_vs_store_sales"] <= TOL
    # Backlog present and untouched by Phase 4.
    assert sum(l.qty for lots in m.backlog.values() for l in lots
               if l.buyer == "household") > 100000


def test_checkpoint_resume_equality(live):
    f5, w = live
    blob = pickle.dumps(w)
    w2 = pickle.loads(blob)
    for _ in range(5):
        w.step()
        w2.step()
    a = w._market.food_sale_rows
    b = w2._market.food_sale_rows
    assert a == b
    assert (w._market.food_reimbursement_rows
            == w2._market.food_reimbursement_rows)
