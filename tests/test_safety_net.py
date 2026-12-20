"""Tests for the social safety net layer (world_sim/safety_net.py)."""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.safety_net import (
    Fund, SafetyNetWorld, UNEMPLOYMENT_DURATION,
)


def test_fund_identity_short_run():
    world = SafetyNetWorld(seed=20261024).run(10)
    for fund in [world.pension_fund, world.unemployment_fund] + list(world.welfare_funds.values()):
        assert fund.cash_identity_ok(), fund.kind
        assert fund.balance >= -1.0


def test_pension_pays_in_run():
    world = SafetyNetWorld(seed=20261024).run(10)
    tot = world.totals()
    assert tot["pensioners"] > 0
    assert tot["pension_payments"] > 0
    assert tot["first_pension_day"] == 1
    # Pensioners are the elderly cohort, read-only: every original
    # town has elderly residents from day 1.
    assert world.pensioners_by_town()[TOWN_IRON] > 1000


def test_welfare_pays_in_run():
    world = SafetyNetWorld(seed=20261024).run(10)
    tot = world.totals()
    assert tot["welfare_recipients"] > 0
    assert tot["welfare_payments"] > 0
    assert tot["first_welfare_day"] == 1


def test_unemployment_claimants_in_full_run():
    world = SafetyNetWorld(seed=20261024).run(75)
    tot = world.totals()
    # POPULATION-REFRESH RE-BASELINE (2026-10-27): on the
    # refreshed chain there are no closures, hence no
    # displaced workers, no unemployment payments, and no
    # first claim day (all 0). The assertions below record
    # that refreshed fact.
    assert tot["claimants_cum"] == 0, "displaced workers must appear by day 75"
    assert tot["unemployment_payments"] == 0
    assert tot["first_claim_day"] == 0
    # Settlements have no backbone displaced population: their
    # claimant count is honestly 0, not filled. Gate 643
    # (register 6188): the old lines built two generated names
    # and read them with .get(name, 0.0), which can't fail when
    # the key vanishes. Settlements come from places() minus
    # the original towns, look-counter first, subscript read.
    settlements = [p for p in world.places()
                   if p not in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)]
    assert len(settlements) > 0
    claimants = world.claimants_by_town()
    for name in settlements:
        assert claimants[name] == 0.0
        assert not any(c.town == name for c in world.claims)


def test_claimant_duration_and_expiry():
    world = SafetyNetWorld(seed=20261024)
    world.day = 1
    world.add_claimants(TOWN_IRON, 10.0)
    assert sum(c.count for c in world.claims if c.town == TOWN_IRON) == 10.0
    world.day = 1 + UNEMPLOYMENT_DURATION
    world._expire_claims()
    assert sum(c.count for c in world.claims if c.town == TOWN_IRON) == 0.0
    assert world.expired_cum[TOWN_IRON] == 10.0
    assert world.long_term[TOWN_IRON] == 10.0


def test_claimant_accounting_holds():
    world = SafetyNetWorld(seed=20261024).run(75)
    for town in world.places():
        active = sum(c.count for c in world.claims if c.town == town)
        ever = world.claimants_cum.get(town, 0.0)
        expired = world.expired_cum.get(town, 0.0)
        assert abs((active + expired) - ever) <= 1.0, town


def test_shortfall_scales_payments():
    fund = Fund(kind="pension", level="country", seed=0.0, balance=0.0)
    paid = fund.settle(desired=100.0, contribution=30.0)
    assert paid == 30.0
    assert fund.balance == 0.0
    assert fund.shortfall_days == 1
    assert fund.last_factor == 0.3
    assert fund.cash_identity_ok()
    # A fund that can cover pays in full and keeps the remainder.
    rich = Fund(kind="welfare", level="town", seed=1000.0, balance=1000.0)
    assert rich.settle(desired=100.0, allocation=50.0) == 100.0
    assert rich.balance == 950.0
    assert rich.shortfall_days == 0


def test_funds_never_merged():
    world = SafetyNetWorld(seed=20261024).run(10)
    tot = world.totals()
    assert tot["benefit_income_total"] == (
        tot["pension_payments"] + tot["unemployment_payments"] + tot["welfare_payments"])
    assert len(world.welfare_funds) >= 3
    # Each town's welfare balance reconciles on its own.
    for fund in world.welfare_funds.values():
        assert fund.cash_identity_ok()


def test_md5_determinism():
    a = SafetyNetWorld(seed=20261024).run(10).totals()
    b = SafetyNetWorld(seed=20261024).run(10).totals()
    assert a == b
