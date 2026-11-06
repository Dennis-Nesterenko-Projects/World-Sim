"""Tests for the central bank layer (world_sim/central_bank.py).

Pure-formula tests use exact identities (policy rule,
lending linkage, fund balance, payout cap).  Full-world
tests run only 10 days (the backbone is expensive to
step); a bank failure in the run is not expected, so
failure, payout, loan transfer, and write-off are proved
here with a stressed bank inserted into a world, and
labelled as such.  The institutions policy hook is reset
to its 0.03 baseline after every test that moves it, so
no test leaks a rate into another test.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
)

import pytest

from world_sim.central_bank import (
    BankSnapshot, CBLedger, CentralBankWorld, DepositInsuranceFund,
    is_distressed, lending_rate, policy_rate,
)
from world_sim.housing import Mortgage
from world_sim.institutions import (
    Institution, interest_rate, policy_rate as inst_policy_rate,
    set_policy_rate,
)


@pytest.fixture(autouse=True)
def _reset_policy():
    set_policy_rate(0.03)
    yield
    set_policy_rate(0.03)


def test_policy_rate_baseline_and_drivers():
    assert policy_rate(0.0, 0.0, 0, 0.0) == pytest.approx(0.03)
    # Credit expansion raises policy.
    assert policy_rate(1.0, 0.0, 0, 0.0) == pytest.approx(0.07)
    # Rent deflation does not lower policy below the base
    # through the rent term (max(0, rent_inflation)).
    assert policy_rate(0.0, -0.50, 0, 0.0) == pytest.approx(0.03)
    # Distress eases policy; deficit pressure raises it.
    assert policy_rate(0.0, 0.0, 2, 1.0) == pytest.approx(0.02)
    # Clamps.
    assert policy_rate(10.0, 10.0, 0, 10.0) == pytest.approx(0.12)
    assert policy_rate(0.0, 0.0, 10, 0.0) == pytest.approx(0.01)


def test_lending_rate_linkage_and_institutions_hook():
    # Pure function: policy moves lending 1:1, clamped.
    assert lending_rate(0.05, 0.03) == pytest.approx(0.05)
    assert lending_rate(0.05, 0.08) == pytest.approx(0.10)
    assert lending_rate(0.05, 0.12) == pytest.approx(0.14)
    assert lending_rate(0.29, 0.12) == pytest.approx(0.30)
    # Institutions hook: at baseline the rate is the old
    # supply/demand rate; at a higher policy it rises by
    # exactly the policy spread.
    set_policy_rate(0.03)
    base = interest_rate(1000.0, 1000.0)
    set_policy_rate(0.08)
    moved = interest_rate(1000.0, 1000.0)
    assert moved == pytest.approx(base + 0.05)
    assert inst_policy_rate() == pytest.approx(0.08)


def test_deposit_insurance_premium_and_fund_identity():
    fund = DepositInsuranceFund()
    assert fund.premium_due(2000.0) == pytest.approx(2.0)
    fund.fund += 2.0
    fund.premiums_total += 2.0
    assert fund.balance_reconciles()
    fund.fund -= 1.0
    fund.payouts_total += 1.0
    assert fund.balance_reconciles()


def test_deposit_insurance_payout_cap_and_order():
    fund = DepositInsuranceFund()
    fund.fund = 1000.0
    # One family depositor over the $500 cap, one under it,
    # plus $1,000 of aggregate deposits ($100 depositors).
    result = fund.payout([("fam_a", 800.0), ("fam_b", 200.0)], 1000.0)
    assert result["family_insured"] == pytest.approx(700.0)
    assert result["family_uninsured"] == pytest.approx(300.0)
    assert result["aggregate_insured"] == pytest.approx(1000.0)
    assert result["insured_total"] == pytest.approx(1700.0)
    assert result["uninsured_total"] == pytest.approx(300.0)
    # Fund covers only $1,000 of the $1,700 insured.
    assert result["payout_paid"] == pytest.approx(1000.0)
    assert result["payout_shortfall"] == pytest.approx(700.0)
    assert result["family_paid"] == pytest.approx(700.0)
    assert result["aggregate_paid"] == pytest.approx(300.0)


def test_deposit_insurance_payout_full_when_fund_covers():
    fund = DepositInsuranceFund()
    fund.fund = 5000.0
    result = fund.payout([("fam_a", 800.0)], 1000.0)
    assert result["payout_paid"] == pytest.approx(1500.0)
    assert result["payout_shortfall"] == pytest.approx(0.0)
    assert result["uninsured_total"] == pytest.approx(300.0)


def test_distress_test():
    assert is_distressed(50.0, 1000.0, 5000.0)  # cash below $100
    assert is_distressed(500.0, 200.0, 5000.0)  # equity below $300
    assert is_distressed(500.0, 400.0, 5000.0)  # equity ratio below 10%
    assert not is_distressed(500.0, 1000.0, 5000.0)


def test_central_bank_ledger_identity():
    cb = CBLedger()
    assert cb.balance_reconciles()
    cb.reserves -= 500.0
    cb.loans_outstanding += 500.0
    assert cb.balance_reconciles()
    cb.loans_outstanding += 10.0
    cb.interest_accrued += 10.0
    assert cb.balance_reconciles()
    cb.loans_outstanding -= 100.0
    cb.writeoffs += 100.0
    assert cb.balance_reconciles()


def _bank(entity_id, town, status="operating", cash=1000.0, deposits=2000.0,
          loans=500.0, equity=1500.0, staff=10.0):
    return Institution(
        entity_id=entity_id, kind="bank", function="Credit",
        cause="Capital Shortage", town=town,
        name=f"Test Bank — {town}", status=status,
        cash=cash, deposits=deposits, loans_outstanding=loans,
        equity=equity, staff=staff)


def test_lender_of_last_resort_loan_and_repayment():
    world = CentralBankWorld(seed=20261024)
    # Starting book reconciles: cash 50 + loans 500 =
    # deposits 200 + equity 350.
    bank = _bank("bank_test", TOWN_IRON, cash=50.0, deposits=200.0,
                 loans=500.0, equity=350.0)
    world.inst.institutions.append(bank)
    world.policy_rate_value = 0.06
    world._process_cb_loans()
    # Distressed by cash: loan brings cash to the $500 target.
    assert bank.cash == pytest.approx(500.0)
    assert bank.central_bank_loans == pytest.approx(450.0)
    assert bank.balance_reconciles()
    assert world.cb.balance_reconciles()
    # Repayment: simulate $300 of income (cash and equity
    # both rise, so the book still reconciles), then cash
    # above the $300 floor is repaid (450.00 principal plus
    # 0.075 interest accrued at 6%/360 for a day, so cash
    # falls from 800.00 to 349.925).
    bank.cash += 300.0
    bank.equity += 300.0
    world._process_cb_loans()
    assert bank.cash == pytest.approx(349.925)
    assert world.cb_loans.get("bank_test", 0.0) == pytest.approx(0.0)
    assert world.cb.balance_reconciles()
    assert bank.balance_reconciles()


def test_bank_failure_resolution_payout_transfer_writeoff():
    world = CentralBankWorld(seed=20261024)
    failed = _bank("bank_failed", TOWN_IRON, status="failed",
                   cash=0.0, deposits=2000.0, loans=800.0, equity=-200.0)
    failed.central_bank_loans = 300.0
    survivor = _bank("bank_survivor", TOWN_GRAIN, cash=5000.0,
                     deposits=3000.0, loans=1000.0, equity=3000.0)
    world.inst.institutions.extend([failed, survivor])
    # A proper CB loan on the ledger: reserves fell by the
    # loan when it was made, so the ledger reconciles
    # before the write-off.
    world.cb.reserves = 19700.0
    world.cb.loans_outstanding = 300.0
    world.cb_loans["bank_failed"] = 300.0
    world.dif.fund = 1200.0
    world.dif.premiums_total = 1200.0
    # One active mortgage on the failed bank, affordable by
    # the survivor; one family depositor over the cap.
    mort = Mortgage(entity_id="mort_1", unit_id="unit_1",
                    town=TOWN_IRON, borrower_family_id="fam_1",
                    bank_id="bank_failed", principal=400.0,
                    balance=400.0, rate=0.05, status="active")
    world.housing.mortgages["mort_1"] = mort
    snap = BankSnapshot(
        entity_id="bank_failed", name=failed.name, town=TOWN_IRON,
        status="failed", cash=0.0, deposits=2000.0,
        loans_outstanding=800.0, equity=-200.0,
        central_bank_loans=300.0, staff=10.0, defaults=1,
        family_deposits=[("fam_1", 800.0)])
    res = world._resolve_failed_bank(failed, snap)
    # Family $800 capped at $500; aggregate $1,200 fully
    # insured; fund $1,200 pays family $500 first, then
    # aggregate $700, leaving a $500 shortfall.
    assert res.insured_total == pytest.approx(1700.0)
    assert res.uninsured_total == pytest.approx(300.0)
    assert res.payout_paid == pytest.approx(1200.0)
    assert res.payout_shortfall == pytest.approx(500.0)
    assert res.loans_written_off == pytest.approx(800.0)
    assert res.cb_loan_written_off == pytest.approx(300.0)
    # Mortgage sold to the survivor: survivor cash falls by
    # the balance, loans rise by it, fund recovers it.
    assert mort.bank_id == "bank_survivor"
    assert res.mortgages_transferred == 1
    assert res.mortgages_held == 0
    # Survivor cash: 5000 - 400 purchase = 4600; fund after
    # payout (0) + recovery (400) = 400.
    assert survivor.cash == pytest.approx(4600.0)
    assert survivor.loans_outstanding == pytest.approx(1400.0)
    assert survivor.balance_reconciles()
    assert world.dif.fund == pytest.approx(400.0)
    assert world.dif.balance_reconciles()
    # Failed bank's books are closed to zero and reconcile.
    assert failed.cash == 0.0 and failed.deposits == 0.0
    assert failed.equity == 0.0 and failed.central_bank_loans == 0.0
    assert failed.balance_reconciles()
    assert world.cb.balance_reconciles()


def test_full_world_10_days_validates():
    world = CentralBankWorld(seed=20261024)
    world.run(10)
    passed, _checks, gaps = world.validate()
    assert passed, gaps
    # No bank has formed yet in 10 days, so policy is near
    # baseline and the fund is empty — reported, not filled.
    assert world.dif.fund == pytest.approx(0.0)
    assert len(world.resolutions) == 0
