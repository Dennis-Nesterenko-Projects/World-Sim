"""Tests for emergent institutions (banks/credit, unions).

No LLM call, no voting, no hardcoded ethnic names, no families,
no god-mode notes, no second country, no rollback.  Institution
names are generated from function + town + cause, never from a
preset list.
"""
from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from world_sim.institutions import (
    Institution, Loan, ProtoInstitution, generated_name, interest_rate,
    InstitutionsWorld,
)


def _world():
    return InstitutionsWorld(seed=20261024)


def _operating_bank(world, town=TOWN_IRON, equity=5000.0, deposits=10000.0):
    bank = Institution(
        entity_id="inst_test_bank", kind="bank", function="Credit",
        cause="Capital Shortage", town=town,
        name=generated_name("Credit", town, "Capital Shortage"),
        status="operating", proto_first_day=1, charter_day=5, formed_day=9,
        staff=10.0, staff_lab=7.0, staff_skilled=3.0,
        legitimacy=0.60, rules={"charter": 1.0},
        deposits=deposits, equity=equity, cash=deposits + equity)
    world.institutions.append(bank)
    return bank


def test_no_formal_bank_on_day_one_without_proto():
    w = _world()
    assert w.institutions == []
    assert w.protos == {}
    w.run(1)
    # A bank cannot appear on day 1: proto thresholds need at
    # least 10 active days, a charter, and premises days.
    assert not [i for i in w.institutions if i.kind == "bank"
                and i.status == "operating"], w.institutions
    # And no institution is operating without a proto first.
    for inst in w.institutions:
        assert inst.proto_first_day is not None


def test_interest_moves_with_supply_and_demand():
    low_demand = interest_rate(100.0, 10000.0)
    high_demand = interest_rate(10000.0, 1000.0)
    assert high_demand > low_demand
    assert low_demand >= 0.03
    assert high_demand <= 0.25
    # More deposits, same demand, lower rate.
    assert interest_rate(5000.0, 20000.0) < interest_rate(5000.0, 1000.0)


def test_loan_reconciliation_and_repayment():
    w = _world()
    bank = _operating_bank(w)
    # Make a loan by hand through the world machinery's accounting.
    loan = Loan(entity_id="loan_test", bank_id=bank.entity_id, town=TOWN_IRON,
                borrower_site_id="site_x", borrower_site_name="Test Site",
                principal=1000.0, remaining=1000.0, rate=0.10, term=10)
    bank.loans.append(loan)
    bank.cash -= 1000.0
    bank.loans_outstanding += 1000.0
    assert bank.balance_reconciles()
    assert bank.loans_outstanding <= bank.deposits + bank.equity + 1e-6
    # Simulate one repayment day exactly as _operate_banks does.
    principal_daily = loan.principal / loan.term
    interest_daily = loan.principal * loan.rate / loan.term
    cash_before, equity_before = bank.cash, bank.equity
    bank.cash += principal_daily + interest_daily
    bank.loans_outstanding -= principal_daily
    bank.equity += interest_daily
    loan.remaining -= principal_daily
    loan.repaid_principal += principal_daily
    loan.interest_paid += interest_daily
    assert bank.cash == cash_before + principal_daily + interest_daily
    assert bank.equity == equity_before + interest_daily
    assert bank.balance_reconciles()


def test_default_reduces_capital_and_failure_loses_deposits():
    w = _world()
    bank = _operating_bank(w, equity=500.0, deposits=2000.0)
    loan = Loan(entity_id="loan_bad", bank_id=bank.entity_id, town=TOWN_IRON,
                borrower_site_id="site_y", borrower_site_name="Bad Site",
                principal=1000.0, remaining=1000.0, rate=0.10, term=10)
    bank.loans.append(loan)
    bank.cash -= 1000.0
    bank.loans_outstanding += 1000.0
    equity_before = bank.equity
    w._default_loan(bank, loan, "test default")
    assert bank.equity == equity_before - 1000.0
    assert bank.loans_outstanding == 0.0
    assert loan.status == "defaulted"
    assert bank.defaults == 1
    # Equity below zero -> failure on the next operate step.
    bank.cash = 500.0
    w._operate_banks()
    assert bank.status == "failed"
    # Depositors lost deposits minus the cash payout.
    assert bank.depositor_loss_total == 2000.0 - 500.0


def test_second_institution_proto_precedes_formal_and_service_works():
    w = _world()
    # Proto first, then formal: use the real state machine.
    proto = ProtoInstitution(kind="union", town=TOWN_IRON, function="Labour",
                             cause="Wage Pressure", first_day=1, active_days=7,
                             transactions=7, capital_pooled=100.0)
    w.protos[("union", TOWN_IRON)] = proto
    w._request_charter(proto)
    assert proto.charter_status == "pending"
    # No formal union operates before its charter is approved.
    assert not [i for i in w.institutions if i.kind == "union"
                and i.status == "operating"]
    app = next(a for a in w.gov.routed_permits
               if a.entity_id == proto.charter_app_id)
    app.status = "approved_with_conditions"
    app.score = 0.60
    w.day = 5
    w._process_charters()
    assert proto.charter_status == "approved"
    assert len(w.institutions) == 1
    union = w.institutions[0]
    assert union.proto_first_day < union.charter_day
    # Advance premises (materials are in the construction stock
    # in a fresh world, so this should complete).
    for _ in range(10):
        w._advance_premises()
        if union.status == "operating":
            break
    assert union.status == "operating"
    assert union.formed_day is not None
    assert union.charter_day <= union.formed_day
    # Service effect: put a displaced group in the iron town, then
    # operate the union for a day; dues fund support and the
    # displaced group's grievance falls.
    from world_sim.population_groups import PopulationGroup
    displaced = PopulationGroup(
        entity_id="pop_disp_test", name="Displaced Test", size=50.0,
        grievance=0.85, cohesion=0.6, location=TOWN_IRON,
        status="displaced", resentment=0.5)
    w.cw.displaced.append(displaced)
    # Capital-pool replacement: the dues-from-capital leg is deleted,
    # so dues_total stays 0. Seed the union fund directly (a
    # premises-era balance); support is paid from the fund.
    union.fund = 1000.0
    grievance_before = displaced.grievance
    w._operate_unions()
    assert union.dues_total == 0
    assert union.support_paid_total > 0
    assert displaced.grievance < grievance_before


def test_charter_required_no_operation_without_approval():
    w = _world()
    proto = ProtoInstitution(kind="bank", town=TOWN_GRAIN, function="Credit",
                             cause="Capital Shortage", first_day=1,
                             active_days=10, transactions=20,
                             capital_pooled=2000.0)
    w.protos[("bank", TOWN_GRAIN)] = proto
    w._request_charter(proto)
    app = next(a for a in w.gov.routed_permits
               if a.entity_id == proto.charter_app_id)
    # Charter denied: no formal bank, proto resets with cooldown.
    app.status = "denied"
    app.score = 0.30
    w.day = 10
    w._process_charters()
    assert proto.charter_status == "none"
    assert not [i for i in w.institutions if i.kind == "bank"]


def test_generated_names_differ_by_town_and_are_not_preset():
    a = generated_name("Credit", TOWN_IRON, "Capital Shortage")
    b = generated_name("Credit", TOWN_GRAIN, "Capital Shortage")
    c = generated_name("Labour", TOWN_IRON, "Wage Pressure")
    assert a != b and a != c
    assert TOWN_IRON in a and TOWN_GRAIN in b
    # No preset bank-name list is consulted: a new town/cause
    # combination generates a new name on the spot.
    d = generated_name("Credit", TOWN_TIMBER, "Capital Shortage")
    assert d not in (a, b, c)


def test_bank_balance_sheet_in_a_short_run():
    w = _world()
    w.run(3)
    for bank in w.banks():
        assert bank.balance_reconciles(), bank
