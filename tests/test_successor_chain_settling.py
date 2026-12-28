"""Successor S1 wholesale settling (register 6125/6129/6130).

Warehouse -> distributor self-haul at clearing exactly
(delivery credit 0), distributor -> store at weighted-average
basis + BASE_HANDLING, site-residual allocation, partial
cash-bounded fills, handled cap, premises pending state,
kind-filter, basis lifecycle, legacy defaults. Live 360-day
E1 firing is measured by the gate probe, not here.
"""
import pickle

import pytest

from world_sim.companies import Company
from world_sim.construction import CFacility
from world_sim.market import (
    BASE_HANDLING,
    Distributor,
    MarketWorld,
)
from world_sim.neutral_gen import TOWN_IRON

TOWN = TOWN_IRON
GOOD = "tools"


def _world(dist_cash=350.0, store_cash=1000.0, wh_stock=80.0,
           store_stock=0.0, staff=2.0, dist_stock=0.0, basis=0.0):
    m = MarketWorld(seed=20261024)
    reg = m._registry()
    wh_comp = Company(entity_id="company_9001", name="warehouse",
                      town=TOWN, kind="warehouse", sector="storage",
                      cash=0.0)
    store_comp = Company(entity_id="company_9002", name="store",
                         town=TOWN, kind="store", sector="storage",
                         cash=store_cash)
    dist_comp = Company(entity_id="company_9003", name="distributor",
                        town=TOWN, kind="distributor",
                        sector="Distribution", cash=dist_cash)
    for comp in (wh_comp, store_comp, dist_comp):
        reg.add(comp)
    wh = CFacility(entity_id="company_9001", town=TOWN,
                   kind="warehouse", owner_id="company_9001",
                   owner_kind="company", capacity={GOOD: 100.0},
                   stock={GOOD: wh_stock},
                   provisions={"covered", "dry"}, status="operating")
    store = CFacility(entity_id="company_9002", town=TOWN,
                      kind="store", owner_id="company_9002",
                      owner_kind="company",
                      capacity={"food": 100.0, GOOD: 100.0,
                                "housing_material": 100.0},
                      stock={GOOD: store_stock} if store_stock else {},
                      provisions={"covered", "dry"},
                      status="operating")
    m.cw.facilities[wh.entity_id] = wh
    m.cw.facilities[store.entity_id] = store
    d = Distributor(dist_id="mktdist_0001",
                    company_id="company_9003", name="distributor",
                    town=TOWN, good=GOOD, formed_day=1,
                    status="operating", stock=dist_stock,
                    staff=staff, staff_hired=staff,
                    cash_ledger=dist_cash,
                    formation_path="warehouse-channel",
                    cost_basis=basis)
    m.distributors[d.dist_id] = d
    fac = m._successor_facility(d)
    fac.status = "operating"
    if dist_stock > 0:
        fac.stock[GOOD] = dist_stock
        fac.bought[GOOD] = dist_stock
        d.bought_total = dist_stock
    return m, reg, d, dist_comp, wh, store, store_comp


def _links(m, reg, d, dist_comp, clearing=20.0, residual=None):
    if residual is None:
        residual = {"company_9001": 80.0}
    m._successor_links(TOWN, GOOD, 10, clearing, reg, d, dist_comp,
                       residual)


def test_buy_sell_pricing_basis_identity():
    m, reg, d, dist_comp, wh, store, store_comp = _world()
    _links(m, reg, d, dist_comp)
    rows = m.successor_sales
    assert [r["link"] for r in rows] == [
        "warehouse_to_distributor", "distributor_to_store"]
    buy, sell = rows
    # Buy-need = store cap_rem 100 - stock 0; cash 350/20 binds.
    assert buy["qty"] == pytest.approx(17.5)
    assert buy["price"] == 20.0
    assert buy["delivery_credit"] == 0.0
    assert buy["amount"] == pytest.approx(
        buy["seller_received"] + buy["tax"], abs=1e-6)
    assert sell["qty"] == pytest.approx(17.5)
    assert sell["price"] == pytest.approx(20.0 + BASE_HANDLING)
    assert sell["handling"] == pytest.approx(17.5 * BASE_HANDLING)
    assert sell["amount"] == pytest.approx(
        sell["seller_received"] + sell["tax"], abs=1e-6)
    assert "competence" in buy and "competence" in sell
    assert wh.stock[GOOD] == pytest.approx(80.0 - 17.5)
    assert store.stock[GOOD] == pytest.approx(17.5)
    assert store.cost_basis[GOOD] == pytest.approx(20.5)
    assert d.stock == 0.0
    assert d.cost_basis == 0.0  # reset at zero stock
    fac = m.cw.facilities[d.facility_id]
    assert fac.bought[GOOD] - fac.sold[GOOD] - fac.loss.get(
        GOOD, 0.0) == pytest.approx(fac.stock.get(GOOD, 0.0),
                                     abs=1e-6)
    assert dist_comp.cash >= 0.0 and store_comp.cash >= 0.0
    assert not getattr(m, "mkt_backstop_unpaid", [])


def test_cash_bounds_partial_both_legs():
    m, reg, d, dist_comp, wh, store, store_comp = _world(
        dist_cash=100.0, store_cash=41.0)
    _links(m, reg, d, dist_comp)
    buy, sell = m.successor_sales
    assert buy["qty"] == pytest.approx(5.0)  # 100/20
    assert sell["qty"] == pytest.approx(2.0)  # 41/20.5
    assert d.stock == pytest.approx(3.0)
    assert d.cost_basis == pytest.approx(20.0)
    assert dist_comp.cash >= 0.0 and store_comp.cash >= 0.0


def test_staff_below_min_no_buy_sell_allowed():
    m, reg, d, dist_comp, wh, store, _ = _world(
        staff=1.0, dist_stock=4.0, basis=20.0)
    _links(m, reg, d, dist_comp)
    assert [r["link"] for r in m.successor_sales] == [
        "distributor_to_store"]
    assert m.successor_sales[0]["qty"] == pytest.approx(4.0)


def test_handled_cap_buy_plus_sell():
    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_cash=100000.0, store_cash=100000.0, wh_stock=100.0)
    d.staff = 2.0
    setattr(d, "_handled_today", 390.0)
    _links(m, reg, d, dist_comp,
           residual={"company_9001": 100.0})
    total = sum(r["qty"] for r in m.successor_sales)
    assert total <= 10.0 + 1e-9
    assert m.successor_sales[0]["qty"] == pytest.approx(10.0)


def test_capacity_and_shrink_no_eviction():
    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_stock=500.0, basis=20.0, store_stock=100.0)
    _links(m, reg, d, dist_comp)
    # Store full: buy-need 0, sell cap_rem 0; stock above the
    # 400 capacity floor is held, never evicted.
    assert m.successor_sales == []
    assert d.stock == pytest.approx(500.0)
    # Buy-need binds uniquely (register 6132 discriminating
    # fixture): store cap_rem 100 > distributor stock 30 > 0, so
    # buy-need 70 sits strictly below cap_rem, warehouse stock
    # and residual 80, handled cap and cash. Dropping the
    # "- dist.stock" term (or the whole bound) buys 80 and
    # fails here. Store cash 0: no sale muddies the buy.
    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_stock=30.0, basis=20.0, store_cash=0.0,
        dist_cash=100000.0)
    _links(m, reg, d, dist_comp)
    assert [r["link"] for r in m.successor_sales] == [
        "warehouse_to_distributor"]
    assert m.successor_sales[0]["qty"] == pytest.approx(70.0)
    assert d.stock == pytest.approx(100.0)
    assert wh.stock[GOOD] == pytest.approx(10.0)
    # Stock already covers the shelf: buy exactly 0.
    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_stock=120.0, basis=20.0, store_cash=0.0,
        dist_cash=100000.0)
    _links(m, reg, d, dist_comp)
    assert m.successor_sales == []
    assert d.stock == pytest.approx(120.0)
    assert wh.stock[GOOD] == pytest.approx(80.0)


def test_site_residual_zero_no_buy():
    m, reg, d, dist_comp, wh, store, _ = _world()
    _links(m, reg, d, dist_comp, residual={"company_9001": 0.0})
    assert m.successor_sales == []
    assert wh.stock[GOOD] == pytest.approx(80.0)


def test_kind_filter_draw_and_facilities():
    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_stock=30.0, basis=20.0, store_stock=25.0)
    ids = [f.entity_id for f in m.cw.facilities_in_town(TOWN, GOOD)]
    assert ids == ["company_9001"]
    assert m.cw.warehouse_stock_in_town(TOWN, GOOD) == \
        pytest.approx(80.0)
    drawn = m.cw.draw_from_warehouses(
        TOWN, GOOD, 1000.0, "company", "company_9001")
    assert drawn == pytest.approx(80.0)
    assert store.stock[GOOD] == pytest.approx(25.0)
    fac = m.cw.facilities[d.facility_id]
    assert fac.stock[GOOD] == pytest.approx(30.0)


def test_basis_weighted_average_and_sale_unchanged():
    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_cash=1000.0, store_cash=0.0)
    _links(m, reg, d, dist_comp, clearing=20.0)
    assert d.stock == pytest.approx(50.0)
    assert d.cost_basis == pytest.approx(20.0)
    dist_comp.cash = 1000.0
    d.cash_ledger = 1000.0
    setattr(d, "_handled_today", 0.0)
    _links(m, reg, d, dist_comp, clearing=30.0,
           residual={"company_9001": 30.0})
    # Second buy 30/30 cash-bound 33.33 -> residual 30 binds;
    # basis = (50*20 + 30*30)/80 = 23.75. Store cash 0: no sale.
    assert d.stock == pytest.approx(80.0)
    assert d.cost_basis == pytest.approx(23.75)


def test_legacy_basis_less_stock_refused():
    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_stock=10.0, basis=0.0, store_stock=100.0)
    _links(m, reg, d, dist_comp)
    assert m.successor_sales == []
    assert len(m.successor_gaps) == 1
    assert d.stock == pytest.approx(10.0)


def test_legacy_migration_exactly_once_and_defaults():
    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_stock=10.0, basis=20.0)
    fac = m.cw.facilities.pop(d.facility_id)
    del d.facility_id
    del d.cost_basis
    first = m._successor_facility(d)
    second = m._successor_facility(d)
    assert first is second
    assert first.stock[GOOD] == pytest.approx(10.0)
    assert d.cost_basis == 0.0
    bare = Distributor(dist_id="x", company_id="y", name="n",
                       town=TOWN, good=GOOD, formed_day=0)
    assert bare.facility_id == "" and bare.cost_basis == 0.0
    assert bare.premises_days_remaining == 0
    restored = pickle.loads(pickle.dumps(bare))
    assert restored.facility_id == ""
    fac2 = CFacility(entity_id="e", town=TOWN, kind="store",
                     owner_id="o", owner_kind="company")
    assert fac2.cost_basis == {}


def test_controls_single_link_and_both_off():
    m, reg, d, dist_comp, wh, store, _ = _world()
    m._successor_off = True
    _links(m, reg, d, dist_comp)
    assert m.successor_sales == []
    m._successor_off = False
    m._successor_store_off = True
    _links(m, reg, d, dist_comp)
    assert [r["link"] for r in m.successor_sales] == [
        "warehouse_to_distributor"]
    m2, reg2, d2, dc2, wh2, store2, _ = _world(
        dist_stock=5.0, basis=20.0)
    m2._successor_wh_off = True
    _links(m2, reg2, d2, dc2)
    assert [r["link"] for r in m2.successor_sales] == [
        "distributor_to_store"]
    # Both-off scope (register 6132): the kind-filter reverts
    # to parent kind-blind inclusion at all three sites, while
    # single-link controls keep it live. One flag on the cw --
    # setting it through the market is what construction and
    # companies read.
    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_stock=30.0, basis=20.0, store_stock=25.0)
    m._successor_wh_off = True
    assert [f.entity_id for f in m.cw.facilities_in_town(
        TOWN, GOOD)] == ["company_9001"]
    m._successor_wh_off = False
    m._successor_store_off = True
    assert m.cw.warehouse_stock_in_town(TOWN, GOOD) == \
        pytest.approx(80.0)
    m._successor_store_off = False
    m._successor_off = True
    ids = [f.entity_id for f in m.cw.facilities_in_town(TOWN, GOOD)]
    assert "company_9001" in ids and "company_9002" in ids
    assert d.facility_id in ids
    assert m.cw.warehouse_stock_in_town(TOWN, GOOD) == \
        pytest.approx(80.0 + 25.0 + 30.0)
    drawn = m.cw.draw_from_warehouses(
        TOWN, GOOD, 1000.0, "company", "company_9001")
    assert drawn == pytest.approx(135.0)


def test_premises_pending_to_operating():
    m, reg, d, dist_comp, wh, store, _ = _world(dist_cash=500.0)
    d.status = "pending"
    d.premises_days_remaining = 3
    d.cash_ledger = 500.0
    fac = m.cw.facilities[d.facility_id]
    fac.status = "building"
    for day in (2, 3, 4):
        m._close_distributor_day(day, {}, reg)
    assert d.status == "operating"
    assert fac.status == "operating"
    assert d.premises_paid == pytest.approx(150.0)
    assert dist_comp.cash == pytest.approx(350.0)
    assert d.cash_ledger == pytest.approx(350.0)


def test_scan_gate_storage_and_duplicate():
    m, reg, d, dist_comp, wh, store, _ = _world()
    m.distributors.clear()
    sponsor = Company(entity_id="company_9009", name="producer",
                      town=TOWN, kind="producer", sector="x",
                      cash=1000.0)
    reg.add(sponsor)

    class _Op:
        entity_id = "op_1"
        effective_capacity = 10.0

    m._producers = lambda town, good: [_Op()]
    reg.company_for_source = lambda eid: sponsor
    scan = {"cond1": True, "local_fee": 0.01}
    m._last_clearing[(TOWN, GOOD)] = 60.0  # rate 0.60 >= 0.50
    assert not m._successor_scan_ok(TOWN, GOOD, 10, dict(scan), reg)
    m._last_clearing[(TOWN, GOOD)] = 40.0  # rate 0.40 < 0.50
    assert m._successor_scan_ok(TOWN, GOOD, 10, dict(scan), reg)
    # Pending duplicate blocks.
    d.status = "pending"
    m.distributors[d.dist_id] = d
    assert not m._successor_scan_ok(TOWN, GOOD, 10, dict(scan), reg)
    m.distributors.clear()
    # No warehouse stock blocks.
    wh.stock[GOOD] = 0.0
    assert not m._successor_scan_ok(TOWN, GOOD, 10, dict(scan), reg)
    wh.stock[GOOD] = 80.0
    # Store shelf full blocks.
    store.stock[GOOD] = 100.0
    assert not m._successor_scan_ok(TOWN, GOOD, 10, dict(scan), reg)
    # Sponsor short: the shared pick asks every qualifying
    # producer then the town government (register 6202-6204),
    # so a short producer no longer blocks -- the gate passes
    # on government money and the scan names the sponsor.
    # Under _sponsor_off the parent single-pick block is exact.
    store.stock[GOOD] = 0.0
    sponsor.cash = 100.0
    gov_scan = dict(scan)
    assert m._successor_scan_ok(TOWN, GOOD, 10, gov_scan, reg)
    assert gov_scan["sponsor_kind"] == "government"
    assert gov_scan["block_reason"] == ""
    m._sponsor_off = True
    assert not m._successor_scan_ok(TOWN, GOOD, 10, dict(scan), reg)
    m._sponsor_off = False


def test_transport_exit_reconciled_no_resurrection():
    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_stock=30.0, basis=20.0, store_stock=100.0)
    d.stock -= 12.0  # external inter-town draw on the mirror
    d.sold_total += 12.0
    _links(m, reg, d, dist_comp)
    fac = m.cw.facilities[d.facility_id]
    assert fac.stock[GOOD] == pytest.approx(18.0)
    assert d.stock == pytest.approx(18.0)
    exits = [r for r in m.successor_sales
             if r["link"] == "transport_exit"]
    assert len(exits) == 1
    assert exits[0]["qty"] == pytest.approx(12.0)
    assert fac.bought[GOOD] - fac.sold[GOOD] == pytest.approx(18.0)


def test_transport_guard_s1_facility_stock_excluded():
    """Register 6131: operating distributor CFacility stock
    (tools + housing_material) exits inter-town qty exactly
    0 at shipment / backhaul / contract sites, stock
    unchanged; legacy no-facility source still moves."""
    from types import SimpleNamespace

    from world_sim.country_registry import get_registry
    from world_sim.transport_leg import TransportLegWorld

    m, reg, d, dist_comp, wh, store, _ = _world(
        dist_stock=30.0, basis=20.0, store_stock=100.0)
    creg = get_registry(m.cw)
    dest = next(t for t in creg.towns_in_order()
                if t != TOWN and t in m.cw.towns
                and creg.country_of_town(t)
                == creg.country_of_town(TOWN))
    buyer = Company(entity_id="company_9010", name="buyer",
                    town=dest, kind="producer", sector="x",
                    cash=1000.0)
    reg.add(buyer)
    leg = TransportLegWorld.__new__(TransportLegWorld)
    leg.base = m
    leg.cw = m.cw
    leg.day = 10
    leg.shipments = {}
    leg.created_today = {}
    leg.staged_flow = {}
    leg.inbound = {}
    leg.delivered_vehicles = {}
    created = []
    leg._registry = lambda: reg
    leg._fleet_cap = lambda: 50.0
    leg._shortage_signal = lambda town, good: True
    leg._unsold_remaining = lambda town, good: 0.0
    leg._backlog_total = lambda town, good: 40.0
    leg._leg_cost = lambda *a: 0.0
    leg._new_shipment = lambda good, qty, origin, dst, sid, \
        sname, kind, source, **kw: created.append(
            (good, qty, origin, dst, kind, source))
    m.backlog[(dest, GOOD)] = [SimpleNamespace(qty=40.0)]

    # Predicate: guarded tools facility; food and both-off not.
    assert leg._successor_stock_guarded(d)
    food = Distributor(dist_id="mktdist_0002",
                       company_id="company_9011", name="food",
                       town=TOWN, good="food", formed_day=1,
                       status="operating", stock=30.0,
                       facility_id="company_9011")
    m.cw.facilities["company_9011"] = CFacility(
        entity_id="company_9011", town=TOWN, kind="distributor",
        owner_id="company_9011", owner_kind="company",
        capacity={"food": 400.0}, stock={"food": 30.0},
        provisions={"covered", "dry"}, status="operating")
    assert not leg._successor_stock_guarded(food)
    m._successor_off = True
    assert not leg._successor_stock_guarded(d)
    m._successor_off = False

    # Shipment creation: guarded tools qty 0, stock unchanged.
    leg._create_shipments()
    assert created == []
    assert d.stock == pytest.approx(30.0)

    # Housing-material facility stock: same exclusion.
    hd = Distributor(dist_id="mktdist_0003",
                     company_id="company_9012", name="housing",
                     town=TOWN, good="housing_material",
                     formed_day=1, status="operating",
                     stock=30.0, staff=2.0, staff_hired=2.0,
                     cost_basis=20.0)
    m.distributors[hd.dist_id] = hd
    hfac = m._successor_facility(hd)
    hfac.status = "operating"
    assert leg._successor_stock_guarded(hd)
    m.backlog[(dest, "housing_material")] = [
        SimpleNamespace(qty=40.0)]
    leg._create_shipments()
    assert created == []
    assert hd.stock == pytest.approx(30.0)
    del m.distributors[hd.dist_id]
    del m.backlog[(dest, "housing_material")]

    # Contract path: guarded seller stock unavailable, no
    # shipment, stock unchanged.
    m.contracts["contract_1"] = SimpleNamespace(
        status="live", good=GOOD, buyer_id="company_9010",
        seller_id="company_9003", seller_name="distributor",
        daily_share=10.0, contract_id="contract_1")
    leg.created_today = {}
    leg._create_shipments()
    assert created == []
    assert d.stock == pytest.approx(30.0)

    # Backhaul: guarded stock not loaded, stock unchanged.
    veh = SimpleNamespace(
        vehicles={"veh_1": SimpleNamespace(
            status="operating", location=TOWN, spec="van")},
        goods_queue={}, operators={},
        _road=lambda a, b: SimpleNamespace(
            distance=10.0, condition=1.0))
    leg._vehicles = lambda: veh
    leg.delivered_vehicles = {"veh_1": {
        "home": dest, "outbound": "ship_0", "wait_days": 0}}
    leg._scan_backhaul()
    assert created == []
    assert d.stock == pytest.approx(30.0)

    # Narrowness control: legacy source (no S1 facility)
    # still moves at every site.
    m.cw.facilities.pop(d.facility_id)
    d.facility_id = ""
    assert not leg._successor_stock_guarded(d)
    leg._scan_backhaul()
    assert created and created[-1][4] == "distributor"
    assert d.stock < 30.0
    d.stock = 30.0
    # BA1: the backhaul debit migrated the legacy distributor
    # to a facility; reset to legacy form for the contract
    # site narrowness control.
    if d.facility_id:
        m.cw.facilities.pop(d.facility_id, None)
        d.facility_id = ""
    created.clear()
    leg.created_today = {}
    leg._create_shipments()
    assert any(c[4] == "contract" for c in created)
    assert d.stock < 30.0


def _legacy_distributor(m, bought_total, bought_value, stock=10.0):
    d = Distributor(dist_id="mktdist_legacy",
                    company_id="company_legacy", name="distributor",
                    town=TOWN, good=GOOD, formed_day=1,
                    status="operating", stock=stock, staff=2.0,
                    staff_hired=2.0, cash_ledger=0.0,
                    formation_path="legacy", cost_basis=0.0)
    d.bought_total = bought_total
    d.bought_value = bought_value
    m.distributors[d.dist_id] = d
    return d


def test_migration_recorded_basis_from_bought_value():
    m = MarketWorld(seed=20261024)
    d = _legacy_distributor(m, bought_total=20.0, bought_value=300.0)
    fac = m._successor_facility(d)
    assert d.cost_basis == pytest.approx(15.0)
    assert fac.cost_basis[GOOD] == pytest.approx(15.0)
    assert fac.stock[GOOD] == pytest.approx(10.0)


def test_migration_zero_bought_value_stays_basis_less():
    m = MarketWorld(seed=20261024)
    d = _legacy_distributor(m, bought_total=20.0, bought_value=0.0)
    m._successor_facility(d)
    assert d.cost_basis == 0.0


def test_migration_basis_off_restores_zero():
    m = MarketWorld(seed=20261024)
    m._successor_migration_basis_off = True
    d = _legacy_distributor(m, bought_total=20.0, bought_value=300.0)
    m._successor_facility(d)
    assert d.cost_basis == 0.0


def test_migration_cure_existing_facility_live_path():
    # Formation creates facility stock 0; basis-less stock
    # arising later cures on the existing-facility path.
    m = MarketWorld(seed=20261024)
    d = _legacy_distributor(m, bought_total=0.0, bought_value=0.0,
                            stock=0.0)
    fac = m._successor_facility(d)
    assert d.cost_basis == 0.0
    d.stock = 10.0
    fac.stock[GOOD] = 10.0
    d.bought_total = 20.0
    d.bought_value = 300.0
    fac2 = m._successor_facility(d)
    assert fac2 is fac
    assert d.cost_basis == pytest.approx(15.0)
    assert fac.cost_basis[GOOD] == pytest.approx(15.0)


def test_migration_cure_existing_facility_off():
    m = MarketWorld(seed=20261024)
    d = _legacy_distributor(m, bought_total=0.0, bought_value=0.0,
                            stock=0.0)
    fac = m._successor_facility(d)
    m._successor_migration_basis_off = True
    d.stock = 10.0
    fac.stock[GOOD] = 10.0
    d.bought_total = 20.0
    d.bought_value = 300.0
    m._successor_facility(d)
    assert d.cost_basis == 0.0
    assert not (getattr(fac, "cost_basis", None) or {}).get(GOOD)
