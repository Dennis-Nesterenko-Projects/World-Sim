"""Tax-payment measurement for the distribution-contracts runner.

Moved verbatim from runners/run_dist_contracts.py at b385cee1
(tax measurement :277-320, tax_payment report section :743-760, TaxPayments.csv write :813-824). Owns the figures keys "gov_tax_validation_passed" and "gov_tax_validation_gaps" and the report section "tax_payment". Writes TaxPayments.csv itself.
"""
from __future__ import annotations

import csv


def register(ctx):
    gov = ctx.gov
    TOL_TRACE = ctx.tol_trace
    tampered_tax = ctx.tampered_tax
    out = ctx.out
    # TC13 tax-payment measurement: recomputed from the §2.1 record
    # rows alone (the verifier's channel), independent of the
    # builder's code path. Rows with an enterprise, due > 0, and
    # paid == 0 are zero-cash enterprise-days: tax_paid is
    # min(due, cash), so a positive due paid at zero means the
    # enterprise held no cash visible at payment time.
    tax_rows = list(getattr(gov, "tax_payments", []) or [])
    tax_rev_by_day = dict(
        getattr(gov, "fiscal_tax_revenue_by_day", {}) or {})
    tax_row_gap = max(
        (abs(float(r.tax_due)
             - (float(r.tax_paid) + float(r.tax_uncollected)))
         for r in tax_rows), default=0.0)
    tax_credit_gap = 0.0
    tax_paid_total = 0.0
    tax_due_total = 0.0
    tax_uncollected_total = 0.0
    tax_payers_total = 0
    tax_zero_cash_days = []
    for _d in sorted({int(r.day) for r in tax_rows}):
        _drows = [r for r in tax_rows if int(r.day) == _d]
        _paid = sum(float(r.tax_paid) for r in _drows)
        _credited = sum((tax_rev_by_day.get(_d) or {}).values())
        tax_credit_gap = max(tax_credit_gap, abs(_paid - _credited))
        tax_paid_total += _paid
        tax_due_total += sum(float(r.tax_due) for r in _drows)
        tax_uncollected_total += sum(float(r.tax_uncollected)
                                     for r in _drows)
        tax_payers_total += len(
            {r.enterprise for r in _drows
             if float(r.tax_paid) > 0 and r.enterprise})
        for r in _drows:
            if (r.enterprise and float(r.tax_due) > 0
                    and float(r.tax_paid) == 0.0):
                tax_zero_cash_days.append(
                    {"day": int(r.day), "enterprise": r.enterprise,
                     "operation": r.operation,
                     "tax_due": float(r.tax_due)})
    # :23632 tax-coverage reader, same predicate as validate(): every
    # (day, operation) in the fiscal step's per-day census must have a
    # row, and a day with a nonzero treasury fiscal credit but no rows
    # is an orphaned credit. TOL 1e-6.
    tax_census = dict(getattr(gov, "tax_census_by_day", {}) or {})
    tax_row_keys = {(int(r.day), r.operation) for r in tax_rows}
    tax_row_days = {int(r.day) for r in tax_rows}
    tax_coverage_list = []
    for _d in sorted(tax_census):
        for _op, _due in sorted(tax_census[_d].items()):
            if (_d, _op) not in tax_row_keys:
                tax_coverage_list.append(
                    f"tax coverage day {_d}: operation {_op} in taxable "
                    f"census but no tax row (expected due {float(_due):.6f})")
    for _d in sorted(tax_rev_by_day):
        if _d in tax_row_days:
            continue
        _credited = sum((tax_rev_by_day.get(_d) or {}).values())
        if abs(_credited) > TOL_TRACE:
            tax_coverage_list.append(
                f"tax coverage day {_d}: treasury fiscal credit "
                f"{_credited:.6f} with no tax rows (orphaned credit)")
    tax_gaps = []
    if tax_row_gap > TOL_TRACE:
        tax_gaps.append(f"tax row identity worst gap {tax_row_gap:.6f}")
    if tax_credit_gap > TOL_TRACE:
        tax_gaps.append(f"tax paid-vs-credited worst gap {tax_credit_gap:.6f}")
    tax_gaps.extend(tax_coverage_list)
    tax_passed = not tax_gaps
    tax_payment = {
            "mode": "post-fix",
            "tampered": tampered_tax,
            "payment_rows": len(tax_rows),
            "totals": {
                "tax_due": tax_due_total,
                "tax_paid": tax_paid_total,
                "tax_uncollected": tax_uncollected_total,
                "tax_payers": tax_payers_total,
            },
            "csv_row_identity_worst_gap": tax_row_gap,
            "csv_paid_vs_credited_worst_gap": tax_credit_gap,
            "zero_cash_enterprise_days": len(tax_zero_cash_days),
            "zero_cash_enterprise_days_sample": tax_zero_cash_days[:10],
            "closing": bool(
                tax_row_gap <= TOL_TRACE
                and tax_credit_gap <= TOL_TRACE),
    }
    with open(out / "TaxPayments.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "enterprise", "operation", "town", "country",
                    "tax_due", "tax_paid", "tax_uncollected"])
        for r in tax_rows:
            w.writerow([int(r.day), str(r.enterprise),
                        str(r.operation), str(r.town), str(r.country),
                        repr(float(r.tax_due)), repr(float(r.tax_paid)),
                        repr(float(r.tax_uncollected))])
    # TC1 CSV vault (floats written with repr() so the exact
    # figure survives a read-back). One row per town per stepped
    # day, single-sourced from the §2.1 records.
    return {
        "figures": {
            "gov_tax_validation_passed": tax_passed,
            "gov_tax_validation_gaps": tax_gaps,
            "gov_tax_coverage_gaps": len(tax_coverage_list),
            "gov_tax_coverage_gap_list": tax_coverage_list,
        },
        "report": {"tax_payment": tax_payment},
        "csvs": [str(out / "TaxPayments.csv")],
    }
