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
# C1 vault conservation emission (register 4772-4778, as repaired
# by the cascade panel register 4834-4841 (a2): the helper COMPUTES
# the three legs from live world state instead of reading validate()
# captures — the validate cascades do not reach all three legs from
# every runner top. No base.validate() calls are added anywhere.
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


def _c1_find(root, type_name):
    """First object of the named type in the vars-graph walk, or None."""
    for obj in _c1_walk(root):
        if type(obj).__name__ == type_name:
            return obj
    return None


def _c1_cohort_rows(demo, exp):
    """Cohort leg, same arithmetic as DemographicsWorld.validate():
    per town in exp._union_towns() only (the settlement lines at
    demographics.py:1165+ are NOT this leg's row set)."""
    rows = []
    for town in exp._union_towns():
        tc = demo.cohorts[town]
        expected = (exp.remaining_population(town)
                    + tc.births_total - tc.deaths_total)
        rows.append((str(town), float(tc.total), float(expected),
                     float(tc.total) - float(expected)))
    return rows


def _c1_expansion_rows(exp):
    """Expansion leg, same arithmetic as ExpansionWorld.validate():
    per-country rows keyed by country_id plus the global "ALL" row."""
    from world_sim.country_registry import get_registry

    reg = get_registry(exp.cw)
    rows = []
    for entry in reg.entries_in_order():
        etowns = entry.towns
        eset = [s for s in exp.settlements
                if exp._settlement_country(s) == entry.country_id]
        etotal = (sum(exp.remaining_population(t) for t in etowns)
                  + sum(s.population for s in eset))
        eday1 = sum(exp._town_population(t) for t in etowns)
        rows.append((str(entry.country_id), float(etotal),
                     float(eday1), float(etotal) - float(eday1)))
    total = sum(exp.remaining_population(t) for t in exp._union_towns()) + sum(
        s.population for s in exp.settlements)
    day1 = sum(exp._town_population(t) for t in exp._union_towns())
    rows.append(("ALL", float(total), float(day1),
                 float(total) - float(day1)))
    return rows


def _c1_ledger_baseline(exp):
    """Expansion-ledger baseline, same rule as
    TownsCapitalWorld.validate(): the geography constant, unless
    generated pre-sim history recorded day-0 populations on the
    expansion object (history_gen.py)."""
    from world_sim.expansion import TOWN_POPULATION
    from world_sim.services import TOWNS

    day0 = getattr(exp, "history_day0_populations", None) \
        if exp is not None else None
    if day0:
        return sum(day0.get(t, TOWN_POPULATION.get(t, 0.0))
                   for t in TOWNS)
    return sum(TOWN_POPULATION.values())


def _c1_ledger_row(exp):
    """Expansion-ledger leg reimplemented from the located
    ExpansionWorld: same arithmetic as
    TownsCapitalWorld.expansion_population_total() (origin-remaining
    over TOWNS plus settlements) with the same baseline rule.
    Used when no TownsCapitalWorld is in the graph (DE/E tops)."""
    from world_sim.services import TOWNS

    total = (sum(exp.remaining_population(t) for t in TOWNS)
             + sum(s.population for s in exp.settlements))
    baseline = _c1_ledger_baseline(exp)
    return ("ALL", float(total), float(baseline),
            float(total) - float(baseline))


def emit_vault_conservation(out_dir, world):
    """Write <out_dir>/Conservation.csv from live world state.

    Locates DemographicsWorld / ExpansionWorld / TownsCapitalWorld
    via the vars-graph walk and computes each leg's rows with the
    same arithmetic the validate() legs use (cohort:
    demographics.py:1141-1146 town loop only; expansion:
    expansion.py:1311 per-country + :1320 global; ledger:
    towns_capital.py:419-428 + baseline :588-595, reimplemented
    from the ExpansionWorld when no TownsCapitalWorld is present).
    Per-leg status in the returned summary is MEASURED when the
    leg's objects were located, NOT_MEASURABLE_BY_CONSTRUCTION
    when the world contains no substrate for the leg (no
    DemographicsWorld / cohort store, no ExpansionWorld, no
    TownsCapitalWorld + no ExpansionWorld). A located object whose
    arithmetic fails raises: a missing measurement for a present
    object is a defect, never NOT_MEASURABLE. Prints one
    C1_CONSERVATION_SUMMARY JSON line to stdout so the measurement
    driver can persist the per-leg statuses (the CSV alone cannot
    distinguish absent-by-construction from absent-by-omission).
    Read-only: never writes sim state.
    """
    import json as _json
    import os as _os

    from world_sim.fixture_conservation import (
        summarise_vault_conservation,
        write_vault_conservation_csv,
    )

    demo = _c1_find(world, "DemographicsWorld")
    exp = _c1_find(world, "ExpansionWorld")
    tc = _c1_find(world, "TownsCapitalWorld")
    rows = []
    statuses = {}
    if demo is not None:
        for row in _c1_cohort_rows(demo, demo.exp):
            rows.append(("cohort",) + row)
        statuses["cohort"] = "MEASURED"
    else:
        statuses["cohort"] = "NOT_MEASURABLE_BY_CONSTRUCTION"
    if exp is not None:
        for row in _c1_expansion_rows(exp):
            rows.append(("expansion",) + row)
        statuses["expansion"] = "MEASURED"
    else:
        statuses["expansion"] = "NOT_MEASURABLE_BY_CONSTRUCTION"
    if tc is not None:
        total = tc.expansion_population_total()
        baseline = _c1_ledger_baseline(exp)
        rows.append(("expansion_ledger", "ALL", float(total),
                     float(baseline), float(total) - float(baseline)))
        statuses["expansion_ledger"] = "MEASURED"
    elif exp is not None:
        rows.append(("expansion_ledger",) + _c1_ledger_row(exp))
        statuses["expansion_ledger"] = "MEASURED"
    else:
        statuses["expansion_ledger"] = "NOT_MEASURABLE_BY_CONSTRUCTION"
    _os.makedirs(out_dir, exist_ok=True)
    csv_path = _os.path.join(_os.fspath(out_dir), "Conservation.csv")
    write_vault_conservation_csv(csv_path, rows)
    summary = summarise_vault_conservation(rows, statuses)
    result = {
        "status": "MEASURED" if rows else "NOT_MEASURED",
        "verdict": bool(summary["verdict"]),
        "legs": {leg: summary[leg]
                 for leg in ("cohort", "expansion", "expansion_ledger")},
        "rows": len(rows),
        "csv": csv_path,
        "located": {
            "DemographicsWorld": demo is not None,
            "ExpansionWorld": exp is not None,
            "TownsCapitalWorld": tc is not None,
        },
    }
    print("C1_CONSERVATION_SUMMARY " + _json.dumps(result, default=str),
          flush=True)
    return result
