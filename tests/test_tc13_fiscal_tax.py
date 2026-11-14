"""TC13 fiscal tax: enterprises pay their own tax (gaps-log:15712).

The fiscal-step tax is debited from the taxed enterprise's own
cash and credited to treasuries as the sum of enterprise payments.
No pool funding, no double payment, no double credit.

No LLM call, no voting. Fixture names are entity ids only, never
invented person/place/faction names; towns come from the registry.
"""
import pickle
from types import SimpleNamespace

import pytest

from runners.lane_figures.tax_payment import register as tax_register

from world_sim.companies import (
    CompaniesWorld, Company, CompanyRegistry,
)
from world_sim.construction import COperation
from world_sim.country_registry import FIRST_ENTRY
from world_sim.governments import GovernmentsWorld
from world_sim.neutral_gen import TOWN_IRON


def _first_entry(world):
    return world._registry().entries[FIRST_ENTRY.country_id]


def _world_with_op(cash, margin=2.0, capacity=100.0, kind="enterprise"):
    """GovernmentsWorld with one taxed operation and its company.

    The company registry rides the world's shared cw, exactly as
    CompaniesWorld publishes it on the canonical chain.
    """
    w = GovernmentsWorld(seed=20261024)
    cw = w.unified.cw
    reg = CompanyRegistry()
    cw.company_registry = reg
    comp = Company(entity_id="company_0001", name="company_0001",
                   town=TOWN_IRON, kind="construction",
                   source_id="op_test_1", cash=cash)
    reg.add(comp)
    op = COperation(entity_id="op_test_1", name="op_test_1",
                    town=TOWN_IRON, output="metal", inputs={},
                    capacity=capacity, workforce=0.0, labourers=0.0,
                    skilled=0.0, price=1.0, margin=margin,
                    sector="metal", kind=kind)
    cw.operations[op.entity_id] = op
    return w, cw, reg, comp, op


def _fiscal(w, cw, day=1):
    w.day = day
    w._fiscal_step_country(_first_entry(w), cw)


def _rates(w):
    return w._effective_tax_rates(FIRST_ENTRY.country_id)


def _treasury_revenue(w):
    return {gid: gov.revenue_total for gid, gov in w.governments.items()}


def test_zero_cash_enterprise_pays_nothing_and_treasury_gets_nothing():
    w, cw, _reg, comp, op = _world_with_op(cash=0.0)
    rev_before = _treasury_revenue(w)
    _fiscal(w, cw)
    rows = [r for r in w.tax_payments if r.operation == op.entity_id]
    assert len(rows) == 1
    row = rows[0]
    assert row.tax_due > 0.0
    assert row.tax_paid == 0.0
    assert row.tax_uncollected == row.tax_due
    assert comp.cash == 0.0
    assert comp.tax_paid_total == 0.0
    assert comp.taxes_total == 0.0
    # Treasury credit for the fiscal step is exactly zero.
    for gid, before in rev_before.items():
        assert w.governments[gid].revenue_total == before
    totals = w.tax_payment_totals(day=1)
    assert totals["tax_paid_total"] == 0.0
    assert totals["tax_uncollected_total"] == row.tax_due
    assert totals["tax_payers"] == 0.0


def test_cash_enterprise_pays_in_full_and_treasuries_credited_by_split():
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0)
    rates = _rates(w)
    base = op.capacity * op.margin
    due_country = base * rates["country"]
    due_state = base * rates["state"]
    due_county = base * rates["county"]
    due_town = base * rates[f"town_{TOWN_IRON}"]
    due = due_country + due_state + due_county + due_town
    assert due == 200.0 * 0.11
    rev_before = _treasury_revenue(w)
    _fiscal(w, cw)
    assert comp.cash == 100000.0 - due
    assert comp.taxes_total == due
    assert comp.tax_paid_total == due
    row = [r for r in w.tax_payments if r.operation == op.entity_id][0]
    assert row.tax_due == due
    assert row.tax_paid == due
    assert row.tax_uncollected == 0.0
    assert row.paid_country == due_country
    assert row.paid_state == due_state
    assert row.paid_county == due_county
    assert row.paid_town == due_town
    entry = _first_entry(w)
    assert (w.governments[entry.government_id].revenue_total
            - rev_before[entry.government_id]) == due_country
    assert (w.governments[entry.state_id].revenue_total
            - rev_before[entry.state_id]) == due_state
    assert (w.governments[entry.town_county[TOWN_IRON]].revenue_total
            - rev_before[entry.town_county[TOWN_IRON]]) == due_county
    assert (w.governments[entry.town_government_id(TOWN_IRON)]
            .revenue_total
            - rev_before[entry.town_government_id(TOWN_IRON)]) == due_town
    totals = w.tax_payment_totals(day=1)
    assert totals["tax_paid_total"] == due
    assert totals["tax_payers"] == 1.0


def test_payment_capped_at_cash_with_proportional_split():
    w, cw, _reg, comp, op = _world_with_op(cash=5.0)
    rates = _rates(w)
    base = op.capacity * op.margin
    due = base * (rates["country"] + rates["state"] + rates["county"]
                  + rates[f"town_{TOWN_IRON}"])
    assert due > 5.0
    _fiscal(w, cw)
    assert comp.cash == 0.0
    assert comp.tax_paid_total == 5.0
    row = [r for r in w.tax_payments if r.operation == op.entity_id][0]
    assert row.tax_paid == 5.0
    assert row.tax_uncollected == due - 5.0
    factor = 5.0 / due
    assert row.paid_country == base * rates["country"] * factor
    assert row.paid_state == base * rates["state"] * factor
    assert row.paid_county == base * rates["county"] * factor
    assert row.paid_town == base * rates[f"town_{TOWN_IRON}"] * factor
    # Float split: the four shares sum to the payment within 1e-9
    # (the 5/22 factor does not divide exactly in binary).
    assert abs((row.paid_country + row.paid_state + row.paid_county
                + row.paid_town) - 5.0) <= 1e-9


def test_operation_without_company_recorded_uncollected():
    w = GovernmentsWorld(seed=20261024)
    cw = w.unified.cw
    cw.company_registry = CompanyRegistry()
    op = COperation(entity_id="op_orphan", name="op_orphan",
                    town=TOWN_IRON, output="metal", inputs={},
                    capacity=100.0, workforce=0.0, labourers=0.0,
                    skilled=0.0, price=1.0, margin=2.0,
                    sector="metal")
    cw.operations[op.entity_id] = op
    _fiscal(w, cw)
    row = [r for r in w.tax_payments if r.operation == op.entity_id][0]
    assert row.enterprise == ""
    assert row.tax_due > 0.0
    assert row.tax_paid == 0.0
    assert row.tax_uncollected == row.tax_due


def test_negative_margin_and_generator_operations_owe_zero():
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0, margin=-1.0)
    op2 = COperation(entity_id="op_gen", name="op_gen",
                     town=TOWN_IRON, output="power", inputs={},
                     capacity=100.0, workforce=0.0, labourers=0.0,
                     skilled=0.0, price=1.0, margin=5.0,
                     sector="power", kind="generator")
    cw.operations[op2.entity_id] = op2
    _fiscal(w, cw)
    assert not [r for r in w.tax_payments if r.operation == op.entity_id]
    assert not [r for r in w.tax_payments if r.operation == op2.entity_id]
    assert comp.cash == 100000.0


def test_no_pool_debit_for_tax():
    w, cw, _reg, _comp, _op = _world_with_op(cash=100000.0)
    capital_before = cw.capital
    spent_before = dict(cw.capital_spent_by_country)
    _fiscal(w, cw)
    assert cw.capital == capital_before
    assert dict(cw.capital_spent_by_country) == spent_before


def test_validate_tax_identity_passes_and_tamper_fails():
    w, cw, _reg, _comp, _op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    _passed, _checks, gaps = w.validate()
    assert not [g for g in gaps if "tax" in g.lower()], gaps
    w.tax_payments[0].tax_paid += 1.0
    _passed2, _checks2, gaps2 = w.validate()
    assert [g for g in gaps2 if "tax" in g.lower()], gaps2


def test_checkpoint_round_trip():
    w, cw, _reg, _comp, _op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    blob = pickle.dumps(w)
    w2 = pickle.loads(blob)
    assert len(w2.tax_payments) == len(w.tax_payments)
    for a, b in zip(w.tax_payments, w2.tax_payments):
        assert a == b
    assert w2.fiscal_tax_revenue_by_day == w.fiscal_tax_revenue_by_day
    assert w2.tax_payment_totals(day=1) == w.tax_payment_totals(day=1)
    assert w2.tax_payment_totals(day=2) == w.tax_payment_totals(day=2)


def test_levy_reversal_split_ops_vs_services():
    # Ops flat (reverse_flat_tax=False): the fiscal step already paid
    # it, so no reversal — capital untouched, treasuries keep the
    # full bracket payment.
    w = CompaniesWorld(seed=20261024)
    comp = Company(entity_id="company_0001", name="company_0001",
                   town=TOWN_IRON, kind="construction", cash=10000.0)
    w.registry.add(comp)
    capital_before = w.cw.capital
    rev_before = sum(g.revenue_total for g in w.gov.governments.values())
    w._levy_taxes(comp, 100.0, 0.0, 11.0, reverse_flat_tax=False)
    assert comp.cash == 10000.0 - 21.0
    assert comp.tax_paid_total == 21.0
    assert w.cw.capital == capital_before
    assert (sum(g.revenue_total for g in w.gov.governments.values())
            - rev_before) == 21.0
    # Services flat (default True): the flat is reversed — money
    # back to investment capital, revenue out of treasuries.
    w2 = CompaniesWorld(seed=20261024)
    comp2 = Company(entity_id="company_0001", name="company_0001",
                    town=TOWN_IRON, kind="construction", cash=10000.0)
    w2.registry.add(comp2)
    capital_before2 = w2.cw.capital
    rev_before2 = sum(g.revenue_total for g in w2.gov.governments.values())
    w2._levy_taxes(comp2, 100.0, 0.0, 11.0)
    assert comp2.cash == 10000.0 - 21.0
    assert comp2.tax_paid_total == 21.0
    assert w2.cw.capital == capital_before2 + 11.0
    # Pre-existing _reverse_flat_tax quirk (out of scope, service
    # path unchanged): it applies the 5/3/2/1 rates to the flat
    # amount, so treasuries lose only flat x 0.11 = 1.21 while the
    # full 11.0 returns to capital. Net revenue: 21.0 - 1.21.
    assert (sum(g.revenue_total for g in w2.gov.governments.values())
            - rev_before2) == pytest.approx(21.0 - 11.0 * 0.11)


def _coverage_gaps(w):
    _passed, _checks, gaps = w.validate()
    return [g for g in gaps if "tax coverage" in g]


def _recompute(w, tmp_path):
    ctx = SimpleNamespace(gov=w, tol_trace=1e-6, tampered_tax=None,
                          out=tmp_path)
    return tax_register(ctx)


def test_coverage_census_recorded_per_day_and_matches_rows():
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    assert set(w.tax_census_by_day) == {1, 2}
    for day in (1, 2):
        assert set(w.tax_census_by_day[day]) == {op.entity_id}
        row = [r for r in w.tax_payments if r.day == day][0]
        assert w.tax_census_by_day[day][op.entity_id] == row.tax_due
    assert _coverage_gaps(w) == []
    _passed, _checks, gaps = w.validate()
    assert not [g for g in gaps if "tax" in g.lower()], gaps


def test_coverage_whole_day_deletion_fails_both_readers(tmp_path):
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    w.tax_payments = [r for r in w.tax_payments if r.day != 2]
    gaps = _coverage_gaps(w)
    assert len(gaps) == 2, gaps  # absent op + orphaned credit
    assert any("tax coverage day 2: operation op_test_1" in g
               and "expected due 22.000000" in g for g in gaps), gaps
    assert any("orphaned credit" in g for g in gaps), gaps
    out = _recompute(w, tmp_path)
    assert out["figures"]["gov_tax_validation_passed"] is False
    assert out["report"]["tax_payment"]["tax_coverage_gaps"] == 2
    assert any("op_test_1" in g
               for g in out["report"]["tax_payment"]["tax_coverage_gap_list"])


def test_coverage_row_plus_credit_deletion_fails(tmp_path):
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = [r for r in w.tax_payments if r.day == 2][0]
    w.tax_payments = [r for r in w.tax_payments if r is not victim]
    rev = w.fiscal_tax_revenue_by_day[2]
    rev["country"] -= victim.paid_country
    rev["state"] -= victim.paid_state
    rev["county"] -= victim.paid_county
    rev["town"] -= victim.paid_town
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps  # absent op only; no orphaned credit
    assert "tax coverage day 2: operation op_test_1" in gaps[0]
    assert "expected due 22.000000" in gaps[0]
    # The paid-vs-credited identity stays silent: paid == credited.
    _passed, _checks, all_gaps = w.validate()
    assert not [g for g in all_gaps
                if "tax paid" in g and "treasury fiscal credit" in g], all_gaps
    out = _recompute(w, tmp_path)
    assert out["figures"]["gov_tax_validation_passed"] is False
    assert out["report"]["tax_payment"]["tax_coverage_gaps"] == 1


def test_coverage_post_pickle_whole_day_deletion_fails():
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    blob = pickle.dumps(w)
    w2 = pickle.loads(blob)
    assert w2.tax_census_by_day == w.tax_census_by_day
    w2.tax_payments = [r for r in w2.tax_payments if r.day != 1]
    gaps = _coverage_gaps(w2)
    assert len(gaps) == 2, gaps
    assert any("tax coverage day 1: operation op_test_1" in g for g in gaps)


def test_coverage_orphaned_credit_predicate():
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    # Zero-credit day with no rows: not an orphaned credit.
    w.fiscal_tax_revenue_by_day[99] = {"country": 0.0, "state": 0.0,
                                       "county": 0.0, "town": 0.0}
    assert _coverage_gaps(w) == []
    # Nonzero credit with no rows: orphaned credit, named.
    w.fiscal_tax_revenue_by_day[98] = {"country": 66.0, "state": 0.0,
                                       "county": 0.0, "town": 0.0}
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert "tax coverage day 98" in gaps[0]
    assert "orphaned credit" in gaps[0]
    assert "66.000000" in gaps[0]


def test_coverage_zero_cash_and_excluded_kinds_pass():
    w, cw, _reg, comp, op = _world_with_op(cash=0.0)
    op2 = COperation(entity_id="op_gen", name="op_gen",
                     town=TOWN_IRON, output="power", inputs={},
                     capacity=100.0, workforce=0.0, labourers=0.0,
                     skilled=0.0, price=1.0, margin=5.0,
                     sector="power", kind="generator")
    cw.operations[op2.entity_id] = op2
    op3 = COperation(entity_id="op_neg", name="op_neg",
                     town=TOWN_IRON, output="metal", inputs={},
                     capacity=100.0, workforce=0.0, labourers=0.0,
                     skilled=0.0, price=1.0, margin=-1.0,
                     sector="metal")
    cw.operations[op3.entity_id] = op3
    _fiscal(w, cw, day=1)
    assert set(w.tax_census_by_day[1]) == {op.entity_id}
    assert _coverage_gaps(w) == []
    _passed, _checks, gaps = w.validate()
    assert not [g for g in gaps if "tax" in g.lower()], gaps


def test_coverage_a9_single_row_deletion_still_caught():
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0)
    op2 = COperation(entity_id="op_test_2", name="op_test_2",
                     town=TOWN_IRON, output="metal", inputs={},
                     capacity=100.0, workforce=0.0, labourers=0.0,
                     skilled=0.0, price=1.0, margin=2.0,
                     sector="metal")
    cw.operations[op2.entity_id] = op2
    # company_for_source(op) keys on source_id: op2 needs its own
    # company or it owes 22.0 but pays 0.0 (no cash).
    comp2 = Company(entity_id="company_0002", name="company_0002",
                    town=TOWN_IRON, kind="construction",
                    source_id="op_test_2", cash=100000.0)
    _reg.add(comp2)
    _fiscal(w, cw, day=1)
    assert len([r for r in w.tax_payments if r.day == 1]) == 2
    victim = [r for r in w.tax_payments if r.operation == "op_test_2"][0]
    w.tax_payments = [r for r in w.tax_payments if r is not victim]
    _passed, _checks, gaps = w.validate()
    assert any("tax paid 22.000000 != treasury fiscal credit 44.000000" in g
               for g in gaps), gaps


def test_coverage_census_survives_checkpoint():
    w, cw, _reg, _comp, _op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    blob = pickle.dumps(w)
    w2 = pickle.loads(blob)
    assert w2.tax_census_by_day == w.tax_census_by_day
    assert w2.tax_payment_totals(day=1) == w.tax_payment_totals(day=1)
    assert w2.tax_payment_totals(day=2) == w.tax_payment_totals(day=2)
    assert _coverage_gaps(w2) == []


def test_coverage_tamper_tax_still_caught_and_coverage_clean():
    w, cw, _reg, _comp, _op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    w.tax_payments[0].tax_paid += 1.0
    _passed, _checks, gaps = w.validate()
    assert [g for g in gaps if "tax" in g.lower()], gaps
    assert _coverage_gaps(w) == []


def test_coverage_recomputation_clean(tmp_path):
    w, cw, _reg, _comp, _op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    out = _recompute(w, tmp_path)
    assert out["figures"]["gov_tax_validation_passed"] is True
    assert out["report"]["tax_payment"]["tax_coverage_gaps"] == 0
    assert out["report"]["tax_payment"]["tax_coverage_gap_list"] == []
    assert out["figures"]["gov_tax_validation_gaps"] == []


def test_coverage_recomputation_row_plus_credit_deletion(tmp_path):
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = [r for r in w.tax_payments if r.day == 2][0]
    w.tax_payments = [r for r in w.tax_payments if r is not victim]
    rev = w.fiscal_tax_revenue_by_day[2]
    rev["country"] -= victim.paid_country
    rev["state"] -= victim.paid_state
    rev["county"] -= victim.paid_county
    rev["town"] -= victim.paid_town
    out = _recompute(w, tmp_path)
    assert out["figures"]["gov_tax_validation_passed"] is False
    assert out["report"]["tax_payment"]["tax_coverage_gaps"] == 1
    assert "op_test_1" in out["report"]["tax_payment"]["tax_coverage_gap_list"][0]
def _recompute_gaps(w, tmp_path):
    out = _recompute(w, tmp_path)
    return out["report"]["tax_payment"]["tax_coverage_gap_list"]


def _victim_row(w, day=2):
    return [r for r in w.tax_payments if r.day == day][0]


def _strip_credit(w, victim, day=2):
    rev = w.fiscal_tax_revenue_by_day[day]
    rev["country"] -= victim.paid_country
    rev["state"] -= victim.paid_state
    rev["county"] -= victim.paid_county
    rev["town"] -= victim.paid_town


def test_coverage_fix_ledger_recorded_per_company_day_and_matches_rows():
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    assert w.tax_fiscal_paid_by_company_day == {
        1: {"company_0001": 22.0}, 2: {"company_0001": 22.0}}
    for day in (1, 2):
        rows_paid = sum(r.tax_paid for r in w.tax_payments
                        if r.day == day and r.enterprise == "company_0001")
        assert rows_paid == w.tax_fiscal_paid_by_company_day[day][
            "company_0001"]
    assert _coverage_gaps(w) == []
    _passed, _checks, gaps = w.validate()
    assert not [g for g in gaps if "tax" in g.lower()], gaps


def test_coverage_fix_triple_delete_fails_both_readers(tmp_path):
    # Red-team verbatim triple-delete, fixture scale: row + census +
    # credit shares deleted, op_test_1 day 2, due/paid 22.0. The
    # absent-op check cannot fire (census gone) and the orphaned
    # credit cannot fire (credit removed) — only the (b) ledger
    # anchor sees it.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    w.tax_payments = [r for r in w.tax_payments if r is not victim]
    del w.tax_census_by_day[2]
    _strip_credit(w, victim)
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 2: company company_0001 fiscal paid "
            "ledger 22.000000 != tax rows paid 0.000000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_coverage_fix_due_forge_row_consistent_fails_both_readers(
        tmp_path):
    # Row due 22.0 -> 32.0, uncollected 0.0 -> 10.0: the row identity
    # (due == paid + uncollected) still holds, so only (a) fires.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.tax_due = 32.0
    victim.tax_uncollected = 10.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 2: operation op_test_1 census due "
            "22.000000 != tax row due 32.000000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_coverage_fix_due_forge_row_consistent_neg_fails_both_readers(
        tmp_path):
    # Row due 22.0 -> 17.0, uncollected 0.0 -> -5.0: (a) fires at
    # gap 5.00 and (a2) fires at -5.00.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.tax_due = 17.0
    victim.tax_uncollected = -5.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 2, gaps
    assert any("census due 22.000000 != tax row due 17.000000" in g
               for g in gaps), gaps
    assert any("tax_uncollected -5.000000 < 0" in g for g in gaps), gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_coverage_fix_due_forge_census_fails_both_readers(tmp_path):
    # Census due 22.0 -> 32.0, row untouched: (a) fires at gap 10.00.
    # Record-only forgery, hides no money — closing test per the
    # panel's Q1(d) correction.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    w.tax_census_by_day[2]["op_test_1"] = 32.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 2: operation op_test_1 census due "
            "32.000000 != tax row due 22.000000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_coverage_fix_both_consistent_neg_fails_via_uncollected(
        tmp_path):
    # Row + census due 22.0 -> 17.0, uncollected 0.0 -> -5.0: (a)
    # passes (equal), (a2) fires at -5.00.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.tax_due = 17.0
    victim.tax_uncollected = -5.0
    w.tax_census_by_day[2]["op_test_1"] = 17.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert "tax_uncollected -5.000000 < 0" in gaps[0]
    assert _recompute_gaps(w, tmp_path) == gaps


def test_coverage_fix_ledger_survives_checkpoint():
    w, cw, _reg, _comp, _op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    blob = pickle.dumps(w)
    w2 = pickle.loads(blob)
    assert (w2.tax_fiscal_paid_by_company_day
            == w.tax_fiscal_paid_by_company_day)
    assert _coverage_gaps(w2) == []


def test_coverage_fix_ledger_entry_deletion_fails_both_readers(tmp_path):
    # Deleting only the ledger entry: the forward anchor loop
    # cannot see the missing key, so the reverse direction fires.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    del w.tax_fiscal_paid_by_company_day[2]
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 2: company company_0001 tax rows paid "
            "22.000000 with no fiscal paid ledger entry") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_coverage_fix_sub_tol_orphan_boundary(tmp_path):
    # Panel Q2 boundary test (NOT a closing test): rows + census +
    # ledger deleted, credit residue left. 5e-7 escapes the
    # orphaned-credit gate (TOL 1e-6 fixed); 2e-6 is caught.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    w.tax_payments = [r for r in w.tax_payments if r is not victim]
    del w.tax_census_by_day[2]
    del w.tax_fiscal_paid_by_company_day[2]
    w.fiscal_tax_revenue_by_day[2] = {"country": 5e-7, "state": 0.0,
                                      "county": 0.0, "town": 0.0}
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []
    w.fiscal_tax_revenue_by_day[2] = {"country": 2e-6, "state": 0.0,
                                      "county": 0.0, "town": 0.0}
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert "orphaned credit" in gaps[0] and "0.000002" in gaps[0]
    assert _recompute_gaps(w, tmp_path) == gaps


def test_coverage_fix_both_consistent_pos_escapes_ceiling(tmp_path):
    # Panel Q5 ceiling (NOT a closing test): row + census due
    # 22.0 -> 32.0, uncollected 0.0 -> 10.0. (a) passes (equal),
    # (a2) passes (uncollected >= 0), (b) passes (paid unchanged).
    # H4-class consistent multi-record forgery; stays open.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.tax_due = 32.0
    victim.tax_uncollected = 10.0
    w.tax_census_by_day[2]["op_test_1"] = 32.0
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []
def test_coverage_fix_ledger_silent_when_census_vouches(tmp_path):
    # The (b) anchor fires only where the census cannot see the
    # deletion. Row + credit deleted, census kept: the absent-op
    # rule fires alone (1 gap); the ledger stays silent, so
    # R-COVERAGE (b) keeps its count of 1.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    w.tax_payments = [r for r in w.tax_payments if r is not victim]
    _strip_credit(w, victim)
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert "in taxable census but no tax row" in gaps[0]
    assert "fiscal paid ledger" not in gaps[0]
    assert _recompute_gaps(w, tmp_path) == gaps
