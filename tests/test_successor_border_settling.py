"""Successor S1 border guard (register 6137), forced real paths.

S1 is same-town v1, so an operating tools/housing distributor never
becomes a border importer while S1 is on: the spot backlog buyer
takes the shipment capped at its own lots, household-only shortage
stages nothing, cross-border formation skips guarded goods, and a
forced distributor delivery fails loud before any mutation. Both-off
restores legacy behaviour exact; single-link controls keep the guard;
other goods are untouched. Distributor imports stay filed-0 until
the inter-town lane designs them by name.

Towns and countries come from the seeded world; no name is invented.
"""
import types

import pytest

from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    SECOND_BORDER_TOWN,
    SECOND_CAPITAL_TOWN,
    SECOND_COUNTRY_ID,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.border_core import BorderCoreWorld, BorderShipment
from world_sim.companies import Company
from world_sim.country_registry import generate_second_entry
from world_sim.market import BacklogLot, Distributor, SUCCESSOR_GOODS


def _world():
    w = BorderCoreWorld(
        seed=20261024, countries=[generate_second_entry(20261024)])
    w.day = 10
    return w


def _add_distributor(w, town, good, stock=0.0):
    """Operating distributor with NO facility on purpose: the guard
    keys on the good, and a not-yet-migrated distributor is exactly
    the record a facility-keyed predicate would leave eligible."""
    market = w._market()
    reg = market._registry()
    comp = Company(entity_id=f"comp_dist_{good}",
                   name=f"{town} {good} Distribution TEST",
                   town=town, kind="distributor", sector="Distribution",
                   cash=500.0, cash_start=500.0)
    reg.add(comp)
    d = Distributor(dist_id=f"d_{good}", company_id=comp.entity_id,
                    name=comp.name, town=town, good=good, formed_day=0,
                    stock=stock, bought_total=stock, cash_ledger=500.0)
    market.distributors[d.dist_id] = d
    return d, comp


def _add_company(w, entity_id, town, cash=1000.0, source_id=None):
    reg = w._market()._registry()
    comp = Company(entity_id=entity_id, name=f"{town} {entity_id}",
                   town=town, kind="construction", source_id=source_id,
                   cash=cash, cash_start=cash)
    reg.add(comp)
    return comp


def _shipment(good, importer_id, kind="distributor", qty=10.0,
              sid="border_test"):
    return BorderShipment(
        shipment_id=sid, good=good, qty=qty, origin=TOWN_IRON,
        dest=SECOND_CAPITAL_TOWN, crossing="node",
        exp_country=PRIMARY_COUNTRY_ID, imp_country=SECOND_COUNTRY_ID,
        exporter_id="comp_exp", importer_id=importer_id, kind=kind,
        price_foreign=8.0, price_import=16.0)


def _priced():
    return {"landed_unit": 10.0, "p_exp": 9.0, "p_imp": 11.0,
            "rate": 1.0, "tariff_rate": 0.05, "freight_imp": 2.0,
            "delay_unit": 1.0}


def test_distributor_never_importer_and_spot_cap(monkeypatch):
    for good in SUCCESSOR_GOODS:
        w = _world()
        market = w._market()
        dist, _comp = _add_distributor(w, SECOND_CAPITAL_TOWN, good)
        buyer = _add_company(w, "comp_spot_buyer", SECOND_CAPITAL_TOWN)
        other = _add_company(w, "comp_other_buyer", SECOND_CAPITAL_TOWN)
        # Household shortage dwarfs the spot buyer's own lots.
        market.backlog[(SECOND_CAPITAL_TOWN, good)] = [
            BacklogLot(qty=5000.0, age=1, buyer="household"),
            BacklogLot(qty=30.0, age=1, buyer=buyer.entity_id),
            BacklogLot(qty=12.0, age=1, buyer=buyer.entity_id),
            BacklogLot(qty=9.0, age=1, buyer=other.entity_id),
        ]
        importer, kind = w._importer_company(SECOND_CAPITAL_TOWN, good)
        assert kind == "spot"
        assert importer.entity_id == buyer.entity_id
        assert dist.stock == 0.0 and dist.bought_total == 0.0

        # Real _stage (fleet/exporter/permit stubbed only, following
        # test_border_stage_registry): qty caps at the buyer's own
        # lots, 30 + 12, never the household-sized shortage.
        w._form_crossing(TOWN_TIMBER, PRIMARY_COUNTRY_ID,
                         SECOND_BORDER_TOWN, SECOND_COUNTRY_ID, 11.0)
        crossing = next(iter(w.crossings.values()))
        monkeypatch.setattr(w.base, "_fleet_cap", lambda: 10000.0)
        monkeypatch.setattr(
            w, "_exporter_company",
            lambda town, g: types.SimpleNamespace(entity_id="comp_exp"))
        monkeypatch.setattr(
            w, "_trader_permit",
            lambda *a, **k: types.SimpleNamespace(decision="approved"))
        result = w._stage(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID,
                          TOWN_IRON, SECOND_CAPITAL_TOWN, good,
                          9000.0, 5051.0, crossing, _priced())
        assert result.startswith("staged:")
        s = w.shipments[result.split(":", 1)[1]]
        assert s.kind == "spot" and s.importer_id == buyer.entity_id
        assert s.qty == 42.0

        # A spot buyer whose own lots sum to zero stages nothing,
        # before the permit.
        market.backlog[(SECOND_CAPITAL_TOWN, good)] = [
            BacklogLot(qty=5000.0, age=1, buyer="household"),
            BacklogLot(qty=0.0, age=1, buyer=buyer.entity_id),
        ]
        assert w._stage(PRIMARY_COUNTRY_ID, SECOND_COUNTRY_ID,
                        TOWN_IRON, SECOND_CAPITAL_TOWN, good,
                        9000.0, 5000.0, crossing,
                        _priced()) == "qty_zero"

        # Household-only shortage has no importer at all, exactly as
        # when no distributor exists.
        market.backlog[(SECOND_CAPITAL_TOWN, good)] = [
            BacklogLot(qty=5000.0, age=1, buyer="household")]
        assert w._importer_company(SECOND_CAPITAL_TOWN, good) == (None, "")


def _cb_setup(w, good, sponsor_cash=1000.0):
    w.cw.operations[f"op_cb_{good}"] = types.SimpleNamespace(
        town=TOWN_IRON, output=good, effective_capacity=50.0,
        entity_id=f"op_cb_{good}", inputs={}, kind="enterprise",
        capacity=50.0, condition=1.0)
    sponsor = _add_company(w, f"comp_sponsor_{good}", TOWN_IRON,
                           cash=sponsor_cash, source_id=f"op_cb_{good}")
    w._market().backlog[(SECOND_CAPITAL_TOWN, good)] = [
        BacklogLot(qty=100.0, age=1, buyer="household")]
    for d in range(1, 11):
        w.scan_log.append({
            "day": d, "exp": PRIMARY_COUNTRY_ID, "exp_town": TOWN_IRON,
            "imp": SECOND_COUNTRY_ID, "imp_town": SECOND_CAPITAL_TOWN,
            "good": good, "surplus": 20.0, "shortage": 50.0,
            "outcome": "demand_no_crossing",
            "importer_pass": True, "exporter_pass": True})
    return sponsor


def test_no_cross_border_formation_for_guarded_goods():
    for good in SUCCESSOR_GOODS:
        w = _world()
        sponsor = _cb_setup(w, good)
        w._maybe_form_cross_border_distributor()
        assert w.cb_distributors == []
        assert w._market()._distributor_for(SECOND_CAPITAL_TOWN,
                                            good) is None
        # Skipped before the sponsor: no seed moved.
        assert sponsor.cash == 1000.0
        assert w.cb_seed_out_total == 0.0
    # Scope boundary: the same fixture in metal still forms one.
    w = _world()
    _cb_setup(w, "metal")
    w._maybe_form_cross_border_distributor()
    assert len(w.cb_distributors) == 1
    assert w.cb_distributors[0]["good"] == "metal"


def test_delivery_fails_loud_and_validate_gaps():
    for good in SUCCESSOR_GOODS:
        w = _world()
        market = w._market()
        dist, comp = _add_distributor(w, SECOND_CAPITAL_TOWN, good,
                                      stock=5.0)
        dist.bought_value = 40.0
        s = _shipment(good, comp.entity_id)
        with pytest.raises(RuntimeError, match="border_test"):
            w._deliver_goods(s, 10.0)
        # Nothing mutated before the raise.
        assert dist.stock == 5.0
        assert dist.bought_total == 5.0
        assert dist.bought_value == 40.0
        assert comp.entity_id not in w.cw.facilities
        # A checkpoint-staged distributor shipment is a validate gap
        # named by id, even though selection can no longer stage it.
        w.shipments[s.shipment_id] = s
        _ok, _checks, gaps = w.validate()
        assert any("border_test" in g and "guarded" in g for g in gaps)
        # Spot delivery of the same good still fills the buyer's own
        # lots exactly and leaves household lots alone.
        buyer = _add_company(w, "comp_spot_buyer", SECOND_CAPITAL_TOWN)
        market.backlog[(SECOND_CAPITAL_TOWN, good)] = [
            BacklogLot(qty=500.0, age=1, buyer="household"),
            BacklogLot(qty=30.0, age=1, buyer=buyer.entity_id),
            BacklogLot(qty=12.0, age=1, buyer=buyer.entity_id),
        ]
        spot = _shipment(good, buyer.entity_id, kind="spot", qty=42.0,
                         sid="border_spot")
        w._deliver_goods(spot, 42.0)
        lots = market.backlog[(SECOND_CAPITAL_TOWN, good)]
        assert [(str(l.buyer), l.qty) for l in lots] == \
            [("household", 500.0)]
        assert not any("over backlog" in e for e in w.events)


def test_legacy_preserved_and_controls():
    for good in SUCCESSOR_GOODS:
        # Both-off: the distributor is the importer again and
        # delivery credits the mirror exactly as the parent did.
        w = _world()
        w._market()._successor_off = True
        dist, comp = _add_distributor(w, SECOND_CAPITAL_TOWN, good)
        buyer = _add_company(w, "comp_spot_buyer", SECOND_CAPITAL_TOWN)
        w._market().backlog[(SECOND_CAPITAL_TOWN, good)] = [
            BacklogLot(qty=30.0, age=1, buyer=buyer.entity_id)]
        importer, kind = w._importer_company(SECOND_CAPITAL_TOWN, good)
        assert kind == "distributor"
        assert importer.entity_id == comp.entity_id
        s = _shipment(good, comp.entity_id)
        w.shipments[s.shipment_id] = s
        assert not any("guarded" in g for g in w.validate()[2])
        w._deliver_goods(s, 10.0)
        assert dist.stock == 10.0
        assert dist.bought_total == 10.0
        assert dist.bought_value == 160.0

        # Each single-link control keeps the guard: the facility is
        # still the stock authority under both.
        for flag in ("_successor_wh_off", "_successor_store_off"):
            w = _world()
            setattr(w._market(), flag, True)
            _d, comp = _add_distributor(w, SECOND_CAPITAL_TOWN, good)
            buyer = _add_company(w, "comp_spot_buyer",
                                 SECOND_CAPITAL_TOWN)
            w._market().backlog[(SECOND_CAPITAL_TOWN, good)] = [
                BacklogLot(qty=30.0, age=1, buyer=buyer.entity_id)]
            importer, kind = w._importer_company(SECOND_CAPITAL_TOWN,
                                                 good)
            assert kind == "spot", flag
            assert importer.entity_id == buyer.entity_id
            with pytest.raises(RuntimeError):
                w._deliver_goods(_shipment(good, comp.entity_id), 10.0)

    # Other goods with S1 on are untouched: a metal distributor is
    # still selected and still credited.
    w = _world()
    dist, comp = _add_distributor(w, SECOND_CAPITAL_TOWN, "metal")
    importer, kind = w._importer_company(SECOND_CAPITAL_TOWN, "metal")
    assert kind == "distributor" and importer.entity_id == comp.entity_id
    w._deliver_goods(_shipment("metal", comp.entity_id), 7.5)
    assert dist.stock == 7.5 and dist.bought_total == 7.5
