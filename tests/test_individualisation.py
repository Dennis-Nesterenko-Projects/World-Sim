"""Tests for world_sim/individualisation.py — pop landlords, tenants, travellers."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.individualisation import (
    IndividualisationWorld, PopLandlord, Tenant, Traveller, md5_offset,
)


def _world(days=10):
    world = IndividualisationWorld(seed=20261024)
    world.run(days)
    return world


def test_landlord_formation_and_cash_identity():
    world = _world(10)
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
        assert any(l.town == town and l.status == "operating"
                   for l in world.landlords.values()), town
    for landlord in world.landlords.values():
        assert landlord.cash_identity_ok(), landlord.landlord_id
    # Targets: the iron town 3, the grain town 2, the timber town 1.
    counts = {}
    for landlord in world.operating_landlords():
        counts[landlord.town] = counts.get(landlord.town, 0) + 1
    assert counts[TOWN_IRON] == 3
    assert counts[TOWN_GRAIN] == 2
    assert counts[TOWN_TIMBER] == 1
    # Mortgages: the iron town only.
    for landlord in world.landlords.values():
        if landlord.town == TOWN_IRON:
            assert landlord.mortgage_initial == 400.0
            assert 0.03 <= landlord.mortgage_rate <= 0.07
        else:
            assert landlord.mortgage_initial == 0.0


def test_personal_rent_tax_not_corporate():
    world = _world(10)
    tot = world.totals()
    assert tot["landlord_rent_total"] > 0
    # Personal rent tax is 15% of rent, not corporate 21%.
    assert abs(tot["landlord_tax_total"] - 0.15 * tot["landlord_rent_total"]) < 0.01
    assert abs(tot["landlord_tax_total"] - 0.21 * tot["landlord_rent_total"]) > 1.0


def test_traveller_accounting_identity():
    world = _world(75)
    tot = world.totals()
    accounted = (tot["travellers_delivered"] + tot["travellers_in_transit"]
                 + tot["travellers_queued"] + tot["travellers_cancelled"])
    assert tot["travellers_generated"] == accounted
    assert tot["travellers_generated"] > 0
    assert tot["travellers_delivered"] > 0
    # At least one delivery per original town pair, in BOTH directions.
    # Delivered records are forward-archived into counts (see the
    # module header), so this is checked via the delivered-by-pair
    # aggregate, not by scanning the active dict for delivered records.
    by_pair = world.delivered_by_pair_counts()
    for origin, destination in ((TOWN_IRON, TOWN_GRAIN),
                                (TOWN_GRAIN, TOWN_IRON),
                                (TOWN_IRON, TOWN_TIMBER),
                                (TOWN_TIMBER, TOWN_IRON),
                                (TOWN_GRAIN, TOWN_TIMBER),
                                (TOWN_TIMBER, TOWN_GRAIN)):
        assert by_pair.get((origin, destination), 0) > 0, (origin, destination)


def test_travel_days_from_distances():
    world = _world(10)
    for traveller in world.travellers.values():
        pair = {traveller.origin, traveller.destination}
        if pair == {TOWN_IRON, TOWN_TIMBER}:
            assert traveller.travel_days == 3
        elif pair in ({TOWN_IRON, TOWN_GRAIN}, {TOWN_GRAIN, TOWN_TIMBER}):
            assert traveller.travel_days == 2


def test_tenant_accounting_and_one_flow():
    world = _world(75)
    tot = world.totals()
    assert tot["tenants_total"] == tot["tenants_active"] + tot["tenants_moved"]
    # One rent flow: tenant rent paid equals landlord rent received.
    assert abs(tot["tenant_rent_total"] - tot["landlord_rent_total"]) < 0.01
    # Tenancy turnover happens in a 75-day run (durations 30-59 days).
    assert tot["tenants_moved"] > 0
    assert tot["landlord_vacant_days"] > 0


def test_layer_indices_bounded_and_distinct():
    world = _world(75)
    for town, index in world.service_index_by_town.items():
        assert 1.0 <= index <= 1.20
    for town, vacant in world.vacant_layer_by_town.items():
        assert vacant >= 0.0
    # Service index rises with arrivals: towns with deliveries sit above 1.0.
    assert any(v > 1.0 for v in world.service_index_by_town.values())


def test_landlord_sale_on_distress():
    world = _world(5)
    landlord = next(l for l in world.operating_landlords()
                    if l.town == TOWN_GRAIN)
    landlord.cash = -10.0
    landlord.distress_days = 9
    tenant_id = landlord.tenant_id
    world._advance_landlord(landlord)
    assert landlord.status == "sold"
    assert landlord.sold_day == world.day
    assert world.tenants[tenant_id].status == "moved"


def test_traveller_cancellation_after_queue_limit():
    world = _world(5)
    # Occupy the pair's single departure slot with an earlier-queued
    # traveller (smaller id sorts first, FIFO), so the old traveller
    # cannot depart this step and must be cancelled instead.
    blocker = Traveller(
        traveller_id="trav_0000", origin=TOWN_IRON,
        destination=TOWN_GRAIN, purpose="work", status="queued",
        generated_day=world.day, queued_since_day=world.day)
    traveller = Traveller(
        traveller_id="trav_test", origin=TOWN_IRON,
        destination=TOWN_GRAIN, purpose="work", status="queued",
        generated_day=world.day, queued_since_day=world.day - 8)
    world.travellers[blocker.traveller_id] = blocker
    world.travellers[traveller.traveller_id] = traveller
    world._advance_travellers()
    assert blocker.status == "in_transit"
    assert traveller.status == "cancelled"


def test_md5_determinism():
    world_a = _world(20)
    world_b = _world(20)
    assert world_a.totals() == world_b.totals()


def test_full_world_validation():
    world = _world(10)
    passed, checks, gaps = world.validate()
    assert passed, gaps
    assert any("individualisation" in c for c in checks)
