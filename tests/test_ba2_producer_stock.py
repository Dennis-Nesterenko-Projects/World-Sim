"""BA2 producer finished-stock falsifiers.

Bars: one producer CFacility per market-good producer op (9
goods), capacity binds with named overflow, supply = opening
+ produced, unsold carry sells next day at zero production,
per-op identity 1e-6, spoilage food/medicine, closure exit
named, transport/border staging debit exactly once,
basis-less/forged/duplicate/missing named by validator,
sell-past-available refused, checkpoint resume carry,
ba2_off = parent flow form. Red on BA1 parent: no producer
kind/rows/fields exist there.
"""
import pickle

import pytest

from world_sim.construction import (
    COperation, STORAGE_REQUIREMENTS, TRANSFORMS, CFacility,
    facility_can_hold, producer_facility_for)
from world_sim.market import GOODS, SPOILAGE_RATE, MarketWorld
from world_sim.neutral_gen import TOWN_IRON

TOWN = TOWN_IRON


def _op(m, good="tools", capacity=10.0, town=TOWN, suffix="a"):
    op = COperation(
        entity_id=f"ba2_op_{good}_{suffix}", name="ba2", town=town,
        output=good, inputs={}, capacity=capacity,
        workforce=10.0, labourers=10.0, skilled=0.0,
        price=10.0, margin=1.0, sector="ba2",
        productivity_factor=1.0, training_factor=1.0,
        tool_stock=0.0, tool_required=0.0, opened_day=1)
    m.cw.operations[op.entity_id] = op
    return op


def _stocked(m, good="tools", qty=10.0, capacity=10.0,
             suffix="a"):
    op = _op(m, good, capacity, suffix=suffix)
    fac = m._producer_facility(op)
    opening, produced, overflow, available = \
        m._producer_credit_day(op, 1, None)
    assert produced == pytest.approx(qty)
    assert available == pytest.approx(qty)
    return op, fac


def test_nine_goods_producer_storage_row_and_exclusion():
    assert len(GOODS) == 9 and set(GOODS) == set(TRANSFORMS)
    m = MarketWorld(seed=20261024)
    for good in GOODS:
        assert STORAGE_REQUIREMENTS[good]["producer"] == \
            {"covered", "dry"}
        fac = CFacility(
            entity_id=f"ba2_fac_{good}", town=TOWN,
            kind="producer", owner_id="ba2_co",
            owner_kind="company", capacity={good: 100.0},
            stock={good: 40.0}, provisions={"covered", "dry"},
            status="operating")
        assert facility_can_hold(fac, good)
        m.cw.facilities[fac.entity_id] = fac
        # Never swept by warehouse draws/mirrors.
        assert fac not in m.cw.facilities_in_town(TOWN, good)
        assert m.cw.warehouse_stock_in_town(TOWN, good) == \
            pytest.approx(
                sum(float(f.stock.get(good, 0.0))
                    for f in m.cw.facilities.values()
                    if f.town == TOWN and f.kind == "warehouse"
                    and f.status == "operating"
                    and facility_can_hold(f, good)))


def test_legacy_migrate_once_born_empty():
    m = MarketWorld(seed=20261024)
    op = _op(m, "cloth")
    assert op.producer_facility_id == ""
    fac = producer_facility_for(m.cw, op)
    assert fac.kind == "producer" and fac.stock == {}
    assert fac.capacity["cloth"] == pytest.approx(300.0)
    assert producer_facility_for(m.cw, op) is fac
    # Raw output is not BA2 stock.
    raw = _op(m, "grain", suffix="raw")
    assert producer_facility_for(m.cw, raw) is None


def test_carry_probe_zero_production_next_day_sells():
    m = MarketWorld(seed=20261024)
    op, fac = _stocked(m, "tools", qty=10.0)
    sold = m._producer_debit(op.entity_id, TOWN, "tools", 4.0,
                             25.0, "ba2_buyer", "spot_fill")
    assert sold == pytest.approx(4.0)
    assert fac.stock["tools"] == pytest.approx(6.0)
    # Next day production zero: carried stock is supply.
    op.capacity = 0.0
    opening, produced, overflow, available = \
        m._producer_credit_day(op, 2, None)
    assert opening == pytest.approx(6.0)
    assert produced == 0.0 and available == pytest.approx(6.0)
    sold2 = m._producer_debit(op.entity_id, TOWN, "tools", 6.0,
                              25.0, "ba2_buyer", "spot_fill")
    assert sold2 == pytest.approx(6.0)
    assert fac.stock["tools"] == pytest.approx(0.0)
    # Identity: opening(0) + produced(10) = sold(10) + closing(0)
    assert fac.bought["tools"] - fac.sold["tools"] \
        - fac.loss.get("tools", 0.0) == pytest.approx(0.0)
    rows = [r for r in m.producer_stock_rows
            if r["seller_op_id"] == op.entity_id]
    assert all(r["facility_id"] == fac.entity_id for r in rows)
    assert rows[-1]["buyer_id"] == "ba2_buyer"
    assert rows[-1]["amount"] == pytest.approx(150.0)


def test_capacity_binds_overflow_named_loss():
    m = MarketWorld(seed=20261024)
    op = _op(m, "metal", capacity=10.0)
    fac = m._producer_facility(op)
    fac.capacity["metal"] = 3.0
    opening, produced, overflow, available = \
        m._producer_credit_day(op, 1, None)
    assert produced == pytest.approx(10.0)
    assert overflow == pytest.approx(7.0)
    assert available == pytest.approx(3.0)
    assert fac.stock["metal"] == pytest.approx(3.0)
    assert fac.loss["metal"] == pytest.approx(7.0)
    row = m.producer_stock_rows[-1]
    assert row["reason"] == "capacity_overflow"
    assert row["refused"] == pytest.approx(7.0)
    assert any(g["reason"] == "capacity_overflow"
               for g in m.producer_stock_gaps)
    # Exactly once: same-day re-credit is a no-op.
    again = m._producer_credit_day(op, 1, None)
    assert again[1] == 0.0
    assert fac.stock["metal"] == pytest.approx(3.0)


def test_spoilage_food_medicine_market_day():
    for good in ("food", "medicine"):
        m = MarketWorld(seed=20261024)
        op = _op(m, good, capacity=1000.0, suffix=good)
        m.run(1)
        fac = m.cw.facilities[op.producer_facility_id]
        spoil = [r for r in m.producer_stock_rows
                 if r["link"] == "spoilage"
                 and r["seller_op_id"] == op.entity_id]
        assert spoil, good
        recs = [r for r in m.day_records
                if r.town == TOWN and r.good == good]
        assert recs and recs[-1].producer_spoiled > 0
        assert recs[-1].producer_closing > 0
        # Spoiled = rate x pre-spoilage closing.
        pre = recs[-1].producer_closing + recs[-1].producer_spoiled
        assert recs[-1].producer_spoiled == pytest.approx(
            pre * SPOILAGE_RATE[good], rel=1e-6)
        assert fac.stock[good] > 0
        assert fac.bought[good] - fac.sold.get(good, 0.0) \
            - fac.loss.get(good, 0.0) == pytest.approx(
                fac.stock[good], abs=1e-6)


def test_closure_exit_named_stock_zero():
    m = MarketWorld(seed=20261024)
    op, fac = _stocked(m, "furniture", qty=10.0)
    m.cw._close_operation(op, "ba2 test closure")
    assert op.entity_id not in m.cw.operations
    assert fac.status == "closed"
    assert fac.stock["furniture"] == 0.0
    assert fac.loss["furniture"] == pytest.approx(10.0)
    rows = m.cw.producer_closure_rows
    assert rows[-1]["qty"] == pytest.approx(10.0)
    assert "closure:" in rows[-1]["reason"]
    assert rows[-1]["facility_id"] == fac.entity_id


def test_transport_border_stage_debit_exactly_once():
    m = MarketWorld(seed=20261024)
    op1, fac1 = _stocked(m, "cloth", qty=10.0, suffix="1")
    op2, fac2 = _stocked(m, "cloth", qty=30.0, capacity=30.0,
                         suffix="2")
    debited = m._producer_stage_debit(
        TOWN, "cloth", 8.0, "transport_stage", "ba2_dest")
    assert debited == pytest.approx(8.0)
    # Pro-rata by held stock: 2 + 6.
    assert fac1.stock["cloth"] == pytest.approx(8.0)
    assert fac2.stock["cloth"] == pytest.approx(24.0)
    debited = m._producer_stage_debit(
        TOWN, "cloth", 32.0, "border_export_stage", "ba2_imp",
        price=14.0)
    assert debited == pytest.approx(32.0)
    assert fac1.stock["cloth"] == pytest.approx(0.0)
    assert fac2.stock["cloth"] == pytest.approx(0.0)
    # Double-debit tamper: second staging of same qty refused.
    again = m._producer_stage_debit(
        TOWN, "cloth", 32.0, "border_export_stage", "ba2_imp")
    assert again == 0.0
    assert any(g["reason"] in ("producer_stock_empty",
                               "stage_refused")
               for g in m.producer_stock_gaps)
    rows = [r for r in m.producer_stock_rows
            if r["link"] == "border_export_stage"]
    assert sum(r["qty"] for r in rows) == pytest.approx(32.0)
    assert all(r["buyer_id"] == "ba2_imp" for r in rows)


def test_forged_basisless_and_sell_past_refused():
    m = MarketWorld(seed=20261024)
    op, fac = _stocked(m, "fuel", qty=10.0)
    fac.stock["fuel"] += 5.0  # forge, no production row
    _ok, _checks, gaps = m.validate()
    assert any("BA2 facility" in g and "basis-less" in g
               for g in gaps), gaps
    # Sale past basis-backed available derates, excess refused.
    take = m._producer_debit(op.entity_id, TOWN, "fuel", 15.0,
                             5.0, "ba2_buyer", "spot_fill")
    assert take == pytest.approx(10.0)
    assert fac.stock["fuel"] == pytest.approx(5.0)
    assert m.producer_stock_rows[-1]["reason"] == \
        "basis_less_refused"
    # Zero closing carry deletion is visible: stock forged
    # remainder still named, never silently sold.
    take2 = m._producer_debit(op.entity_id, TOWN, "fuel", 5.0,
                              5.0, "ba2_buyer", "spot_fill")
    assert take2 == 0.0


def test_duplicate_and_missing_facility_named():
    m = MarketWorld(seed=20261024)
    op, fac = _stocked(m, "tools", qty=10.0)
    dup = CFacility(
        entity_id=f"{op.entity_id}:producer:tools:dup",
        town=TOWN, kind="producer", owner_id=fac.owner_id,
        owner_kind="company", capacity={"tools": 100.0},
        provisions={"covered", "dry"}, status="operating")
    m.cw.facilities[dup.entity_id] = dup
    _ok, _checks, gaps = m.validate()
    assert any("facility count 2" in g for g in gaps), gaps
    del m.cw.facilities[dup.entity_id]
    del m.cw.facilities[fac.entity_id]
    _ok, _checks, gaps = m.validate()
    assert any("facility count 0" in g for g in gaps), gaps


def test_checkpoint_resume_carry_no_double_credit():
    m = MarketWorld(seed=20261024)
    op, fac = _stocked(m, "housing_material", qty=10.0)
    m._producer_debit(op.entity_id, TOWN, "housing_material",
                      3.0, 16.0, "ba2_buyer", "spot_fill")
    restored = pickle.loads(pickle.dumps(m))
    rop = restored.cw.operations[op.entity_id]
    rfac = restored.cw.facilities[rop.producer_facility_id]
    assert rfac.stock["housing_material"] == pytest.approx(7.0)
    # Same-day credit guard survives restore: no resurrection.
    opening, produced, overflow, available = \
        restored._producer_credit_day(rop, 1, None)
    assert produced == 0.0
    assert available == pytest.approx(7.0)


def test_run_identity_counters_positive():
    m = MarketWorld(seed=20261024)
    m.run(30)
    ok, checks, gaps = m.validate()
    assert not [g for g in gaps if g.startswith("BA2")], gaps
    line = [c for c in checks if c.startswith("BA2 producer")]
    assert line and "produced rows" in line[0]
    facs = [f for f in m.cw.facilities.values()
            if f.kind == "producer"]
    assert facs
    for fac in facs:
        for good, stock in fac.stock.items():
            expect = (fac.bought.get(good, 0.0)
                      + fac.recycled.get(good, 0.0)
                      - fac.sold.get(good, 0.0)
                      - fac.loss.get(good, 0.0))
            assert stock == pytest.approx(expect, abs=1e-6)
            assert stock <= fac.capacity[good] + 1e-6
    # Town identity on day records (pre-staging closing):
    # opening + produced = market-sold + spoiled + loss +
    # closing, market-sold = supply - unsold_flow.
    checked = 0
    for r in m.day_records:
        if r.producer_produced > 0 or r.producer_opening > 0:
            sold = r.supply - r.unsold_flow
            lhs = r.producer_opening + r.producer_produced
            rhs = (sold + r.producer_spoiled + r.producer_loss
                   + r.producer_closing)
            assert lhs == pytest.approx(rhs, abs=1e-6), r
            checked += 1
    assert checked > 0


def test_ba2_off_parent_flow_form():
    m = MarketWorld(seed=20261024)
    m._ba2_off = True
    m.run(15)
    assert not [f for f in m.cw.facilities.values()
                if f.kind == "producer"]
    assert m.producer_stock_rows == []
    assert all(r.producer_produced == 0.0
               for r in m.day_records)
    assert any(r.supply > 0 for r in m.day_records)
