"""Lane C zero-finding trace (register 6311): guarded distributor
import attempts filed beside spot-staged + unserved; live census
zero both seeds/venues, forced paths prove the reader. Guard not
lifted (proved pair set empty); no new flow."""
import types
import pytest
from world_sim.neutral_gen import (PRIMARY_COUNTRY_ID, SECOND_BORDER_TOWN,
    SECOND_CAPITAL_TOWN, SECOND_COUNTRY_ID, TOWN_IRON, TOWN_TIMBER)
from world_sim.border_core import BorderCoreWorld
from world_sim.companies import Company
from world_sim.country_registry import generate_second_entry
from world_sim.market import BacklogLot, Distributor, SUCCESSOR_GOODS

def _world(off=False):
    w = BorderCoreWorld(seed=20261024,
        countries=[generate_second_entry(20261024)])
    w.day = 10; w._lane_c_off = off; return w

def _dist(w, town, good):
    market = w._market(); reg = market._registry()
    comp = Company(entity_id=f"comp_dist_{good}", name=f"{town} {good} TEST",
        town=town, kind="distributor", sector="Distribution",
        cash=500.0, cash_start=500.0)
    reg.add(comp)
    d = Distributor(dist_id=f"d_{good}", company_id=comp.entity_id,
        name=comp.name, town=town, good=good, formed_day=0,
        stock=0.0, bought_total=0.0, cash_ledger=500.0)
    market.distributors[d.dist_id] = d; return d

def _company(w, eid, town):
    reg = w._market()._registry()
    c = Company(entity_id=eid, name=f"{town} {eid}", town=town,
        kind="construction", cash=1000.0, cash_start=1000.0)
    reg.add(c); return c

def _priced():
    return {"landed_unit": 10.0, "p_exp": 9.0, "p_imp": 11.0,
            "rate": 1.0, "tariff_rate": 0.05, "freight_imp": 2.0,
            "delay_unit": 1.0}

def _stage(w, good, monkeypatch, surplus=9000.0, shortage=5051.0):
    w._form_crossing(TOWN_TIMBER, PRIMARY_COUNTRY_ID,
                     SECOND_BORDER_TOWN, SECOND_COUNTRY_ID, 11.0)
    crossing = next(iter(w.crossings.values()))
    monkeypatch.setattr(w.base, "_fleet_cap", lambda: 10000.0)
    monkeypatch.setattr(w, "_exporter_company",
        lambda town, g: types.SimpleNamespace(entity_id="comp_exp"))
    monkeypatch.setattr(w, "_trader_permit",
        lambda *a, **k: types.SimpleNamespace(decision="approved"))
    return w._stage(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID, TOWN_IRON,
        SECOND_CAPITAL_TOWN, good, surplus, shortage, crossing, _priced())

def test_guarded_attempt_spot_cap_trace(monkeypatch):
    for good in SUCCESSOR_GOODS:
        w = _world(); _dist(w, SECOND_CAPITAL_TOWN, good)
        buyer = _company(w, "comp_spot", SECOND_CAPITAL_TOWN)
        w._market().backlog[(SECOND_CAPITAL_TOWN, good)] = [
            BacklogLot(qty=5000.0, age=1, buyer="household"),
            BacklogLot(qty=42.0, age=1, buyer=buyer.entity_id)]
        assert _stage(w, good, monkeypatch).startswith("staged:")
        tr = w.lane_c_trace()
        assert tr["attempts"] == 1 and tr["proved"]
        assert tr["filed_qty"] == 5051.0
        assert tr["spot_staged_qty"] == 42.0
        assert tr["unserved_qty"] == 5009.0
        assert tr["filed_usd"] == 50510.0

def test_household_only_no_importer_trace(monkeypatch):
    w = _world(); good = SUCCESSOR_GOODS[0]
    _dist(w, SECOND_CAPITAL_TOWN, good)
    w._market().backlog[(SECOND_CAPITAL_TOWN, good)] = [
        BacklogLot(qty=5000.0, age=1, buyer="household")]
    assert _stage(w, good, monkeypatch) == "no_importer_company"
    tr = w.lane_c_trace()
    assert tr["attempts"] == 1 and tr["spot_staged_qty"] == 0.0
    assert tr["unserved_qty"] == tr["filed_qty"] > 0

def test_cb_formation_skip_trace():
    w = _world(); good = SUCCESSOR_GOODS[0]
    for day in range(1, 11):
        w.scan_log.append({"day": day, "exp": PRIMARY_COUNTRY_ID,
            "exp_town": TOWN_IRON, "imp": SECOND_COUNTRY_ID,
            "imp_town": SECOND_CAPITAL_TOWN, "good": good,
            "surplus": 100.0, "shortage": 100.0,
            "importer_pass": True, "exporter_pass": True})
    w._market().backlog[(SECOND_CAPITAL_TOWN, good)] = [
        BacklogLot(qty=100.0, age=1, buyer="household")]
    w.day = 10; w._maybe_form_cross_border_distributor()
    assert w.cb_distributors == []
    assert w.lane_c_trace()["cb_formation_skips"] == 1

def test_nonguarded_vacuous_and_off_leakage(monkeypatch):
    w = _world(); _dist(w, SECOND_CAPITAL_TOWN, "metal")
    buyer = _company(w, "comp_spot", SECOND_CAPITAL_TOWN)
    w._market().backlog[(SECOND_CAPITAL_TOWN, "metal")] = [
        BacklogLot(qty=10.0, age=1, buyer=buyer.entity_id)]
    _stage(w, "metal", monkeypatch, surplus=100.0, shortage=100.0)
    assert w.lane_c_trace()["attempts"] == 0
    w2 = _world(off=True); good = SUCCESSOR_GOODS[0]
    _dist(w2, SECOND_CAPITAL_TOWN, good)
    w2._market().backlog[(SECOND_CAPITAL_TOWN, good)] = [
        BacklogLot(qty=5000.0, age=1, buyer="household")]
    assert _stage(w2, good, monkeypatch) == "no_importer_company"
    assert w2.lane_c_rows == [] and w2.lane_c_trace()["attempts"] == 0

def test_tampers_red(monkeypatch):
    w = _world(); good = SUCCESSOR_GOODS[0]
    _dist(w, SECOND_CAPITAL_TOWN, good)
    w._market().backlog[(SECOND_CAPITAL_TOWN, good)] = [
        BacklogLot(qty=5000.0, age=1, buyer="household")]
    _stage(w, good, monkeypatch)
    ok, _, gaps = w.validate()
    assert not [g for g in gaps if "lane_c" in g]
    w.lane_c_rows[0]["filed_qty"] += 1.0  # mint
    _, _, gaps = w.validate()
    assert any("lane_c" in g for g in gaps)
    w.lane_c_rows[0]["filed_qty"] -= 1.0
    w.lane_c_rows[0]["spot_staged_qty"] = w.lane_c_rows[0]["filed_qty"] + 5
    _, _, gaps = w.validate()
    assert any("lane_c" in g for g in gaps)
