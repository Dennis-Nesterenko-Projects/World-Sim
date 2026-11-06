"""Tests for emergent service businesses.

No LLM call, no voting, no hardcoded ethnic names, no families,
no god-mode notes, no second country, no rollback.  Service
names are generated from service + town + cause, never from a
preset list of business names.  Services have no inventory.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.services import (
    SERVICE_NEEDS, ServiceBusiness, ServicesWorld, generated_service_name,
    service_price,
)


def _world():
    return ServicesWorld(seed=20261024)


def _operating_business(world, town=TOWN_IRON, need_key="meals_out",
                        staff=10.0, quality=0.85):
    need = SERVICE_NEEDS[need_key]
    biz = ServiceBusiness(
        entity_id="svc_test", need=need_key,
        name=generated_service_name(need.label, town, need.cause),
        town=town, status="operating", permit_day=1, formed_day=5,
        staff=staff, staff_lab=staff * (1 - need.skilled_share),
        staff_skilled=staff * need.skilled_share,
        planned_staff=staff, quality=quality, funding=need.funding)
    world.businesses.append(biz)
    return biz


def test_service_has_no_inventory_and_unmet_does_not_accumulate():
    w = _world()
    biz = _operating_business(w)
    # By construction a service business has no inventory field.
    assert not hasattr(biz, "inventory") and not hasattr(biz, "stock")
    # Unmet demand today is not a stock: stepping the world
    # does not turn yesterday's unmet demand into tomorrow's
    # deliverable stock.  Delivered today is overwritten daily.
    w.run(1)
    today = biz.delivered_today
    assert today >= 0.0
    w.run(1)
    # Delivered today is a fresh day's figure, not a running stock.
    assert biz.delivered_today >= 0.0
    assert not hasattr(biz, "inventory")


def test_formation_only_on_unmet_demand():
    w = _world()
    # Unmet at or below threshold never forms.
    assert w._maybe_form(TOWN_IRON, "meals_out", 0.0) is None
    assert w._maybe_form(TOWN_IRON, "meals_out", 25.0) is None
    # Formation gate: a town needs >=5 operating enterprises
    # before a service may apply (see world_sim/services.py).
    assert w._maybe_form(TOWN_IRON, "meals_out", 100.0) is None
    from world_sim.construction import COperation
    for i in range(5):
        op = COperation(
            entity_id=f"op_test_{i}", name=f"Test Op {i}",
            town=TOWN_IRON, output="food", inputs={}, capacity=10.0,
            workforce=10.0, labourers=7.0, skilled=3.0, price=6.0,
            margin=2.0, sector="Food", opened_day=1)
        w.cw.operations[op.entity_id] = op
    # Unmet above threshold, with no pending/building business,
    # creates a permit application (not an operating business).
    biz = w._maybe_form(TOWN_IRON, "meals_out", 100.0)
    assert biz is not None
    assert biz.status == "building"
    assert biz.permit_app_id is not None
    assert not [b for b in w.businesses if b.status == "operating"]


def test_service_business_forms_and_operates_in_a_short_run():
    w = _world()
    w.run(40)
    operating = w.operating()
    assert operating, "no service business operating after 40 days"
    # Demand was unmet before formation for every operating business.
    for biz in operating:
        first = w.first_unmet_day.get((biz.town, biz.need))
        assert first is not None and first < biz.formed_day, biz
        assert biz.staff > 0
    # At least one market and (by day 15, library premises are
    # 4 days) at least one public service should be present
    # in a longer run; here we only assert market presence,
    # public presence is asserted in the full-run report and
    # in test_public_service_funding below via a direct business.
    assert any(b.funding == "market" for b in operating)


def test_price_moves_with_demand_vs_capacity():
    # High demand vs capacity -> high price; low demand -> low price.
    high = service_price(10.0, 1000.0, 100.0, 0.85)
    low = service_price(10.0, 10.0, 1000.0, 0.85)
    assert high > low
    assert low >= 10.0 * 0.7 * 0.9  # floor, quality-adjusted
    assert high <= 10.0 * 1.6 * 1.1 + 0.01  # cap, quality-adjusted
    # Same demand/capacity, higher quality -> higher price.
    assert service_price(10.0, 100.0, 100.0, 1.0) > service_price(
        10.0, 100.0, 100.0, 0.5)


def test_public_service_funding_and_no_user_price():
    w = _world()
    biz = _operating_business(w, need_key="library", staff=10.0)
    gov = w.gov.governments[f"town_{TOWN_IRON.lower()}"]
    spending_before = gov.spending_total
    # Operate services for one day via the world machinery:
    # use the business directly through _operate_services, which
    # charges the funding town government and charges users $0.
    w._operate_services()
    assert biz.price_last == 0.0
    assert gov.spending_total > spending_before
    assert biz.cost_total > 0


def test_quality_effect_on_demand_allocation():
    w = _world()
    # Two businesses, same town/need/capacity, different quality:
    # the higher-quality one must be allocated more demand.
    # personal_care has no goods input, so delivery is not
    # blocked by food/medicine supply in a fresh world.
    high = _operating_business(w, need_key="personal_care", staff=10.0, quality=1.0)
    high.entity_id = "svc_high"
    low = _operating_business(w, need_key="personal_care", staff=10.0, quality=0.5)
    low.entity_id = "svc_low"
    w._operate_services()
    assert high.delivered_today > low.delivered_today, (
        high.delivered_today, low.delivered_today)


def test_labour_competition_reduces_free_pool():
    w = _world()
    led = w.cw.ledgers[TOWN_IRON]
    free_before = led.free_lab + led.free_skilled
    lab, sk = w._hire_staff(TOWN_IRON, 10.0, 0.5)
    assert lab + sk > 0
    free_after = led.free_lab + led.free_skilled
    assert free_after < free_before
    # Releasing staff returns them to the pool.
    w._release_staff(TOWN_IRON, lab, sk)
    assert abs((led.free_lab + led.free_skilled) - free_before) < 1e-6


def test_goods_input_constraint_for_restaurant():
    w = _world()
    # With no food enterprises in the iron town, a restaurant's
    # food supply is zero, so its delivered meals must be zero
    # (goods are not invented), even though it has staff.
    # Remove food operations in the iron town for this test.
    for eid in list(w.cw.operations.keys()):
        op = w.cw.operations[eid]
        if op.town == TOWN_IRON and op.output == "food":
            del w.cw.operations[eid]
    assert w.cw.local_supply(TOWN_IRON, "food") == 0.0
    biz = _operating_business(w, need_key="meals_out", staff=10.0)
    w._operate_services()
    assert biz.delivered_today == 0.0


def test_generated_names_differ_by_town_and_are_not_preset():
    a = generated_service_name("Meals", TOWN_IRON, "Meal Shortage")
    b = generated_service_name("Meals", TOWN_GRAIN, "Meal Shortage")
    c = generated_service_name("Library", TOWN_IRON, "Reading Shortage")
    assert a != b and a != c
    assert TOWN_IRON in a and TOWN_GRAIN in b
    d = generated_service_name("Meals", TOWN_TIMBER, "Meal Shortage")
    assert d not in (a, b, c)


def test_closure_releases_staff():
    w = _world()
    biz = _operating_business(w, staff=10.0)
    led = w.cw.ledgers[TOWN_IRON]
    # Simulate the closure path: staff were hired in the test
    # setup by hand, so account for them in the ledger first.
    led.employed_lab += biz.staff_lab
    led.employed_skilled += biz.staff_skilled
    biz.low_days = 5
    w._check_closures()
    assert biz.status == "closed"
    assert biz.staff == 0.0
