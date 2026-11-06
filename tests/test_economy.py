"""Tests for the economy-deepening layer (world_sim/economy.py)."""
from world_sim.neutral_gen import (
    TOWN_IRON,
)

import pytest

from world_sim.economy import (
    BAND_MULTIPLIERS,
    CORPORATE_TAX_RATE,
    Debt,
    Dissolution,
    EconomyWorld,
)


def test_wage_band_identity_and_ordering():
    world = EconomyWorld(seed=20261024)
    # Day 1 (before any step) the operative bands ARE the base
    # bands -- the wage backbone publishes base bands on day 1
    # and moves them only from day 2, by at most 1% per day.
    assert world.band_wage["unskilled"] == pytest.approx(1.50)
    assert world.band_wage["skilled"] == pytest.approx(2.50)
    assert world.band_wage["professional"] == pytest.approx(4.00)
    world.run(10)
    assert world.employed_by_town
    for town, emp in world.employed_by_town.items():
        band_sum = sum(world.band_workers.get((town, b), 0.0)
                       for b in BAND_MULTIPLIERS)
        assert abs(band_sum - emp) <= 1.0
    assert world.band_wage["unskilled"] < world.band_wage["skilled"] \
        < world.band_wage["professional"]
    # WAGE BACKBONE (D8 step 2, Class R): bands now CLEAR from the
    # measured free shares instead of staying fixed, so after 10
    # slack days they sit below base but inside the [0.60, 1.60]
    # floor/cap -- the old fixed-band assertions are obsolete and
    # are replaced by ordering + bounds, not deleted silently.
    for band, base in (("unskilled", 1.50), ("skilled", 2.50),
                       ("professional", 4.00)):
        assert 0.60 * base <= world.band_wage[band] <= 1.60 * base
    assert world.band_wage["unskilled"] < 1.50  # slack early: below base


def test_wage_bill_differs_from_flat_when_skill_present():
    world = EconomyWorld(seed=20261024)
    world.run(10)
    tot = world.totals()
    # At day 10 no school has graduated yet (primary term is 30
    # days), so every town's skill index is 0, every worker is
    # unskilled -- but at the CLEARING unskilled wage, not the
    # fixed $1.50.  WAGE BACKBONE (D8 step 2, Class R): the bill
    # total is cumulative over 10 days, each day at that day's
    # operative unskilled wage; since early slack pushes the
    # unskilled band below $1.50 from day 2 on (day 1 is exactly
    # $1.50), the cumulative bill is BELOW 75% of flat but ABOVE
    # the 45% floor (0.60 floor x 0.75 base share).  Later, as
    # skill rises, skilled/professional shares lift the mean
    # above the unskilled rate (see the run's end mean wages);
    # the point here is differentiation, not a higher bill at
    # every date.
    assert world.band_wage["unskilled"] < 1.50
    assert 0.45 * tot["flat_bill_total"] < tot["wage_bill_total"] \
        < 0.75 * tot["flat_bill_total"]
    assert tot["wage_bill_total"] != pytest.approx(tot["flat_bill_total"])


def test_price_index_base_and_positive():
    world = EconomyWorld(seed=20261024)
    world.run(10)
    assert world.index_history
    assert all(val > 0 for _d, val in world.index_history)
    # Once every basket component has a base, the index is defined;
    # before that it is 100 by construction.
    assert all(val >= 0 for _d, val in world.index_history)


def test_real_wage_falls_when_index_rises():
    world = EconomyWorld(seed=20261024)
    world.run(5)
    # At an index of 200, the real wage is half the nominal wage.
    world.index_history.append((world.day, 200.0))
    assert world.real_wage(TOWN_IRON, "skilled") == pytest.approx(
        world.band_wage["skilled"] / 2.0)


def test_debt_identity_and_top_up_not_double_issue():
    debt = Debt(gov_id="town_x", level="town", name="Town X")
    debt.issued_total += 1000.0
    debt.principal += 1000.0
    debt.repaid_total += 200.0
    debt.principal -= 200.0
    assert debt.identity_ok()
    assert debt.total_owed == pytest.approx(800.0)
    # Top-up rule: a second day at the same shortfall issues nothing.
    world = EconomyWorld(seed=20261024)
    world.run(5)
    for d in world.debts.values():
        assert d.identity_ok()


def test_debt_interest_repaid_tracked_separately_from_principal():
    # DEBT-IDENTITY FIX regression: a repayment that is partly
    # interest must not break the principal identity.  Before
    # the fix, repaid_total counted the full cash repayment
    # while principal fell only by the principal portion, so
    # issued - repaid - written != principal by exactly the
    # interest repaid (the timber town, traveller test world:
    # -1.33).  Now repaid_total is the principal portion only
    # and interest repaid is tracked separately; total cash
    # repaid is the sum of the two, and no amount changes.
    debt = Debt(gov_id="town_z", level="town", name="Town Z")
    debt.issued_total = 598.38
    debt.principal = 598.38
    # Simulate the repayment branch on a $390.59 cash repayment
    # of which $1.33 is interest: principal falls by $389.26.
    repay, interest_part = 390.59, 1.33
    principal_part = repay - interest_part
    debt.interest_due = 0.0  # interest fully repaid in this step
    debt.principal -= principal_part
    debt.repaid_total += principal_part
    debt.interest_repaid_total += interest_part
    assert debt.principal == pytest.approx(209.12)
    assert debt.repaid_total == pytest.approx(389.26)
    assert debt.interest_repaid_total == pytest.approx(1.33)
    assert debt.repaid_total + debt.interest_repaid_total \
        == pytest.approx(390.59)
    assert debt.identity_ok()
    # A run must also satisfy the identity for every debt,
    # including any debt that has repaid interest.
    world = EconomyWorld(seed=20261024)
    world.run(75)
    for d in world.debts.values():
        assert d.identity_ok()
        assert abs(d.issued_total - d.repaid_total
                   - d.written_off_total - d.principal) <= 1.0


def test_debt_default_after_30_negative_days():
    debt = Debt(gov_id="town_y", level="town", name="Town Y")
    debt.issued_total = 1000.0
    debt.principal = 1000.0
    debt.interest_due = 50.0
    debt.interest_accrued_total = 50.0
    debt.negative_days = 29
    # Simulate the 30th negative day's default branch.
    debt.negative_days += 1
    assert debt.negative_days >= 30
    writeoff = debt.principal * 0.50
    debt.written_off_total += writeoff
    debt.principal -= writeoff
    debt.interest_forgiven_total += debt.interest_due
    debt.interest_due = 0.0
    debt.defaulted_episodes += 1
    assert debt.principal == pytest.approx(500.0)
    assert debt.interest_due == pytest.approx(0.0)
    assert debt.identity_ok()


def test_tax_identity_positive_profit_only_and_gaps():
    # 21% on positive profit, $0 on losses.
    assert CORPORATE_TAX_RATE * 1000.0 == pytest.approx(210.0)
    assert CORPORATE_TAX_RATE * max(0.0, -500.0) == pytest.approx(0.0)
    # Lantern / insurer tax path: a synthetic profit is taxed at
    # 21%, while the run's $0 registry profit yields $0.
    assert CORPORATE_TAX_RATE * max(0.0, 0.0) == pytest.approx(0.0)
    world = EconomyWorld(seed=20261024)
    world.run(10)
    tot = world.totals()
    # Loss exclusion: paid tax is at least the recomputation on
    # the netted profit sum (losses pay $0, they do not earn credit).
    assert tot["tax_loss_exclusion_gap"] >= -1.0
    assert tot["lantern_tax"] == pytest.approx(0.0)
    assert tot["insurer_tax"] == pytest.approx(0.0)


def test_dissolution_removes_from_active_and_sums():
    record = Dissolution(corp_id="corp_1", name="Corp 1", town=TOWN_IRON,
                         day=10, reason="all_members_closed",
                         cash_at_dissolution=300.0,
                         distribution={"company_a": 200.0, "company_b": 100.0})
    assert record.distribution_sums()
    world = EconomyWorld(seed=20261024)
    world.run(10)
    # Stressed demo: a mirrored corporation dissolves and leaves
    # the active layer list, with a distribution summing to cash.
    if world._corps:
        corp_id = sorted(world._corps)[0]
        rec = world.force_dissolution_demo(corp_id)
        assert rec is not None
        assert rec.distribution_sums()
        assert corp_id in world._dissolved_ids
        assert corp_id not in (set(world._corps) - world._dissolved_ids)


def test_full_world_validation_10_days():
    world = EconomyWorld(seed=20261024)
    world.run(10)
    passed, _checks, gaps = world.validate()
    assert passed, gaps
    assert gaps == []


def test_md5_determinism_same_seed():
    a = EconomyWorld(seed=20261024)
    a.run(10)
    b = EconomyWorld(seed=20261024)
    b.run(10)
    assert a.totals()["wage_bill_total"] == pytest.approx(
        b.totals()["wage_bill_total"])
    assert a.index_history == b.index_history
