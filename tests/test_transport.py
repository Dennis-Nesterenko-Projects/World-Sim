"""Tests for transport, travellers, and accommodation."""

from vespera.transport import (
    TransportWorld, travel_days, clamp, VEHICLE_SPECS,
)


def test_travel_days_by_spec():
    assert travel_days("van", "Ironbridge", "Lakeside") == 2
    assert travel_days("bus", "Ironbridge", "Harrowfield") == 4
    assert travel_days("truck", "Lakeside", "Harrowfield") == 2


def test_fare_and_freight_clamps():
    assert clamp(5.0 * 2.0, 3.0, 12.0) == 10.0
    assert clamp(5.0 * 0.1, 3.0, 12.0) == 3.0
    assert clamp(2.0 * 10.0, 1.0, 5.0) == 5.0


def test_company_formation_and_movement():
    w = TransportWorld(seed=20261024)
    # Force demand in Ironbridge so formation is not left to chance.
    for dest in ("Lakeside", "Harrowfield"):
        w.pax_queue[("Ironbridge", dest)]["work"] = 200.0
    for _ in range(10):
        w.step()
    companies = [c for c in w.companies if c.town == "Ironbridge"]
    assert companies, "no Ironbridge transport company formed"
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
    # Seed arrivals demand directly: staying guests in Lakeside.
    from vespera.transport import StayingGuest
    w.staying["Lakeside"].append(StayingGuest(purpose="tourism", nights_remaining=2, count=50.0))
    w.arrivals_yesterday["Lakeside"] = 50.0
    w._accom_proto["Lakeside_unmet"] = 50.0
    # Sponsor cash: give a Lakeside company plenty of cash.
    for c in w.registry.companies.values():
        if c.town == "Lakeside" and c.status == "operating":
            c.cash = max(c.cash, 2000.0)
            break
    for _ in range(15):
        w.step()
    assert any(a.town == "Lakeside" for a in w.accommodations), \
        "no Lakeside accommodation formed on arrival demand"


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
    assert w.svc.visitor_factor_by_town["Ironbridge"] == 1.0


def test_full_run_validates():
    w = TransportWorld(seed=20261024)
    w.run(75)
    passed, checks, gaps = w.validate()
    assert passed, gaps
    assert any("passengers reconcile" in c for c in checks)
    assert any("goods reconcile" in c for c in checks)
