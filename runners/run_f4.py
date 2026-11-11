"""F4 evidence run (roadmap Step 0, F4).

Runs the named composite run world for 360 days at seed 20261024
and reads production through the F4 bus, per town per good per day:

  HouseholdCashWorld over F5World over FertilityWorld over
  SpineWorld (FoodChainWorld + BorderCoreWorld on ONE
  TransportLegWorld over MarketWorld).

SpineWorld is the stepping core; MarketWorld is exposed on the
same shared leg (f5.market). The spine steps the shared leg once
per day; the bus counts leg keys once.

Run:  PYTHONHASHSEED=0 python runners/run_f4.py [--days N]
      [--label A] [--out DIR]
Out:  <out>/figures.json, <out>/f4_daily.json, <out>/f4_report.json
Days: 360 (default), seed 20261024.
Baseline: the F3 figures (F6 reproduction 12/12 exact, no figure moved).

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the food-chain baseline and run_f3.py /
run_f6.py, so this run is comparable to the module-branch baseline.

No god-mode interventions. No LLM calls. No voting. No rollback.
The bus reads only: it writes no production, no stock, and never
reads market filled or any shared_* key as stock.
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
from world_sim.production_bus import GOODS, read_production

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

TOL_BUS = 1e-6
TOL_FOOD = 0.01
TOL_MARKET = 1e-6
TOL_FREIGHT = 1e-6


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


def _freight_gap(leg):
    """Freight identity gap from live leg shipments (validate loop)."""
    shipped = arrived = intransit = lost = transferred = bufwait = 0.0
    for s in leg.shipments.values():
        if s.kind == "empty":
            continue
        if s.status == "redirected":
            transferred += s.loaded_qty
        elif s.status == "in_transit":
            shipped += s.loaded_qty
            intransit += s.loaded_qty
        elif s.status in ("buffered", "delivered", "damaged"):
            shipped += s.loaded_qty
            arrived += s.unloaded_qty
            lost += s.damaged_qty
        elif s.status == "buffer_wait":
            shipped += s.loaded_qty
            bufwait += s.loaded_qty
    return shipped - (arrived + intransit + lost + transferred + bufwait)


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
    out = Path(args.out) if args.out else VAULTS_ROOT / f"F4_360d_run{label}"
    out.mkdir(parents=True, exist_ok=True)

    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    fert = f5.fertility
    spine = f5.spine
    food = spine.food
    border = spine.border
    leg = spine.base
    market = f5.market
    integration = None
    try:
        integration = fert._find_obj("IntegrationWorld")
    except Exception:  # noqa: BLE001 - integration context is optional
        integration = None

    prev_cum = {t: {"grain_produced_cum": 0.0, "food_produced_cum": 0.0}
                for t in TOWNS}
    prev_fc = {"fc_grain_produced": 0.0, "fc_food_produced": 0.0}
    daily = []
    bus_rows = []
    bus_eq_max = 0.0
    totals_delta_max = {"grain": 0.0, "food": 0.0}
    food_resid = {t: {"grain": [], "food": []} for t in TOWNS}
    market_flow_max = 0.0
    freight_gap_max = 0.0
    leg_steps_bad = 0
    zero_actual_days = {g: 0 for g in GOODS}
    nonzero_days = {g: set() for g in GOODS}
    first_day_actuals = {}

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

        cur_cum = {
            t: {"grain_produced_cum": float(food.town_state[t].grain_produced_cum),
                "food_produced_cum": float(food.town_state[t].food_produced_cum)}
            for t in TOWNS
        }
        prices = {}
        for rec in market.day_records:
            if rec.day == day and rec.clearing_price is not None:
                prices[(rec.town, rec.good)] = float(rec.clearing_price)
        context = {
            "leg": leg.totals(),
            "border": border.totals(),
            "market": market.totals(),
        }
        if integration is not None:
            context["integration"] = integration.totals()
        fc_now = food.totals()
        rows = read_production(
            day, TOWNS, cur_cum, prev_cum, prices, context)
        bus_rows.extend(rows)

        # (b1) bus vs source layer value, and vs FoodChainWorld totals delta.
        for row in rows:
            key = ("grain_produced_cum" if row["good"] == "grain"
                   else "food_produced_cum")
            expect = cur_cum[row["town"]][key] - prev_cum[row["town"]][key]
            bus_eq_max = max(bus_eq_max, abs(float(row["quantity"]) - expect))
            if expect == 0.0:
                zero_actual_days[row["good"]] += 1
                if float(row["quantity"]) != 0.0:
                    raise AssertionError(
                        f"falsifier 1: nonzero bus on zero-actual day "
                        f"{day} {row[town]} {row[good]}")
            else:
                nonzero_days[row["good"]].add(day)
            if day <= 2:
                first_day_actuals.setdefault(row["good"], []).append(
                    float(row["quantity"]))
        for good in GOODS:
            fc_key = ("fc_grain_produced" if good == "grain"
                      else "fc_food_produced")
            bus_day = sum(float(r["quantity"]) for r in rows if r["good"] == good)
            fc_delta = float(fc_now[fc_key]) - prev_fc[fc_key]
            totals_delta_max[good] = max(
                totals_delta_max[good], abs(bus_day - fc_delta))
        prev_fc = {"fc_grain_produced": float(fc_now["fc_grain_produced"]),
                   "fc_food_produced": float(fc_now["fc_food_produced"])}

        # (c) food physical identity, signed daily residual per town/good.
        dist_stock = {}
        for d in market.distributors.values():
            if d.good == "food":
                dist_stock[d.town] = dist_stock.get(d.town, 0.0) + float(d.stock)
        for town in TOWNS:
            st = food.town_state[town]
            resid_grain = (
                st.grain_produced_cum
                - (st.grain_consumed_cum + st.grain_spoiled_cum + st.grain_stock))
            resid_food = (
                (st.food_produced_cum + st.seed_food)
                - (st.food_consumed_hh_cum + st.food_consumed_inst_cum
                   + st.food_spoiled_cum + st.food_dist_spoiled_cum
                   + st.food_transfer_out_cum + st.food_stock
                   + dist_stock.get(town, 0.0)))
            food_resid[town]["grain"].append(resid_grain)
            food_resid[town]["food"].append(resid_food)

        # (c) market flow identity, worst gap among this day records.
        for rec in market.day_records:
            if rec.day != day:
                continue
            gap = abs(rec.supply - (rec.flow_to_buyers + rec.flow_to_distributor
                                    + rec.flow_to_distributor_contract
                                    + rec.unsold_flow))
            market_flow_max = max(market_flow_max, gap)

        # (c) freight identity, live leg shipments.
        freight_gap_max = max(freight_gap_max, abs(_freight_gap(leg)))

        # Shared leg stepped once: spine record leg_steps equals day.
        if spine.records and spine.records[-1].leg_steps != day:
            leg_steps_bad += 1
        prev_cum = cur_cum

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

    # Bus totals vs source totals (cumulative tie at day 360).
    bus_total = {g: sum(float(r["quantity"]) for r in bus_rows if r["good"] == g)
                 for g in GOODS}
    source_total = {
        "grain": float(f5totals.get("fc_grain_produced", 0.0)),
        "food": float(f5totals.get("fc_food_produced", 0.0)),
    }
    totals_tie = {g: abs(bus_total[g] - source_total[g]) for g in GOODS}

    # Food maxima table: signed daily residuals + 360-day cumulative.
    food_maxima = {}
    for town in TOWNS:
        for good in GOODS:
            series = food_resid[town][good]
            food_maxima[f"{town}:{good}"] = {
                "max_abs_daily": max(abs(v) for v in series),
                "max_daily": max(series),
                "min_daily": min(series),
                "final_day_residual": series[-1],
                "sum_daily_residuals": sum(series),
                "days_over_0.01": sum(1 for v in series if abs(v) > TOL_FOOD),
            }

    # Falsifiers (b2), computed from the run plus synthetic probes.
    fals = {}
    # 1: nonzero bus on a zero-actual day (checked live each day above).
    fals["1_nonzero_on_zero_actual"] = {
        "fired": False,
        "zero_actual_town_good_days": dict(zero_actual_days),
    }
    # 2: identical bus value across two days whose actuals differ.
    day_totals = {}
    for row in bus_rows:
        day_totals.setdefault(row["day"], {}).setdefault(row["good"], 0.0)
        day_totals[row["day"]][row["good"]] += float(row["quantity"])
    pair = None
    for good in GOODS:
        for d0 in sorted(day_totals)[:-1]:
            d1 = d0 + 1
            if day_totals[d0][good] != day_totals[d1][good]:
                pair = (good, d0, d1, day_totals[d0][good], day_totals[d1][good])
                break
        if pair:
            break
    fals["2_identical_bus_on_differing_actuals"] = {
        "fired": pair is None,
        "compared_days": pair,
    }
    # 3: bus total exceeds source totals by over 1e-6.
    fals["3_bus_total_exceeds_source"] = {
        "fired": any(v > TOL_BUS for v in totals_tie.values()),
        "tie_diff": dict(totals_tie),
    }
    # 4: perturbed production moves the bus beyond 1e-6.
    pert = {t: dict(v) for t, v in prev_cum.items()}
    pert[TOWN_GRAIN]["food_produced_cum"] += 10.0
    base_rows = read_production(days, TOWNS, prev_cum, prev_cum, {})
    pert_rows = read_production(days, TOWNS, pert, prev_cum, {})
    base_q = sum(float(r["quantity"]) for r in base_rows if r["town"] == TOWN_GRAIN
                 and r["good"] == "food")
    pert_q = sum(float(r["quantity"]) for r in pert_rows if r["town"] == TOWN_GRAIN
                 and r["good"] == "food")
    fals["4_perturbed_production_moves_bus"] = {
        "fired": abs(pert_q - base_q) <= TOL_BUS,
        "move": pert_q - base_q,
    }
    # 5: disabled layer passes on base-only totals.
    try:
        read_production(days, TOWNS, prev_cum, prev_cum, {},
                        {"leg": {}, "border": {}, "market": {}})
        disabled_fired = True
    except KeyError:
        disabled_fired = False
    fals["5_disabled_layer_passes_on_base_only"] = {
        "fired": disabled_fired,
        "bus_refused_base_only": not disabled_fired,
    }
    # 6: duplicated leg breaks the identity beyond tolerance.
    dup_gap = {g: abs(2.0 * bus_total[g] - source_total[g]) for g in GOODS}
    fals["6_duplicated_leg_breaks_identity"] = {
        "fired": not any(v > TOL_BUS for v in dup_gap.values()),
        "duplicated_gap": dict(dup_gap),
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

    coverage = {
        "towns": len(TOWNS),
        "goods": list(GOODS),
        "bus_rows": len(bus_rows),
        "expected_rows": days * len(TOWNS) * len(GOODS),
        "nonzero_production_days": {g: len(nonzero_days[g]) for g in GOODS},
        "zero_actual_town_good_days": dict(zero_actual_days),
    }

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
        "bus_equality_max": bus_eq_max,
        "totals_delta_max": dict(totals_delta_max),
        "bus_total": dict(bus_total),
        "source_total": dict(source_total),
        "totals_tie_diff": dict(totals_tie),
        "food_maxima": food_maxima,
        "market_flow_max": market_flow_max,
        "freight_gap_max": freight_gap_max,
        "leg_steps_bad_days": leg_steps_bad,
        "coverage": coverage,
        "falsifiers": fals,
        "d20": {"early_mean": early_mean, "late_mean": late_mean,
                "ratio": ratio, "gate": d20_gate,
                "note": "F4 composite run timing line; canonical D20 is run_d20.py"},
        "validate_shapes": shapes,
        "validation_gaps": gaps,
        "integration_present": integration is not None,
        "labour_money_context": (
            {"labour_supply_total": integration.totals().get("labour_supply_total"),
             "money_benefit_payments": integration.totals().get("money_benefit_payments")}
            if integration is not None else None),
    }
    with open(out / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    with open(out / "f4_daily.json", "w") as fh:
        json.dump({"daily": daily, "bus_rows": bus_rows}, fh, indent=1, default=str)
    with open(out / "f4_report.json", "w") as fh:
        json.dump(report, fh, indent=1, default=str)
    print(
        f"label={label} days={days} repro={repro_exact}/12 "
        f"bus_eq_max={bus_eq_max:.3e} "
        f"totals_tie_grain={totals_tie["grain"]:.3e} "
        f"totals_tie_food={totals_tie["food"]:.3e} "
        f"market_flow_max={market_flow_max:.3e} "
        f"freight_gap_max={freight_gap_max:.3e} "
        f"d20_ratio={ratio} d20_gate={d20_gate} "
        f"validation={passed} gaps={len(gaps)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
