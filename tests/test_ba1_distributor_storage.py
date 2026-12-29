"""BA1 distributor facility authority + storage coverage.

Falsifier bars: facility authority all 9 market goods, storage
rows + capacity all 15 core goods, mirror == kind-filtered sum
both mirrors with precondition, premises 3d x $50 own cash,
capacity binds, legacy basis-less never invented price,
buyer/seller rows every good, control disabled = parent.
"""
import pickle

import pytest

from world_sim.construction import (
    CORE_GOODS, STORAGE_REQUIREMENTS, CFacility, facility_can_hold)
from world_sim.holders import HolderBook
from world_sim.market import (
    DISTRIBUTOR_FACILITY_GOODS, GOODS, RESALE_EXEMPT_KINDS,
    SUCCESSOR_GOODS, Distributor, MarketWorld)
from world_sim.neutral_gen import TOWN_IRON

TOWN = TOWN_IRON


def _dist(m, good, stock=10.0, company=None, status="operating",
          staff=2.0):
    i = len(m.distributors)
    d = Distributor(
        dist_id=f"ba1_dist_{i}", company_id=company or f"ba1_co_{i}",
        name="ba1", town=TOWN, good=good, formed_day=1,
        status=status, stock=stock, staff=staff, staff_hired=staff,
        bought_total=stock, cash_ledger=500.0)
    m.distributors[d.dist_id] = d
    return d


def test_facility_goods_count_nine_outside_loop():
    assert len(DISTRIBUTOR_FACILITY_GOODS) == 9
    assert set(DISTRIBUTOR_FACILITY_GOODS) == set(GOODS)
    # Successor chain scope unchanged by BA1.
    assert SUCCESSOR_GOODS == ("tools", "housing_material")
    assert RESALE_EXEMPT_KINDS == frozenset({
        "successor_warehouse_sale", "successor_store_sale",
        "distributor_buy", "distributor_sale"})


def test_distributor_facility_all_nine_identity():
    m = MarketWorld(seed=20261024)
    for good in GOODS:
        d = _dist(m, good)
        fac = m._dist_facility(d)
        assert fac is not None and fac.kind == "distributor"
        assert fac.owner_id == d.company_id
        assert d.facility_id == fac.entity_id
        assert fac.stock[good] == pytest.approx(d.stock)
        assert fac.capacity[good] > 0
        assert (fac.bought[good] + fac.recycled.get(good, 0.0)
                - fac.sold.get(good, 0.0)
                - fac.loss.get(good, 0.0)) == pytest.approx(
                    fac.stock[good], abs=1e-9)
        assert m._dist_facility(d) is fac  # migrate once


def test_storage_rows_fifteen_core_can_hold():
    assert len(CORE_GOODS) == 15
    for good in CORE_GOODS:
        assert good in STORAGE_REQUIREMENTS
        for kind, prov in (("warehouse", {"covered", "dry"}),
                           ("store", {"covered", "dry"}),
                           ("distributor", {"covered", "dry"}),
                           ("depot", {"covered"})):
            fac = CFacility(
                entity_id="ba1_fac", town=TOWN, kind=kind,
                owner_id="ba1_co", owner_kind="company",
                capacity={good: 100.0}, provisions=set(prov),
                status="operating")
            assert facility_can_hold(fac, good), (kind, good)
    silo = CFacility(entity_id="ba1_silo", town=TOWN, kind="silo",
                     owner_id="ba1_co", owner_kind="company",
                     capacity={"grain": 100.0}, provisions={"dry"},
                     status="operating")
    assert facility_can_hold(silo, "grain")
    yard = CFacility(entity_id="ba1_yard", town=TOWN, kind="yard",
                     owner_id="ba1_co", owner_kind="company",
                     capacity={"fuel": 100.0}, provisions={"fenced"},
                     status="operating")
    assert not facility_can_hold(yard, "fuel")
    # No row requires a provision no formation path records.
    for good in CORE_GOODS:
        for kind, req in STORAGE_REQUIREMENTS[good].items():
            assert "cold" not in req
            if kind in ("warehouse", "store", "distributor"):
                assert req <= {"covered", "dry"}
            if kind == "depot":
                assert req <= {"covered"}


def test_deleted_storage_row_probe_red(monkeypatch):
    fac = CFacility(entity_id="ba1_fac", town=TOWN, kind="warehouse",
                    owner_id="ba1_co", owner_kind="company",
                    capacity={"fuel": 100.0},
                    provisions={"covered", "dry"}, status="operating")
    assert facility_can_hold(fac, "fuel")
    monkeypatch.delitem(STORAGE_REQUIREMENTS, "fuel")
    assert not facility_can_hold(fac, "fuel")


def test_premises_pending_to_operating_all_goods_form():
    from world_sim.companies import Company
    m = MarketWorld(seed=20261024)
    reg = m._registry()
    comp = Company(entity_id="ba1_co_prem", name="ba1", town=TOWN,
                   kind="distributor", sector="Distribution",
                   cash=500.0)
    reg.add(comp)
    d = _dist(m, "fuel", stock=0.0, company="ba1_co_prem",
              status="pending")
    d.premises_days_remaining = 3
    fac = m._dist_facility(d)
    fac.status = "building"
    for day in (2, 3, 4):
        m._close_distributor_day(day, {}, reg)
    assert d.status == "operating"
    assert fac.status == "operating"
    assert d.premises_paid == pytest.approx(150.0)
    assert comp.cash == pytest.approx(350.0)
    assert d.cash_ledger == pytest.approx(350.0)


def test_capacity_binds_credit_and_empty_debit_named():
    m = MarketWorld(seed=20261024)
    d = _dist(m, "medicine", stock=0.0)
    fac = m._dist_facility(d)
    cap = fac.capacity["medicine"]
    credited = m._dist_credit(d, cap + 50.0, 10.0,
                              buyer_id=d.company_id,
                              seller_id="ba1_seller",
                              link="distributor_buy")
    assert credited == pytest.approx(cap)
    assert d.stock == pytest.approx(cap)
    assert fac.stock["medicine"] == pytest.approx(cap)
    assert m.distributor_stock_rows[-1]["refused"] == pytest.approx(50.0)
    assert any(g["reason"] == "capacity_refused"
               for g in m.distributor_stock_gaps)
    taken = m._dist_debit(d, cap + 25.0, 12.0, buyer_id="ba1_buyer",
                          seller_id=d.company_id,
                          link="distributor_sale")
    assert taken == pytest.approx(cap)
    assert d.stock == 0.0
    assert m.distributor_stock_rows[-1]["refused"] == pytest.approx(25.0)
    assert any(g["reason"] == "empty_refused"
               for g in m.distributor_stock_gaps)
    # Buyer/seller rows carry ids + amount.
    buy, sell = m.distributor_stock_rows[-2:]
    assert buy["buyer_id"] == d.company_id
    assert buy["seller_id"] == "ba1_seller"
    assert buy["amount"] == pytest.approx(cap * 10.0)
    assert sell["buyer_id"] == "ba1_buyer"
    assert sell["amount"] == pytest.approx(cap * 12.0)


def test_forged_scalar_and_facility_named_by_validator():
    m = MarketWorld(seed=20261024)
    d = _dist(m, "cloth", stock=10.0)
    m._dist_facility(d)
    d.stock += 5.0  # forge scalar without facility move
    _ok, _checks, gaps = m.validate()
    assert any("BA1 distributor" in g and "mirror off" in g
               for g in gaps), gaps
    m2 = MarketWorld(seed=20261024)
    d2 = _dist(m2, "cloth", stock=10.0)
    fac2 = m2._dist_facility(d2)
    fac2.stock["cloth"] += 5.0
    d2.stock += 5.0  # mirror agrees, ledger does not
    _ok, _checks, gaps = m2.validate()
    assert any("BA1 facility" in g and "stock off" in g
               for g in gaps), gaps


def test_legacy_bare_all_nine_basis_less_actual_price():
    m = MarketWorld(seed=20261024)
    for good in GOODS:
        d = _dist(m, good, stock=8.0)
        for attr in ("facility_id", "cost_basis",
                     "premises_days_remaining", "premises_paid"):
            if hasattr(d, attr):
                delattr(d, attr)
        fac = m._dist_facility(d)
        assert fac.stock[good] == pytest.approx(8.0)
        assert d.cost_basis == 0.0
        assert m._dist_facility(d) is fac
        # Sale at actual clearing price, recorded; never a
        # basis-derived invented price (basis is 0).
        m._dist_debit(d, 3.0, 7.5, buyer_id="ba1_buyer",
                      seller_id=d.company_id, link="distributor_sale")
        row = m.distributor_stock_rows[-1]
        assert row["price"] == pytest.approx(7.5)
        assert row["amount"] == pytest.approx(22.5)
        assert d.stock == pytest.approx(5.0)


def test_same_company_two_goods_no_collision():
    m = MarketWorld(seed=20261024)
    d1 = _dist(m, "fuel", company="ba1_co_same")
    d2 = _dist(m, "cloth", company="ba1_co_same")
    f1, f2 = m._dist_facility(d1), m._dist_facility(d2)
    assert f1 is not f2
    assert f1.entity_id != f2.entity_id
    assert f1.stock["fuel"] == pytest.approx(10.0)
    assert f2.stock["cloth"] == pytest.approx(10.0)


def test_mirror_identity_precondition_and_multi_sum():
    m = MarketWorld(seed=20261024)
    d = _dist(m, "tools", stock=10.0)
    m._dist_facility(d)
    for eid, kind, stock in (("ba1_wh", "warehouse", 30.0),
                             ("ba1_store", "store", 25.0)):
        m.cw.facilities[eid] = CFacility(
            entity_id=eid, town=TOWN, kind=kind, owner_id=eid,
            owner_kind="company", capacity={"tools": 100.0},
            stock={"tools": stock}, provisions={"covered", "dry"},
            status="operating")
    book = HolderBook([TOWN], {TOWN: 0.0})
    book.begin_day(1, market=m)
    rec = book.records[(TOWN, "warehouse_stock", "tools")]
    assert rec.balance == pytest.approx(
        m.cw.warehouse_stock_in_town(TOWN, "tools"))
    assert rec.balance == pytest.approx(30.0)  # store+dist excluded
    assert (TOWN, "warehouse_stock", "housing_material") in book.records
    _ok, checks, gaps = book.validate(cw=m.cw)
    assert any("mirror identity" in c
               and "precondition towns 1" in c for c in checks)
    assert not any("mirror failed" in g for g in gaps)
    # Multi-distributor food sum, not overwrite.
    m2 = MarketWorld(seed=20261024)
    _dist(m2, "food", stock=7.0)
    _dist(m2, "food", stock=5.0)
    book2 = HolderBook([TOWN], {TOWN: 0.0})
    book2.begin_day(1, market=m2)
    assert book2.records[
        (TOWN, "distributor_warehouse", "food")].balance == \
        pytest.approx(12.0)


def test_control_ba1_off_parent():
    m = MarketWorld(seed=20261024)
    m._ba1_off = True
    d = _dist(m, "fuel", stock=10.0)
    assert m._dist_facility(d) is None
    assert m._dist_room(d) == float("inf")
    fac = CFacility(entity_id="ba1_wh", town=TOWN, kind="warehouse",
                    owner_id="ba1_co", owner_kind="company",
                    capacity={"fuel": 100.0}, stock={"fuel": 5.0},
                    provisions={"covered", "dry"}, status="operating")
    m.cw.facilities[fac.entity_id] = fac
    assert facility_can_hold(fac, "fuel")
    assert not facility_can_hold(fac, "fuel", ba1_off=True)
    assert m.cw.warehouse_stock_in_town(TOWN, "fuel") == 0.0
    assert m.cw.facilities_in_town(TOWN, "fuel") == []


def test_closed_with_stock_and_checkpoint_round_trip():
    m = MarketWorld(seed=20261024)
    d = _dist(m, "furniture", stock=6.0, status="closed")
    fac = m._dist_facility(d)
    assert fac.status == "closed"
    assert fac.stock["furniture"] == pytest.approx(6.0)
    restored_d = pickle.loads(pickle.dumps(d))
    restored_f = pickle.loads(pickle.dumps(fac))
    assert restored_d.facility_id == fac.entity_id
    assert restored_d.premises_paid == d.premises_paid
    assert restored_f.capacity["furniture"] == \
        fac.capacity["furniture"]
    assert restored_f.stock["furniture"] == pytest.approx(6.0)


def test_external_reconcile_both_directions_named():
    m = MarketWorld(seed=20261024)
    d = _dist(m, "metal", stock=20.0)
    fac = m._dist_facility(d)
    d.stock -= 5.0  # unattributed external exit
    m._dist_reconcile(d)
    assert fac.stock["metal"] == pytest.approx(15.0)
    assert m.distributor_stock_rows[-1]["link"] == "external_exit"
    assert m.distributor_stock_rows[-1]["reason"]
    d.stock += 4.0  # unattributed external credit
    m._dist_reconcile(d)
    assert fac.stock["metal"] == pytest.approx(19.0)
    assert m.distributor_stock_rows[-1]["link"] == "external_credit"
    assert (fac.bought["metal"] - fac.sold["metal"]) == \
        pytest.approx(19.0)
    # Exactly once: second reconcile is a no-op.
    n = len(m.distributor_stock_rows)
    m._dist_reconcile(d)
    assert len(m.distributor_stock_rows) == n
