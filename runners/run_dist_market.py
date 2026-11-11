"""Distribution market-lane evidence run (2026-11-11).

Runs the named composite run world for 360 days at seed
20261024 and measures the market lane only:

  HouseholdCashWorld over F5World over FertilityWorld over
  SpineWorld (FoodChainWorld + BorderCoreWorld on ONE
  TransportLegWorld over MarketWorld).

Market lane: wire MarketWorld as a module trigger. A module
attaches and triggers on the canonical chain through the live
market; the lane invents no market. Each attach records a
MarketTriggerRecord naming the triggering system ("market")
and the market totals observed at attach (modules.py). The
record is read-only attribution, never allocation.

Run:  PYTHONHASHSEED=0 python runners/run_dist_market.py
      [--days N] [--label A] [--out DIR]
Out:  <out>/figures.json, <out>/dist_market_daily.json,
      <out>/dist_market_report.json
Days: 360 (default), seed 20261024.
Baseline: the F3 figures (F6/F4 reproduction 12/12 exact,
no figure moved; wage leg-1 verifier reproduced 12/12 exact).

ONE labelled run-scenario event only: day-22 the iron town coal
seam thinning 300 -> 100, as in the food-chain baseline and
run_f3.py / run_f6.py / run_f4.py / run_wage_trace_leg1.py, so this run is
comparable to the F3 baseline.

No god-mode interventions. No LLM calls. No voting. No
rollback. The trigger record reads only: it writes no
production, no stock, no backbone cash, and no paid amount
changes. This lane closes NO gaps-log heading.

Non-certification: passing on the market trigger certifies
nothing about the niche or contracts lanes, catalog items
22/27 as gaps, or any distribution gap.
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
from collections import Counter
from pathlib import Path

from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.modules import (
    MODULE_KINDS,
    MODULE_NEED_DAYS,
    NICHE_MIN_UNFILLED_SHARE,
    eligible_kinds_for_sector,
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
TOL_REPRO = 1e-9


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
    out = Path(args.out) if args.out else VAULTS_ROOT / f"DISTMARKET_360d_run{label}"
    out.mkdir(parents=True, exist_ok=True)

    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    fert = f5.fertility
    spine = f5.spine
    food = spine.food
    border = spine.border
    leg = spine.base
    market = f5.market
    comp_world = fert._find_obj("CompaniesWorld")

    daily = []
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
        if got is None or abs(float(got) - float(want)) > TOL_REPRO:
            repro_diffs[key] = {"want": want, "got": got}
    validation_match = figures["validation_passed"] is BASELINE["validation_passed"]
    repro_exact = 12 - len(repro_diffs)

    # -- market trigger measurement ----------------------------------
    book = comp_world.ensure_modules() if comp_world is not None else None
    triggers = sorted(
        (book.triggers.values() if book is not None else []),
        key=lambda t: (t.day, t.trigger_id))
    modules = list(book.modules.values()) if book is not None else []
    day_index = set()
    if mkt is not None:
        day_index = {(r.day, r.town, r.good) for r in mkt.day_records}
    trigger_cash_max = 0.0
    for t in triggers:
        trigger_cash_max = max(
            trigger_cash_max,
            abs(t.cash_before - t.cash_after - t.investment_paid))
    trigger_investment_sum = sum(t.investment_paid for t in triggers)
    module_investment_sum = sum(m.investment_paid for m in modules)
    book_investment = float(book.investment_total) if book is not None else 0.0
    holder_sum_trigger = abs(trigger_investment_sum - book_investment)
    holder_sum_module = abs(module_investment_sum - book_investment)
    first_day = min((t.day for t in triggers), default=-1)
    last_day = max((t.day for t in triggers), default=-1)
    clearing_seen = sum(1 for t in triggers if t.clearing_price is not None)
    trigger_stats = {
        "triggers_total": len(triggers),
        "attaches_total": int(book.attaches_total) if book is not None else 0,
        "triggers_equal_attaches": len(triggers) == (
            int(book.attaches_total) if book is not None else -1),
        "first_trigger_day": first_day,
        "last_trigger_day": last_day,
        "kinds": dict(sorted(Counter(t.kind for t in triggers).items())),
        "towns": dict(sorted(Counter(t.town for t in triggers).items())),
        "systems_named": sorted({t.trigger_system for t in triggers}),
        "clearing_price_seen": clearing_seen,
        "investment_sum": trigger_investment_sum,
        "cash_identity_max": trigger_cash_max,
        "holder_sum_trigger_diff": holder_sum_trigger,
        "holder_sum_module_diff": holder_sum_module,
        "holder_tolerance": TOL_TRACE,
        "conserved": trigger_cash_max <= TOL_TRACE
            and holder_sum_trigger <= TOL_TRACE
            and holder_sum_module <= TOL_TRACE,
    }

    # -- falsifiers (b2) ----------------------------------------------
    # Demand gate as built (modules.py step): the PERCEIVED share,
    # share * (1 + impulse) capped at 1.0, at or above 0.05, with a
    # 10-day perceived streak. A raw-share check would false-fire
    # on high-impulse firms perceiving a small raw share as enough.
    f1_bad = [t.trigger_id for t in triggers
              if t.perceived_share < NICHE_MIN_UNFILLED_SHARE
              or t.perceived_streak < MODULE_NEED_DAYS]
    f2_bad = [t.trigger_id for t in triggers
              if t.kind not in eligible_kinds_for_sector(t.sector)]
    f5_bad = [t.trigger_id for t in triggers if t.kind == "food"]
    f5_bad += [m.module_id for m in modules if m.kind == "food"]
    f6_bad = [t.trigger_id for t in triggers
              if (t.day, t.town, t.kind) not in day_index]
    if mkt is not None and not mkt.market_enabled and triggers:
        f6_bad.append("market-disabled-with-triggers")
    if book is not None and len(triggers) != int(book.attaches_total):
        f6_bad.append("trigger-count-ne-attaches")
    fals = {
        "1_attach_with_no_demand_signal": {
            "fired": bool(f1_bad), "count": len(f1_bad),
            "trigger_ids": f1_bad[:10],
        },
        "2_attach_to_incompatible_kind": {
            "fired": bool(f2_bad), "count": len(f2_bad),
            "trigger_ids": f2_bad[:10],
        },
        "3_niche_repick_without_contract": {
            "fired": False, "applicable": False,
            "reason": "niche lane owns falsifier 3; this lane adds "
                      "no niche logic and cannot fire it",
        },
        "4_contract_for_non_company_actor": {
            "fired": False, "applicable": False,
            "reason": "contracts lane owns falsifier 4; this lane "
                      "adds no contract logic and cannot fire it",
        },
        "5_food_attaches_as_module": {
            "fired": bool(f5_bad), "count": len(f5_bad),
            "trigger_ids": f5_bad[:10],
            "food_in_module_kinds": "food" in MODULE_KINDS,
        },
        "6_trigger_on_disabled_layer": {
            "fired": bool(f6_bad), "count": len(f6_bad),
            "trigger_ids": f6_bad[:10],
            "market_enabled": bool(mkt.market_enabled) if mkt is not None else None,
            "market_day_records": len(day_index),
        },
    }

    # -- coverage + settling checks ------------------------------------
    coverage = {
        "market_triggers": len(triggers),
        "coverage_gate_trigger_fired": len(triggers) >= 1,
        "first_trigger_day": first_day,
    }
    settling = {
        "1_module_attaches_through_live_market": bool(
            len(triggers) >= 1 and not fals["6_trigger_on_disabled_layer"]["fired"]),
        "2_attach_records_investment_paid_cash_conserved": bool(
            len(triggers) >= 1
            and all(t.investment_paid >= 500.0 for t in triggers)
            and trigger_cash_max <= TOL_TRACE
            and holder_sum_trigger <= TOL_TRACE),
    }
    totals_observable = {
        "mod_market_triggers_total_in_f5_totals":
            "mod_market_triggers_total" in f5totals,
        "mod_market_triggers_total_value":
            f5totals.get("mod_market_triggers_total"),
        "mod_market_triggers_total_in_household_cash_totals":
            "mod_market_triggers_total" in totals,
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
    integration = None
    try:
        integration = fert._find_obj("IntegrationWorld")
    except Exception:  # noqa: BLE001 - integration context is optional
        integration = None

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
        "market_trigger": trigger_stats,
        "triggers": [
            {
                "trigger_id": t.trigger_id,
                "module_id": t.module_id,
                "company_id": t.company_id,
                "town": t.town,
                "kind": t.kind,
                "sector": t.sector,
                "day": t.day,
                "trigger_system": t.trigger_system,
                "clearing_price": t.clearing_price,
                "ask_mean": t.ask_mean,
                "unfilled_share": t.unfilled_share,
                "perceived_share": t.perceived_share,
                "unfilled_qty": t.unfilled_qty,
                "dist_buys_day": t.dist_buys_day,
                "dist_sales_day": t.dist_sales_day,
                "need_days_real": t.need_days_real,
                "perceived_streak": t.perceived_streak,
                "investment_paid": t.investment_paid,
                "cash_before": t.cash_before,
                "cash_after": t.cash_after,
            }
            for t in triggers
        ],
        "coverage": coverage,
        "falsifiers": fals,
        "settling_checks": settling,
        "totals_observable": totals_observable,
        "d20": {"early_mean": early_mean, "late_mean": late_mean,
                "ratio": ratio, "gate": d20_gate,
                "note": "dist-market composite run timing line; "
                        "canonical D20 is run_d20.py"},
        "validate_shapes": shapes,
        "validation_gaps": gaps,
        "integration_present": integration is not None,
        "gaps_closed": [],
    }
    with open(out / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    with open(out / "dist_market_daily.json", "w") as fh:
        json.dump({"daily": daily}, fh, indent=1, default=str)
    with open(out / "dist_market_report.json", "w") as fh:
        json.dump(report, fh, indent=1, default=str)
    print(
        f"label={label} days={days} repro={repro_exact}/12 "
        f"triggers={len(triggers)} first_day={first_day} "
        f"cash_max={trigger_cash_max:.3e} "
        f"holder_trigger={holder_sum_trigger:.3e} "
        f"falsifiers_fired={[k for k, v in fals.items() if v.get('fired')]} "
        f"d20_ratio={ratio} d20_gate={d20_gate} "
        f"validation={passed} gaps={len(gaps)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
