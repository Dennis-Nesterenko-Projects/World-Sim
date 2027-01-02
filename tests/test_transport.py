"""Tests for transport, travellers, and accommodation."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.transport import (
    TransportWorld, travel_days, clamp, VEHICLE_SPECS,
)


def test_travel_days_by_spec():
    assert travel_days("van", TOWN_IRON, TOWN_GRAIN) == 2
    assert travel_days("bus", TOWN_IRON, TOWN_TIMBER) == 4
    assert travel_days("truck", TOWN_GRAIN, TOWN_TIMBER) == 2


def test_fare_and_freight_clamps():
    assert clamp(5.0 * 2.0, 3.0, 12.0) == 10.0
    assert clamp(5.0 * 0.1, 3.0, 12.0) == 3.0
    assert clamp(2.0 * 10.0, 1.0, 5.0) == 5.0


def test_company_formation_and_movement():
    w = TransportWorld(seed=20261024)
    # Force demand in the iron town so formation is not left to chance.
    for dest in (TOWN_GRAIN, TOWN_TIMBER):
        w.pax_queue[(TOWN_IRON, dest)]["work"] = 200.0
    for _ in range(10):
        w.step()
    companies = [c for c in w.companies if c.town == TOWN_IRON]
    assert companies, f"no {TOWN_IRON} transport company formed"
    assert any(c.status == "operating" for c in companies)
    # Run a few more days so a trip can be delivered.
    for _ in range(10):
        w.step()
    assert w.pax_delivered > 0
    assert w.goods_delivered >= 0


def test_passenger_goods_reconciliation_short_run():
    w = TransportWorld(seed=20261024)
    w.run(20)
    queued_pax = sum(sum(q.values()) for q in w.pax_queue.values())
    in_transit_pax = sum(e.pax for e in w.in_transit)
    assert abs(w.pax_generated - (w.pax_delivered + in_transit_pax + queued_pax)) < 1.0
    queued_goods = sum(w.goods_queue.values())
    in_transit_goods = sum(e.goods for e in w.in_transit)
    assert abs(w.goods_generated - (w.goods_delivered + in_transit_goods + queued_goods)) < 1.0


def test_accommodation_forms_on_arrivals():
    w = TransportWorld(seed=20261024)
    # Seed arrivals demand directly: staying guests in the grain town.
    from world_sim.transport import StayingGuest
    w.staying[TOWN_GRAIN].append(StayingGuest(purpose="tourism", nights_remaining=2, count=50.0))
    w.arrivals_yesterday[TOWN_GRAIN] = 50.0
    w._accom_proto[f"{TOWN_GRAIN}_unmet"] = 50.0
    # Sponsor cash: give a the grain town company plenty of cash.
    for c in w.registry.companies.values():
        if c.town == TOWN_GRAIN and c.status == "operating":
            c.cash = max(c.cash, 2000.0)
            break
    for _ in range(15):
        w.step()
    assert any(a.town == TOWN_GRAIN for a in w.accommodations), \
        f"no {TOWN_GRAIN} accommodation formed on arrival demand"


def test_accommodation_room_nights_reconcile():
    w = TransportWorld(seed=20261024)
    w.run(30)
    for acc in w.accommodations:
        if acc.status == "operating":
            # Demanded nights are delivered + unmet for nights
            # that have actually been presented (staying guests
            # with remaining nights are not yet demanded).
            assert acc.room_nights_delivered + acc.room_nights_unmet <= \
                acc.room_nights_demanded + 1.0


def test_company_distress_closure():
    w = TransportWorld(seed=20261024)
    for _ in range(10):
        w.step()
    # Force an operating company into distress by draining cash
    # and stepping costs directly (a full step would earn
    # revenue first and rescue it, which is not distress).
    target = next((c for c in w.companies if c.status == "operating"), None)
    assert target is not None
    comp = w.registry.companies[target.company_id]
    comp.cash = -10.0
    for _ in range(15):
        w._step_company_costs()
    assert target.status in ("distressed", "closed")


def test_visitor_factor_hook_default():
    w = TransportWorld(seed=20261024)
    # Before any arrivals, the hook factor must be 1.0.
    w.step()
    assert w.svc.visitor_factor_by_town[TOWN_IRON] == 1.0


def test_full_run_validates():
    w = TransportWorld(seed=20261024)
    # 6457 live-branch: sponsor event delayed 75->120d
    # under BA5 earner basis; same identity asserts.
    w.run(120)
    passed, checks, gaps = w.validate()
    assert passed, gaps
    assert any("passengers reconcile" in c for c in checks)
    assert any("goods reconcile" in c for c in checks)
    # BA4 remedy 6455 sponsor identity exact: one accommodation
    # sponsor debit 300 captured once in backbone_out, cash
    # exact; no-debit/double/re-add mutants bite here.
    sponsors = [a for a in w.accommodations
                if float(getattr(
                    w.registry.companies.get(a.company_id),
                    "sponsor_seed_out_total", 0.0)) > 0]
    assert len(sponsors) == 1
    acc = sponsors[0]
    comp = w.registry.companies.get(acc.company_id)
    assert comp.sponsor_seed_out_total == 300.0
    assert acc.backbone_out_total == 300.0
    assert comp.cash == 16341.294445714293
