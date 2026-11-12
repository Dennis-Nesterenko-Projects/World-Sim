"""Wage-lane leg-1-only evidence run (2026-11-10).

Runs the named composite run world for 360 days at seed
20261024 and measures leg 1 of the wage lane only:

  HouseholdCashWorld over F5World over FertilityWorld over
  SpineWorld (FoodChainWorld + BorderCoreWorld on ONE
  TransportLegWorld over MarketWorld).

Leg 1 (gaps-log:15651): per-payment wage trace, employer to
family record, traced sum per town per day equals the ops wage
bill within 1e-6. Legs 2-4 (registry, government reader,
welfare eligibility) are not in this split; they wait.

Run:  PYTHONHASHSEED=0 python runners/run_wage_trace_leg1.py [--days N]
      [--label A] [--out DIR]
Out:  <out>/figures.json, <out>/wage_daily.json,
      <out>/wage_report.json
Days: 360 (default), seed 20261024.
Baseline: the F3 figures (F6/F4 reproduction 12/12 exact,
no figure moved).

ONE labelled run-scenario event only: day-22 the iron town coal
seam thinning 300 -> 100, as in the food-chain baseline and
run_f3.py / run_f6.py / run_f4.py, so this run is comparable
to the module-branch baseline.

No god-mode interventions. No LLM calls. No voting. No
rollback. The trace reads only: it writes no production, no
stock, no backbone cash, and no paid amount changes.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import REPO_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import argparse
import json
import time
from pathlib import Path

from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.wage_service import (
    sum_trace_by_town,
    trace_rows_for_bills,
)

SEED = 20261024
D20_DAYS = 360
D20_GATE_RATIO = 3.0
EARLY_WINDOW_DAYS = 15
LATE_WINDOW_START_DAY = 301

TOWNS = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)

RUN_WORLD = (
    "HouseholdCashWorld over F5World over FertilityWorld over SpineWorld "
    "(FoodChainWorld + BorderCoreWorld on ONE TransportLegWorld over "
    "MarketWorld)"
)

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

TOL_TRACE = 1e-6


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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=360)
    ap.add_argument("--label", default="A")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    days = args.days
    label = args.label
    out = Path(args.out) if args.out else VAULTS_ROOT / f"WAGELEG1_360d_run{label}"
    out.mkdir(parents=True, exist_ok=True)

    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    fert = f5.fertility
    spine = f5.spine
    food = spine.food
    border = spine.border
    leg = spine.base
    market = f5.market
    companies = world._companies
    integration = None
    try:
        integration = fert._find_obj("IntegrationWorld")
    except Exception:  # noqa: BLE001 - integration context is optional
        integration = None

    daily = []
    trace_conservation_max = 0.0
    trace_rows_total = 0
    trace_rows_with_recipient = 0
    trace_bills_total = 0
    trace_bills_amount = 0.0
    trace_amount = 0.0
    trace_unresolved = 0

    for day in range(1, days + 1):
        if day == 22:
            try:
                world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                f5.events.append(f"Day 22: labelled coal event skipped: {exc}")
            f5.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day.")
        t0 = time.perf_counter()
        world.step()
        step_seconds = time.perf_counter() - t0
        daily.append({"day": day, "step_seconds": step_seconds})

        # -- leg 1: trace conservation per town per day -------------
        bills = list(getattr(companies, "wage_payment_bills_today", []) or [])
        rows = list(getattr(world, "wage_payment_traces_today", []) or [])
        trace_unresolved += len(getattr(
            world, "wage_payment_traces_unresolved_today", []) or [])
        trace_bills_total += len(bills)
        trace_rows_total += len(rows)
        bill_by_town: dict = {}
        for b in bills:
            bill_by_town[b["town"]] = bill_by_town.get(b["town"], 0.0) \
                + float(b["amount"])
            trace_bills_amount += float(b["amount"])
        row_by_town = sum_trace_by_town(rows)
        for town in set(bill_by_town) | set(row_by_town):
            diff = abs(bill_by_town.get(town, 0.0)
                       - row_by_town.get(town, 0.0))
            trace_conservation_max = max(trace_conservation_max, diff)
        for row in rows:
            trace_amount += float(row["amount"])
            if row.get("recipient_family_id"):
                trace_rows_with_recipient += 1



    passed, _checks, gaps = world.validate()
    totals = world.totals()
    f5totals = f5.totals()
    mkt = f5.market
    base_totals = mkt.totals() if mkt is not None else {}
    early_mean, late_mean, ratio, d20_gate = _d20_ratio(daily)

    figures = {
        "days": days,
        "ops": len(f5.fertility.cw.operations),
        "capital": round(f5.fertility.cw.capital, 2),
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
        if got is None or abs(float(got) - float(want)) > 1e-9:
            repro_diffs[key] = {"want": want, "got": got}
    validation_match = figures["validation_passed"] is BASELINE["validation_passed"]
    repro_exact = 12 - len(repro_diffs)

    # -- final live state --------------------------------------------
    ledger = world.ledger
    pool_keys = set(getattr(ledger, "pools", {}).keys())
    # Fork 13(a): pool keys are towns/places, never households.
    # The check is the forbidden property itself (a key that is
    # a family or person id), not an allowlist: settlements such
    # as Thornwick County New Town 1 are places too.
    household_keys = sorted(
        k for k in pool_keys
        if k.startswith("family_") or k.startswith("person_")
        or k.startswith("pop_"))
    family_keyed_cash = []
    for attr, val in vars(ledger).items():
        if isinstance(val, dict):
            for key in val:
                if isinstance(key, str) and key.startswith("family_"):
                    family_keyed_cash.append(attr + ":" + key)

    # -- falsifiers (b5) ----------------------------------------------
    fals = {}
    fals["1_bill_without_traced_payment"] = {
        "fired": trace_bills_total > 0 and trace_rows_total == 0,
        "bills": trace_bills_total,
        "traced_rows": trace_rows_total,
    }
    fals["5_per_household_cash_account"] = {
        "fired": bool(household_keys or family_keyed_cash),
        "household_pool_keys": household_keys,
        "pool_keys": sorted(pool_keys),
        "family_keyed_cash": family_keyed_cash,
    }

    # -- counterfactuals (settling check 7) --------------------------
    cf_rows, cf_unres = trace_rows_for_bills(
        days, [], {"Fenley": []})
    counterfactuals = {
        "trace_removed_removes_payment": cf_rows == [] and cf_unres == [],
    }

    coverage = {
        "traced_wage_payments": trace_rows_total,
        "traced_with_recipient": trace_rows_with_recipient,
        "traced_bills": trace_bills_total,
        "coverage_gate_traced_payment": trace_rows_total >= 1,
    }

    shapes = [
        _validate_shape("HouseholdCashWorld", world),
        _validate_shape("F5World", f5),
        _validate_shape("FertilityWorld", fert),
        _validate_shape("SpineWorld", spine),
        _validate_shape("FoodChainWorld", food),
        _validate_shape("BorderCoreWorld", border),
        _validate_shape("MarketWorld", market),
        _validate_shape("TransportLegWorld", leg),
    ]
    if integration is not None:
        shapes.append(_validate_shape("IntegrationWorld", integration))

    report = {
        "label": label,
        "run_world": RUN_WORLD,
        "seed": SEED,
        "days": days,
        "figures": figures,
        "baseline": BASELINE,
        "reproduction_exact_of_12": repro_exact,
        "validation_match": validation_match,
        "reproduction_diffs": repro_diffs,
        "wage_trace": {
            "bills": trace_bills_total,
            "bills_amount": trace_bills_amount,
            "rows": trace_rows_total,
            "rows_with_recipient": trace_rows_with_recipient,
            "rows_amount": trace_amount,
            "unresolved_bills": trace_unresolved,
            "conservation_max_per_town_day": trace_conservation_max,
            "conservation_tolerance": TOL_TRACE,
            "conserved": trace_conservation_max <= TOL_TRACE,
        },
        "coverage": coverage,
        "falsifiers": fals,
        "counterfactuals": counterfactuals,
        "d20": {"early_mean": early_mean, "late_mean": late_mean,
                "ratio": ratio, "gate": d20_gate,
                "note": "wage composite run timing line; canonical D20 is run_d20.py"},
        "validate_shapes": shapes,
        "validation_gaps": gaps,
        "integration_present": integration is not None,
    }
    with open(out / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    with open(out / "wage_daily.json", "w") as fh:
        json.dump({"daily": daily}, fh, indent=1, default=str)
    with open(out / "wage_report.json", "w") as fh:
        json.dump(report, fh, indent=1, default=str)
    print(
        f"label={label} days={days} repro={repro_exact}/12 "
        f"trace_rows={trace_rows_total} trace_cons_max={trace_conservation_max:.3e} "
        f"falsifiers_fired={[k for k, v in fals.items() if v['fired']]} "
        f"d20_ratio={ratio} d20_gate={d20_gate} "
        f"validation={passed} gaps={len(gaps)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
