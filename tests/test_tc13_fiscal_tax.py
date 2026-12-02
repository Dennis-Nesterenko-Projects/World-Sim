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
from world_sim.country_registry import FIRST_ENTRY, \
    generate_second_entry
from world_sim.governments import GovernmentsWorld, TaxPayment
from world_sim.neutral_gen import TOWN_IRON, TOWN_TIMBER


def _first_entry(world):
    return world._registry().entries[FIRST_ENTRY.country_id]


def _seed_prior_day(cw, op, netted, day=0, margin_due=None,
                    output_basis="capacity", true_up=""):
    """Booking row for (op, day) with the given netted margin.

    Mirrors CompaniesWorld._merge_day's booking row shape. The
    fiscal step reads only rows with day == self.day - 1 and
    true_up == "" (:23646 base (c)).
    """
    rows = getattr(cw, "spot_margin_rows", None)
    if rows is None:
        rows = cw.spot_margin_rows = []
    rows.append({"day": int(day), "operation_id": op.entity_id,
                 "town": op.town, "output_basis": output_basis,
                 "margin_rate": op.margin,
                 "margin_due": (netted if margin_due is None
                                else margin_due),
                 "sold_qty": 0.0, "margin_on_sold": 0.0,
                 "margin_paid_to_company": float(netted),
                 "true_up": true_up,
                 "contract_sold_qty": 0.0, "distributor_sold_qty": 0.0,
                 "distributor_2b_qty": 0.0})


def _seed_actual_record(cw, op, actual, day=0, margin_rate=None, country=""):
    # New-data lane: seed the independent actual-output record the
    # way _merge_day writes it at booking -- one entry per booking
    # row, (day, op) -> (actual, margin_rate snapshotted at booking).
    # country resolves from the registry when not given.
    if margin_rate is None:
        margin_rate = op.margin
    if not country:
        country = ""
    rec = getattr(cw, "actual_output_by_day", None)
    if rec is None:
        rec = cw.actual_output_by_day = {}
    rec.setdefault(int(day), {})[op.entity_id] = {
        "actual": float(actual), "margin_rate": float(margin_rate),
        "town": str(op.town), "country": str(country)}


def _world_with_op(cash, margin=2.0, capacity=100.0, kind="enterprise",
                   countries=None, output="metal", actual=None,
                   output_basis="capacity"):
    """GovernmentsWorld with one taxed operation and its company.

    The company registry rides the world's shared cw, exactly as
    CompaniesWorld publishes it on the canonical chain.
    """
    w = GovernmentsWorld(seed=20261024, countries=countries)
    cw = w.unified.cw
    reg = CompanyRegistry()
    cw.company_registry = reg
    comp = Company(entity_id="company_0001", name="company_0001",
                   town=TOWN_IRON, kind="construction",
                   source_id="op_test_1", cash=cash)
    reg.add(comp)
    op = COperation(entity_id="op_test_1", name="op_test_1",
                    town=TOWN_IRON, output=output, inputs={},
                    capacity=capacity, workforce=0.0, labourers=0.0,
                    skilled=0.0, price=1.0, margin=margin,
                    sector=output, kind=kind)
    cw.operations[op.entity_id] = op
    # :23646 base (c): the flat base is the op's prior-day netted
    # margin, so the fixture seeds prior-day booking rows at full
    # margin (sold 0) for days 0 and 1. Day-1 dues read the day-0
    # row, day-2 dues the day-1 row, so the legacy due assertions
    # (22.0 = 200.0 x 0.11) keep their values. The new closing
    # tests below control the rows explicitly instead.
    _seed_prior_day(cw, op, capacity * margin, day=0,
                    output_basis=output_basis)
    _seed_prior_day(cw, op, capacity * margin, day=1,
                    output_basis=output_basis)
    if output in ("grain", "food"):
        # _merge_day books grain/food ops on food_actual_prev.
        cw.food_actual_prev = {op.entity_id: float(actual if actual is not None
                                                   else capacity)}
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
    # :23646 base (c): seed the prior-day booking row at full margin
    # so the orphan op owes 22.0 (else its base is 0.0 with no rows).
    _seed_prior_day(cw, op, 200.0, day=0)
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
    # Capital-pool replacement: the fiscal step must not move the
    # sponsor record (no SponsorDecision row, no paid-amount change).
    w, cw, _reg, _comp, _op = _world_with_op(cash=100000.0)
    rows_before = len(cw.sponsor_decisions)
    paid_before = sum(float(r.amount) for r in cw.sponsor_decisions
                      if r.decision_kind in ("daily", "seed", "premises",
                                             "subsidy", "topup"))
    _fiscal(w, cw)
    assert len(cw.sponsor_decisions) == rows_before
    paid_after = sum(float(r.amount) for r in cw.sponsor_decisions
                     if r.decision_kind in ("daily", "seed", "premises",
                                            "subsidy", "topup"))
    assert paid_after == paid_before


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
    # Capital-pool replacement: _reverse_flat_tax is DELETED with
    # the pool. Both paths now behave the same: the bracket tax is
    # paid, the flat stays in the treasuries that paid it (no
    # reversal, no pool leg). The reverse_flat_tax kwarg is gone.
    w = CompaniesWorld(seed=20261024)
    comp = Company(entity_id="company_0001", name="company_0001",
                   town=TOWN_IRON, kind="construction", cash=10000.0)
    w.registry.add(comp)
    rev_before = sum(g.revenue_total for g in w.gov.governments.values())
    w._levy_taxes(comp, 100.0, 0.0, 11.0)
    assert comp.cash == 10000.0 - 21.0
    assert comp.tax_paid_total == 21.0
    assert (sum(g.revenue_total for g in w.gov.governments.values())
            - rev_before) == 21.0
    # Services path (same call shape): identical, no reversal.
    w2 = CompaniesWorld(seed=20261024)
    comp2 = Company(entity_id="company_0001", name="company_0001",
                    town=TOWN_IRON, kind="construction", cash=10000.0)
    w2.registry.add(comp2)
    rev_before2 = sum(g.revenue_total for g in w2.gov.governments.values())
    w2._levy_taxes(comp2, 100.0, 0.0, 11.0)
    assert comp2.cash == 10000.0 - 21.0
    assert comp2.tax_paid_total == 21.0
    assert (sum(g.revenue_total for g in w2.gov.governments.values())
            - rev_before2) == 21.0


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
    # :23646 base (c): seed op2's prior-day booking row at full
    # margin so it owes 22.0 like op_test_1 (else its base is 0.0).
    _seed_prior_day(cw, op2, 200.0, day=0)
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


def test_coverage_tamper_tax_still_caught_and_coverage_clean(tmp_path):
    w, cw, _reg, _comp, _op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    w.tax_payments[0].tax_paid += 1.0
    _passed, _checks, gaps = w.validate()
    assert [g for g in gaps if "tax" in g.lower()], gaps
    # :23639 fix (panel 3835-3881 Q2): the tamper changes a row's paid
    # amount on a vouched pair with rows present, so the (b) anchor
    # now fires too -- the ledger (22.0) genuinely disagrees with the
    # tampered rows (23.0). The old `== []` expectation encoded the
    # pre-fix scoping where (b) stayed silent on vouched pairs.
    assert _coverage_gaps(w) == [
        "tax coverage day 1: company company_0001 fiscal paid "
        "ledger 22.000000 != tax rows paid 23.000000"]
    assert _recompute_gaps(w, tmp_path) == _coverage_gaps(w)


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
    # (due == paid + uncollected) still holds, so (a) fires -- and
    # :23646 §3.1 fires too (row due 32.0 vs spot-expected 22.0).
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.tax_due = 32.0
    victim.tax_uncollected = 10.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 2, gaps
    assert ("tax coverage day 2: operation op_test_1 census due "
            "22.000000 != tax row due 32.000000") in gaps
    assert ("tax coverage day 2: operation op_test_1 flat due 32.000000 "
            "!= 0.11 x prior-day netted 22.000000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_coverage_fix_due_forge_row_consistent_neg_fails_both_readers(
        tmp_path):
    # Row due 22.0 -> 17.0, uncollected 0.0 -> -5.0: (a) fires at
    # gap 5.00 and (a2) fires at -5.00; :23646 §3.1 fires too
    # (row due 17.0 vs spot-expected 22.0).
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.tax_due = 17.0
    victim.tax_uncollected = -5.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 3, gaps
    assert any("census due 22.000000 != tax row due 17.000000" in g
               for g in gaps), gaps
    assert any("tax_uncollected -5.000000 < 0" in g for g in gaps), gaps
    assert any("flat due 17.000000 != 0.11 x prior-day netted 22.000000"
               in g for g in gaps), gaps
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
    # passes (equal), (a2) fires at -5.00; :23646 §3.1 fires too
    # (row due 17.0 vs spot-expected 22.0).
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.tax_due = 17.0
    victim.tax_uncollected = -5.0
    w.tax_census_by_day[2]["op_test_1"] = 17.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 2, gaps
    assert "tax_uncollected -5.000000 < 0" in gaps[0]
    assert ("tax coverage day 2: operation op_test_1 flat due 17.000000 "
            "!= 0.11 x prior-day netted 22.000000") in gaps[1]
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


def test_coverage_fix_both_consistent_pos_caught_by_due_vs_spot(tmp_path):
    # Was a panel Q5 ceiling (row + census due 22.0 -> 32.0,
    # uncollected 0.0 -> 10.0: (a), (a2), (b) all pass). :23646 fix
    # panel 3900-3940 Q3 NARROWS it: the post-hoc variant is NO
    # LONGER a ceiling -- base (c) voids the "no per-day store"
    # premise, and §3.1 catches it at 10.00. Live-input variants
    # (DELETE-live, SPOT-DUE-DOWN-ACTUAL-live) join the ceilings list
    # instead; they are not tested here.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.tax_due = 32.0
    victim.tax_uncollected = 10.0
    w.tax_census_by_day[2]["op_test_1"] = 32.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 2: operation op_test_1 flat due 32.000000 "
            "!= 0.11 x prior-day netted 22.000000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps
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


def _per_level_gaps(w):
    _passed, _checks, gaps = w.validate()
    return [g for g in gaps if ": tax paid_" in g]


def _row_internal_gaps(w):
    _passed, _checks, gaps = w.validate()
    return [g for g in gaps
            if "paid_country + paid_state + paid_county + paid_town" in g]


def _per_level_recompute(w, tmp_path):
    out = _recompute(w, tmp_path)
    return out["report"]["tax_payment"]["tax_per_level_gap_list"]


def _row_internal_recompute(w, tmp_path):
    out = _recompute(w, tmp_path)
    return [g for g in out["report"]["tax_payment"]["tax_per_level_gap_list"]
            if "paid_country + paid_state + paid_county + paid_town" in g]


def test_per_level_clean_no_gaps_and_figures_zero(tmp_path):
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    _passed, _checks, gaps = w.validate()
    assert not [g for g in gaps if "tax" in g.lower()], gaps
    out = _recompute(w, tmp_path)
    assert out["figures"]["gov_tax_validation_passed"] is True
    rep = out["report"]["tax_payment"]
    assert rep["tax_per_level_gaps"] == 0
    assert rep["tax_per_level_worst_gap"] == 0.0
    assert rep["tax_per_level_gap_list"] == []


@pytest.mark.parametrize("level,field", [
    ("country", "paid_country"), ("state", "paid_state"),
    ("county", "paid_county"), ("town", "paid_town"),
])
def test_per_level_each_field_forgery_fails_both_readers(
        tmp_path, level, field):
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    before = getattr(victim, field)
    setattr(victim, field, before + 1.0)
    gaps = _per_level_gaps(w)
    assert len(gaps) == 1, gaps  # only the mutated level fires
    assert f"day 2: tax {field}" in gaps[0], gaps
    assert f"{before + 1.0:.6f}" in gaps[0], gaps
    assert f"treasury fiscal credit {level} {before:.6f}" in gaps[0], gaps
    assert len(_row_internal_gaps(w)) == 1, gaps  # split sum off by 1.0
    rgaps = _per_level_recompute(w, tmp_path)
    assert len(rgaps) == 2, rgaps  # per-level + row-internal, same texts
    assert gaps[0] in rgaps
    out = _recompute(w, tmp_path)
    assert out["figures"]["gov_tax_validation_passed"] is False


def test_per_level_row_internal_only_forgery(tmp_path):
    # Compensating two-row forgery: move 1.0 of paid_country from
    # one row to another on the same day, credit dict untouched.
    # Per-level sums and the total are unchanged, so check (1)
    # passes; only the per-row split identity (2) can catch it.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    op2 = COperation(entity_id="op_test_2", name="op_test_2",
                     town=TOWN_IRON, output="metal", inputs={},
                     capacity=100.0, workforce=0.0, labourers=0.0,
                     skilled=0.0, price=1.0, margin=2.0,
                     sector="metal")
    cw.operations[op2.entity_id] = op2
    comp2 = Company(entity_id="company_0002", name="company_0002",
                    town=TOWN_IRON, kind="construction",
                    source_id="op_test_2", cash=100000.0)
    _reg.add(comp2)
    # :23646 base (c): seed op2's prior-day booking rows at full
    # margin so both rows carry 22.0 (else op2's base is 0.0 and
    # the forgery moves paid between a 22.0 row and a 0.0 row).
    _seed_prior_day(cw, op2, 200.0, day=0)
    _seed_prior_day(cw, op2, 200.0, day=1)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    rows = [r for r in w.tax_payments if r.day == 2]
    assert len(rows) == 2
    rows[0].paid_country += 1.0
    rows[1].paid_country -= 1.0
    assert _per_level_gaps(w) == []  # (1) passes: sums unchanged
    ri = _row_internal_gaps(w)
    assert len(ri) == 2, ri  # both rows' splits off by 1.0
    assert all("op_test_" in g for g in ri), ri
    rri = _row_internal_recompute(w, tmp_path)
    assert len(rri) == 2, rri
    assert _per_level_recompute(w, tmp_path) == rri
    out = _recompute(w, tmp_path)
    assert out["figures"]["gov_tax_validation_passed"] is False


def test_per_level_zero_cash_and_no_company_pass():
    w, cw, _reg, _comp, op = _world_with_op(cash=0.0)
    op2 = COperation(entity_id="op_orphan", name="op_orphan",
                     town=TOWN_IRON, output="metal", inputs={},
                     capacity=100.0, workforce=0.0, labourers=0.0,
                     skilled=0.0, price=1.0, margin=2.0,
                     sector="metal")
    cw.operations[op2.entity_id] = op2
    # :23646 base (c): seed op2's prior-day booking row at full
    # margin so the orphan op owes 22.0 and pays 0.0 (else its
    # due is 0.0 and the no-company path is untested).
    _seed_prior_day(cw, op2, 200.0, day=0)
    _fiscal(w, cw, day=1)
    rows = [r for r in w.tax_payments if r.day == 1]
    assert len(rows) == 2
    for r in rows:
        assert r.tax_paid == 0.0
        assert (r.paid_country + r.paid_state + r.paid_county
                + r.paid_town) == 0.0
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    _passed, _checks, gaps = w.validate()
    assert not [g for g in gaps if "tax" in g.lower()], gaps


def test_per_level_csv_carries_split_columns(tmp_path):
    import csv
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    out = _recompute(w, tmp_path)
    assert out["figures"]["gov_tax_validation_passed"] is True
    with open(tmp_path / "TaxPayments.csv") as fh:
        rd = csv.reader(fh)
        header = next(rd)
        first = next(rd)
    assert header == ["day", "enterprise", "operation", "town", "country",
                      "tax_due", "tax_paid", "tax_uncollected",
                      "paid_country", "paid_state", "paid_county",
                      "paid_town"], header
    row = [r for r in w.tax_payments if r.day == 1][0]
    assert first[8] == repr(float(row.paid_country))
    assert first[9] == repr(float(row.paid_state))
    assert first[10] == repr(float(row.paid_county))
    assert first[11] == repr(float(row.paid_town))


def test_per_level_a8_credit_tamper_still_caught(tmp_path):
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    w.fiscal_tax_revenue_by_day[1]["town"] += 1.0
    _passed, _checks, gaps = w.validate()
    assert any("tax paid 22.000000 != treasury fiscal credit 23.000000" in g
               for g in gaps), gaps  # total gap, unchanged
    # The new check adds its own gap for the same tamper (town level
    # off by 1.0); that is expected, not a second failure mode.
    assert len(_per_level_gaps(w)) == 1, gaps
    assert "tax paid_town" in _per_level_gaps(w)[0], gaps
    out = _recompute(w, tmp_path)
    assert out["figures"]["gov_tax_validation_passed"] is False


def test_per_level_coverage_counts_preserved(tmp_path):
    # Whole-day deletion: the coverage reader keeps its 16/1/16
    # shape (here 2: absent op + orphaned credit); the per-level
    # check fires on days with rows only, so it adds nothing.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    w.tax_payments = [r for r in w.tax_payments if r.day != 2]
    assert len(_coverage_gaps(w)) == 2, _coverage_gaps(w)
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    out = _recompute(w, tmp_path)
    rep = out["report"]["tax_payment"]
    assert rep["tax_coverage_gaps"] == 2
    assert rep["tax_per_level_gaps"] == 0
    assert out["figures"]["gov_tax_validation_passed"] is False


def test_fix_row_total_credit_neg_fails_both_readers(tmp_path):
    # :23639 fix, panel 3835-3881 Q3(1): vouched-pair paid forgery.
    # Row paid_country -1.0, tax_paid -1.0, uncollected +1.0, credit
    # country -1.0. Due identity holds (22.0 == 21.0 + 1.0), (a2)
    # passes (uncollected +1.0 >= 0), per-level sums match the forged
    # credit -- only the (b) anchor can fire, and only once it is
    # conditioned on rows-present.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.paid_country -= 1.0
    victim.tax_paid -= 1.0
    victim.tax_uncollected += 1.0
    w.fiscal_tax_revenue_by_day[2]["country"] -= 1.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 2: company company_0001 fiscal paid "
            "ledger 22.000000 != tax rows paid 21.000000") in gaps
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix_row_total_credit_pos_partial_fails_both_readers(tmp_path):
    # :23639 fix, panel Q3(2): partially-paid row, positive
    # direction. Cash 5.0 of due 22.0 paid; forge paid +1.0,
    # uncollected -1.0, credit country +1.0, paid_country +1.0. The
    # uncollected headroom (17.0 -> 16.0) absorbs the -1.0 and stays
    # >= 0, so only (b) can fire.
    w, cw, _reg, _comp, op = _world_with_op(cash=5.0)
    _fiscal(w, cw, day=1)
    victim = _victim_row(w, day=1)
    victim.paid_country += 1.0
    victim.tax_paid += 1.0
    victim.tax_uncollected -= 1.0
    w.fiscal_tax_revenue_by_day[1]["country"] += 1.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 1: company company_0001 fiscal paid "
            "ledger 5.000000 != tax rows paid 6.000000") in gaps
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix_row_total_credit_neg_enterprise_blank_fails_both_readers(
        tmp_path):
    # :23639 fix, panel Q3(3): same NEG forgery as (1) with the row's
    # enterprise blanked. The row still exists, so rows-present is
    # true and (b) must compare -- against a per-company sum of 0.0,
    # because the blanked row contributes nothing to it. An
    # enterprise-keyed rows-present test would read rows-absent here
    # and let the forgery escape.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.paid_country -= 1.0
    victim.tax_paid -= 1.0
    victim.tax_uncollected += 1.0
    w.fiscal_tax_revenue_by_day[2]["country"] -= 1.0
    victim.enterprise = None
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 2: company company_0001 fiscal paid "
            "ledger 22.000000 != tax rows paid 0.000000") in gaps
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == gaps


def test_flat_base_is_prior_day_netted_margin(tmp_path):
    # :23646, panel 3883-3899 Q1 base (c): the flat base is the op's
    # prior-day netted margin, not capacity x margin. Capacity 100
    # x margin 2.0 = 200.0 would owe 22.0; the seeded prior-day
    # netted margin is 150.0, so due is 16.5. Both readers agree.
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0)
    cw.spot_margin_rows = []
    _seed_prior_day(cw, op, 150.0, day=1)
    _fiscal(w, cw, day=2)
    row = [r for r in w.tax_payments if r.operation == op.entity_id][0]
    assert row.tax_due == pytest.approx(150.0 * 0.11)
    assert row.tax_paid == pytest.approx(150.0 * 0.11)
    assert row.tax_uncollected == pytest.approx(0.0)
    assert comp.tax_paid_total == pytest.approx(150.0 * 0.11)
    assert _coverage_gaps(w) == []
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_flat_base_zero_without_prior_day_rows(tmp_path):
    # :23646 Q1: no prior-day booking row -> base 0.0 -> due 0.0,
    # paid 0.0, uncollected 0.0. The row still exists and every
    # identity holds; both readers stay clean.
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0)
    cw.spot_margin_rows = []
    _fiscal(w, cw, day=1)
    row = [r for r in w.tax_payments if r.operation == op.entity_id][0]
    assert row.tax_due == 0.0
    assert row.tax_paid == 0.0
    assert row.tax_uncollected == 0.0
    assert comp.tax_paid_total == 0.0
    assert _coverage_gaps(w) == []
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_flat_base_ignores_true_up_rows(tmp_path):
    # :23646 Q4: booking-rows-only. A true-up row for day 1 with a
    # negative margin_paid_to_company must never enter the base;
    # with no booking row the due is 0.0, not negative.
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0)
    cw.spot_margin_rows = []
    _seed_prior_day(cw, op, -150.0, day=1, true_up="spot")
    _fiscal(w, cw, day=2)
    row = [r for r in w.tax_payments if r.operation == op.entity_id][0]
    assert row.tax_due == 0.0
    assert row.tax_paid == 0.0
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_flat_base_zero_output_op_pays_zero_next_day(tmp_path):
    # :23646 Q3: the ent_fenley_food_3 shape — an actual-basis op
    # whose prior-day output was zero books margin_due 0.0 and
    # netted 0.0, so the next day's flat is 0.0. Lag-labelled: the
    # day-2 flat reflects the day-1 output, not day 2's.
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0)
    cw.spot_margin_rows = []
    _seed_prior_day(cw, op, 0.0, day=1, margin_due=0.0,
                    output_basis="actual")
    _fiscal(w, cw, day=2)
    row = [r for r in w.tax_payments if r.operation == op.entity_id][0]
    assert row.tax_due == 0.0
    assert row.tax_paid == 0.0
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_flat_due_ratio_is_11pct_on_uncapped_rows(tmp_path):
    # :23646 Q2 (§3.1 CORRECTED): flat DUE / ruled base = 0.11
    # within 1e-6 — the ratio is on DUE, not paid (the cash cap
    # :2134 can hold paid below due). Uncapped row: paid ratio is
    # 0.11 too. Capped row (cash 5.0 < due 22.0): DUE ratio stays
    # 0.11 while PAID ratio is 5.0 / 200.0.
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    row = [r for r in w.tax_payments if r.operation == op.entity_id][0]
    assert abs(row.tax_due / 200.0 - 0.11) <= 1e-6
    assert abs(row.tax_paid / 200.0 - 0.11) <= 1e-6
    w2, cw2, _reg2, comp2, op2 = _world_with_op(cash=5.0)
    _fiscal(w2, cw2, day=1)
    row2 = [r for r in w2.tax_payments if r.operation == op2.entity_id][0]
    assert abs(row2.tax_due / 200.0 - 0.11) <= 1e-6
    assert row2.tax_paid == 5.0
    assert abs(row2.tax_paid / 200.0 - 0.11) > 1e-6


def test_flat_base_uses_latest_prior_day_only(tmp_path):
    # :23646 Q1: the base reads day == self.day - 1 only. Day-1
    # netted 100.0 and day-2 netted 50.0 -> the day-3 due is
    # 50.0 x 0.11, not the sum of both days.
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0)
    cw.spot_margin_rows = []
    _seed_prior_day(cw, op, 100.0, day=1)
    _seed_prior_day(cw, op, 50.0, day=2)
    _fiscal(w, cw, day=3)
    row = [r for r in w.tax_payments if r.operation == op.entity_id][0]
    assert row.tax_due == pytest.approx(50.0 * 0.11)
    assert row.tax_paid == pytest.approx(50.0 * 0.11)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_fix_due_forge_pos_fails_both_readers(tmp_path):
    # :23646 fix, panel 3900-3940 Q1(1): DUE-FORGE-POS at fixture scale
    # (canonical day 107, +10.0). Row due 22.0 -> 32.0, uncollected
    # 0.0 -> 10.0, census 22.0 -> 32.0. Row identity holds, (a) holds
    # (census == row), (a2) holds (uncollected >= 0), (b) holds (paid
    # untouched) -- only the §3.1 due-vs-spot check can fire, at 10.00.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.tax_due += 10.0
    victim.tax_uncollected += 10.0
    w.tax_census_by_day[2]["op_test_1"] += 10.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 2: operation op_test_1 flat due 32.000000 "
            "!= 0.11 x prior-day netted 22.000000") in gaps
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix_due_forge_down_fails_both_readers(tmp_path):
    # :23646 fix, panel 3900-3940 Q1(2): DUE-FORGE-DOWN at fixture scale
    # (canonical day 157, -1.0). Partially-paid row (cash 5.0 of due
    # 22.0): due 22.0 -> 21.0, uncollected 17.0 -> 16.0, census
    # 22.0 -> 21.0. Identity holds, (a) holds, (a2) holds, (b) holds --
    # only §3.1 fires, at 1.00. An aggregate-ratio-only predicate would
    # silently pass this (dev 2.7e-7 < 1e-6 on the canonical victim);
    # the per-row lagged join does not.
    w, cw, _reg, _comp, op = _world_with_op(cash=5.0)
    _fiscal(w, cw, day=1)
    victim = _victim_row(w, day=1)
    victim.tax_due -= 1.0
    victim.tax_uncollected -= 1.0
    w.tax_census_by_day[1]["op_test_1"] -= 1.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 1: operation op_test_1 flat due 21.000000 "
            "!= 0.11 x prior-day netted 22.000000") in gaps
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix_due_vs_spot_predicate_conformance(tmp_path):
    # :23646 fix, panel 3900-3940 Q1(3): the §3.1 predicate, facet by
    # facet. Lagged day-1 join (not a sum over days); booking rows only
    # (true-up rows excluded); actual-basis rows included (capacity-only
    # would silently pass both forge victims); TOL 1e-6 (a sub-TOL
    # deviation stays silent, a supra-TOL one fires). Every sub-case:
    # V gaps == R gaps.
    # (a) lagged join: day-1 netted 100.0 + day-2 netted 50.0 -> the
    # day-3 due reads day 2 only (5.5), not the sum (16.5).
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    cw.spot_margin_rows = []
    _seed_prior_day(cw, op, 100.0, day=1)
    _seed_prior_day(cw, op, 50.0, day=2)
    _fiscal(w, cw, day=3)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []
    # (b) booking-rows-only: a day-1 true-up row (-150.0) must not
    # enter the expected; forge the due +10.0 and the check still reads
    # the booking row (expected 22.0).
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    cw.spot_margin_rows = []
    _seed_prior_day(cw, op, 200.0, day=1)
    _seed_prior_day(cw, op, -150.0, day=1, true_up="spot")
    _fiscal(w, cw, day=2)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []
    victim = _victim_row(w)
    victim.tax_due += 10.0
    victim.tax_uncollected += 10.0
    w.tax_census_by_day[2]["op_test_1"] += 10.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 2: operation op_test_1 flat due 32.000000 "
            "!= 0.11 x prior-day netted 22.000000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps
    # (c) actual-basis included: a day-1 actual-basis row (100.0)
    # books the due (11.0); a capacity-only reader would expect 0.0
    # and false-fire.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    cw.spot_margin_rows = []
    _seed_prior_day(cw, op, 100.0, day=1, output_basis="actual")
    _fiscal(w, cw, day=2)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []
    # (d) TOL 1e-6: +5e-7 stays silent, +2e-6 fires exactly once.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    victim = _victim_row(w)
    victim.tax_due += 5e-7
    victim.tax_uncollected += 5e-7
    w.tax_census_by_day[2]["op_test_1"] += 5e-7
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []
    victim.tax_due += 1.5e-6
    victim.tax_uncollected += 1.5e-6
    w.tax_census_by_day[2]["op_test_1"] += 1.5e-6
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 2: operation op_test_1 flat due 22.000002 "
            "!= 0.11 x prior-day netted 22.000000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix2_rate_change_day_pair_uses_recorded_rate(tmp_path):
    # :23646 fix 2, panel 3963-3986 Q2(a): rate-change day pair.
    # Canonical victim ent_corshire_lumber_1, netted 35.36: day 39
    # due 3.1824 at rate 0.09, day 40 due 3.0056 at 0.085. Fixture
    # mirrors the canonical days exactly (seeded rows day 38/39,
    # policies moved as the canonical run moved them: base_tax_rate
    # 0.05 -> 0.03 day 39, local_fee 0.01 -> 0.005 day 40).
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0)
    cw.spot_margin_rows = []
    _seed_prior_day(cw, op, 35.36, day=38)
    _seed_prior_day(cw, op, 35.36, day=39)
    entry = _first_entry(w)
    country_gov = w.governments[entry.government_id]
    town_gov = w.governments[entry.town_government_id(TOWN_IRON)]
    # R1 lane: rate moves go through enactment (policy_changes log),
    # not direct assignment -- the log is now a reader input, and an
    # unlogged move is the R1 forge shape. w.day is set to the fiscal
    # day the change first affects, so the logged day is exact.
    w.day = 39
    w._apply_policy_change(country_gov, "base_tax_rate", 0.03,
                           "test enactment", None)
    _fiscal(w, cw, day=39)
    row39 = [r for r in w.tax_payments if r.day == 39][0]
    assert row39.tax_due == pytest.approx(3.1824)
    w.day = 40
    w._apply_policy_change(town_gov, "local_fee", 0.005,
                           "test enactment", None)
    _fiscal(w, cw, day=40)
    row40 = [r for r in w.tax_payments if r.day == 40][0]
    assert row40.tax_due == pytest.approx(3.0056)
    assert w.tax_rate_sum_by_day[39][entry.country_id][TOWN_IRON] == (
        pytest.approx(0.09))
    assert w.tax_rate_sum_by_day[40][entry.country_id][TOWN_IRON] == (
        pytest.approx(0.085))
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_fix2_same_day_town_split_uses_per_op_leg_sum(tmp_path):
    # :23646 fix 2, panel 3963-3986 Q2(b): same-day town split.
    # Two ops, two towns, one day: Fenley at 0.085 (local_fee
    # 0.005) vs Corshire at 0.09 (local_fee 0.01), base_tax_rate
    # 0.03. A dict-sum predicate would expect sum(rates.values())
    # for both and false-fire on the genuine dues; the per-op leg
    # sum passes both — and a due forged to the dict-sum value is
    # caught with the per-op rate in the string.
    w, cw, reg, _comp, op = _world_with_op(cash=100000.0)
    comp2 = Company(entity_id="company_0002", name="company_0002",
                    town=TOWN_TIMBER, kind="construction",
                    source_id="op_test_2", cash=100000.0)
    reg.add(comp2)
    op2 = COperation(entity_id="op_test_2", name="op_test_2",
                     town=TOWN_TIMBER, output="metal", inputs={},
                     capacity=100.0, workforce=0.0, labourers=0.0,
                     skilled=0.0, price=1.0, margin=2.0,
                     sector="metal", kind="enterprise")
    cw.operations[op2.entity_id] = op2
    cw.spot_margin_rows = []
    _seed_prior_day(cw, op, 100.0, day=0)
    _seed_prior_day(cw, op2, 100.0, day=0)
    entry = _first_entry(w)
    # R1 lane: rate moves go through enactment (see the rate-change
    # day pair above) -- w.day is the fiscal day the change first
    # affects, so the logged day is exact.
    w.day = 1
    w._apply_policy_change(
        w.governments[entry.government_id], "base_tax_rate", 0.03,
        "test enactment", None)
    w._apply_policy_change(
        w.governments[entry.town_government_id(TOWN_IRON)], "local_fee",
        0.005, "test enactment", None)
    _fiscal(w, cw, day=1)
    row1 = [r for r in w.tax_payments
            if r.operation == "op_test_1"][0]
    row2 = [r for r in w.tax_payments
            if r.operation == "op_test_2"][0]
    assert row1.tax_due == pytest.approx(8.5)
    assert row2.tax_due == pytest.approx(9.0)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []
    # Trap control: forge op_test_1's due to the dict-sum value
    # (sum of every leg in the rates dict), consistently with
    # uncollected + census so only §3.1 can fire.
    trap = sum(_rates(w).values())
    assert trap == pytest.approx(0.105)
    victim = row1
    victim.tax_due = trap * 100.0
    victim.tax_uncollected = trap * 100.0 - victim.tax_paid
    w.tax_census_by_day[1]["op_test_1"] = trap * 100.0
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 1: operation op_test_1 flat due 10.500000 "
            "!= 0.085 x prior-day netted 8.500000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix2_recorded_rates_not_end_of_run(tmp_path):
    # :23646 fix 2, panel 3963-3986 Q2(c): history-not-final. Rates
    # move 0.11 -> 0.09 -> 0.11 across days 1/2/3; the end-of-run
    # rate is 0.11, but day 2 was charged at 0.09. A reader calling
    # bare _effective_tax_rates() at validate time would misprice
    # day 2 and false-fire; the recorded day rates pass.
    w, cw, _reg, comp, op = _world_with_op(cash=100000.0)
    _seed_prior_day(cw, op, 200.0, day=2)
    entry = _first_entry(w)
    country_gov = w.governments[entry.government_id]
    _fiscal(w, cw, day=1)
    # R1 lane: rate moves go through enactment (see the rate-change
    # day pair above) -- w.day is the fiscal day the change first
    # affects, so the logged day is exact.
    w.day = 2
    w._apply_policy_change(country_gov, "base_tax_rate", 0.03,
                           "test enactment", None)
    _fiscal(w, cw, day=2)
    w.day = 3
    w._apply_policy_change(country_gov, "base_tax_rate", 0.05,
                           "test enactment", None)
    _fiscal(w, cw, day=3)
    rows = {r.day: r for r in w.tax_payments
            if r.operation == op.entity_id}
    assert rows[1].tax_due == pytest.approx(22.0)
    assert rows[2].tax_due == pytest.approx(18.0)
    assert rows[3].tax_due == pytest.approx(22.0)
    assert w.tax_rate_sum_by_day[1][entry.country_id][TOWN_IRON] == (
        pytest.approx(0.11))
    assert w.tax_rate_sum_by_day[2][entry.country_id][TOWN_IRON] == (
        pytest.approx(0.09))
    assert w.tax_rate_sum_by_day[3][entry.country_id][TOWN_IRON] == (
        pytest.approx(0.11))
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


# :23646 fix 3 (third fix-first panel, register 3987-3994 Q1/Q2):
# the rate-record key comes from the OP, never from the tax row.
# Every closer below must fire V>=1 + R>=1 with V==R counts +
# strings, except the inert/skip cases, which must stay silent.


def _town_split_world(cash=100000.0, countries=None):
    """Two-op / two-town fixture (fix 2 test (b) setup, shared by
    the fix-3 closers): op_test_1 in TOWN_IRON at 0.085, op_test_2
    in TOWN_TIMBER at 0.09, netted 100.0 day 0, dues 8.5 / 9.0 day 1.
    Returns (w, cw, entry, op1, op2, row1, row2)."""
    w, cw, reg, _comp, op = _world_with_op(cash=cash, countries=countries)
    comp2 = Company(entity_id="company_0002", name="company_0002",
                    town=TOWN_TIMBER, kind="construction",
                    source_id="op_test_2", cash=cash)
    reg.add(comp2)
    op2 = COperation(entity_id="op_test_2", name="op_test_2",
                     town=TOWN_TIMBER, output="metal", inputs={},
                     capacity=100.0, workforce=0.0, labourers=0.0,
                     skilled=0.0, price=1.0, margin=2.0,
                     sector="metal", kind="enterprise")
    cw.operations[op2.entity_id] = op2
    cw.spot_margin_rows = []
    _seed_prior_day(cw, op, 100.0, day=0)
    _seed_prior_day(cw, op2, 100.0, day=0)
    entry = _first_entry(w)
    # R1 lane: rate moves go through enactment (see the rate-change
    # day pair above) -- w.day is the fiscal day the change first
    # affects, so the logged day is exact.
    w.day = 1
    w._apply_policy_change(
        w.governments[entry.government_id], "base_tax_rate", 0.03,
        "test enactment", None)
    w._apply_policy_change(
        w.governments[entry.town_government_id(TOWN_IRON)], "local_fee",
        0.005, "test enactment", None)
    _fiscal(w, cw, day=1)
    row1 = [r for r in w.tax_payments if r.operation == "op_test_1"][0]
    row2 = [r for r in w.tax_payments if r.operation == "op_test_2"][0]
    assert row1.tax_due == pytest.approx(8.5)
    assert row2.tax_due == pytest.approx(9.0)
    assert _coverage_gaps(w) == []
    return w, cw, entry, op, op2, row1, row2


def _forge_due(w, row, due, town=None, country=None):
    """Forge a tax row's due (and town/country) consistently with
    uncollected + census, so only §3.1 can fire."""
    if town is not None:
        row.town = town
    if country is not None:
        row.country = country
    row.tax_due = due
    row.tax_uncollected = due - row.tax_paid
    w.tax_census_by_day[row.day][row.operation] = due


def test_fix3_town_relabel_fails_both_readers(tmp_path):
    # F6: iron row town iron->timber, due 8.5->9.0. Fix 2 reads
    # the row's town and agrees with the forgery (V/R 0/0); fix 3
    # keys from op.town (iron, 0.085) and fires exactly once.
    w, _cw, _entry, _op, _op2, row1, _row2 = _town_split_world()
    _forge_due(w, row1, 9.0, town=TOWN_TIMBER)
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 1: operation op_test_1 flat due 9.000000 "
            "!= 0.085 x prior-day netted 8.500000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix3_town_relabel_reverse_fails_both_readers(tmp_path):
    # F7: timber row town timber->iron, due 9.0->8.5 (down
    # direction, cash-limited so paid <= due). Same shape as F6.
    # Fix 4 Q1(a): the (a2) uncollected gap fires on the fixture
    # too (forged due 8.5 < paid 9.0), so the §3.1 count filters
    # to "flat due" gaps, symmetric on both readers.
    w, _cw, _entry, _op, _op2, _row1, row2 = _town_split_world()
    _forge_due(w, row2, 8.5, town=TOWN_IRON)
    gaps_all = _coverage_gaps(w)
    # Q2(2) side-observation: the unfiltered list still carries
    # the pre-existing (a2) gap — the signal stays visible while
    # the §3.1 count stays uncoupled.
    assert any("tax_uncollected -0.500000 < 0" in g for g in gaps_all), gaps_all
    gaps = [g for g in gaps_all if "flat due" in g]
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 1: operation op_test_2 flat due 8.500000 "
            "!= 0.09 x prior-day netted 9.000000") in gaps
    r_all = _recompute_gaps(w, tmp_path)
    assert r_all == gaps_all
    assert any("tax_uncollected -0.500000 < 0" in g for g in r_all), r_all
    assert [g for g in r_all if "flat due" in g] == gaps


def test_fix3_bogus_town_fires_both_readers(tmp_path):
    # F8: row town -> "" + due -> 99.0. Fix 2 skips (no record for
    # the blanked key, ruled ceiling (2)); fix 3 keys from the op,
    # the record exists, and the due fires.
    w, _cw, _entry, _op, _op2, row1, _row2 = _town_split_world()
    _forge_due(w, row1, 99.0, town="")
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 1: operation op_test_1 flat due 99.000000 "
            "!= 0.085 x prior-day netted 8.500000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix3_bogus_country_fires_both_readers(tmp_path):
    # F9: row country -> "" + due -> 99.0. Same shape as F8.
    w, _cw, _entry, _op, _op2, row1, _row2 = _town_split_world()
    _forge_due(w, row1, 99.0, country="")
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 1: operation op_test_1 flat due 99.000000 "
            "!= 0.085 x prior-day netted 8.500000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix3_spot_row_town_forgery_fails_both_readers(tmp_path):
    # (i): spot row town + tax row town + due forged consistently
    # (iron->timber, 8.5->9.0). A fix that scanned spot rows for
    # the key would agree; the registry key catches it.
    w, cw, _entry, op, _op2, row1, _row2 = _town_split_world()
    _forge_due(w, row1, 9.0, town=TOWN_TIMBER)
    spot = [s for s in cw.spot_margin_rows
            if s["operation_id"] == op.entity_id and s["day"] == 0]
    assert len(spot) == 1
    spot[0]["town"] = TOWN_TIMBER
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 1: operation op_test_1 flat due 9.000000 "
            "!= 0.085 x prior-day netted 8.500000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix3_zero_margin_spot_row_insert_is_inert(tmp_path):
    # (ii): a zero-margin spot row with a forged town is inert —
    # it adds 0.0 to the netted sum and the key never scans spot
    # rows. Must stay silent in both readers.
    w, cw, _entry, op, _op2, _row1, _row2 = _town_split_world()
    _seed_prior_day(cw, op, 0.0, day=0)
    cw.spot_margin_rows[-1]["town"] = TOWN_TIMBER
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_fix3_closed_op_forged_due_skipped_and_counted(tmp_path):
    # (iii): op closed (removed from cw.operations), historical due
    # forged 8.5->18.5. The reader SKIPs the pair (Q1(5)) — 0 gaps
    # — and reports the skip count in V checks and the R report.
    w, cw, _entry, op, _op2, row1, _row2 = _town_split_world()
    del cw.operations[op.entity_id]
    _forge_due(w, row1, 18.5)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []
    _passed, checks, _gaps = w.validate()
    assert any("tax coverage skipped 1 closed-op (day, operation) rows"
               in c for c in checks), checks
    out = _recompute(w, tmp_path)
    assert (out["report"]["tax_payment"]
            ["tax_coverage_skipped_closed_op_rows"] == 1)


def test_fix3_row_country_to_other_country_fires_both_readers(tmp_path):
    # (iv): row country -> the second entry's real country id (not
    # "") + due -> 99.0. Fix 2 skips (no record for the wrong
    # country); fix 3 keys from the op and fires.
    w, _cw, entry, _op, _op2, row1, _row2 = _town_split_world(
        countries=[generate_second_entry()])
    others = [cid for cid in w._registry().entries
              if cid != entry.country_id]
    assert len(others) == 1
    _forge_due(w, row1, 99.0, country=others[0])
    gaps = _coverage_gaps(w)
    assert len(gaps) == 1, gaps
    assert ("tax coverage day 1: operation op_test_1 flat due 99.000000 "
            "!= 0.085 x prior-day netted 8.500000") in gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_fix3_duplicate_zero_due_row_with_forged_town_is_inert(tmp_path):
    # (v): a duplicate zero-due tax row with a forged town inserted
    # FIRST. A scanned key (first-row-wins) flips to the forged
    # town while the summed census compare stays blind (0.0 adds
    # nothing); the registry key ignores the duplicate entirely.
    w, _cw, _entry, _op, _op2, row1, _row2 = _town_split_world()
    dup = TaxPayment(day=1, enterprise=row1.enterprise,
                     operation=row1.operation, town=TOWN_TIMBER,
                     country=row1.country, tax_due=0.0, tax_paid=0.0,
                     tax_uncollected=0.0, paid_country=0.0,
                     paid_state=0.0, paid_county=0.0, paid_town=0.0)
    w.tax_payments.insert(0, dup)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_fix3_unattributed_town_fails_loud(tmp_path):
    # (vi): the op's town has no country record (popped from this
    # world's registry map). No silent PRIMARY_COUNTRY_ID fallback:
    # the reader fails loud with a tax-coverage gap in both readers.
    w, _cw, _entry, _op, _op2, _row1, _row2 = _town_split_world()
    reg = w._registry()
    assert reg.country_of_town(TOWN_IRON) is not None
    saved = reg.town_country.pop(TOWN_IRON)
    try:
        gaps = _coverage_gaps(w)
        assert len(gaps) == 1, gaps
        assert (f"tax coverage day 1: operation op_test_1 town "
                f"{TOWN_IRON} has no country record") in gaps
        assert _recompute_gaps(w, tmp_path) == gaps
    finally:
        reg.town_country[TOWN_IRON] = saved


def test_fix3_missing_record_still_escapes_both_readers(tmp_path):
    # Q3(2) boundary, fixture half: the op-derived key has no
    # record (day-1 record deleted) -> defined skip, 0 gaps in both
    # readers. BOGUS fires because its record exists; MISSING-RECORD
    # escapes because its record does not — the record's presence,
    # not the row's content, decides.
    w, _cw, entry, _op, _op2, row1, _row2 = _town_split_world()
    del w.tax_rate_sum_by_day[1][entry.country_id][TOWN_IRON]
    _forge_due(w, row1, 18.5)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_fix4_guard_value_pin_road_one_for_countyless_town():
    # Q2(3): town_grievance on a town with no county record
    # returns without raising and equals the road=1.0 value —
    # the fix-4 guard substitutes the road_factor start value.
    w, _cw, _entry, _op, _op2, _row1, _row2 = _town_split_world()
    reg = w._registry()
    county = reg.town_county(TOWN_IRON)
    assert county is not None
    w.road_factor[county] = 1.0
    expected = w.town_grievance(TOWN_IRON)
    saved = reg.town_country.pop(TOWN_IRON)
    try:
        assert reg.town_county(TOWN_IRON) is None
        assert w.town_grievance(TOWN_IRON) == expected
    finally:
        reg.town_country[TOWN_IRON] = saved


def test_fix4_guard_bound_missing_road_factor_still_raises():
    # Q2(4): a county present in the registry but absent from
    # road_factor still raises KeyError — the fix-4 guard is
    # None-only; .get() would have swallowed this case.
    w, _cw, _entry, _op, _op2, _row1, _row2 = _town_split_world()
    reg = w._registry()
    county = reg.town_county(TOWN_IRON)
    assert county is not None
    assert county in w.road_factor
    saved = w.road_factor.pop(county)
    try:
        with pytest.raises(KeyError) as excinfo:
            w.town_grievance(TOWN_IRON)
        assert county in str(excinfo.value)
    finally:
        w.road_factor[county] = saved


def test_fix4_unattributed_town_plus_forgery_both_gaps(tmp_path):
    # Q2(5): an unattributed town does not blind the reader to
    # an independent flat-due forgery in the same world — both
    # gaps are returned, in both readers.
    w, _cw, _entry, _op, _op2, _row1, row2 = _town_split_world()
    reg = w._registry()
    assert reg.country_of_town(TOWN_IRON) is not None
    saved = reg.town_country.pop(TOWN_IRON)
    try:
        _forge_due(w, row2, 99.0)
        gaps = _coverage_gaps(w)
        assert len(gaps) == 2, gaps
        assert (f"tax coverage day 1: operation op_test_1 town "
                f"{TOWN_IRON} has no country record") in gaps
        assert ("tax coverage day 1: operation op_test_2 flat due 99.000000 "
                "!= 0.09 x prior-day netted 9.000000") in gaps
        assert _recompute_gaps(w, tmp_path) == gaps
    finally:
        reg.town_country[TOWN_IRON] = saved


def test_fix4_closed_op_forged_due_skipped_and_counted(tmp_path):
    # Q2(6): forge due +10 on a CLOSED op (op_test_2, 9.0->19.0).
    # The reader SKIPs the pair (panel Q1(5)) — 0 gaps — and
    # reports the skip count in V checks and the R report. Pins
    # the escape as defined behavior; a future tombstone fix
    # flips it to a gap.
    w, cw, _entry, _op, op2, _row1, row2 = _town_split_world()
    del cw.operations[op2.entity_id]
    _forge_due(w, row2, 19.0)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []
    _passed, checks, _gaps = w.validate()
    assert any("tax coverage skipped 1 closed-op (day, operation) rows"
               in c for c in checks), checks
    out = _recompute(w, tmp_path)
    assert (out["report"]["tax_payment"]
            ["tax_coverage_skipped_closed_op_rows"] == 1)


def test_newdata_delete_live_fails_both_readers(tmp_path):
    # DELETE-live (panel 4064-4078 Q1 (i)): the prior-day spot booking
    # row is deleted BEFORE the fiscal step reads it -> netted 0.0 ->
    # due 0.0, readers pass while the op produced output that day. The
    # independent actual-output record (written by _merge_day at
    # booking) still holds actual 100.0 for day 0, so both readers
    # fire exactly one gap: the booking row is missing.
    w, cw, reg, comp, op = _world_with_op(100000.0)
    country = w._registry().country_of_town(op.town)
    _seed_actual_record(cw, op, 100.0, day=0, country=country)
    cw.spot_margin_rows[:] = [r for r in cw.spot_margin_rows
                             if not (r.get("day") == 0
                                     and r.get("operation_id") == op.entity_id)]
    _fiscal(w, cw, day=1)
    gaps = _coverage_gaps(w)
    assert gaps == ["tax coverage day 1: operation op_test_1 "
                    "actual-output booking row missing, actual 100.000000 "
                    "x margin_rate 2, claimed due 0.000000"]
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == gaps


def test_newdata_spot_due_down_actual_live_fails_both_readers(tmp_path):
    # SPOT-DUE-DOWN-ACTUAL-live (panel 4064-4078 Q1): the spot booking
    # row's netted margin is forged DOWN before the fiscal step reads
    # it, margin_due AND margin_paid_to_company lowered together so
    # the per-row identity still holds and §3.1's expected due drops
    # to the forged row due. The record still holds actual 100.0 at
    # margin_rate 2, so both readers fire exactly one gap: the row's
    # margin_due (100.0) != actual x margin_rate (200.0).
    w, cw, reg, comp, op = _world_with_op(100000.0, output="food",
                                          actual=100.0,
                                          output_basis="actual")
    country = w._registry().country_of_town(op.town)
    _seed_actual_record(cw, op, 100.0, day=0, country=country)
    for r in cw.spot_margin_rows:
        if r.get("day") == 0 and r.get("operation_id") == op.entity_id:
            r["margin_due"] = 100.0
            r["margin_paid_to_company"] = 100.0
    _fiscal(w, cw, day=1)
    gaps = _coverage_gaps(w)
    assert gaps == ["tax coverage day 1: operation op_test_1 "
                    "actual-output margin_due 100.000000 != actual "
                    "100.000000 x margin_rate 2"]
    assert _per_level_gaps(w) == []
    assert _row_internal_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == gaps
def _rate_history_gaps(w):
    return [g for g in _coverage_gaps(w) if "rate history" in g]


def _entry_rates(w):
    entry = _first_entry(w)
    rates = entry.tax_rates
    return (entry.country_id, list(entry.towns),
            rates["country"] + rates["state"] + rates["county"]
            + rates["town"])


def test_rate_history_clean_no_gaps(tmp_path):
    # R1 lane: replayed defaults match the recorded sums on a clean
    # run (no rate-policy change fires) -- 0 rate-history gaps.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    cid, towns, default_sum = _entry_rates(w)
    for day in (1, 2):
        for town in towns:
            assert w.tax_rate_sum_by_day[day][cid][town] == pytest.approx(
                default_sum)
    assert _rate_history_gaps(w) == []
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_rate_history_unlogged_source_change_caught_both_readers(tmp_path):
    # R1 forge at unit scale: the rate source moves (country gov
    # policy set directly) with policy_changes silent -- the §3.1
    # flat-due check stays silent (due follows the lowered rate)
    # but the replay fires one gap per town, V==R.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    entry = _first_entry(w)
    cid, towns, default_sum = _entry_rates(w)
    lowered = (0.025 + entry.tax_rates["state"]
               + entry.tax_rates["county"] + entry.tax_rates["town"])
    w.governments[entry.government_id].policies["base_tax_rate"] = 0.025
    assert w.policy_changes == []
    _fiscal(w, cw, day=1)
    for town in towns:
        assert w.tax_rate_sum_by_day[1][cid][town] == pytest.approx(lowered)
    expected = [f"tax coverage day 1: rate history {cid} {town} "
                f"expected {default_sum:g} != recorded {lowered:g}"
                for town in sorted(towns)]
    gaps = _coverage_gaps(w)
    assert _rate_history_gaps(w) == expected, gaps
    assert not [g for g in gaps if "flat due" in g], gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_rate_history_logged_enactment_passes_both_readers(tmp_path):
    # Ceiling (c): a legitimate enacted cut is logged, so the replay
    # follows it and passes by design -- the cut lowers the charge
    # (recorded 0.085) and no gap fires.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    entry = _first_entry(w)
    cid, towns, default_sum = _entry_rates(w)
    lowered = (0.025 + entry.tax_rates["state"]
               + entry.tax_rates["county"] + entry.tax_rates["town"])
    w._apply_policy_change(w.governments[entry.government_id],
                           "base_tax_rate", 0.025, "test trigger", None)
    assert len(w.policy_changes) == 1
    assert w.policy_changes[0]["policy"] == "country base_tax_rate"
    _fiscal(w, cw, day=1)
    _fiscal(w, cw, day=2)
    for day in (1, 2):
        for town in towns:
            assert w.tax_rate_sum_by_day[day][cid][town] == pytest.approx(
                lowered)
    assert _rate_history_gaps(w) == []
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_rate_history_logged_town_fee_passes(tmp_path):
    # A logged town local_fee enactment moves only that town's leg;
    # the replay follows per town -- 0 gaps.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    entry = _first_entry(w)
    cid, towns, default_sum = _entry_rates(w)
    raised = (entry.tax_rates["country"] + entry.tax_rates["state"]
              + entry.tax_rates["county"] + 0.02)
    town_gov = w.governments[entry.town_government_id(op.town)]
    w._apply_policy_change(town_gov, "local_fee", 0.02,
                           "test trigger", None)
    _fiscal(w, cw, day=1)
    assert w.tax_rate_sum_by_day[1][cid][op.town] == pytest.approx(raised)
    for town in towns:
        if town != op.town:
            assert w.tax_rate_sum_by_day[1][cid][town] == pytest.approx(
                default_sum)
    assert _rate_history_gaps(w) == []
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_rate_history_unlogged_town_fee_caught_for_that_town_only(tmp_path):
    # Unlogged town-fee move: the gap fires for that town only, V==R.
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    entry = _first_entry(w)
    cid, towns, default_sum = _entry_rates(w)
    raised = (entry.tax_rates["country"] + entry.tax_rates["state"]
              + entry.tax_rates["county"] + 0.02)
    w.governments[entry.town_government_id(op.town)].policies[
        "local_fee"] = 0.02
    assert w.policy_changes == []
    _fiscal(w, cw, day=1)
    expected = [f"tax coverage day 1: rate history {cid} {op.town} "
                f"expected {default_sum:g} != recorded {raised:g}"]
    gaps = _coverage_gaps(w)
    assert _rate_history_gaps(w) == expected, gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_rate_history_unresolvable_change_skips_scope(tmp_path):
    # Ceiling (b): a policy_changes entry with no matching GovEvent
    # cannot be attributed, so its scope is skipped from its day
    # onward -- the reader neither crashes nor false-fires. (The
    # skip means a forge in that scope would escape; that is the
    # honest ceiling, ruled in the build report, not a pass.)
    w, cw, _reg, _comp, op = _world_with_op(cash=100000.0)
    entry = _first_entry(w)
    cid, towns, _default = _entry_rates(w)
    w.governments[entry.government_id].policies["base_tax_rate"] = 0.025
    w.policy_changes.append(
        {"day": 1, "trigger": "test", "policy": "country base_tax_rate",
         "old": 0.05, "new": 0.025, "package_id": None,
         "effect": "test"})
    assert not [e for e in w.gov_events if e.kind == "policy_change"]
    _fiscal(w, cw, day=1)
    assert _rate_history_gaps(w) == []
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def _r2_seed_sold_legs(cw, op, day=0, sold_qty=25.0, margin_on_sold=50.0,
                       margin_paid=150.0):
    # R2 lane: seed the spot row + the record with CONSISTENT sold
    # legs (the way _merge_day writes them at booking) -- the
    # record's legs are the anchor the new branch checks the spot
    # row against.
    for r in cw.spot_margin_rows:
        if (r.get("day") == day
                and r.get("operation_id") == op.entity_id
                and str(r.get("true_up", "")) == ""):
            r["sold_qty"] = float(sold_qty)
            r["margin_on_sold"] = float(margin_on_sold)
            r["margin_paid_to_company"] = float(margin_paid)
    rec = cw.actual_output_by_day[day][op.entity_id]
    rec["sold_qty"] = float(sold_qty)
    rec["margin_on_sold"] = float(margin_on_sold)
    rec["margin_paid_to_company"] = float(margin_paid)


def _r2_expected_gap(country, town, fday=1, sq=50.0, mos=100.0, mpfc=100.0,
                     rsq=25.0, rmos=50.0, rmpfc=150.0):
    return (f"tax coverage day {fday}: operation op_test_1 {country} "
            f"{town} sold legs mismatch: sold_qty spot {sq:.6f} != "
            f"record {rsq:.6f}; margin_on_sold spot {mos:.6f} != record "
            f"{rmos:.6f}; margin_paid_to_company spot {mpfc:.6f} != "
            f"record {rmpfc:.6f}")


def test_r2_clean_sold_legs_no_gaps(tmp_path):
    # (a) Clean control: spot row + record carry the same sold legs
    # (a real 25-unit sale: sold 25, on_sold 50, paid 150 of due
    # 200) -- 0 gaps V==R. The fiscal step charges on the netted
    # paid (150), so the due follows the sale and §3.1 stays silent.
    w, cw, _reg, _comp, op = _world_with_op(100000.0)
    country = w._registry().country_of_town(op.town)
    _seed_actual_record(cw, op, 100.0, day=0, country=country)
    _r2_seed_sold_legs(cw, op, day=0)
    _fiscal(w, cw, day=1)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_r2_writer_dict_sold_inflation_caught_both_readers(tmp_path):
    # (b) R2 Variant 2 at unit scale: the spot row's sold legs are
    # forged post-booking (sold 25 -> 50, on_sold 50 -> 100, paid
    # 150 -> 100; margin_due stays 200) while the record keeps the
    # true legs -- the §3.1 flat-due check stays silent (due follows
    # the forged paid) and branch 2 stays silent (margin_due
    # unchanged), but the sold-legs branch fires exactly one gap
    # naming both legs, V==R.
    w, cw, _reg, _comp, op = _world_with_op(100000.0)
    country = w._registry().country_of_town(op.town)
    _seed_actual_record(cw, op, 100.0, day=0, country=country)
    _r2_seed_sold_legs(cw, op, day=0)
    for r in cw.spot_margin_rows:
        if (r.get("day") == 0
                and r.get("operation_id") == op.entity_id
                and str(r.get("true_up", "")) == ""):
            r["sold_qty"] = 50.0
            r["margin_on_sold"] = 100.0
            r["margin_paid_to_company"] = 100.0
    _fiscal(w, cw, day=1)
    gaps = _coverage_gaps(w)
    expected = _r2_expected_gap(country, op.town)
    assert gaps == [expected], gaps
    assert "margin_on_sold" in gaps[0] and "margin_paid_to_company" in gaps[0]
    assert not [g for g in gaps if "flat due" in g], gaps
    assert _recompute_gaps(w, tmp_path) == gaps


def test_r2_legitimate_sale_passes_both_readers(tmp_path):
    # (c) Legitimate heavy sale: 80 of 100 units sold (sold 80,
    # on_sold 160, paid 40 of due 200), spot row + record agree --
    # the reader does not false-fire on real sales, V==R, 0 gaps.
    # The fiscal step charges on the netted paid (40).
    w, cw, _reg, _comp, op = _world_with_op(100000.0)
    country = w._registry().country_of_town(op.town)
    _seed_actual_record(cw, op, 100.0, day=0, country=country)
    _r2_seed_sold_legs(cw, op, day=0, sold_qty=80.0,
                        margin_on_sold=160.0, margin_paid=40.0)
    _fiscal(w, cw, day=1)
    assert _coverage_gaps(w) == []
    assert _recompute_gaps(w, tmp_path) == []


def test_r2_row_only_forge_caught_by_sold_legs_branch(tmp_path):
    # (d) R2 Variant 1 at unit scale: the spot row's margin legs are
    # forged (on_sold 50 -> 100, paid 150 -> 100) but sold_qty stays
    # 25 -- the row violates the market rate identity (on_sold 100
    # != sold_qty 25 x margin_rate 2), the shape the market
    # validate rate cross-check (3) fires on (proven at full scale
    # by the probe re-run: 181 market gaps), and the sold-legs
    # branch fires exactly one gap, V==R.
    w, cw, _reg, _comp, op = _world_with_op(100000.0)
    country = w._registry().country_of_town(op.town)
    _seed_actual_record(cw, op, 100.0, day=0, country=country)
    _r2_seed_sold_legs(cw, op, day=0)
    for r in cw.spot_margin_rows:
        if (r.get("day") == 0
                and r.get("operation_id") == op.entity_id
                and str(r.get("true_up", "")) == ""):
            r["margin_on_sold"] = 100.0
            r["margin_paid_to_company"] = 100.0
    _fiscal(w, cw, day=1)
    gaps = _coverage_gaps(w)
    expected = _r2_expected_gap(country, op.town, sq=25.0)
    assert gaps == [expected], gaps
    assert _recompute_gaps(w, tmp_path) == gaps
