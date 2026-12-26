"""Successor S2 retail settling (register 6138).

Forced fixtures pin the forms live cash cannot reach (the funded
bound binds only here: live town cash measured >=40.7x shelf
value), plus one live F5+HouseholdCash run for existence and the
cross-reader identities. No build literal enters: every figure
reconciles against another figure from the same run or fixture.
"""
from types import SimpleNamespace as NS

import pytest

from world_sim.construction import CFacility
from world_sim.market import MarketWorld

TOL = 1e-6
TOWN = "town_a"


def _store(fid="store_1", stock=10.0, basis=20.0, good="tools",
           owner="owner_1"):
    f = CFacility(entity_id=fid, town=TOWN, kind="store",
                  owner_id=owner, owner_kind="company",
                  capacity={good: 100.0}, stock={good: stock},
                  status="operating")
    f.bought[good] = stock
    if basis:
        f.cost_basis[good] = basis
    return f


def _market(stores, cash=(1000.0, 1000.0), housing=True):
    m = MarketWorld.__new__(MarketWorld)
    m.cw = NS(facilities={f.entity_id: f for f in stores})
    m._init_state()
    m.day = 5
    fams = {}
    budgets = {}
    for i, c in enumerate(cash):
        fid = f"fam_{i:02d}"
        fams[fid] = NS(entity_id=fid, town=TOWN, cash=float(c))
        budgets[fid] = NS(spending_total=0.0, spending_by_kind={})
    house = NS(families=fams,
               fam=NS(budgets=NS(household=budgets))) if housing else None
    m._find_obj = lambda name: house if name == "HousingWorld" else None
    m._competence = lambda town: 0.5
    reg = NS(companies={f.owner_id: NS(cash=0.0) for f in stores})
    return m, reg, house


def _items(demand=100.0):
    return [["household", 7.0, "backlog", ""],
            ["household", float(demand), "today"]]


def test_retail_full_sale_atomic_identities():
    s = _store(stock=10.0, basis=20.0)
    m, reg, house = _market([s])
    items = _items(100.0)
    cut = m._successor_retail(TOWN, "tools", 5, items, reg)
    assert cut == 10.0
    assert items[1][1] == 90.0          # today item cut exact
    assert items[0][1] == 7.0           # backlog untouched
    assert s.stock["tools"] == 0.0 and s.sold["tools"] == 10.0
    assert s.cost_basis["tools"] == 0.0  # empty shelf, no basis
    row, = m.successor_sales
    assert row["link"] == "store_to_household"
    assert row["qty"] == row["consumed"] == 10.0
    assert row["price"] == 20.0
    # Buyer-borne final tax (6139): sale value x the recorded
    # charge-time tiers, on top of the store credit.
    rate = sum(row["tier_rates"].values())
    assert rate > 0 and abs(row["tax"] - 200.0 * rate) <= TOL
    assert row["amount"] == row["seller_received"] == 200.0
    assert abs(row["family_debit"] - 200.0 - row["tax"]) <= TOL
    assert row["delivery_credit"] == row["handling"] == 0.0
    assert row["item_before"] - row["item_after"] == row["qty"]
    # Family debit == store credit + tax, first family by
    # entity_id pays first (food spread), owner credited once.
    assert reg.companies["owner_1"].cash == 200.0
    assert abs(house.families["fam_00"].cash
               - (1000.0 - row["family_debit"])) <= TOL
    assert house.families["fam_01"].cash == 1000.0
    assert s.trade_sold_amount == 200.0
    assert m.household_store_purchases[(TOWN, "store_1")] == 200.0
    assert m.household_store_purchases_by_good[
        (TOWN, "store_1", "tools")] == 200.0
    b = house.fam.budgets.household["fam_00"]
    assert abs(b.spending_total - row["family_debit"]) <= TOL
    assert b.spending_by_kind["successor_retail"] == 200.0
    assert abs(b.spending_by_kind["successor_retail_tax"]
               - row["tax"]) <= TOL
    assert m.successor_unfunded == [] and m.successor_gaps == []


def test_retail_demand_caps_and_basis_unchanged():
    s = _store(stock=10.0, basis=20.0)
    m, reg, _h = _market([s])
    items = _items(4.0)
    assert m._successor_retail(TOWN, "tools", 5, items, reg) == 4.0
    assert items[1][1] == 0.0 and s.stock["tools"] == 6.0
    assert s.cost_basis["tools"] == 20.0  # retail never moves basis
    assert m.successor_unfunded == []


def test_retail_unfunded_partial_event_exact():
    # Town cash 150 against wanted 10 x 20 plus tax: the funded
    # bound includes the tax (6139), so cash / (basis + unit
    # tax) leaves, the rest stays with an exact event, credit 0.
    s = _store(stock=10.0, basis=20.0)
    m, reg, house = _market([s], cash=(100.0, 50.0))
    items = _items(100.0)
    rate, _rates = m._tax_rate_total(TOWN)
    funded = 150.0 / (20.0 * (1.0 + rate))
    cut = m._successor_retail(TOWN, "tools", 5, items, reg)
    assert abs(cut - funded) <= TOL
    assert abs(s.stock["tools"] - (10.0 - funded)) <= TOL
    ev, = m.successor_unfunded
    assert abs(ev["qty"] - (10.0 - funded)) <= TOL
    assert ev["wanted"] == 10.0
    assert abs(ev["funded_qty"] - funded) <= TOL
    assert abs(ev["unit_tax"] - 20.0 * rate) <= TOL
    assert ev["facility_id"] == "store_1" and ev["good"] == "tools"
    # Per-family exact: entity_id order, each min(cash, remaining)
    # of the whole due; store + tax shares sum to that debit.
    pays = {p["family_id"]: p["total"]
            for p in m.successor_retail_payments}
    assert pays == {"fam_00": 100.0, "fam_01": 50.0}
    for p in m.successor_retail_payments:
        assert abs(p["amount"] + p["tax_amount"] - p["total"]) <= TOL
        assert p["tax_amount"] > 0
    assert all(f.cash == 0.0 for f in house.families.values())
    row, = m.successor_sales
    assert abs(reg.companies["owner_1"].cash - row["amount"]) <= TOL
    assert abs(row["family_debit"] - 150.0) <= TOL
    assert abs(items[1][1] - (100.0 - funded)) <= TOL


def test_retail_zero_cash_sells_nothing_event_only():
    s = _store()
    m, reg, _h = _market([s], cash=(0.0, 0.0))
    assert m._successor_retail(TOWN, "tools", 5, _items(), reg) == 0.0
    assert s.stock["tools"] == 10.0 and m.successor_sales == []
    ev, = m.successor_unfunded
    assert ev["qty"] == 10.0 and ev["funded_qty"] == 0.0


def test_retail_basis_less_refused_with_gap():
    s = _store(basis=0.0)
    m, reg, _h = _market([s])
    assert m._successor_retail(TOWN, "tools", 5, _items(), reg) == 0.0
    assert s.stock["tools"] == 10.0 and m.successor_sales == []
    gap, = m.successor_gaps
    assert "basis-less" in gap["reason"]


@pytest.mark.parametrize("flag", ["_successor_retail_off",
                                  "_successor_off_bare"])
def test_retail_controls_off(flag):
    s = _store()
    m, reg, house = _market([s])
    if flag == "_successor_off_bare":
        m.cw._successor_off_flag = True
    else:
        setattr(m, flag, True)
    items = _items()
    assert m._successor_retail(TOWN, "tools", 5, items, reg) == 0.0
    assert s.stock["tools"] == 10.0 and items[1][1] == 100.0
    assert m.successor_sales == [] and m.successor_unfunded == []


def test_retail_absent_housing_no_op():
    s = _store()
    m, reg, _h = _market([s], housing=False)
    assert m._successor_retail(TOWN, "tools", 5, _items(), reg) == 0.0
    assert s.stock["tools"] == 10.0 and m.successor_sales == []


def test_retail_two_stores_entity_order_item_shared():
    a = _store("store_1", stock=6.0, basis=20.0, owner="owner_1")
    b = _store("store_2", stock=6.0, basis=10.0, owner="owner_2")
    m, reg, _h = _market([b, a])
    items = _items(8.0)
    assert m._successor_retail(TOWN, "tools", 5, items, reg) == 8.0
    rows = m.successor_sales
    assert [(r["facility_id"], r["qty"]) for r in rows] == [
        ("store_1", 6.0), ("store_2", 2.0)]
    assert items[1][1] == 0.0


def test_retail_legacy_checkpoint_defaults():
    s = _store()
    m, reg, _h = _market([s], cash=(100.0,))
    for attr in ("successor_unfunded", "successor_retail_payments",
                 "household_store_purchases_by_good"):
        delattr(m, attr)
    assert m._successor_retail(TOWN, "tools", 5, _items(), reg) > 0
    assert m.successor_unfunded and m.successor_retail_payments


def test_empty_shelf_refill_sets_basis_fresh():
    # Wholesale into a retail-emptied shelf: WAC over 0 stock is
    # the incoming price, never the stale basis.
    s = _store(stock=10.0, basis=20.0)
    fac = CFacility(entity_id="dist_1", town=TOWN, kind="distributor",
                    owner_id="dist_1", owner_kind="company",
                    capacity={"tools": 400.0}, stock={"tools": 50.0},
                    status="operating")
    fac.bought["tools"] = 50.0
    m, reg, _h = _market([s])
    m.cw.facilities["dist_1"] = fac
    m.cw.warehouse_capacity_remaining = (
        lambda f, g: f.capacity.get(g, 0.0) - f.stock.get(g, 0.0))
    m._successor_retail(TOWN, "tools", 5, _items(), reg)
    assert s.stock["tools"] == 0.0 and s.cost_basis["tools"] == 0.0
    reg.companies["owner_1"].cash = 10000.0
    m._transfer = lambda buyer, seller, amt, town, kind, **kw: (amt, 0.0)
    dist = NS(status="operating", staff=2.0, stock=50.0, good="tools",
              town=TOWN, company_id="dist_1", facility_id="dist_1",
              cost_basis=30.0, bought_total=50.0, bought_value=0.0,
              sold_total=0.0, sold_value=0.0, cash_ledger=0.0,
              tax_withheld_on_sales=0.0, handling_earned=0.0,
              handled_total=0.0, _handled_today=0.0, formed_day=1)
    m._successor_links(TOWN, "tools", 5, 30.0, reg, dist,
                       NS(cash=10000.0), {})
    assert s.stock["tools"] > 0
    assert abs(s.cost_basis["tools"] - 30.5) <= TOL  # basis+handling


def _book_market(rows, facs, records, off=False):
    return NS(cw=NS(facilities={f.entity_id: f for f in facs}),
              distributors={}, day_records=records,
              successor_sales=rows, _successor_off=False,
              _successor_book_off=off)


def _rec(day=5, town=TOWN, good="tools"):
    return NS(day=day, town=town, good=good, flow_to_buyers=0.0,
              sold_from_stock=0.0, stock_open=0.0, stock_close=0.0,
              flow_to_distributor=0.0,
              flow_to_distributor_contract=0.0, spoiled=0.0)


def _fac(kind, fid, good="tools", stock=0.0, sold=0.0):
    f = CFacility(entity_id=fid, town=TOWN, kind=kind, owner_id=fid,
                  owner_kind="company", stock={good: stock},
                  status="operating")
    f.sold[good] = sold
    return f


def test_book_e_join_facilities_and_food_untouched():
    from world_sim.shared_stock import SharedStockBook
    facs = [_fac("warehouse", "w1", stock=40.0),
            _fac("distributor", "d1", stock=5.0),
            _fac("store", "s1", stock=3.0, sold=2.0),
            _fac("store", "s2", good="food", stock=99.0)]
    rows = [{"day": 5, "town": TOWN, "good": "tools",
             "link": "store_to_household", "qty": 2.0}]
    food = NS(town_state={TOWN: NS(
        food_stock=50.0, grain_stock=0.0, food_produced_cum=50.0,
        seed_food=0.0, food_transfer_in_cum=0.0,
        food_consumed_hh_cum=0.0, food_consumed_inst_cum=0.0,
        food_spoiled_cum=0.0, food_dist_spoiled_cum=0.0,
        food_transfer_out_cum=0.0, food_dist_buys_unbacked_cum=0.0)},
        _construction=lambda: None, _find_obj=lambda n: None)
    book = SharedStockBook(food=food, market=_book_market(
        rows, facs, [_rec(), _rec(good="food")]))
    book.step(5)
    rec = book.records[(TOWN, "tools")]
    assert (rec.warehouse_stock, rec.distributor_stock,
            rec.store_stock) == (40.0, 5.0, 3.0)
    assert rec.balance == 48.0
    frec = book.records[(TOWN, "food")]
    assert frec.balance == 50.0  # shelf 99 never joins food
    assert frec.store_stock == 0.0
    assert book.gaps == []


def test_book_off_restores_legacy_balance():
    from world_sim.shared_stock import SharedStockBook
    facs = [_fac("warehouse", "w1", stock=40.0)]
    book = SharedStockBook(food=None, market=_book_market(
        [], facs, [_rec()], off=True))
    book.step(5)
    assert book.records[(TOWN, "tools")].balance == 0.0


def test_book_retail_term_and_unknown_link_loud():
    from world_sim.shared_stock import SharedStockBook
    facs = [_fac("store", "s1", stock=3.0, sold=2.0)]
    book = SharedStockBook(food=None, market=_book_market(
        [], facs, [_rec()]))          # sold delta, no retail row
    book.step(5)
    assert any("store sold delta" in g for g in book.gaps)
    book2 = SharedStockBook(food=None, market=_book_market(
        [{"day": 5, "town": TOWN, "good": "tools",
          "link": "mystery", "qty": 1.0}], [], [_rec()]))
    book2.step(5)
    assert any("unknown successor link" in g for g in book2.gaps)


def test_market_validate_unknown_link_and_store_identity():
    s = _store()
    m, reg, _h = _market([s])
    m.base = NS(validate=lambda: (True, [], []))
    m.market_enabled = True
    m._successor_retail(TOWN, "tools", 5, _items(), reg)
    ok, _c, gaps = m.validate()
    assert not [g for g in gaps if "successor" in g], gaps
    m.successor_sales.append({"day": 5, "town": TOWN, "good": "tools",
                              "link": "mystery", "qty": 1.0})
    _ok, _c, gaps = m.validate()
    assert any("unknown successor link" in g for g in gaps)
    m.successor_sales.pop()
    s.stock["tools"] += 3.0           # forged shelf
    _ok, _c, gaps = m.validate()
    assert any("successor store" in g for g in gaps)


def test_modules_snapshot_successor_rows():
    from world_sim.modules import _market_day_snapshot
    rec = NS(town=TOWN, good="tools", day=5, clearing_price=30.0,
             ask_mean=29.0, flow_to_distributor=0.0,
             flow_to_distributor_contract=0.0, sold_from_stock=0.0)
    rows = [{"day": 5, "town": TOWN, "good": "tools",
             "link": "warehouse_to_distributor", "qty": 8.0},
            {"day": 5, "town": TOWN, "good": "tools",
             "link": "distributor_to_store", "qty": 6.0},
            {"day": 5, "town": TOWN, "good": "tools",
             "link": "store_to_household", "qty": 4.0},
            {"day": 4, "town": TOWN, "good": "tools",
             "link": "warehouse_to_distributor", "qty": 99.0}]
    mkt = NS(day_records=[rec], successor_sales=rows,
             _successor_off=False, _successor_book_off=False)
    _p, _a, buys, sales = _market_day_snapshot(mkt, TOWN, "tools", 5)
    assert (buys, sales) == (8.0, 6.0)  # retail is no dist sale
    mkt._successor_book_off = True
    _p, _a, buys, sales = _market_day_snapshot(mkt, TOWN, "tools", 5)
    assert (buys, sales) == (0.0, 0.0)


@pytest.fixture(scope="module")
def live():
    from world_sim.f5_world import F5World
    from world_sim.household_cash import HouseholdCashWorld
    from world_sim.neutral_gen import TOWN_IRON
    f5 = F5World(seed=20261024)
    w = HouseholdCashWorld(base=f5)
    for day in range(1, 181):
        if day == 22:
            f5.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
        w.step()
    return f5, w


def test_live_retail_existence_and_readers(live):
    f5, w = live
    m, cw = f5.market, f5.fertility.cw
    rows = m.successor_sales
    for good in ("tools", "housing_material"):
        for link in ("warehouse_to_distributor",
                     "distributor_to_store", "store_to_household"):
            sel = [r for r in rows
                   if r["link"] == link and r["good"] == good]
            assert sum(r["qty"] for r in sel) > 0, (link, good)
            assert sum(r["amount"] for r in sel) > 0, (link, good)
        assert not [r for r in rows if r["link"] == "transport_exit"
                    and r["good"] == good and r["qty"] != 0.0]
    retail = [r for r in rows if r["link"] == "store_to_household"]
    # Final tax live (6139): every retail row taxed once at its
    # recorded charge-time tiers, debit == store credit + tax.
    assert retail and all(r["tax"] > 0 for r in retail)
    assert all(abs(r["tax"] - r["amount"]
                   * sum(r["tier_rates"].values())) <= TOL
               for r in retail)
    assert all(abs(r["family_debit"] - r["seller_received"]
                   - r["tax"]) <= TOL for r in retail)
    assert all(r["amount"] == r["seller_received"] for r in retail)
    assert all(abs(r["item_before"] - r["item_after"] - r["qty"]) <= TOL
               for r in retail)
    # Store identity + sold == retail rows per facility/good.
    for f in cw.facilities.values():
        if f.kind != "store":
            continue
        for good in ("tools", "housing_material", "lumber", "metal"):
            if good in ("lumber", "metal"):
                assert f.stock.get(good, 0.0) == 0.0
                continue
            assert abs(f.stock.get(good, 0.0)
                       - (f.bought.get(good, 0.0)
                          + f.recycled.get(good, 0.0)
                          - f.sold.get(good, 0.0)
                          - f.loss.get(good, 0.0))) <= TOL
            assert abs(f.sold.get(good, 0.0) - sum(
                r["qty"] for r in retail
                if r["facility_id"] == f.entity_id
                and r["good"] == good)) <= TOL
            assert 0.0 <= f.stock.get(good, 0.0) \
                <= f.capacity.get(good, 0.0) + TOL
    # Cash: family debits == retail credit == spending term; the
    # wrapper recorded rows without paying retail twice.
    paid = sum(p["amount"] for p in m.successor_retail_payments)
    assert abs(paid - sum(r["amount"] for r in retail)) <= TOL
    house = m._find_obj("HousingWorld")
    spend = sum(b.spending_by_kind.get("successor_retail", 0.0)
                for b in house.fam.budgets.household.values())
    assert abs(spend - paid) <= TOL
    tax_paid = sum(p["tax_amount"]
                   for p in m.successor_retail_payments)
    assert tax_paid > 0
    assert abs(tax_paid - sum(r["tax"] for r in retail)) <= TOL
    spend_tax = sum(b.spending_by_kind.get("successor_retail_tax", 0.0)
                    for b in house.fam.budgets.household.values())
    assert abs(spend_tax - tax_paid) <= TOL
    tax_rows = [r for r in w.ledger.debit_rows
                if r["edge"] == "family_to_government_tax"]
    assert tax_rows and all(r["kind"] == "retail_sales_tax"
                            for r in tax_rows)
    # Grid C+D (6267): food final tax rides the same edge/kind
    # (good=food). Retail identity filters retail goods; food
    # tax identity asserted separately against its own rows.
    _retail_tax = [r for r in tax_rows if r.get("good") != "food"]
    _food_tax = [r for r in tax_rows if r.get("good") == "food"]
    assert abs(sum(r["amount"] for r in _retail_tax)
               - tax_paid) <= TOL
    _food_tax_rows = getattr(m, "food_final_tax_rows", []) or []
    assert abs(sum(r["amount"] for r in _food_tax)
               - sum(float(r["tax"]) for r in _food_tax_rows)) <= TOL
    if _food_tax_rows:
        assert _food_tax, "food tax rows without ledger debit"
    assert w.reader.maxima[
        "family_to_government_tax_vs_retail_tax"] <= TOL
    ledger = [r for r in w.ledger.debit_rows
              if r["edge"] == "family_to_store"]
    # Step 3 FIRMS fail panel (6285): counter_town also books
    # food store purchases (== household food due published at
    # store buy); family_to_store ledger is nonfood retail.
    # Parent identity was coincidental (food due 0 @180).
    # Identity-form: counter == ledger + food due, and the
    # by-good counter equals ledger by good exact.
    _food_due = w.ledger.shadow_settlement_cum["food"]["due"]
    assert _food_due > 0
    # Step 4 TRADE (6288): counter = nonfood retail ledger
    # + food store purchases (paid at buy); food due is
    # household due, not purchases (2974.53 != 3014.22
    # @180 probe). Decomposition identity, by-good below
    # binds ledger exact.
    _counter = sum(m.household_store_purchases_by_town.values())
    _by_good_total = sum(
        m.household_store_purchases_by_good.values())
    _food_purchases = _counter - _by_good_total
    assert _food_purchases >= -1e-6
    assert abs(sum(r["amount"] for r in ledger)
               + _food_purchases - _counter) <= 1e-6
    _by_good = {}
    for (_t, _f, _g), _a in \
            m.household_store_purchases_by_good.items():
        _by_good[_g] = _by_good.get(_g, 0.0) + _a
    for _g, _a in _by_good.items():
        assert abs(_a - sum(r["amount"] for r in ledger
                            if r.get("good") == _g)) <= 1e-6
    assert all(r["kind"] == "store_payment" for r in ledger)
    assert {r.get("good") for r in ledger} >= {"tools",
                                               "housing_material"}
    # Book: successor balance is facilities, food is three terms.
    for (town, good), rec in f5.book.records.items():
        if good in ("tools", "housing_material"):
            fac = sum(float(f.stock.get(good, 0.0))
                      for f in cw.facilities.values()
                      if f.town == town
                      and f.kind in ("warehouse", "distributor", "store"))
            assert abs(rec.balance - fac
                       - rec.institution_stock) <= TOL, (town, good)
        if good == "food":
            assert abs(rec.balance - rec.town_stock
                       - rec.distributor_stock
                       - rec.institution_stock) <= TOL
    assert not [g for g in f5.book.gaps if "successor" in g
                or "store sold" in g or "legacy town" in g]
    ok, _c, gaps = m.validate()
    assert not [g for g in gaps if "successor" in g], gaps
