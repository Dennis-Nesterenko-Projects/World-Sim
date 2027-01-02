"""Gap 2 lane tests: distributor churn, negative cash, bankruptcy exemption.

A market distributor is a standalone company with real operating
costs (wages, insurance premiums, freight) and, before this lane,
no revenue: it buys and sells intermediated stock at the same
clearing price, capturing no spread, while household sales move
no cash at all. The lane books a handling fee on household sales
at the tabled handling price, narrows the bankruptcy exemption
to backbone-backed grid companies, and closes a distributor
record when its company bankrupts.
"""

import pytest

from world_sim.companies import (
    Company,
    CompaniesWorld,
    DISTRESS_GRACE_DAYS,
)
from world_sim.f5_world import F5World
from world_sim.market import (
    BASE_HANDLING,
    Distributor,
    MarketWorld,
)
from world_sim.neutral_gen import TOWN_IRON

SEED = 20261024
FIXTURE_DAYS = 200


# ---------------------------------------------------------------- unit rules
def test_market_distributor_accrues_distress_and_bankrupts():
    """A market distributor (no source_id) goes through distress."""
    w = CompaniesWorld(seed=SEED)
    comp = Company(
        entity_id="company_gap2_mkt", name="Gap2 Market Dist Co",
        town=TOWN_IRON, kind="distributor", cash=-50.0)
    w.registry.add(comp)
    for _ in range(DISTRESS_GRACE_DAYS):
        w._merge_day()
    assert comp.status == "closed"
    assert comp.distress_days == DISTRESS_GRACE_DAYS
    assert any("BANKRUPTCY" in e and "Gap2 Market Dist Co" in e
               for e in w.events)


def test_grid_backed_distributor_exempt_from_distress():
    """A grid distributor (live source_id) stays exempt."""
    w = CompaniesWorld(seed=SEED)
    comp = Company(
        entity_id="company_gap2_grid", name="Gap2 Grid Dist Co",
        town=TOWN_IRON, kind="distributor",
        source_id="op_gap2_test_grid", cash=-50.0)
    w.registry.add(comp)
    for _ in range(DISTRESS_GRACE_DAYS):
        w._merge_day()
    assert comp.distress_days == 0
    assert comp.status == "operating"


def test_bankruptcy_closes_distributor_record():
    """A distributor whose company closed is closed as bankruptcy.

    The closure sale is skipped (no cash credit to a closed
    company) and leftover stock spoils.
    """
    w = MarketWorld(seed=SEED)
    reg = w._registry()
    comp = Company(
        entity_id="company_9001", name="Dead Dist Co",
        town=TOWN_IRON, kind="distributor", cash=-50.0)
    comp.status = "closed"
    reg.add(comp)
    dist = Distributor(
        dist_id="mktdist_9001", company_id="company_9001",
        name="Dead Dist Co", town=TOWN_IRON, good="food",
        formed_day=1, stock=10.0, staff=2.0, staff_hired=2.0)
    w.distributors["mktdist_9001"] = dist
    w._close_distributor_day(day=5, snap={}, reg=reg)
    assert dist.status == "closed"
    assert dist.close_reason == "bankruptcy"
    assert dist.stock == 0.0
    assert dist.spoiled_total == 10.0
    assert comp.cash == -50.0


def test_cash_distress_close_keeps_reason():
    """The market closure rule still closes as cash_distress."""
    w = MarketWorld(seed=SEED)
    reg = w._registry()
    comp = Company(
        entity_id="company_9002", name="Cash Poor Dist Co",
        town=TOWN_IRON, kind="distributor", cash=50.0)
    reg.add(comp)
    dist = Distributor(
        dist_id="mktdist_9002", company_id="company_9002",
        name="Cash Poor Dist Co", town=TOWN_IRON, good="food",
        formed_day=1, stock=0.0, staff=2.0, staff_hired=2.0,
        low_cash_days=29)
    w.distributors["mktdist_9002"] = dist
    w._close_distributor_day(day=5, snap={}, reg=reg)
    assert dist.status == "closed"
    assert dist.close_reason == "cash_distress"


# ---------------------------------------------------------------- run level
@pytest.fixture(scope="module")
def g2_200():
    world = F5World(seed=SEED)
    for day in range(1, FIXTURE_DAYS + 1):
        if day == 22:
            world.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
        world.step()
    return world


def _food_distributors(world):
    return [d for d in world.market.distributors.values()
            if d.good == "food"]


def test_handling_fee_earned_on_household_sales(g2_200):
    """Every fee-earning food distributor books a handling fee.

    6457 live-branch: fee writers are store-branch and
    successor non-contract sales only (market.py); contract
    sales book handling=0 by construction, so a seller with
    only contract sales earns 0 legitimately. Select the
    fee-earner branch dynamically; rate bounds verbatim.
    """
    sellers = [d for d in _food_distributors(g2_200)
               if d.sold_total > 0]
    assert len(sellers) >= 1
    earners = [d for d in sellers if d.handling_earned > 0.0]
    assert earners, "no fee-earning distributor on fixture"
    for d in earners:
        assert d.handling_earned > 0.0
        rate = d.handling_earned / d.sold_total
        assert 0.05 <= rate <= 2.00
    assert BASE_HANDLING == 0.50


def test_market_cash_identity_exact_with_fee(g2_200):
    """The market cash identity still closes exactly with the fee."""
    gaps = [abs(gap) for (_day, _did, gap)
            in g2_200.market.market_cash_gaps]
    assert len(gaps) > 0
    assert max(gaps) <= 1e-9


def test_no_zombie_distributor_on_closed_company(g2_200):
    """No operating distributor sits on a closed company."""
    reg = g2_200.market._registry()
    for d in g2_200.market.distributors.values():
        if d.status == "operating":
            comp = reg.companies.get(d.company_id)
            assert comp is not None
            assert comp.status != "closed"


def test_bankruptcy_close_reason_appears_in_run(g2_200):
    """At least one distributor closes by bankruptcy, not the
    market cash rule, once the exemption is narrowed."""
    reasons = [d.close_reason
               for d in g2_200.market.distributors.values()
               if d.status == "closed"]
    assert "bankruptcy" in reasons
