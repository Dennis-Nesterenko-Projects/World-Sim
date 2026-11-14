"""Population-identity trace runner (gaps-log:19863).

Steps the LongRun chain (BailWorld, seed 20261024, 360 days,
day-22 coal event exactly as runners/run_long_run.py) and records,
EVERY day, the demographics identity gap

    gap = total_population - (27000 + total_births - total_deaths)

plus per-place gap contributions and every settlement formation /
close / merge event with populations.  The vault gap of +358.57
was a merged settlement's orphan cohorts (commit 535a1b6,
"Fix demographics ghost gap", 2026-10-26): when a settlement
merged on day 246, its cohorts kept stepping while the backbone
read 0.0.  The fix retires the cohorts in DemographicsWorld.step()
when a settlement leaves "operating".  This runner proves, day by
day, that the identity now holds across the merge, and names the
creating step.

--retire-off is a DIAGNOSTIC control only (probe process only):
it monkeypatches DemographicsWorld._retire_settlement_cohorts to
a no-op to reproduce the pre-fix jump on the merge day.  It is
never a default and never a shipped behaviour change.

Tier 1 :14958: after each stepped day the runner also calls
world_sim.fixture_conservation.check_population_identity and
writes its rows to population_identity.csv (all rows) and
settlement_identity.csv (settlement rows only) in the vault.
The 12 reproduction figures keep their names, values, and
file bytes exactly; the settlement figures live in
settlement_figures.json (and in the report's "settlement"
section), never inside figures.json. A14 adds the departed
pair (settlement_departed_names, settlement_departed_count)
to the settlement figures.  --tamper-settlement is
a DIAGNOSTIC control only, mirroring --retire-off: it adds
1.0 to one settlement cohort mid-run (first live settlement
on or after day 250).  On the tampered run the settlement
record verdict MUST be False and the settlement gap figure
MUST be nonzero; on clean runs it MUST be True.

Usage (laptop):
  PYTHONHASHSEED=0 /home/dennis/workspace/vespera-venv/bin/python \\
      runners/run_pop_identity.py --label A \\
      --out evidence/vaults/POPIDENTITY_360d_runA
  PYTHONHASHSEED=0 ... --label B --out evidence/vaults/POPIDENTITY_360d_runB
  PYTHONHASHSEED=0 ... --label CONTROL --retire-off \\
      --out /home/dennis/workspace/pop-identity-control-vault

Reproduction: runs A and B must be bit-identical at 1e-9 on all
12 figures (see FIGURES below) and match the dispatch baseline
figures md5 when no sim code changed.  D20 is reported as a
timing line only; the canonical run_d20.py verdict governs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from world_sim.paths import VAULTS_ROOT

from world_sim.bail_prison import BailWorld
from world_sim.fixture_conservation import (
    check_population_identity,
    write_population_identity_csv,
)
from world_sim.neutral_gen import TOWN_IRON
import world_sim.demographics as demo_mod

SEED = 20261024
DAYS = 360
BASE_TOTAL = 27000.0
TOL = 1.0  # the module's own tolerance (demographics.py conservation)


def find_objs(world, type_name):
    seen = set()
    stack = [world]
    out = []
    while stack:
        obj = stack.pop()
        if obj is None or id(obj) in seen:
            continue
        seen.add(id(obj))
        if type(obj).__name__ == type_name:
            out.append(obj)
        try:
            children = vars(obj).values()
        except Exception:
            continue
        for child in children:
            if isinstance(child, (str, int, float, bool)):
                continue
            if isinstance(child, (list, tuple, set)):
                stack.extend(c for c in child
                             if not isinstance(c, (str, int, float, bool)))
            elif isinstance(child, dict):
                stack.extend(v for v in child.values()
                             if not isinstance(v, (str, int, float, bool)))
            else:
                stack.append(child)
    return out


def _d20_ratio(daily):
    if len(daily) < 360:
        return 0.0, 0.0, 0.0, False
    early = [d["step_seconds"] for d in daily[:15]]
    late = [d["step_seconds"] for d in daily[300:360]]
    early_mean = sum(early) / len(early)
    late_mean = sum(late) / len(late)
    ratio = late_mean / early_mean if early_mean > 0 else 0.0
    return early_mean, late_mean, ratio, ratio <= 3.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=DAYS)
    ap.add_argument("--label", default="A")
    ap.add_argument("--out", default=None)
    ap.add_argument("--retire-off", action="store_true",
                    help="DIAGNOSTIC control only: disable settlement "
                         "cohort retirement to reproduce the pre-fix jump.")
    ap.add_argument("--tamper-settlement", action="store_true",
                    help="DIAGNOSTIC control only: add 1.0 to one "
                         "settlement cohort mid-run (day >= 250).")
    args = ap.parse_args()
    days = args.days
    out = Path(args.out) if args.out else (
        VAULTS_ROOT / f"POPIDENTITY_360d_run{args.label}")
    out.mkdir(parents=True, exist_ok=True)

    if args.retire_off:
        demo_mod.DemographicsWorld._retire_settlement_cohorts = (
            lambda self, settlement: None)

    world = BailWorld(seed=SEED)
    demos = find_objs(world, "DemographicsWorld")
    exps = find_objs(world, "ExpansionWorld")
    assert len(demos) == 1, f"DemographicsWorld count {len(demos)}"
    assert len(exps) == 1, f"ExpansionWorld count {len(exps)}"
    demo = demos[0]
    exp = exps[0]

    def snapshot_settlements():
        return {s.name: (s.status, float(s.population),
                         getattr(s, "closure_reason", ""),
                         getattr(s, "merged_into", ""))
                for s in exp.settlements}

    def day_record(day):
        total = float(demo.total_population)
        births = float(demo.total_births)
        deaths = float(demo.total_deaths)
        gap = total - (BASE_TOTAL + births - deaths)
        places = {}
        for town in exp._union_towns():
            tc = demo.cohorts[town]
            pg = tc.total - (exp.remaining_population(town)
                             + tc.births_total - tc.deaths_total)
            if abs(pg) > 1e-6:
                places[town] = pg
        for s in exp.settlements:
            tc = demo.settlement_cohorts.get(s.name)
            if tc is None:
                continue
            pg = tc.total - (float(s.population)
                             + tc.births_total - tc.deaths_total)
            if abs(pg) > 1e-6:
                places[s.name] = pg
        backbone = (sum(exp.remaining_population(t)
                        for t in exp._union_towns())
                    + sum(float(s.population) for s in exp.settlements))
        return {"day": day, "gap": gap, "total": total,
                "births": births, "deaths": deaths,
                "places_nonzero": places,
                "backbone_total": backbone,
                "backbone_minus_27000": backbone - BASE_TOTAL,
                "settlements_live": len(demo.settlement_cohorts),
                "retirements": len(demo.settlement_retirements)}

    series = [day_record(0)]
    events = []
    daily = []
    # Tier 1 :14958 settlement record: per-day identity rows.
    identity_prev = None
    identity_verdicts = []
    settlement_rows_total = 0
    settlement_gap_abs_max = 0.0
    settlement_migration_aggregate_abs_max = 0.0
    settlement_retirements_checked = 0
    settlement_identity_passed = True
    tampered_from = None
    identity_out = out / "population_identity.csv"
    settlement_out = out / "settlement_identity.csv"
    for _path in (identity_out, settlement_out):
        if _path.exists():
            _path.unlink()
    prev_sett = snapshot_settlements()
    prev_ret = 0
    for _ in range(days):
        day = world.day + 1
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled): the iron town "
                "coal potential 300 -> 100/day. No closure scripted.")
        t0 = time.perf_counter()
        world.step()
        daily.append({"day": world.day,
                      "step_seconds": time.perf_counter() - t0})
        cur_sett = snapshot_settlements()
        for name, (status, pop, reason, merged_into) in cur_sett.items():
            if name not in prev_sett:
                events.append({"day": world.day, "kind": "formed",
                               "settlement": name, "status": status,
                               "population": pop})
            elif prev_sett[name][0] == "operating" and status != "operating":
                events.append({"day": world.day, "kind": "left_operating",
                               "settlement": name, "status": status,
                               "population_before": prev_sett[name][1],
                               "population_after": pop,
                               "closure_reason": reason,
                               "merged_into": merged_into})
        for name in prev_sett:
            if name not in cur_sett:
                events.append({"day": world.day, "kind": "removed_from_list",
                               "settlement": name})
        if len(demo.settlement_retirements) > prev_ret:
            for rec in demo.settlement_retirements[prev_ret:]:
                events.append({"day": world.day, "kind": "cohorts_retired",
                               "settlement": rec["settlement"],
                               "closure_reason": rec["closure_reason"],
                               "merged_into": rec["merged_into"],
                               "cohort_total_before":
                                   rec["cohort_total_before"],
                               "backbone_population_before":
                                   rec["backbone_population_before"],
                               "final_delta": rec["final_delta"],
                               "delta_applied": rec["delta_applied"],
                               "cohort_total_at_removal":
                                   rec["cohort_total_at_removal"],
                               "births_total": rec["births_total"],
                               "deaths_total": rec["deaths_total"]})
            prev_ret = len(demo.settlement_retirements)
        prev_sett = cur_sett
        if (args.tamper_settlement and tampered_from is None
                and world.day >= 250):
            live = sorted(demo.settlement_cohorts)
            if live:
                demo.settlement_cohorts[live[0]].counts["children"] += 1.0
                tampered_from = world.day
        identity_rows, identity_verdict, identity_prev = (
            check_population_identity(demo, world.day, identity_prev))
        identity_verdicts.append(bool(identity_verdict))
        settlement_day_rows = [r for r in identity_rows
                             if r.kind == "settlement"]
        settlement_rows_total += len(settlement_day_rows)
        for row in settlement_day_rows:
            settlement_gap_abs_max = max(settlement_gap_abs_max,
                                         abs(row.diff))
        settlement_migration_aggregate_abs_max = max(
            settlement_migration_aggregate_abs_max,
            abs(float(identity_prev.get(
                "settlement_migration_aggregate", 0.0))))
        settlement_retirements_checked = max(
            settlement_retirements_checked,
            int(identity_prev.get("settlement_retirements_checked", 0)))
        if not bool(identity_prev.get("settlement_verdict", False)):
            settlement_identity_passed = False
        write_population_identity_csv(identity_out, identity_rows)
        write_population_identity_csv(settlement_out, settlement_day_rows)
        series.append(day_record(world.day))

    gaps = [r["gap"] for r in series]
    jumps = []
    for i in range(1, len(series)):
        delta = series[i]["gap"] - series[i - 1]["gap"]
        if abs(delta) > 1.0:
            jumps.append({"day": series[i]["day"], "delta": delta,
                          "gap_before": series[i - 1]["gap"],
                          "gap_after": series[i]["gap"]})
    passed, checks, val_gaps = demo.validate()
    demo_gaps = [g for g in val_gaps if "cohorts do not conserve" in g
                 or "retired settlement" in g]
    early_mean, late_mean, ratio, d20_gate = _d20_ratio(daily)
    # 12 reproduction figures (same count as the dispatch baseline).
    figures = {
        "days": days,
        "total": series[-1]["total"],
        "births": series[-1]["births"],
        "deaths": series[-1]["deaths"],
        "gap_day360": series[-1]["gap"],
        "gap_abs_max": max(abs(g) for g in gaps),
        "gap_day0": series[0]["gap"],
        "jumps_over_1": len(jumps),
        "retirements": len(demo.settlement_retirements),
        "settlements_formed": sum(1 for e in events if e["kind"] == "formed"),
        "settlements_live": series[-1]["settlements_live"],
        "validation_passed": passed,
    }
    settlement_figures = {
        "settlement_gap_abs_max": settlement_gap_abs_max,
        "settlement_rows": settlement_rows_total,
        "settlement_retirements_checked": settlement_retirements_checked,
        "settlement_identity_passed": settlement_identity_passed,
        "settlement_migration_aggregate_abs_max": (
            settlement_migration_aggregate_abs_max),
        "settlement_departed_names": sorted(
            identity_prev.get("settlement_departed_names", [])),
        "settlement_departed_count": len(
            identity_prev.get("settlement_departed_names", [])),
        "identity_verdict_full_all_days": all(identity_verdicts),
        "tamper_settlement_control": bool(args.tamper_settlement),
        "tampered_from_day": tampered_from,
    }
    report = {
        "label": args.label,
        "retire_off_control": bool(args.retire_off),
        "tamper_settlement_control": bool(args.tamper_settlement),
        "tampered_from_day": tampered_from,
        "settlement": settlement_figures,
        "seed": SEED,
        "days": days,
        "base_total": BASE_TOTAL,
        "tolerance": TOL,
        "identity_holds": max(abs(g) for g in gaps) <= TOL,
        "gap_day0": series[0]["gap"],
        "gap_day360": series[-1]["gap"],
        "gap_min": min(gaps),
        "gap_max": max(gaps),
        "gap_abs_max": max(abs(g) for g in gaps),
        "jumps_over_1": jumps,
        "events": events,
        "retirements": list(demo.settlement_retirements),
        "validate_passed": passed,
        "validate_gap_count": len(val_gaps),
        "validate_gaps": val_gaps,
        "demographics_validate_gaps": demo_gaps,
        "d20_early_mean": early_mean,
        "d20_late_mean": late_mean,
        "d20_ratio": ratio,
        "d20_gate": d20_gate,
        "figures": figures,
        "series": series,
    }
    with open(out / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    with open(out / "settlement_figures.json", "w") as fh:
        json.dump(settlement_figures, fh, indent=1, default=str)
    with open(out / "pop_identity_report.json", "w") as fh:
        json.dump(report, fh, indent=1, default=str)
    with open(out / "gap_series.csv", "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["day", "gap", "total", "births", "deaths",
                         "backbone_total", "settlements_live",
                         "retirements"])
        for r in series:
            writer.writerow([r["day"], f"{r['gap']:.10f}",
                             f"{r['total']:.10f}", f"{r['births']:.10f}",
                             f"{r['deaths']:.10f}",
                             f"{r['backbone_total']:.10f}",
                             r["settlements_live"], r["retirements"]])
    md5 = hashlib.md5(
        (out / "figures.json").read_bytes()).hexdigest()
    print(f"label={args.label} retire_off={args.retire_off} "
          f"tamper_settlement={args.tamper_settlement} "
          f"settlement_gap_abs_max={settlement_gap_abs_max:.6g} "
          f"settlement_rows={settlement_rows_total} "
          f"settlement_retirements_checked={settlement_retirements_checked} "
          f"settlement_identity_passed={settlement_identity_passed} "
          f"gap_day0={series[0]['gap']:.6g} "
          f"gap_day360={series[-1]['gap']:.6g} "
          f"gap_abs_max={max(abs(g) for g in gaps):.6g} "
          f"jumps={len(jumps)} events={len(events)} "
          f"retirements={len(demo.settlement_retirements)} "
          f"validate_passed={passed} demo_gaps={len(demo_gaps)} "
          f"d20_ratio={ratio:.3f} figures_md5={md5}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
