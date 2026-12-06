"""Border-core evidence run (D8 step 11, Class R).

NEW script and NEW vault only. It does NOT overwrite any existing
vault or run_*.py, and it does NOT touch LongRun10Year_Vault/ or
any checkpoint file outside its own vault.

Run:  python run_border.py [--days N] [--vault DIR]
       python run_border.py --resume-from Border_Vault/checkpoints
              --days 75 --vault Border_Vault_ResumeProof
       python run_border.py --baseline-json /path/to/pre.json
              (writes Gate_Diff.md comparing headline figures to
              the registry baseline; the gate is ZERO diff except
              the registry_metadata allowlist and the border
              section, which the baseline has no keys for)
       python run_border.py --second-entry [--days 75]
              [--vault Border_Vault_TwoCountry]
              (two-country evidence run: ZERO scenario events)
       python run_border.py --second-entry --shock DAY:TOWN:RESOURCE:VALUE
              (labelled supply shocks only, e.g. E1/E2; repeatable)

Vault: Border_Vault/ (default)
Days: 75 (default), seed 20261024, mode population_growth, capital
       the iron town.
Chain: BorderCoreWorld over TransportLegWorld over MarketWorld
       over BailWorld.

first-entry-only gate config: day-22 the iron town coal seam thinning
300 -> 100, as in the transport/registry baselines, so this run
is comparable (ops 148 / capital $34,585.93 / demographics
27,018.79 / settlements 1/964.0 / bail 44/15 / prison 4 = 4).
Two-country runs carry ZERO scenario events unless --shock
labelled events are passed.

No god-mode interventions. No LLM calls. No voting. No rollback.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    SECOND_COUNTRY_ID,
    TOWN_IRON,
)

import argparse
import json
from pathlib import Path

from world_sim.country_registry import generate_second_entry
from world_sim.border_core import BorderCoreWorld
from runners.run_evidence_common import emit_vault_conservation

SEED = 20261024


def _figures(world, days, ckpt_info, start_day):
    base_passed, _checks, base_gaps = world.base.validate()
    border_passed, _border_checks, border_gaps = world.validate()
    totals = world.base.totals()
    base_totals = world.base.base.totals()
    govw = world.base._find_obj("GovernmentsWorld")
    govs = {}
    if govw is not None:
        for gid, gov in govw.governments.items():
            govs[gid] = {
                "treasury": gov.treasury,
                "start_treasury": gov.start_treasury,
                "revenue_total": gov.revenue_total,
                "spending_total": gov.spending_total,
            }
    reg = getattr(world.cw, "country_registry", None)
    # Capital-pool replacement: "capital" is the cumulative
    # sponsor-paid construction funding (SponsorDecision paid
    # amounts); the per-country pool split is dropped with the
    # pool (the gate allowlist still filters the old key).
    _sponsor_paid = float(sum(
        float(r.amount) for r in
        getattr(world.cw, "sponsor_decisions", [])
        if r.decision_kind in ("daily", "seed", "premises",
                               "subsidy", "topup")))
    figures = {
        "days": days,
        "ops": len(world.cw.operations),
        "capital": _sponsor_paid,
        "capital_rounded": round(_sponsor_paid, 2),
        "demographics": base_totals.get("demographics_total"),
        "settlements_operating": base_totals.get("settlements_operating"),
        "settlements_population": base_totals.get("settlements_population"),
        "bail_set": base_totals.get("bail_set"),
        "bail_posted": base_totals.get("bail_posted"),
        "register_prison": base_totals.get("register_prison"),
        "security_prison": base_totals.get("security_prison"),
        "leg": totals,
        "validation_passed": bool(base_passed and border_passed),
        "base_validation_passed": bool(base_passed),
        "base_validation_gaps": base_gaps,
        "border_validation_passed": bool(border_passed),
        "border_validation_gaps": border_gaps,
        "validation_gaps": list(base_gaps) + list(border_gaps),
        "governments": govs,
        "registry_metadata": (
            {"countries": list(reg.entries.keys())} if reg is not None else None
        ),
        "checkpoint_day30": ckpt_info,
        "resumed_from_day": start_day if start_day else None,
    }
    figures["border"] = _border_figures(world)
    return figures


def _border_figures(world):
    out = {
        "crossings": {},
        "shipments_by_status": {},
        "shipments_by_class": {},
        "volumes": {},  # good -> {direction: delivered qty}
        "tariff_revenue": {},  # country -> {duties, storage, fines, swept}
        "queue_stats": {},
        "fx_history": world.fx_history,
        "tariff_moves": world.tariff_moves,
        "tariffs": {f"{c}|{g}": r for (c, g), r in world.tariffs.items()},
        "permits_granted": 0,
        "permits_pending": 0,
        "permits_denied": 0,
        "permit_refusals": world.permit_refusals,
        "seizures": world.seizures,
        "scan_outcomes": {},
        "formation_demand": {
            f"{ta}|{ca}|{tb}|{cb}": per_day
            for (ta, ca, tb, cb), per_day in world.formation_demand.items()},
        "transfer_tax_skipped": world.transfer_tax_skipped,
        # F2: cross-border distributor formations + seed mirror.
        "cb_distributors": world.cb_distributors,
        "cb_seed": {"out": world.cb_seed_out_total,
                    "in": world.cb_seed_in_total},
    }
    for s in world.shipments.values():
        out["shipments_by_status"][s.status] = \
            out["shipments_by_status"].get(s.status, 0) + 1
        out["shipments_by_class"][s.kind] = \
            out["shipments_by_class"].get(s.kind, 0) + 1
        if s.status == "delivered":
            row = out["volumes"].setdefault(
                s.good, {f"{PRIMARY_COUNTRY_ID}->{SECOND_COUNTRY_ID}": 0.0,
                         f"{SECOND_COUNTRY_ID}->{PRIMARY_COUNTRY_ID}": 0.0})
            key = f"{s.exp_country}->{s.imp_country}"
            row[key] = row.get(key, 0.0) + s.delivered_qty
    for node, crossing in world.crossings.items():
        out["crossings"][node] = {
            "towns": (crossing.town_a, crossing.town_b),
            "countries": (crossing.country_a, crossing.country_b),
            "formed_day": crossing.formed_day,
            "posts": {c: {"town": p["town"], "staff": p["staff"]}
                      for c, p in crossing.posts.items()},
            "customs_balance": dict(crossing.customs_balance),
            "customs_duties": dict(crossing.customs_duties),
            "customs_storage": dict(crossing.customs_storage),
            "customs_fines": dict(crossing.customs_fines),
            "customs_wages": dict(crossing.customs_wages),
            "customs_swept": dict(crossing.customs_swept),
            "customs_confiscated_value": dict(
                crossing.customs_confiscated_value),
            "shortfall_days": dict(crossing.shortfall_days),
            "reduced_hours": dict(crossing.reduced_hours),
            "closed": dict(crossing.closed),
        }
        for (exp_c, imp_c), st in crossing.queue_stats.items():
            times = st["queue_times"]
            out["queue_stats"][f"{node}|{exp_c}->{imp_c}"] = {
                "arrivals": st["arrivals"], "inspected": st["inspected"],
                "waved": st["waved"], "held": st["held"],
                "released": st["released"],
                "confiscated": st["confiscated"],
                "mean_queue_time": (sum(times) / len(times)) if times else 0.0,
                "max_queue_time": max(times) if times else 0,
            }
        for country in (crossing.country_a, crossing.country_b):
            row = out["tariff_revenue"].setdefault(country, {
                "duties": 0.0, "storage": 0.0, "fines": 0.0,
                "wages": 0.0, "swept": 0.0})
            row["duties"] += crossing.customs_duties.get(country, 0.0)
            row["storage"] += crossing.customs_storage.get(country, 0.0)
            row["fines"] += crossing.customs_fines.get(country, 0.0)
            row["wages"] += crossing.customs_wages.get(country, 0.0)
            row["swept"] += crossing.customs_swept.get(country, 0.0)
    for p in world.permits.values():
        if p.decision in ("approved", "approved_with_conditions"):
            out["permits_granted"] += 1
        elif p.decision == "denied":
            out["permits_denied"] += 1
        else:
            out["permits_pending"] += 1
    for log in world.scan_log:
        out["scan_outcomes"][log["outcome"]] = \
            out["scan_outcomes"].get(log["outcome"], 0) + 1
    return out


def _walk_diff(a, b, path=""):
    diffs = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                diffs.append(f"{path}.{k} MISSING in baseline")
            elif k not in b:
                diffs.append(f"{path}.{k} MISSING in this run")
            else:
                diffs += _walk_diff(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, float) or isinstance(b, float):
        try:
            if abs(float(a) - float(b)) > 1e-6:
                diffs.append(f"{path}: baseline={a} this={b}")
        except (TypeError, ValueError):
            if a != b:
                diffs.append(f"{path}: baseline={a} this={b}")
    elif a != b:
        diffs.append(f"{path}: baseline={a} this={b}")
    return [d for d in diffs if "registry_metadata" not in d
            and "checkpoint_day30" not in d
            and "resumed_from_day" not in d
            and not d.startswith(".border")
            and ".border" not in d
            and "capital_by_country" not in d
            and "base_validation" not in d
            and "border_validation" not in d]


def _parse_shock(spec: str):
    day, town, resource, value = spec.split(":")
    return int(day), town, resource, float(value)


def run(days: int, vault: Path, resume_from=None, baseline_json=None,
        second_entry: bool = False, shocks=(), history: bool = False,
        history_depth: int = 100) -> None:
    vault.mkdir(exist_ok=True)
    (vault / "Reports").mkdir(exist_ok=True)
    (vault / "checkpoints").mkdir(exist_ok=True)
    shock_map = {}
    for spec in shocks:
        day, town, resource, value = _parse_shock(spec)
        shock_map.setdefault(day, []).append((town, resource, value))

    if resume_from is not None:
        if history:
            raise ValueError(
                "history cannot be combined with --resume-from: "
                "history applies at world creation, pre-day-1")
        from world_sim.checkpoint import (
            load_checkpoint,
            resolve_resume_path,
            verify_config,
        )
        pkl = resolve_resume_path(resume_from)
        world, _harness, meta = load_checkpoint(pkl)
        verify_config(meta, seed=SEED, expansion_mode="population_growth",
                      capital_town=TOWN_IRON)
        start_day = world.day
        print(f"resumed from day {start_day} ({pkl})")
    else:
        if second_entry:
            world = BorderCoreWorld(
                seed=SEED, countries=[generate_second_entry(SEED)])
        else:
            world = BorderCoreWorld(seed=SEED)
        start_day = 0

    # Generated pre-sim history (world_sim/history_gen.py): OFF by
    # default, so existing runs are unchanged. When ON, the
    # skeleton is generated + reconciled + applied pre-day-1
    # (traces land before the first step() call); a failed
    # reconciliation raises and no run ships.
    history_store = None
    if history:
        from world_sim.history_gen import generate_history_for_world
        history_store = generate_history_for_world(
            world, seed=SEED, depth_years=history_depth)
        print(f"history: depth={history_depth} "
              f"events={len(history_store.skeleton.events)} "
              f"attempts={history_store.report['attempts']}")

    ckpt_info = None
    for day in range(start_day + 1, days + 1):
        # Gate run: day-22 the iron town coal event only (first-entry-only).
        # Two-country runs: zero scenario events unless --shock given.
        if day == 22 and not second_entry:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        for town, resource, value in shock_map.get(day, []):
            try:
                world.cw.towns[town].resources[resource] = value
                print(f"shock day {day}: {town} {resource} -> {value}")
            except Exception as exc:
                print(f"shock day {day} FAILED: {exc}")
        world.step()
        if day == 30 and resume_from is None:
            from world_sim.checkpoint import save_checkpoint
            ckpt_info = save_checkpoint(
                vault / "checkpoints", world, {"run": "border"})

    figures = _figures(world, days, ckpt_info, start_day)
    if history_store is not None:
        skel = history_store.skeleton
        figures["history"] = {
            "enabled": True,
            "seed": skel.seed,
            "depth_years": skel.depth_years,
            "attempts": history_store.report["attempts"],
            "counts_per_kind": history_store.report["counts"],
            "population_deltas": skel.population_deltas,
            "influence_values": skel.influence_values,
            "tariff_levels": skel.tariff_levels,
            "checks_passed": all(
                c["passed"] for c in history_store.report["checks"]),
            "application": history_store.report["application"],
            "deferred": history_store.report["application"]["deferred"],
        }
    emit_vault_conservation(vault, world)
    with open(vault / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    if history_store is not None:
        with open(vault / "Reports" / "History_Timeline.md", "w") as fh:
            fh.write(history_store.timeline_dump())
        with open(vault / "Reports"
                  / "History_Reconciliation.json", "w") as fh:
            json.dump(history_store.report, fh, indent=1, default=str)

    diffs = None
    if baseline_json is not None:
        with open(baseline_json) as fh:
            baseline = json.load(fh)
        diffs = _walk_diff(baseline, figures)
        with open(vault / "Reports" / "Gate_Diff.md", "w") as fh:
            fh.write("# Border-core first-entry-only gate diff (75 days)\n\n")
            fh.write("Gate: ZERO diff vs the registry baseline except "
                     "the registry_metadata allowlist, the border "
                     "section, and the per-country capital split.\n\n")
            if not diffs:
                fh.write("RESULT: PASS — 0 diffs.\n")
            else:
                fh.write(f"RESULT: FAIL — {len(diffs)} diffs:\n\n")
                fh.write("\n".join(f"- {d}" for d in diffs) + "\n")

    border = figures["border"]
    with open(vault / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write("# Border-core run summary (D8 step 11)\n\n")
        fh.write(f"Standard evidence run: {days} days, seed {SEED}. "
                 f"Chain: BorderCoreWorld over TransportLegWorld over "
                 f"MarketWorld over BailWorld.\n\n")
        fh.write("## Headline figures\n\n")
        fh.write(f"- Operations: {figures['ops']}\n")
        fh.write(f"- Sponsor-paid construction funding: "
                 f"${figures['capital_rounded']:,.2f}\n")
        fh.write(f"- Demographics: {figures['demographics']}\n")
        fh.write("- Settlements operating/population: "
                 f"{figures['settlements_operating']}/"
                 f"{figures['settlements_population']}\n")
        fh.write(f"- Bail set/posted: {figures['bail_set']}/"
                 f"{figures['bail_posted']}\n")
        fh.write("- Prison register/security: "
                 f"{figures['register_prison']} = "
                 f"{figures['security_prison']}\n")
        fh.write(f"- Validation passed: {figures['validation_passed']}, "
                 f"gaps: {figures['validation_gaps']}\n")
        fh.write(f"- Registry countries: "
                 f"{figures['registry_metadata']}\n\n")
        fh.write("## Border figures\n\n")
        fh.write(f"- Crossings: {list(border['crossings'].keys()) or 'none'}\n")
        fh.write(f"- Shipments by status: {border['shipments_by_status']}\n")
        fh.write(f"- Shipments by class: {border['shipments_by_class']}\n")
        fh.write(f"- Volumes per good per direction: {border['volumes']}\n")
        fh.write(f"- Tariff revenue per country: "
                 f"{border['tariff_revenue']}\n")
        fh.write(f"- Queue stats: {border['queue_stats']}\n")
        fh.write(f"- Tariff moves: {border['tariff_moves']}\n")
        fh.write(f"- Final tariffs: {border['tariffs']}\n")
        fh.write(f"- Permits granted/pending/denied: "
                 f"{border['permits_granted']}/"
                 f"{border['permits_pending']}/"
                 f"{border['permits_denied']}\n")
        fh.write(f"- Scan outcomes: {border['scan_outcomes']}\n")
        fh.write(f"- Cross-border distributors (F2): "
                 f"{border['cb_distributors']}\n")
        fh.write(f"- Cross-border seed out/in (F2): "
                 f"{border['cb_seed']}\n")
        fx = border["fx_history"]
        fh.write(f"- FX final rate: {fx[-1]['rate'] if fx else 'n/a'} "
                 f"(series length {len(fx)})\n")
    print(f"done: days={days} ops={figures['ops']} "
          f"capital={figures['capital_rounded']} "
          f"validate={figures['validation_passed']} "
          f"gaps={figures['validation_gaps']} "
          f"gate_diffs={len(diffs) if diffs is not None else 'n/a'} "
          f"crossings={list(border['crossings'].keys())} "
          f"shipments={border['shipments_by_status']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=75)
    ap.add_argument("--vault", default=VAULTS_ROOT / "Border_Vault")
    ap.add_argument("--resume-from", default=None)
    ap.add_argument("--baseline-json", default=None)
    ap.add_argument("--second-entry", action="store_true")
    ap.add_argument("--shock", action="append", default=[],
                    help="DAY:TOWN:RESOURCE:VALUE labelled supply shock")
    ap.add_argument("--history", action="store_true", default=False,
                    help="generate + apply pre-sim history at creation "
                         "(default OFF; see world_sim/history_gen.py)")
    ap.add_argument("--history-depth", type=int, default=100,
                    help="history depth in years (default 100)")
    args = ap.parse_args()
    run(args.days, Path(args.vault), resume_from=args.resume_from,
        baseline_json=args.baseline_json, second_entry=args.second_entry,
        shocks=args.shock, history=args.history,
        history_depth=args.history_depth)


if __name__ == "__main__":
    main()
