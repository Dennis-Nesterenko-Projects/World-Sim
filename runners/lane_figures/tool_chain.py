"""Tool-chain measurement for the distribution-contracts runner.

Moved verbatim from runners/run_dist_contracts.py at b385cee1
(tool-chain measurement :321-388, ToolsChain.csv write :825-839). Owns the figures keys "tools_worn_total", "tools_bought_via_market_total", "tools_pool_drawn_total", "tools_producer_cash_total" and the report section "tool_chain". Writes ToolsChain.csv itself.
"""
from __future__ import annotations

import csv


def register(ctx):
    market = ctx.market
    cw = ctx.cw
    days = ctx.days
    args = ctx.args
    TOL_TRACE = ctx.tol_trace
    out = ctx.out
    # TC1 tool-chain measurement: recomputed from the §2.1 record
    # rows alone (the verifier's channel), independent of the
    # builder's code path. Merges the construction per-day record
    # (worn / pool-drawn, per town) with the market per-(day, town)
    # record (bought via market, producer cash, filled - physical).
    # The lantern column is 0.0 on the canonical chain (no lantern
    # exists where a market exists; the lantern leg is measured on
    # the unified runner).
    tc1_towns = sorted({t for (_d, t) in
                        (getattr(market, "tool_day", {}) or {}).keys()})
    if not tc1_towns:
        tc1_towns = sorted(cw.towns.keys())
    tc1_rows = []
    for _day in range(1, days + 1):
        _cwrec = (getattr(cw, "tools_day", {}) or {}).get(_day, {}) or {}
        for _town in tc1_towns:
            _mrec = (getattr(market, "tool_day", {}) or {}).get(
                (_day, _town), {}) or {}
            tc1_rows.append({
                "day": _day, "town": _town,
                "tools_worn": float(
                    (_cwrec.get("worn_by_town", {}) or {}).get(_town, 0.0)),
                "tools_bought_via_market": float(
                    _mrec.get("bought", 0.0)),
                "tools_pool_drawn": float(
                    (_cwrec.get("pool_drawn_by_town", {}) or {}).get(
                        _town, 0.0)),
                "tools_producer_cash_from_sales": float(
                    _mrec.get("producer_cash", 0.0)),
                "tools_lantern_drawn": 0.0,
                "tools_filled_minus_physical": float(
                    _mrec.get("filled_minus_physical", 0.0))})
    tc1_worn_total = sum(r["tools_worn"] for r in tc1_rows)
    tc1_bought_total = sum(r["tools_bought_via_market"] for r in tc1_rows)
    tc1_pool_drawn_total = sum(r["tools_pool_drawn"] for r in tc1_rows)
    tc1_producer_cash_total = sum(
        r["tools_producer_cash_from_sales"] for r in tc1_rows)
    tc1_identity_worst = max(
        (abs(r["tools_filled_minus_physical"]) for r in tc1_rows),
        default=0.0)
    tc1_identity_bad_days = sorted(
        {(r["day"], r["town"]) for r in tc1_rows
         if abs(r["tools_filled_minus_physical"]) > TOL_TRACE})
    tc1_pool_draw_days = sorted(
        {r["day"] for r in tc1_rows if r["tools_pool_drawn"] > 1e-9})
    tc1 = {
        "mode": ("tc1-pre-fix-control" if args.tc1_pre_fix_control
                 else "post-fix"),
        "rows": len(tc1_rows),
        "totals": {
            "tools_worn": tc1_worn_total,
            "tools_bought_via_market": tc1_bought_total,
            "tools_pool_drawn": tc1_pool_drawn_total,
            "tools_producer_cash": tc1_producer_cash_total,
        },
        "csv_identity_worst_gap": tc1_identity_worst,
        "csv_identity_bad_days": tc1_identity_bad_days[:10],
        "csv_identity_bad_days_total": len(tc1_identity_bad_days),
        "pool_draw_days": tc1_pool_draw_days[:10],
        "pool_draw_days_total": len(tc1_pool_draw_days),
        "closing": bool(
            (tc1_pool_drawn_total <= 1e-9
             if not args.tc1_pre_fix_control
             else tc1_pool_drawn_total > 0)
            and tc1_identity_worst <= TOL_TRACE
            and tc1_producer_cash_total > 0),
    }
    with open(out / "ToolsChain.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "town", "tools_worn",
                    "tools_bought_via_market", "tools_pool_drawn",
                    "tools_producer_cash_from_sales",
                    "tools_lantern_drawn",
                    "tools_filled_minus_physical"])
        for r in tc1_rows:
            w.writerow([int(r["day"]), str(r["town"]),
                        repr(float(r["tools_worn"])),
                        repr(float(r["tools_bought_via_market"])),
                        repr(float(r["tools_pool_drawn"])),
                        repr(float(r["tools_producer_cash_from_sales"])),
                        repr(float(r["tools_lantern_drawn"])),
                        repr(float(r["tools_filled_minus_physical"]))])
    return {
        "figures": {
            "tools_worn_total": tc1_worn_total,
            "tools_bought_via_market_total": tc1_bought_total,
            "tools_pool_drawn_total": tc1_pool_drawn_total,
            "tools_producer_cash_total": tc1_producer_cash_total,
        },
        "report": {"tool_chain": tc1},
        "csvs": [str(out / "ToolsChain.csv")],
    }
