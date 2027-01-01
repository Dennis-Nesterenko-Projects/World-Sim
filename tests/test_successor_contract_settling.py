"""Successor contract settling (register 6160-6166).

Rolling accrual with a five-day cure on both wholesale legs:
arrears catch up, future lots do not exist yet, liability is
decided once at maturity, and a pair re-earns eligibility on spot
after any non-death ending. Forced fixtures carry the forms live
runs may never reach (clearing None, the tail, handling binding,
a broke buyer); the canonical world carries existence. Nothing
here claims supply is secured -- no stock is held across a day.
"""
import pickle
from types import SimpleNamespace as NS

from world_sim.construction import CFacility
from world_sim.market import (Contract, Distributor, MarketWorld,
                              successor_contract_detector)
from world_sim.neutral_gen import TOWN_IRON

TOWN = TOWN_IRON
GOOD = "housing_material"
TOL = 1e-6


def _company(cid, cash=100000.0, status="operating"):
    return NS(entity_id=cid, name=cid, cash=float(cash), status=status,
              source_id="")


def _market(facilities=()):
    m = MarketWorld.__new__(MarketWorld)
    m.cw = NS(
        facilities={f.entity_id: f for f in facilities},
        warehouse_capacity_remaining=lambda f, g: max(
            0.0, float(f.capacity.get(g, 0.0))
            - float(f.stock.get(g, 0.0))))
    m.events = []
    m._counter = 0
    m._init_state()
    m.day = 1
    m._policy_snapshot = {TOWN: {
        "country": 0.05, "state": 0.03, "county": 0.02,
        "town_fee": 0.01, "road_factor": 1.0}}
    m._find_obj = lambda name: None
    m._competence = lambda town: 0.5
    m.base = NS(validate=lambda: (True, [], []))
    m.market_enabled = True
    return m


def _contract(m, leg="warehouse", share=10.0, price=20.0, start=1,
              buyer="dist_co", seller="wh_co", formed=0):
    c = Contract(
        contract_id=m._next_id("contract"), buyer_id=buyer,
        buyer_name=buyer, seller_id=seller, seller_name=seller,
        town=TOWN, good=GOOD, start_day=start, end_day=start + 60,
        price=price, volume=share * 60, daily_share=share,
        outstanding=share * 60, formation_price=price,
        formation_volume=share * 60, window_start=start)
    c.successor = True
    c.leg = leg
    c.formed_day = formed
    c.formation_record = {
        "watermark": None, "earning_days": [1, 2, 3, 4, 5],
        "trailing_qty": share * 30, "spot_qty": share * 30,
        "spot_days": [1, 2, 3, 4, 5], "spot_vwap": price}
    m.contracts[c.contract_id] = c
    return c


def _reg(*companies):
    return NS(companies={c.entity_id: c for c in companies})


def _eval(m, c, day, capacity=1000.0, avail=1000.0, buyer=None,
          seller=None, reg=None, spot=25.0):
    buyer = buyer or _company(c.buyer_id)
    seller = seller or _company(c.seller_id)
    reg = reg or _reg(buyer, seller)
    m.day = day
    qty, deliveries = m._sc_plan_tranche(c, day, capacity, avail)
    m._sc_apply_deliveries(c, day, deliveries, spot)
    m._sc_close_day(c, day, buyer, seller, reg)
    return qty


def _run(m, c, days, **kw):
    buyer = kw.pop("buyer", None) or _company(c.buyer_id)
    seller = kw.pop("seller", None) or _company(c.seller_id)
    reg = kw.pop("reg", None) or _reg(buyer, seller)
    out = []
    for day in days:
        if c.status != "live":
            break
        out.append(_eval(m, c, day, buyer=buyer, seller=seller,
                         reg=reg, **kw))
    return out, buyer, seller, reg


# -- cadence ------------------------------------------------------

def test_sawtooth_cures_inside_the_cure_period():
    m = _market(); c = _contract(m, share=3.0)
    buyer, seller = _company(c.buyer_id), _company(c.seller_id)
    for day in range(1, 31):
        avail = 40.0 if day % 3 == 0 else 0.0
        _eval(m, c, day, avail=avail, buyer=buyer, seller=seller)
    assert c.breaches == 0 and c.fee_rows == []
    assert c.delivered == 90.0
    assert max(l["completed_day"] - l["d"] for l in c.lots) == 2


def test_no_future_borrowing_spike_takes_only_accrued():
    m = _market(); c = _contract(m)
    qty = _eval(m, c, 1, capacity=1000.0, avail=1000.0)
    assert qty == 10.0
    assert c.tranche_rows[0]["undelivered_accrued_before"] == 10.0


def test_catchup_tranche_exceeds_daily_share():
    m = _market(); c = _contract(m)
    _run(m, c, range(1, 4), avail=0.0)
    qty = _eval(m, c, 4, avail=1000.0)
    assert qty == 40.0 and c.delivered == 40.0 and c.breaches == 0


def test_priority_arrears_then_unmatured_then_buyer_late():
    m = _market(); c = _contract(m)
    _run(m, c, range(1, 2), avail=1000.0)
    c.lots = [
        {"d": 1, "qty": 10.0, "delivered": 5.0, "funded_ceiling": 5.0,
         "matured": True, "arrears": 0.0, "buyer_late": 5.0,
         "arrears_at_maturity": 0.0, "buyer_late_at_maturity": 5.0,
         "late_delivered": 0.0, "completed_day": None},
        {"d": 2, "qty": 10.0, "delivered": 5.0, "funded_ceiling": 10.0,
         "matured": True, "arrears": 5.0, "buyer_late": 0.0,
         "arrears_at_maturity": 5.0, "buyer_late_at_maturity": 0.0,
         "late_delivered": 0.0, "completed_day": None}]
    c.booked_days = 2
    qty, deliveries = m._sc_plan_tranche(c, 3, 7.0, 7.0)
    m._sc_apply_deliveries(c, 3, deliveries, 25.0)
    assert qty == 7.0
    assert c.lots[1]["arrears"] == 0.0          # arrears first
    assert c.lots[2]["delivered"] == 2.0        # then unmatured
    assert c.lots[0]["buyer_late"] == 5.0       # buyer-late last


def test_broke_buyer_never_fines_the_seller():
    m = _market(); c = _contract(m)
    _run(m, c, range(1, 20), capacity=0.0, avail=1000.0)
    assert c.breaches == 0 and c.fee_rows == []
    assert sum(l["buyer_late"] for l in c.lots) > 0
    assert c.seller_missed == 0.0


def test_fee_once_at_maturity_late_delivery_no_refund():
    m = _market(); c = _contract(m)
    buyer, seller = _company(c.buyer_id), _company(c.seller_id)
    reg = _reg(buyer, seller)
    for day in range(1, 7):
        _eval(m, c, day, avail=0.0, buyer=buyer, seller=seller, reg=reg)
    assert len(c.fee_rows) == 1 and c.breaches == 1
    fee = c.fee_rows[0]
    assert fee["fee_base_qty"] == 10.0
    assert abs(fee["fee_assessed"] - 0.10 * 10.0 * 20.0) <= TOL
    cash_after_fee = seller.cash
    _eval(m, c, 7, avail=1000.0, buyer=buyer, seller=seller, reg=reg)
    assert len(c.fee_rows) == 1                 # not per breach day
    assert c.delivered == 70.0                  # arrears delivered late
    assert seller.cash == cash_after_fee        # and no refund
    assert c.breaches == 1                      # curing erases nothing


def test_three_breach_days_terminate_and_release_split():
    m = _market(); c = _contract(m)
    _run(m, c, range(1, 30), avail=0.0)
    assert c.end_cause == "breach_termination" and c.end_actual == 8
    assert c.breach_days == [6, 7, 8]
    assert c.released_unaccrued > 0 and c.released_unmatured > 0
    total = (c.delivered + c.seller_missed + c.buyer_missed
             + c.released + c.outstanding)
    assert abs(total - c.volume) <= TOL
    assert abs(c.breached - (c.seller_missed + c.buyer_missed)) <= TOL
    assert m.successor_watermarks[
        (TOWN, GOOD, "warehouse", "dist_co", "wh_co")] == 8


def test_buyer_credit_once_per_lot_and_window_fee():
    m = _market(); c = _contract(m)
    buyer, seller = _company(c.buyer_id), _company(c.seller_id)
    reg = _reg(buyer, seller)
    # Buyer funds everything, seller has nothing until day 6 cure,
    # then the buyer goes broke: arrears get re-funded daily in the
    # first stretch and must still credit once per lot.
    for day in range(1, 36):
        _eval(m, c, day, capacity=1000.0 if day <= 6 else 0.0,
              avail=1000.0 if day == 6 else 0.0,
              buyer=buyer, seller=seller, reg=reg)
        if c.status != "live":
            break
    ds = [r["lot_d"] for r in c.credit_rows]
    assert len(ds) == len(set(ds))
    assert all(r["ordered"] <= 10.0 + TOL for r in c.credit_rows)


def test_buyer_window_shortfall_fee_floored():
    m = _market(); c = _contract(m)
    buyer = _company(c.buyer_id, cash=30.0)
    seller = _company(c.seller_id)
    _run(m, c, range(1, 36), capacity=0.0, avail=1000.0,
         buyer=buyer, seller=seller)
    rows = [r for r in m.transfer_tax_rows
            if r["kind"] == "shortfall_fee"]
    assert len(rows) == 1
    row = rows[0]
    assert row["paid"] == 30.0                  # floored at cash
    assert abs(row["paid"] + row["unpaid"] - row["fee_assessed"]) <= TOL
    assert row["tax"] == 0.0 and row["contract_id"] == c.contract_id
    assert buyer.cash == 0.0                   # never minted negative


def test_tail_matures_last_lots_without_accruing():
    m = _market(); c = _contract(m)
    buyer, seller = _company(c.buyer_id), _company(c.seller_id)
    reg = _reg(buyer, seller)
    for day in range(1, 70):
        if c.status != "live":
            break
        avail = 0.0 if 56 <= day <= 60 else 1000.0
        _eval(m, c, day, avail=avail, buyer=buyer, seller=seller, reg=reg)
    assert len(c.lots) == 60 and c.booked_days == 60
    assert c.tail_days == 1 and c.delivered == 600.0
    assert c.end_cause == "expired_no_spot"


def test_early_close_when_every_lot_delivered():
    m = _market(); c = _contract(m)
    _run(m, c, range(1, 70))
    assert c.tail_days == 0 and c.end_actual == 60
    assert len(c.window_rows) == 2


def test_death_releases_and_charges_nothing_after():
    m = _market(); c = _contract(m)
    _run(m, c, range(1, 7), avail=0.0)
    m._sc_terminate_death(c, 7)
    fees = len(m.transfer_tax_rows)
    assert c.end_cause == "death" and c.released > 0
    assert (TOWN, GOOD, "warehouse", "dist_co", "wh_co") \
        not in m.successor_watermarks
    assert len(m.transfer_tax_rows) == fees


# -- formation, watermark, renewal --------------------------------

def _distributor(m, status="operating"):
    d = Distributor(dist_id="dist_1", company_id="dist_co", name="dist_co",
                    town=TOWN, good=GOOD, formed_day=1, status=status,
                    staff=2.0, facility_id="dist_fac")
    m.distributors[d.dist_id] = d
    return d


def _history(m, key, rows):
    hist, _ = m._sc_state()
    hist[key] = [{"day": d, "total": float(t), "spot_qty": float(s),
                  "spot_price": float(p), "spot_dollars": float(s) * p,
                  "ordered": float(t), "price_below": True, "caps": {}}
                 for d, t, s, p in rows]


KEY = (TOWN, GOOD, "warehouse", "dist_co", "wh_co")


def test_formation_diluted_mean_spot_vwap_not_trough():
    m = _market(); _distributor(m)
    reg = _reg(_company("dist_co"), _company("wh_co"))
    _history(m, KEY, [(1, 1, 1, 20), (2, 1, 1, 20), (3, 50, 50, 22),
                      (4, 1, 1, 20), (5, 47, 47, 20)])
    m._form_successor_contracts(5, reg)
    c, = m.contracts.values()
    assert abs(c.daily_share - 100.0 / 30) <= TOL   # divisor never prorated
    assert c.daily_share > 1.0                       # not the trough
    assert abs(c.price - (1 * 20 + 1 * 20 + 50 * 22 + 1 * 20
                          + 47 * 20) / 100) <= TOL
    assert c.start_day == 6


def test_watermark_reearn_five_fresh_days_not_cooldown():
    m = _market(); _distributor(m)
    reg = _reg(_company("dist_co"), _company("wh_co"))
    rows = [(d, 30, 30, 20) for d in range(1, 31)]
    rows += [(d, 6, 6, 18) for d in range(31, 36)]
    _history(m, KEY, rows)
    m.successor_watermarks[KEY] = 30
    m._form_successor_contracts(34, reg)
    assert m.contracts == {}                    # four fresh days: no
    m._form_successor_contracts(35, reg)        # five: yes, not day 60
    c, = m.contracts.values()
    assert abs(c.daily_share - 30.0 / 30) <= TOL
    assert c.price == 18.0
    assert c.formation_record["earning_days"] == [31, 32, 33, 34, 35]
    assert len(m.successor_pair_history[KEY]) == 35  # history kept whole


def test_closed_pair_never_reforms():
    m = _market(); _distributor(m, status="closed")
    reg = _reg(_company("dist_co"), _company("wh_co"))
    _history(m, KEY, [(d, 10, 10, 20) for d in range(1, 8)])
    m._form_successor_contracts(7, reg)
    assert m.contracts == {}


def test_renewal_capped_at_demonstrated_capacity_spot_price():
    m = _market(); _distributor(m)
    c = _contract(m, share=2.0, price=20.0)
    # Trailing flow is huge, but spot price stayed 21; contract
    # tranches inside total must not enter the price.
    _history(m, KEY, [(d, 100, 90, 21) for d in range(31, 61)])
    _run(m, c, range(1, 70))
    assert c.end_cause == "renewed"
    new = [x for x in m.contracts.values() if x is not c][0]
    assert new.daily_share == 2.0               # capped, never raised
    assert new.price == 21.0
    assert new.prior_term_id == c.contract_id
    assert new.contract_id != c.contract_id
    assert new.renewal_record["uncapped_share"] > 90


def test_declined_band_sets_watermark_no_same_evening_bypass():
    m = _market(); _distributor(m)
    c = _contract(m, share=2.0, price=20.0)
    _history(m, KEY, [(d, 10, 10, 30) for d in range(31, 61)])
    _run(m, c, range(1, 70))
    assert c.end_cause == "declined_band"
    assert m.successor_watermarks[KEY] == 60
    reg = _reg(_company("dist_co"), _company("wh_co"))
    m._form_successor_contracts(60, reg)
    assert len(m.contracts) == 1


# -- detector ------------------------------------------------------

def _term(i, formed, start, end, cause, delivered=100.0, booked=20,
          share=10.0, formation="auto", renewal=None):
    if formation == "auto":
        formation = {"watermark": None if i == 0 else formed - 5,
                     "earning_days": list(range(formed - 4, formed + 1)),
                     "spot_days": list(range(formed - 4, formed + 1)),
                     "trailing_qty": share * 30}
    return {"formed_day": formed, "start_day": start, "end_actual": end,
            "end_cause": cause, "delivered": delivered,
            "booked_days": booked, "daily_share": share,
            "formation": formation, "renewal_of": renewal,
            "lots": [], "tranches": [], "fee_rows": [], "credit_rows": []}


def test_detector_fires_from_sequence_when_watermark_dropped():
    terms = [_term(0, 0, 1, 40, "breach_termination"),
             _term(1, 40, 41, 50, "breach_termination",
                   formation={"watermark": None,
                              "earning_days": [36, 37, 38, 39, 40],
                              "spot_days": [36, 37, 38, 39, 40],
                              "trailing_qty": 300.0})]
    fires = successor_contract_detector(terms)
    assert any(f.startswith("I1") for f in fires)
    assert any(f.startswith("I2") for f in fires)


def test_detector_loop_conditions_have_no_coverage_escape():
    # High coverage, rapid rolling defaults: still churn.
    terms = [_term(0, 0, 1, 30, "breach_termination", delivered=290.0, booked=30),
             _term(1, 35, 36, 44, "breach_termination", delivered=85.0, booked=9),
             _term(2, 49, 50, 58, "breach_termination", delivered=85.0, booked=9)]
    terms[1]["formation"]["watermark"] = 30
    terms[2]["formation"]["watermark"] = 44
    fires = successor_contract_detector(terms)
    assert any(f.startswith("L1") for f in fires)
    assert any(f.startswith("L4") for f in fires)


def test_detector_phantom_empty_and_ledger_invariants():
    terms = [_term(0, 0, 1, 30, "breach_termination", delivered=10.0, booked=30),
             _term(1, 35, 36, 70, "breach_termination", delivered=10.0, booked=30)]
    terms[1]["formation"]["watermark"] = 30
    assert any(f.startswith("L2") for f in successor_contract_detector(terms))
    empty = [_term(0, 0, 1, 30, "expired_no_spot", delivered=0.0, booked=30)]
    assert any(f.startswith("L3") for f in successor_contract_detector(empty))
    forged = _term(0, 0, 1, 30, "expired_no_spot")
    forged["tranches"] = [{"day": 2, "qty": 50.0,
                           "undelivered_accrued_before": 20.0}]
    forged["lots"] = [{"d": 1, "qty": 10.0, "delivered": 10.0,
                       "arrears": 0.0, "buyer_late": 0.0, "matured": True}]
    forged["fee_rows"] = [{"lot_d": 1, "fee_base_qty": 5.0},
                          {"lot_d": 1, "fee_base_qty": 5.0}]
    fires = successor_contract_detector([forged])
    assert any(f.startswith("I5") for f in fires)
    assert any(f.startswith("I6") for f in fires)


def test_detector_renewal_by_sequence_not_dict():
    terms = [_term(0, 0, 1, 60, "renewed", booked=60),
             _term(1, 60, 61, 120, "expired_no_spot", booked=60,
                   share=20.0, formation=None, renewal=None)]
    assert any(f.startswith("I4") for f in successor_contract_detector(terms))


# -- links integration ---------------------------------------------

def _facility(fid, kind, owner, stock=0.0, capacity=1000.0):
    f = CFacility(entity_id=fid, town=TOWN, kind=kind, owner_id=owner,
                  owner_kind="company", capacity={GOOD: capacity},
                  stock={GOOD: stock} if stock else {}, status="operating")
    if stock:
        f.bought[GOOD] = stock
    return f


def _world(wh_stock=100.0, store_stock=0.0, dist_stock=0.0, basis=0.0,
           store_cap=100.0):
    wh = _facility("wh_1", "warehouse", "wh_co", wh_stock)
    store = _facility("store_1", "store", "store_co", store_stock, store_cap)
    fac = _facility("dist_fac", "distributor", "dist_co", dist_stock, 400.0)
    m = _market((wh, store, fac))
    d = _distributor(m)
    d.stock = dist_stock
    d.cost_basis = basis
    companies = [_company("wh_co"), _company("dist_co"), _company("store_co")]
    return m, d, _reg(*companies), companies, wh, store, fac


def test_warehouse_tranche_first_spot_remainder_residual_once():
    m, d, reg, companies, wh, store, fac = _world()
    c = _contract(m, share=10.0, price=20.0)
    m._successor_links(TOWN, GOOD, 1, 25.0, reg, d, companies[1],
                       {"wh_1": 60.0})
    buys = [r for r in m.successor_sales
            if r["link"] == "warehouse_to_distributor"]
    assert [(r["qty"], r["price"], r["contract_id"]) for r in buys] == [
        (10.0, 20.0, c.contract_id), (50.0, 25.0, "")]
    assert sum(r["qty"] for r in buys) == 60.0   # residual drawn once
    cash = [r for r in m.transfer_tax_rows
            if r["kind"] == "successor_warehouse_sale"]
    assert cash[0]["contract_id"] == c.contract_id
    assert cash[0]["tax"] == 0.0 and cash[0]["qty"] == 10.0
    assert cash[1]["contract_id"] == ""
    # WAC carries the contract price into the store leg basis.
    sells = [r for r in m.successor_sales
             if r["link"] == "distributor_to_store"]
    assert sells and abs(sells[0]["basis_before"]
                         - (200.0 + 1250.0) / 60) <= TOL
    hist = m.successor_pair_history[KEY]
    assert hist[0]["total"] == 60.0 and hist[0]["spot_qty"] == 50.0


def test_store_tranche_at_contract_price_spot_at_basis():
    m, d, reg, companies, wh, store, fac = _world(
        wh_stock=0.0, dist_stock=50.0, basis=20.0)
    c = _contract(m, leg="store", share=10.0, price=18.0,
                  buyer="store_co", seller="dist_co")
    m._successor_links(TOWN, GOOD, 1, 25.0, reg, d, companies[1],
                       {"wh_1": 0.0})
    sells = [r for r in m.successor_sales
             if r["link"] == "distributor_to_store"]
    assert [(r["qty"], r["price"]) for r in sells] == [(10.0, 18.0),
                                                       (40.0, 20.5)]
    assert sells[0]["contract_id"] == c.contract_id
    cash = [r for r in m.transfer_tax_rows if r.get("contract_id")]
    assert len(cash) == 1 and cash[0]["tax"] == 0.0
    assert abs(store.cost_basis[GOOD] - (180.0 + 820.0) / 50) <= TOL


def test_clearing_none_still_evaluates_the_contract():
    m, d, reg, companies, wh, store, fac = _world()
    c = _contract(m, share=10.0, price=20.0)
    m._successor_links(TOWN, GOOD, 1, None, reg, d, companies[1],
                       {"wh_1": 60.0})
    assert c.delivered == 10.0 and c.not_called_days == 1
    assert all(r.get("contract_id") for r in m.successor_sales)


def test_empty_warehouse_is_seller_shortfall_not_a_skip():
    m, d, reg, companies, wh, store, fac = _world(wh_stock=0.0)
    c = _contract(m, share=10.0, price=20.0)
    for day in range(1, 7):
        m.day = day
        m._successor_links(TOWN, GOOD, day, 25.0, reg, d, companies[1],
                           {"wh_1": 0.0})
    assert c.booked_days == 6 and c.breaches == 1 and len(c.fee_rows) == 1


def test_handling_buyer_side_buy_seller_side_sell():
    m, d, reg, companies, wh, store, fac = _world()
    d._handled_today = 395.0
    c = _contract(m, share=10.0, price=20.0)
    m._successor_links(TOWN, GOOD, 1, 25.0, reg, d, companies[1],
                       {"wh_1": 60.0})
    assert c.delivered == 5.0
    assert c.lots[0]["funded_ceiling"] == 5.0    # buyer cap, not seller
    m2, d2, reg2, co2, *_ = _world(wh_stock=0.0, dist_stock=50.0,
                                   basis=20.0)
    d2._handled_today = 395.0
    c2 = _contract(m2, leg="store", share=10.0, price=18.0,
                   buyer="store_co", seller="dist_co")
    m2._successor_links(TOWN, GOOD, 1, 25.0, reg2, d2, co2[1],
                        {"wh_1": 0.0})
    assert c2.delivered == 5.0
    assert c2.lots[0]["funded_ceiling"] == 10.0  # seller handling bound


def test_contracts_off_records_nothing_and_keeps_old_rows():
    m, d, reg, companies, wh, store, fac = _world()
    m._successor_contracts_off = True
    m._successor_links(TOWN, GOOD, 1, 25.0, reg, d, companies[1],
                       {"wh_1": 60.0})
    assert m.successor_pair_history == {} and m.contracts == {}
    assert m.successor_sales
    assert all("contract_id" not in r for r in m.successor_sales)
    assert all("contract_id" not in r for r in m.transfer_tax_rows)


def test_validator_unknown_kind_and_penalty_teeth():
    m = _market(); c = _contract(m)
    buyer, seller = _company(c.buyer_id), _company(c.seller_id)
    m._sc_fee(c, 6, seller, buyer, "breach_fee", 10.0, lot_d=1)
    gaps = [g for g in m.validate()[2] if "tax recomputation" in g]
    assert gaps == []
    m.transfer_tax_rows[0]["tax"] = 2.0
    assert [g for g in m.validate()[2] if "tax recomputation" in g]
    m.transfer_tax_rows[0]["tax"] = 0.0
    m.transfer_tax_rows.append({
        "day": 1, "kind": "mystery_sale", "town": TOWN, "paid": 10.0,
        "tax": 0.0, "net": 10.0, "tier_rates": {}, "tier_credits": {},
        "tier_skipped": {}})
    assert [g for g in m.validate()[2] if "unknown transfer kind" in g]


def test_checkpoint_pickle_keeps_lot_ledger():
    m = _market(); c = _contract(m)
    _run(m, c, range(1, 8), avail=0.0)
    back = pickle.loads(pickle.dumps(c))
    assert back.lots == c.lots and back.fee_rows == c.fee_rows
    assert back.breach_days == c.breach_days


# -- live canonical -------------------------------------------------

def test_live_housing_both_legs_detector_silent(canonical360):
    m = canonical360.market
    grouped = m.successor_contract_terms()
    for leg in ("warehouse", "store"):
        terms = [t for ts in grouped.values() for t in ts
                 if t["good"] == "housing_material" and t["leg"] == leg]
        rows = [r for r in m.transfer_tax_rows
                if r.get("contract_id") and r.get("leg") == leg
                and r.get("good") == "housing_material"
                and r["kind"].startswith("successor_")]
        assert terms and sum(r["qty"] for r in rows) > 0
        assert sum(r["paid"] for r in rows) > 0
        assert abs(sum(r["qty"] for r in rows)
                   - sum(t["delivered"] for t in terms)) <= 1e-6
        assert all(r["tax"] == 0.0 for r in rows)
        assert any(tr["qty"] > 0 and tr.get("spot_price")
                   and abs(t["price"] - tr["spot_price"]) > 1e-9
                   for t in terms for tr in t["tranches"])
        for t in terms:
            assert abs(t["delivered"] + t["seller_missed"]
                       + t["buyer_missed"] + t["released"]
                       + t["outstanding"] - t["volume"]) <= 1e-6
    for key, terms in grouped.items():
        for t in terms:
            assert abs(t["delivered"] + t["seller_missed"]
                       + t["buyer_missed"] + t["released"]
                       + t["outstanding"] - t["volume"]) <= 1e-6, key
        fires = successor_contract_detector(terms)
        for fire in fires:
            # Sponsor lane + Grid C+D (6267): tolerated fire
            # classes are L3 empty breach_termination and L3
            # empty death, only when the term itself proves
            # the cause -- delivered 0, booked >= 3 days, end
            # cause named. Grid F1 (6275): L3 empty live also
            # tolerated only for an epsilon-volume term
            # (volume <= TOL, delivered 0, booked >= 3, still
            # live at horizon; measured volume ~1e-15 class).
            # Every other detector class (I1-I6, L2, L4)
            # fails. Step 5 MONEY (6291): L1 breach x3
            # tolerated only when every breach term
            # delivered > 0 (real supply failure, volume
            # identity above, no phantom L2).
            if fire.startswith("L1 breach"):
                breach = [t for t in terms
                          if t["end_cause"]
                          == "breach_termination"]
                assert breach and all(
                    t["delivered"] > 0 for t in breach), \
                    (key, fire)
                continue
            assert fire.startswith("L3 term") and (
                fire.endswith("empty breach_termination")
                or fire.endswith("empty death")
                or fire.endswith("empty renewed")
                or fire.endswith("empty live")), (key, fire)
            idx = int(fire.split()[1][4:])
            t = terms[idx]
            assert t["delivered"] == 0 and t["booked_days"] >= 3
            assert t["end_cause"] in (
                "breach_termination", "death", "renewed", "live")
            if t["end_cause"] == "renewed":
                # 6438: renewal event fired = successor term
                # naming this term as prior; housing legs
                # terms/qty/paid > 0 asserted above.
                assert any(x.get("prior_term_id") ==
                           t["contract_id"] for x in terms), \
                    (key, fire)
            if t["end_cause"] == "live":
                assert t["volume"] <= TOL
    tools = [t for ts in grouped.values() for t in ts if t["good"] == "tools"]
    # Sponsor lane: tools successor terms exist canonical now;
    # absence was a filed-exact pin, not a bar. Every tools
    # term classifies by cause: delivered live, or the L3
    # empty breach-termination class proven above. No third
    # silent outcome.
    for t in tools:
        assert t["delivered"] > 0 or (
            t["delivered"] == 0 and t["booked_days"] >= 3
            and (t["end_cause"] in ("breach_termination",
                                    "death")
                 or (t["end_cause"] == "live"
                     and t["volume"] <= TOL))) or (
            # Step 5 MONEY (6292): death before booking,
            # released == volume identity, no silent loss.
            t["delivered"] == 0
            and t["end_cause"] == "death"
            and abs(t["released"] - t["volume"]) <= 1e-6), t


def test_all_off_pair_history_dead():
    m, d, reg, companies, wh, store, fac = _world()
    m.cw._successor_off_flag = True
    assert m._successor_contracts_on() is False
    m._successor_links(TOWN, GOOD, 1, 25.0, reg, d, companies[1],
                       {"wh_1": 60.0})
    assert m.successor_pair_history == {} and m.successor_sales == []
