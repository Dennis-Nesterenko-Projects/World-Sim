"""Shared evidence-runner helpers (F1 consolidation, register 4622-4626).

Canonical copies of helper definitions that were duplicated byte-identically
across runners/. Import-safe: definitions only, no import-time side effects.
Each runner imports the names it uses AFTER its sys.path bootstrap line.
"""

D20_DAYS = 360
D20_GATE_RATIO = 3.0
EARLY_WINDOW_DAYS = 15
LATE_WINDOW_START_DAY = 301

def _d20_ratio(daily):
    """Early/late window means, D20 ratio, gate verdict."""
    early = [r["step_seconds"] for r in daily if r["day"] <= EARLY_WINDOW_DAYS]
    late = [r["step_seconds"] for r in daily if r["day"] >= LATE_WINDOW_START_DAY]
    if len(early) != EARLY_WINDOW_DAYS or len(late) != D20_DAYS - LATE_WINDOW_START_DAY + 1:
        return None, None, None, "NOT_MEASURED"
    early_mean = sum(early) / len(early)
    late_mean = sum(late) / len(late)
    ratio = late_mean / early_mean if early_mean > 0 else None
    if ratio is None:
        return early_mean, late_mean, None, "NOT_MEASURED"
    gate = "PASS" if ratio <= D20_GATE_RATIO else "FAIL"
    return early_mean, late_mean, ratio, gate


def _validate_shape(name, obj):
    try:
        result = obj.validate()
    except Exception as exc:  # noqa: BLE001 - shape table records failure
        return {"world": name, "shape": "RAISED", "passed": False,
                "error": str(exc)}
    if isinstance(result, tuple):
        return {"world": name, "shape": f"{len(result)}-tuple",
                "passed": bool(result[0]), "gaps": list(result[2])
                if len(result) > 2 else []}
    return {"world": name, "shape": type(result).__name__,
            "passed": bool(getattr(result, "passed", result))}


BASELINE = {
    "ops": 347,
    "capital": 969513.1,
    "demographics": 26596.797048209828,
    "produced": 131375.1914591619,
    "household": 157638.9549002185,
    "institutional": 3018.811354031585,
    "dist_buys": 88879.47726585723,
    "dist_sales": 88879.47726585755,
    "hungry": 20098.45807969643,
    "unmet": 805350.7356411042,
    "closures": 5,
    "farms": 22,
    "validation_passed": True,
}


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def fmt_auto2(x):
    return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"


def fmt_auto2_safe(x):
    try:
        return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"
    except Exception:
        return str(x)


def fmt_auto2_raw(x):
    return f"{x:,.2f}" if abs(x - round(x)) > 0.01 else f"{x:,.0f}"


def fmt_dec(v, dec=1):
    return f"{v:,.{dec}f}"


def build_spine_figures(*, base_totals, chain, ckpt_info, ckpt_note,
                        d20_gate, days, early_mean, f5_rows, f5_stepped,
                        fert_totals, gaps, identity_verdict, late_mean,
                        passed, ratio, spine, spine_rows, totals, world):
    return {
        "days": days,
        "ops": len(world.fertility.cw.operations),
        "capital": round(world.fertility.cw.capital, 2),
        "demographics": base_totals.get("demographics_total"),
        "settlements_operating": base_totals.get("settlements_operating"),
        "settlements_population": base_totals.get("settlements_population"),
        "bail_set": base_totals.get("bail_set"),
        "bail_posted": base_totals.get("bail_posted"),
        "register_prison": base_totals.get("register_prison"),
        "security_prison": base_totals.get("security_prison"),
        "contracts": base_totals.get("market_contracts_total"),
        "food": {k: v for k, v in totals.items() if k.startswith("fc_")},
        "validation_passed": passed,
        "validation_gaps": gaps,
        "checkpoint_day30": ckpt_info,
        "checkpoint_note": ckpt_note,
        "closures": chain.closures,
        "fertility": fert_totals,
        "spine": {
            "leg_steps": int(getattr(spine.base, "leg_steps", 0)),
            "days": int(spine.day),
            "records": len(spine_rows),
            "identity_verdict": identity_verdict,
            "border_cash_max": max((r.border_cash_max for r in spine_rows), default=0.0),
            "food_identity_max": max((r.food_identity_max for r in spine_rows), default=0.0),
            "shared_flow_cum": float(spine.base.totals()["shipped_qty"]),
            "shared_flow_nonzero": bool(
                float(spine.base.totals()["shipped_qty"]) > 0.0
            ),
            "border_shipments": int(totals.get("cb_shipments", 0)),
            "border_delivered_qty": float(totals.get("cb_delivered_qty", 0.0)),
            "d20_early_mean": early_mean,
            "d20_late_mean": late_mean,
            "d20_ratio": ratio,
            "d20_gate": d20_gate,
        },
        "f5": {
            "days": int(world.day),
            "records": len(f5_rows),
            "all_three_stepped": bool(f5_stepped),
            "market_filled_total": float(
                totals.get("f5_market_filled_total", 0.0)),
            "market_filled_nonzero": bool(
                float(totals.get("f5_market_filled_total", 0.0)) > 0.0),
            "shared_records": int(totals.get("shared_records", 0)),
            "shared_market_filled_food": float(
                totals.get("shared_market_filled_food", 0.0)),
            "shared_unbacked_buys_food": float(
                totals.get("shared_unbacked_buys_food", 0.0)),
            "shared_sold_total": float(
                totals.get("shared_sold_total", 0.0)),
            "shared_balance_food": float(
                totals.get("shared_balance_food", 0.0)),
            "shared_settling_max_food": float(
                totals.get("shared_settling_max_food", 0.0)),
            "shared_settling_alarms_food": float(
                totals.get("shared_settling_alarms_food", 0.0)),
            "shared_settling_max": float(
                totals.get("shared_settling_max", 0.0)),
            "shared_settling_alarms": float(
                totals.get("shared_settling_alarms", 0.0)),
            "identity_gap_max_food": float(
                totals.get("f5_identity_gap_max_food", 0.0)),
            "sale_gap_max": float(totals.get("f5_sale_gap_max", 0.0)),
            "housing_check_errors": int(
                totals.get("f5_housing_check_errors", 0)),
            "g1_read_days": int(totals.get("g1_read_days", 0)),
            "g1_defaults_emitted": int(
                totals.get("g1_defaults_emitted", 0)),
            "g1_signals_delivered": int(
                totals.get("g1_signals_delivered", 0)),
            "g1_gaps": int(totals.get("g1_gaps", 0)),
            "g1_delivered_price_food_mean": totals.get(
                "g1_delivered_price_food_mean"),
            "holder_records": int(totals.get("holder_records", 0)),
            "holder_days_min": int(totals.get("holder_days_min", 0)),
            "holder_gap_max_food": float(
                totals.get("holder_gap_max_food", 0.0)),
            "holder_gap_max_grain": float(
                totals.get("holder_gap_max_grain", 0.0)),
            "holder_sales_total": float(
                totals.get("holder_sales_total", 0.0)),
            "holder_sales_food": float(
                totals.get("holder_sales_food", 0.0)),
            "holder_sales_to_households": float(
                totals.get("holder_sales_to_households", 0.0)),
            "holder_buys_from_shelf": float(
                totals.get("holder_buys_from_shelf", 0.0)),
            "holder_sales_holder_identified": int(
                totals.get("holder_sales_holder_identified", 0)),
            "holder_sellable_food": float(
                totals.get("holder_sellable_food", 0.0)),
            "shared_holder_gap_max_food": float(
                totals.get("shared_holder_gap_max_food", 0.0)),
            "shared_holder_gap_max_grain": float(
                totals.get("shared_holder_gap_max_grain", 0.0)),
        },
    }


# ---------------------------------------------------------------------
# C1 vault conservation emission (register 4772-4778)
# ---------------------------------------------------------------------

def _c1_walk(root):
    """Vars-traversal of the world graph (the layers' own _walk
    pattern): yields every reachable object exactly once."""
    seen = set()
    stack = [root]
    while stack:
        obj = stack.pop()
        if obj is None or id(obj) in seen:
            continue
        seen.add(id(obj))
        yield obj
        try:
            vals = list(vars(obj).values())
        except Exception:
            continue
        for v in vals:
            if isinstance(v, dict):
                stack.extend(v.values())
            elif isinstance(v, (list, tuple)):
                stack.extend(v)
            elif hasattr(v, "__dict__"):
                stack.append(v)


def emit_vault_conservation(out_dir, world):
    """Write <out_dir>/Conservation.csv from validate() captures.

    Reads the read-only _c1_capture records the demographics /
    expansion / towns_capital validate legs stored on their
    layer objects (register 4772-4778). Returns a summary dict:
    {"status": "MEASURED"|"NOT_MEASURED", "verdict": bool,
    "legs": {leg: {rows, max_abs_diff, tolerance, verdict}},
    "rows": n, "csv": path}. When no layer captured (validate()
    not called), writes a header-only CSV and reports
    NOT_MEASURED with verdict False. Read-only: never writes
    sim state.
    """
    import os as _os

    from world_sim.fixture_conservation import (
        summarise_vault_conservation,
        write_vault_conservation_csv,
    )

    captures = {}
    for obj in _c1_walk(world):
        cap = getattr(obj, "_c1_capture", None)
        if isinstance(cap, dict):
            for leg, leg_rows in cap.items():
                captures.setdefault(leg, []).extend(leg_rows)
    rows = []
    for leg in ("cohort", "expansion", "expansion_ledger"):
        for town, total, expected, diff in captures.get(leg, []):
            rows.append((leg, town, float(total), float(expected),
                         float(diff)))
    _os.makedirs(out_dir, exist_ok=True)
    csv_path = _os.path.join(_os.fspath(out_dir), "Conservation.csv")
    write_vault_conservation_csv(csv_path, rows)
    summary = summarise_vault_conservation(rows)
    return {
        "status": "MEASURED" if rows else "NOT_MEASURED",
        "verdict": bool(summary["verdict"]),
        "legs": {leg: summary[leg]
                 for leg in ("cohort", "expansion", "expansion_ledger")},
        "rows": len(rows),
        "csv": csv_path,
    }
