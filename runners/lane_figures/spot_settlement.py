"""Spot-settlement measurement for the distribution-contracts runner.

Moved verbatim from runners/run_dist_contracts.py at b385cee1
(spot measurement :611-681, SpotSettlements.csv write :783-797, SpotMargin.csv write :798-812). Owns the figures keys "market_validation_passed" and "market_validation_gaps" (values copied from ctx; the validate call stays in main()) and the report section "spot_settlement". Writes SpotSettlements.csv and SpotMargin.csv itself.
"""
from __future__ import annotations

import csv


def register(ctx):
    market = ctx.market
    comp_world = ctx.comp_world
    base_totals = ctx.base_totals
    args = ctx.args
    tampered = ctx.tampered
    gaps = ctx.gaps
    TOL_TRACE = ctx.tol_trace
    out = ctx.out
    market_passed = ctx.market_passed
    market_gaps = ctx.market_gaps
    # -- :19942 spot settlement measurement ---------------------------
    # Recomputed from the §2.1 record rows alone (the verifier's
    # channel), independent of the builder's code path.
    spot_rows = list(market.spot_settlements) if market is not None else []
    margin_rows = (list(comp_world.spot_margin_rows)
                   if comp_world is not None else [])
    spot_groups = {}
    for r in spot_rows:
        key = (int(r["day"]), str(r["town"]), str(r["good"]))
        g = spot_groups.setdefault(key, {"cash": 0.0, "recv": 0.0,
                                         "tax": 0.0, "qty": 0.0,
                                         "unpaid": 0.0})
        g["cash"] += float(r["amount_paid"])
        g["recv"] += float(r["seller_received"])
        g["tax"] += float(r["tax"])
        if float(r["amount_paid"]) > 0:
            g["qty"] += float(r["qty"])
        else:
            g["unpaid"] += float(r["qty"])
    spot_cash_gap = max(
        (abs(g["cash"] - (g["recv"] + g["tax"]))
         for g in spot_groups.values()), default=0.0)
    spot_csv_unpaid = sum(g["unpaid"] for g in spot_groups.values())
    spot_margin_gap = max(
        (abs(float(m["margin_paid_from_capital"])
             - (float(m["margin_due"]) - float(m["margin_on_sold"])))
         for m in margin_rows), default=0.0)
    spot = {
        "mode": "pre-fix-control" if args.pre_fix_control else "post-fix",
        "tampered": tampered,
        "settlement_rows": len(spot_rows),
        "margin_rows": len(margin_rows),
        "totals": {
            "settled_qty": base_totals.get("market_spot_settled_qty"),
            "settled_cash": base_totals.get("market_spot_settled_cash"),
            "settled_tax": base_totals.get("market_spot_settled_tax"),
            "seller_received": base_totals.get(
                "market_spot_seller_received"),
            "unpaid_qty": base_totals.get("market_spot_unpaid_qty"),
        },
        "csv_settled_qty": sum(g["qty"] for g in spot_groups.values()),
        "csv_unpaid_qty": spot_csv_unpaid,
        "csv_settled_cash": sum(g["cash"] for g in spot_groups.values()),
        "csv_settled_tax": sum(g["tax"] for g in spot_groups.values()),
        "csv_seller_received": sum(g["recv"] for g in spot_groups.values()),
        "csv_cash_identity_worst_gap": spot_cash_gap,
        "csv_margin_identity_worst_gap": spot_margin_gap,
        "margin_paid_from_capital_total": sum(
            float(m["margin_paid_from_capital"]) for m in margin_rows),
        "margin_due_total": sum(float(m["margin_due"])
                                for m in margin_rows),
        "margin_on_sold_total": sum(float(m["margin_on_sold"])
                                    for m in margin_rows),
        "transfer_tax_total": base_totals.get("market_transfer_tax"),
        "transfer_paid_total": base_totals.get("market_transfer_paid"),
        "first_settlement": (dict(spot_rows[0]) if spot_rows else None),
        # Runner-level proxies; the verifier proves the full
        # no-double-taxation claim from the CSVs plus treasury
        # revenue_total movement.
        "all_company_fills_settle": bool(
            not args.pre_fix_control and spot_csv_unpaid <= TOL_TRACE
            and spot_cash_gap <= TOL_TRACE),
        "no_double_payment": bool(spot_margin_gap <= TOL_TRACE),
        "no_double_taxation": bool(
            abs(float(base_totals.get("market_spot_settled_tax") or 0.0)
                - sum(g["tax"] for g in spot_groups.values()))
            <= TOL_TRACE
            and not any("spot settlement" in g or "spot margin" in g
                        for g in gaps)),
    }

    with open(out / "SpotSettlements.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "town", "good", "buyer_id", "seller_id",
                    "seller_op_id", "vintage", "qty", "clearing_price",
                    "amount_paid", "tax", "seller_received"])
        for r in spot_rows:
            w.writerow([int(r["day"]), str(r["town"]), str(r["good"]),
                        str(r["buyer_id"]), str(r["seller_id"]),
                        str(r["seller_op_id"]), str(r["vintage"]),
                        repr(float(r["qty"])),
                        (repr(float(r["clearing_price"]))
                         if r["clearing_price"] is not None else ""),
                        repr(float(r["amount_paid"])),
                        repr(float(r["tax"])),
                        repr(float(r["seller_received"]))])
    with open(out / "SpotMargin.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "operation_id", "town", "output_basis",
                    "margin_rate", "margin_due", "sold_qty",
                    "margin_on_sold", "margin_paid_from_capital"])
        for m in margin_rows:
            w.writerow([int(m["day"]), str(m["operation_id"]),
                        str(m["town"]), str(m["output_basis"]),
                        repr(float(m["margin_rate"])),
                        repr(float(m["margin_due"])),
                        repr(float(m["sold_qty"])),
                        repr(float(m["margin_on_sold"])),
                        repr(float(m["margin_paid_from_capital"]))])
    # TC13 CSV vault (floats written with repr() so the exact
    # figure survives a read-back).
    return {
        "figures": {
            "market_validation_passed": market_passed,
            "market_validation_gaps": market_gaps,
        },
        "report": {"spot_settlement": spot},
        "csvs": [str(out / "SpotSettlements.csv"),
                 str(out / "SpotMargin.csv")],
    }
