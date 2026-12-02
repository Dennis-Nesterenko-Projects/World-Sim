"""Canonical figures for the distribution-contracts runner.

Moved verbatim from runners/run_dist_contracts.py at b385cee1
(figures dict :395-409, reproduction comparison :419-429). Owns the 14 dispatch figures keys and the report keys "baseline", "reproduction_exact_of_12", "validation_match", "reproduction_diffs". Writes no CSV.
"""
from __future__ import annotations



def register(ctx):
    days = ctx.days
    f5 = ctx.f5
    base_totals = ctx.base_totals
    f5totals = ctx.f5totals
    passed = ctx.passed
    BASELINE = ctx.baseline
    TOL_REPRO = ctx.tol_repro
    figures = {
        "days": days,
        "ops": len(f5.fertility.cw.operations),
        # Capital-pool replacement: "capital" is the cumulative
        # sponsor-paid construction funding (SponsorDecision paid
        # amounts, payment kinds only), not a pool balance. Key
        # name stays for shape-compat; the value moves by design.
        "capital": round(sum(
            float(r.amount) for r in
            getattr(f5.fertility.cw, "sponsor_decisions", [])
            if r.decision_kind in ("daily", "seed", "premises",
                                   "subsidy", "topup")), 2),
        "demographics": base_totals.get("demographics_total"),
        "produced": f5totals.get("fc_food_produced"),
        "household": f5totals.get("fc_food_consumed_hh"),
        "institutional": f5totals.get("fc_food_consumed_inst"),
        "dist_buys": f5totals.get("fc_food_dist_buys"),
        "dist_sales": f5totals.get("fc_food_dist_sales"),
        "hungry": f5totals.get("fc_food_hungry_today"),
        "unmet": f5totals.get("fc_food_unmet"),
        "closures": f5totals.get("fc_closures"),
        "farms": f5totals.get("fc_farms"),
        "validation_passed": passed,
    }
    repro_keys = ["ops", "capital", "demographics", "produced", "household",
                  "institutional", "dist_buys", "dist_sales", "hungry",
                  "unmet", "closures", "farms"]
    repro_diffs = {}
    for key in repro_keys:
        want = BASELINE[key]
        got = figures[key]
        if got is None or abs(float(got) - float(want)) > TOL_REPRO:
            repro_diffs[key] = {"want": want, "got": got}
    validation_match = figures["validation_passed"] is BASELINE["validation_passed"]
    repro_exact = 12 - len(repro_diffs)
    return {
        "figures": figures,
        "report": {
            "baseline": BASELINE,
            "reproduction_exact_of_12": repro_exact,
            "validation_match": validation_match,
            "reproduction_diffs": repro_diffs,
        },
        "csvs": [],
    }
