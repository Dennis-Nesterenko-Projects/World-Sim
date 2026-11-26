"""TC6 labour-settling instrument (shipped by the TC6 build).

Builds the exact canonical run world (HouseholdCashWorld over F5World
over FertilityWorld over SpineWorld), same seed handling and day-22
coal event as runners/run_dist_contracts.py, steps 360 days, and
records per-day per-town labour figures. Reads state only; writes
nothing into the sim except the tamper injection (see below), which
is added after the day's read and removed before the next step.

Post-build total (residual form): the layer debits live INSIDE the
ledger employed counters, so the total is ledger employed +
construction + faculty + landlords. Adding the layer rows again
would double-count them (the probe's pre-build total did add them,
because pre-build the layers were outside the ledger). The layer
rows are reported as detail and cross-checked against the mirrors;
the diagnostic's backbone row is the residual (employed - layers -
dist-shortage), so diagnostic shortage and full-ledger excess agree
exactly when the claim set is complete.

Per town per day records: labour supply, ledger employed, the
backbone residual, construction, faculty, the 7 layer mirrors,
individual landlords, intermediation-shortage distributor staff
(diagnostic row + market cross-check), total, excess over supply,
the integration diagnostic's own shortage, and the agreement
|shortage - excess|. Also daily layer wage deltas and the corrected
double-paid bound (military staff-days in the denominator).

Tamper mode (--tamper-town/--tamper-n): after each day's step, +N
phantom workers are injected into the town's ledger employed_lab
AND +N into its diagnostic security claim row, the row is re-read,
then both injections are removed before the next step. Checks per
day: total rises by exactly N, the security row rises by exactly N,
excess equals max(0, pre_total + N - supply). The tamper run's
recorded daily rows are the PRE-injection rows.

F2 adaptation (replacement deleted): labour claims, supply and
shortage are recomputed fresh at read time after each step via
integ._labour_claims() + integ._labour_supply(town) +
integ._allocate(); the stored labour_claims_by_town /
labour_supply_by_town / labour_shortage_by_town dicts are never
read for the agreement check (the stored shortage-days counter
and residual-negative summary fields are still read, and are
cross-checked against the direct count). Military bar amended
to claim 150 / allocated >= 148 / shortage <= 2.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from world_sim.f5_world import F5World  # noqa: E402
from world_sim.household_cash import HouseholdCashWorld  # noqa: E402
from world_sim.neutral_gen import TOWN_IRON  # noqa: E402

LAYERS = ("security", "emergency", "health", "education",
          "infrastructure", "religion", "innovation")
LAYER_WORLD = {
    "security": "SecurityForcesWorld",
    "emergency": "EmergencyWorld",
    "health": "HealthWorld",
    "education": "EducationWorld",
    "infrastructure": "InfrastructureWorld",
    "religion": "ReligionCultureWorld",
    "innovation": "InnovationWorld",
}
INFRA_WAGE = 2.0
FLAT_WAGE = 2.0
TOL = 1e-6


def _staff_total(obj):
    val = getattr(obj, "staff_total", 0.0)
    return float(val() if callable(val) else val)


def layer_wages_cum(fert, layer_objs):
    """Cumulative wages paid per escaping layer (all facilities)."""
    out = {}
    for layer in LAYERS:
        obj = layer_objs[layer]
        if obj is None:
            out[layer] = 0.0
            continue
        if layer == "security":
            out[layer] = float(sum(
                getattr(f, "wages_total", 0.0)
                for f in getattr(obj, "forces", {}).values()))
        elif layer == "emergency":
            out[layer] = float(sum(
                getattr(s, "wages_total", 0.0)
                for s in getattr(obj, "stations", {}).values()))
        elif layer == "health":
            out[layer] = float(sum(
                getattr(h, "wages_total", 0.0)
                for h in getattr(obj, "hospitals", {}).values()))
        elif layer == "education":
            out[layer] = float(sum(
                getattr(s, "wages_total", 0.0)
                for s in getattr(obj, "schools", {}).values()))
        elif layer == "infrastructure":
            # DAILY rate only (wages live in fac.costs, no
            # cumulative wages_total field): the caller accumulates
            # this across days into the running total.
            out[layer] = float(sum(
                INFRA_WAGE * _staff_total(f)
                for f in getattr(obj, "facilities", {}).values()
                if getattr(f, "status", "") == "operating"))
        elif layer == "religion":
            out[layer] = float(sum(
                getattr(o, "wages_total", 0.0)
                for o in getattr(obj, "orgs", {}).values()))
        elif layer == "innovation":
            out[layer] = float(sum(
                getattr(l, "wages_total", 0.0)
                for l in getattr(obj, "labs", {}).values()))
    return out


def dist_shortage(market):
    """Intermediation-shortage distributors: staff + wages_paid."""
    staff_by_town = {}
    wages_total = 0.0
    formed = 0
    operating = 0
    staff_total = 0.0
    for d in getattr(market, "distributors", {}).values():
        if getattr(d, "formation_path", "") != "intermediation-shortage":
            continue
        formed += 1
        wages_total += float(getattr(d, "wages_paid", 0.0))
        if getattr(d, "status", "") == "operating":
            operating += 1
            staff_total += float(getattr(d, "staff", 0.0))
            staff_by_town[d.town] = (
                staff_by_town.get(d.town, 0.0)
                + float(getattr(d, "staff", 0.0)))
    return staff_by_town, wages_total, formed, operating, staff_total


def town_row(town, supply, claims_for_town, shortage, integ, fert, econ,
             ds_by_town):
    # F2: claims + shortage arrive fresh (recomputed after the step by
    # the caller); the stored labour_*_by_town dicts are never read here.
    claims = claims_for_town
    led = fert.cw.ledgers.get(town)
    if led is None:
        # No TownLedger: ledger employed is 0 by construction.
        # Backbone term is the EconomyWorld estimate the
        # integration diagnostic itself uses -- flagged as
        # estimate, never presented as a count. Post-build no
        # town should take this path (settlement ledgers exist).
        backbone = float(
            (getattr(econ, "employed_by_town", {}) or {}).get(town, 0.0))
        backbone_source = "estimate"
        employed = 0.0
        construction = 0.0
        faculty = 0.0
    else:
        employed = float(getattr(led, "employed_lab", 0.0)
                         + getattr(led, "employed_skilled", 0.0))
        backbone = employed
        backbone_source = "ledger"
        construction = float(getattr(led, "construction_lab", 0.0)
                             + getattr(led, "construction_skilled", 0.0))
        faculty = float(getattr(led, "faculty", 0.0))
    layer_staff = {l: float(claims.get(l, 0.0)) for l in LAYERS}
    landlord = float(claims.get("individual_landlord", 0.0))
    dshort_diag = float(claims.get("distributor_shortage", 0.0))
    dshort_mkt = float(ds_by_town.get(town, 0.0))
    # Residual form: layer + dist staff are inside `employed`
    # (they debit the ledger), so the total adds them once via
    # `employed`, never again as rows.
    total = employed + construction + faculty + landlord
    excess = max(0.0, total - float(supply))
    shortage_diag = float(shortage)
    return {
        "town": town,
        "supply": float(supply),
        "backbone_employed": backbone,
        "backbone_source": backbone_source,
        "backbone_residual": float(claims.get("backbone_employed", 0.0)),
        "construction": construction,
        "faculty": faculty,
        "layer": layer_staff,
        "landlord": landlord,
        "dist_shortage_diag": dshort_diag,
        "dist_shortage_market": dshort_mkt,
        "dist_shortage_diff": abs(dshort_diag - dshort_mkt),
        "total": total,
        "excess": excess,
        "shortage_diag": shortage_diag,
        "shortage_days_cum": int(
            integ.labour_shortage_days_by_town.get(town, 0)),
        "agreement": abs(shortage_diag - excess),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261024)
    ap.add_argument("--days", type=int, default=360)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tamper-town", default="")
    ap.add_argument("--tamper-n", type=float, default=0.0)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tamper = bool(args.tamper_town) and args.tamper_n > 0

    commit = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
        capture_output=True, text=True).stdout.strip()
    t_start = time.time()

    f5 = F5World(seed=args.seed)
    world = HouseholdCashWorld(base=f5)
    fert = f5.fertility
    market = f5.market
    integ = fert._find_obj("IntegrationWorld")
    assert integ is not None, "IntegrationWorld not found in chain"
    econ = fert._find_obj("EconomyWorld")
    assert econ is not None, "EconomyWorld not found in chain"
    layer_objs = {l: fert._find_obj(LAYER_WORLD[l]) for l in LAYERS}
    missing = [l for l, o in layer_objs.items() if o is None]
    assert not missing, f"layer worlds missing from chain: {missing}"

    daily = []
    prev_wages = {l: 0.0 for l in LAYERS}
    infra_wages_cum = 0.0
    prev_dist_wages = 0.0
    for day in range(1, args.days + 1):
        if day == 22:
            try:
                world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - same guard as runner
                f5.events.append(
                    f"Day 22: labelled coal event skipped: {exc}")
        t0 = time.perf_counter()
        world.step()
        step_seconds = time.perf_counter() - t0

        wages_cum = layer_wages_cum(fert, layer_objs)
        infra_wages_cum += wages_cum["infrastructure"]
        wages_cum["infrastructure"] = infra_wages_cum
        wages_day = {l: wages_cum[l] - prev_wages[l] for l in LAYERS}
        prev_wages = wages_cum
        ds_by_town, ds_wages, ds_formed, ds_operating, ds_staff = (
            dist_shortage(market))
        dist_wages_day = ds_wages - prev_dist_wages
        prev_dist_wages = ds_wages

        # F2: recompute labour claims + supply + shortage fresh at read
        # time (after the step); never the stored labour_*_by_town dicts.
        claims_by_town, _military = integ._labour_claims()
        rows = []
        for town in claims_by_town:
            supply = integ._labour_supply(town)
            _allocated, shortage = integ._allocate(claims_by_town[town], supply)
            rows.append(town_row(town, supply, claims_by_town[town], shortage,
                                 integ, fert, econ, ds_by_town))
        tamper_day = None
        if tamper:
            town = args.tamper_town
            pre = next((t for t in rows if t["town"] == town), None)
            led = fert.cw.ledgers.get(town)
            claims = claims_by_town.get(town, {})
            if pre is not None and led is not None and "security" in claims:
                n = float(args.tamper_n)
                led.employed_lab += n
                claims["security"] += n
                supply = pre["supply"]
                _p_alloc, post_shortage = integ._allocate(claims, supply)
                post = town_row(town, supply, claims, post_shortage,
                                integ, fert, econ, ds_by_town)
                led.employed_lab -= n
                claims["security"] -= n
                tamper_day = {
                    "day": day,
                    "town": town,
                    "n": n,
                    "supply": supply,
                    "pre_total": pre["total"],
                    "post_total": post["total"],
                    "total_diff": post["total"] - pre["total"],
                    "pre_security": pre["layer"]["security"],
                    "post_security": post["layer"]["security"],
                    "security_diff": (post["layer"]["security"]
                                     - pre["layer"]["security"]),
                    "pre_excess": pre["excess"],
                    "post_excess": post["excess"],
                    "expected_excess": max(0.0, pre["total"] + n - supply),
                }
        daily.append({
            "day": day,
            "step_seconds": step_seconds,
            "military_claim": float(integ.military_claim),
            "military_allocated": float(integ.military_allocated),
            "military_shortage": float(integ.military_shortage),
            "layer_wages_day": wages_day,
            "dist_shortage_wages_day": dist_wages_day,
            "dist_shortage_formed_cum": ds_formed,
            "dist_shortage_operating": ds_operating,
            "dist_shortage_staff": ds_staff,
            "towns": rows,
            "tamper": tamper_day,
        })

    # :23601 terminal true-up, replicated verbatim from
    # run_dist_contracts.py (after the day loop, before
    # validation): nets the final day's sales. Labour snapshots
    # above were taken during the loop, so this cannot move them;
    # it only makes the end-of-run trajectory figures bit-identical
    # to the canonical runner's.
    comp_world = fert._find_obj("CompaniesWorld")
    if comp_world is not None and market is not None:
        comp_world.true_up_terminal(
            market.spot_sold_by_op, args.days,
            contract_by_op=getattr(market, "contract_sold_by_op", None),
            distributor_by_op=getattr(
                market, "distributor_bought_by_op", None))

    passed, _checks, gaps = world.validate()
    try:
        mkt_passed, _mc, mkt_gaps = market.validate()
    except Exception as exc:  # noqa: BLE001
        mkt_passed, mkt_gaps = False, [f"market.validate() raised: {exc}"]
    totals = world.totals()
    f5totals = f5.totals()
    mkt_totals = market.totals() if market is not None else {}

    # -- summary ------------------------------------------------------
    cells = 0
    excess_cells = 0
    excess_worker_days = 0.0
    worst = None
    layer_staff_days = {l: 0.0 for l in LAYERS}
    layer_staff_360 = {l: 0.0 for l in LAYERS}
    dist_staff_days = 0.0
    mil_staff_days = 0.0
    shortage_total = 0.0
    shortage_direct_days = 0
    agreement_max = 0.0
    estimate_rows = 0
    dist_diff_max = 0.0
    residual_negative = dict(
        getattr(integ, "labour_residual_negative_by_town", {}) or {})
    for rec in daily:
        mil_staff_days += float(rec["military_claim"])
        for t in rec["towns"]:
            cells += 1
            excess_worker_days += t["excess"]
            if t["excess"] > 0:
                excess_cells += 1
                if worst is None or t["excess"] > worst["excess"]:
                    worst = {"town": t["town"], "day": rec["day"],
                             "excess": t["excess"], "total": t["total"],
                             "supply": t["supply"],
                             "excess_pct": 100.0 * t["excess"] / t["supply"]
                             if t["supply"] > 0 else 0.0}
            if t["shortage_diag"] > 0:
                shortage_direct_days += 1
            if t["backbone_source"] == "estimate":
                estimate_rows += 1
            agreement_max = max(agreement_max, t["agreement"])
            dist_diff_max = max(dist_diff_max, t["dist_shortage_diff"])
            for l in LAYERS:
                layer_staff_days[l] += t["layer"][l]
                if rec["day"] == args.days:
                    layer_staff_360[l] += t["layer"][l]
            dist_staff_days += t["dist_shortage_diag"]
        shortage_total += sum(
            t["shortage_diag"] for t in rec["towns"])
    # Direct count of shortage>0 days per town vs the diagnostic's
    # internal counter (dual count closes the NT4 freeze hole).
    shortage_direct_by_town = {}
    for rec in daily:
        for t in rec["towns"]:
            if t["shortage_diag"] > 0:
                shortage_direct_by_town[t["town"]] = (
                    shortage_direct_by_town.get(t["town"], 0) + 1)
    shortage_counter_by_town = dict(integ.labour_shortage_days_by_town)
    # Frozen rows: last day each town's (supply, backbone, layer)
    # tuple changed (a settlement that closed freezes its rows).
    frozen_from = {}
    for town in {t["town"] for rec in daily for t in rec["towns"]}:
        last_change = 1
        prev = None
        for rec in daily:
            row = next((t for t in rec["towns"] if t["town"] == town),
                       None)
            if row is None:
                continue
            key = (round(row["supply"], 6), round(row["total"], 6),
                   round(sum(row["layer"].values()), 6))
            if prev is not None and key != prev:
                last_change = rec["day"]
            prev = key
        if last_change < args.days:
            frozen_from[town] = last_change + 1
    layer_wages_total = layer_wages_cum(fert, layer_objs)
    layer_wages_total["infrastructure"] = infra_wages_cum
    ds_by_town, ds_wages_total, ds_formed, ds_operating, ds_staff = (
        dist_shortage(market))
    total_layer_wages = sum(layer_wages_total.values()) + ds_wages_total
    # Corrected bound: military staff-days in the denominator.
    total_staff_days = (sum(layer_staff_days.values()) + dist_staff_days
                        + mil_staff_days)
    mean_layer_wage = (total_layer_wages / total_staff_days
                       if total_staff_days > 0 else 0.0)
    double_paid_bound = {
        "excess_worker_days": excess_worker_days,
        "mean_layer_wage_per_day": mean_layer_wage,
        "flat_wage_per_day": FLAT_WAGE,
        "layer_side_bound": excess_worker_days * mean_layer_wage,
        "ledger_side_bound": excess_worker_days * FLAT_WAGE,
        "total_bound": excess_worker_days * (mean_layer_wage + FLAT_WAGE),
        "note": ("BOUND, not a person-level measurement: no person "
                 "record links a layer worker to a ledger job. "
                 "Excess worker-days x measured mean layer wage + "
                 "flat wage; assumes each excess worker-day is one "
                 "person paid by both sides."),
    }
    tamper_summary = None
    tamper_pass = None
    if tamper:
        td = [r["tamper"] for r in daily if r.get("tamper")]
        bad = []
        for r in td:
            if abs(r["total_diff"] - r["n"]) > TOL:
                bad.append((r["day"], "total_diff", r["total_diff"]))
            if abs(r["security_diff"] - r["n"]) > TOL:
                bad.append((r["day"], "security_diff", r["security_diff"]))
            if abs(r["post_excess"] - r["expected_excess"]) > TOL:
                bad.append((r["day"], "excess", r["post_excess"],
                            r["expected_excess"]))
        tamper_summary = {
            "town": args.tamper_town,
            "n": float(args.tamper_n),
            "days": len(td),
            "failures": bad[:10],
            "n_failures": len(bad),
        }
        tamper_pass = len(bad) == 0 and len(td) > 0
    mil_final = {
        "claim": float(integ.military_claim),
        "allocated": float(integ.military_allocated),
        "shortage": float(integ.military_shortage),
    }
    bar = {
        "excess_cells_zero": excess_cells == 0,
        "excess_worker_days_zero": excess_worker_days == 0.0,
        "shortage_direct_zero": shortage_direct_days == 0,
        "shortage_counter_zero": sum(shortage_counter_by_town.values()) == 0,
        "agreement_max_le_tol": agreement_max <= TOL,
        "military_150_148_2": (
            abs(mil_final["claim"] - 150.0) <= TOL
            and mil_final["allocated"] >= 148.0
            and mil_final["shortage"] <= 2.0),
        "double_paid_bound_zero": double_paid_bound["total_bound"] == 0.0,
        "no_residual_negative": not residual_negative,
        "no_estimate_backbone": estimate_rows == 0,
        "dist_diff_zero": dist_diff_max <= TOL,
    }
    verdict = "PASS" if all(bar.values()) else "FAIL"
    if tamper:
        verdict = "TAMPER-PASS" if tamper_pass else "TAMPER-FAIL"
    summary = {
        "seed": args.seed,
        "days": args.days,
        "commit": commit,
        "wall_seconds": time.time() - t_start,
        "tamper": tamper_summary,
        "verdict": verdict,
        "bar": bar,
        "towns": len(daily[-1]["towns"]) if daily else 0,
        "cells": cells,
        "excess_cells": excess_cells,
        "excess_worker_days": excess_worker_days,
        "worst_cell": worst,
        "layer_staff_day360": layer_staff_360,
        "layer_staff_total_day360": sum(layer_staff_360.values()),
        "layer_wages_total": layer_wages_total,
        "layer_wages_total_sum": sum(layer_wages_total.values()),
        "dist_shortage": {
            "formed_cum": ds_formed,
            "operating_day360": ds_operating,
            "staff_day360": ds_staff,
            "wages_total": ds_wages_total,
        },
        "total_escaping_wages": total_layer_wages,
        "total_escaping_staff_days": total_staff_days,
        "shortage_diag_total": shortage_total,
        "shortage_direct_days": shortage_direct_days,
        "shortage_direct_by_town": shortage_direct_by_town,
        "shortage_days_total": sum(shortage_counter_by_town.values()),
        "shortage_days_by_town": shortage_counter_by_town,
        "shortage_by_town_final": (
            {t["town"]: t["shortage_diag"] for t in daily[-1]["towns"]}
            if daily else {}),
        "agreement_max": agreement_max,
        "estimate_rows": estimate_rows,
        "dist_diff_max": dist_diff_max,
        "residual_negative_by_town": residual_negative,
        "frozen_from_day": frozen_from,
        "military_final": mil_final,
        "military_shortage_max": max(
            (r["military_shortage"] for r in daily), default=0.0),
        "double_paid_bound": double_paid_bound,
        "trajectory": {
            "days": args.days,
            "ops": len(fert.cw.operations),
            "capital": round(float(fert.cw.capital), 2),
            "demographics": mkt_totals.get("demographics_total"),
            "produced": f5totals.get("fc_food_produced"),
            "household": f5totals.get("fc_food_consumed_hh"),
            "institutional": f5totals.get("fc_food_consumed_inst"),
            "dist_buys": f5totals.get("fc_food_dist_buys"),
            "dist_sales": f5totals.get("fc_food_dist_sales"),
            "hungry": f5totals.get("fc_food_hungry_today"),
            "unmet": f5totals.get("fc_food_unmet"),
            "closures": f5totals.get("fc_closures"),
            "farms": f5totals.get("fc_farms"),
            "validation_passed": bool(passed),
        },
        "validation": {
            "passed": bool(passed),
            "gaps": len(gaps),
            "market_passed": bool(mkt_passed),
            "market_gaps": len(mkt_gaps),
        },
    }
    result = {"summary": summary, "daily": daily}
    name = ("tc6-settling-tamper.json" if tamper else "tc6-settling.json")
    with open(out / name, "w") as fh:
        json.dump(result, fh, indent=1, default=str)
    print(json.dumps(summary, indent=1, default=str))
    return 0 if verdict in ("PASS", "TAMPER-PASS") else 1


if __name__ == "__main__":
    raise SystemExit(main())
