"""Trust rule (D16) + unconditional sanction (D8 step 3, Class R) -- 75-day run.

NEW script and NEW vault only. It does NOT overwrite any existing vault
or run_*.py, it does NOT touch LongRun10Year_Vault/ or any checkpoint
file, and it does NOT attempt a 360-day pilot or a 3,600-day run.

Run:  python run_trust.py
Vault: Trust_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.
Chain: BailWorld -- the backbone chain itself, no wrapper: the
trust rule lives in governments.py / corruption.py /
migration_settlement.py, not in a wrapper layer.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the wage-backbone run, so this run is
comparable to the wage-backbone baseline (ops 150, capital
$45,139.87, demographics 27,018.8, settlements 1/964.0, bail 38/12,
prison 2 = 2, validation passed, gaps 0).

This is a CLASS R build: figures INTENTIONALLY diverge from the
baseline where the trust/sanction mechanism moves them. The gate is
the attributed diff (every divergence named by mechanism), not
exact-match -- exact-match is FORBIDDEN as a criterion here, except
for the isolation run (zero convictions: rule present, never fires).

No god-mode interventions. No LLM calls. No voting. No rollback.
The grievance-truth audit is NOT built here; this script only
RECORDS a grievance baseline measurement (backbone vs integration
vs settlement values) for the audit build to start from, without
changing any grievance behaviour.
"""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import json

from world_sim.bail_prison import BailWorld
from world_sim.governments import trust_state
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Trust_Vault"
DAYS = 75
SEED = 20261024
TOWNS = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)


def gov_snapshot(govw):
    out = {}
    for gid, gov in govw.governments.items():
        out[gid] = {
            "trust": round(gov.trust, 4),
            "state": trust_state(gov, govw.day),
            "sanction_day": getattr(gov, "trust_sanction_day", None),
            "cooldown_until": getattr(gov, "trust_cooldown_until", 0),
            "pre_sanction": getattr(gov, "trust_pre_sanction", None),
            "scar_cap": getattr(gov, "trust_scar_cap", None),
            "fine_open": getattr(gov, "trust_fine_open", False),
            "writeoff_day": getattr(gov, "trust_fine_writeoff_day", None),
            "clean_days": getattr(gov, "trust_clean_days", 0),
            "scar_holder": getattr(gov, "trust_scar_holder", None),
            "cap_lifted": getattr(gov, "trust_cap_lifted", False),
            "holder_approval": round(gov.holder.approval, 4),
            "holder_influence": round(gov.holder.influence, 4),
        }
    return out


def grievance_baseline(world, govw, integ, mig, traits):
    """Reader values only -- no grievance behaviour is changed."""
    base = {"backbone_towns": {}, "settlements": {}}
    cw = world.cw
    for town in TOWNS:
        base["backbone_towns"][town] = {
            "gov": govw.town_grievance(town),
            "cw": cw.town_grievance(town),
        }
    mig_dict = dict(getattr(mig, "settlement_grievance_by_town", {}) or {})
    int_dict = dict(getattr(integ, "settlement_grievance_by_town", {}) or {})
    for name, mig_val in mig_dict.items():
        entry = {"migration_measured": round(mig_val, 4),
                 "integration_proxy": (round(int_dict[name], 4)
                                       if name in int_dict else None)}
        if traits is not None:
            try:
                entry["traits_read"] = round(float(traits._grievance(name)), 4)
            except Exception as exc:  # noqa: BLE001 - baseline only
                entry["traits_read_error"] = str(exc)
        base["settlements"][name] = entry
    return base


def run() -> None:
    world = BailWorld(seed=SEED)
    corr = world._find_obj("CorruptionWorld")
    mig = world._find_obj("SettlementBackboneWorld")
    govw = world._find_obj("GovernmentsWorld")
    integ = world._find_obj("IntegrationWorld")
    traits = world._find_obj("PopulationTraitsWorld")
    exp = world._find_obj("ExpansionWorld")
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily_trust = {}
    daily_state_days = {}
    for day in range(1, DAYS + 1):
        if day == 22:
            try:
                cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day. "
                "No closure is scripted; closures follow from the "
                "treasury-distress / merger rules.")
        world.step()
        snap = gov_snapshot(govw)
        daily_trust[day] = snap
        for gid, g in snap.items():
            daily_state_days.setdefault(gid, {}).setdefault(
                g["state"], []).append(day)
        if day % 15 == 0 or day == DAYS:
            tot = world.totals()
            (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
                f"# Day {day}\n\n"
                f"- Operations (backbone): {len(cw.operations)}, "
                f"construction investment capital: ${cw.capital:,.2f}\n"
                f"- Demographics total: "
                f"{tot['demo_pkg_total_population']:.1f}, settlements "
                f"operating: {tot['settlements_operating']:.0f}, "
                f"settlement population: "
                f"{tot['settlements_population']:.1f}\n"
                f"- Bail: set {tot.get('bail_set', 0):.0f}, posted "
                f"{tot.get('bail_posted', 0):.0f}\n"
                f"- Prison register {tot.get('register_prison', 0):.0f} = "
                f"security {tot.get('security_prison', 0):.0f}\n"
                f"- Government trust: "
                + ", ".join(f"{gid}={g['trust']:.3f}({g['state']})"
                            for gid, g in snap.items())
                + "\n")

    valid, _checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    figures = {
        "ops": len(cw.operations),
        "capital": round(cw.capital, 2),
        "totals": world.totals(),
        "validate": valid,
        "gaps": gaps,
        "daily_trust": daily_trust,
        "daily_state_days": {k: {s: len(v) for s, v in d.items()}
                             for k, d in daily_state_days.items()},
        "convictions": [
            {"kind": "standalone", "day": d.convicted_day, "town": d.town,
             "authority_id": d.authority_id, "holder": d.holder_name,
             "fine_due": d.fine_due, "fine_paid": d.fine_paid,
             "fine_unpaid": d.fine_unpaid}
            for d in corr.decisions if d.status == "convicted"],
        "settlement_convictions": [
            {"kind": "settlement", "day": d.convicted_day, "town": d.town,
             "authority_id": d.authority_id, "holder": d.holder_name,
             "fine_due": d.fine_due, "fine_paid": d.fine_paid,
             "fine_unpaid": d.fine_unpaid}
            for d in mig.settlement_corruption if d.status == "convicted"],
        "decisions_formed": [
            {"day": d.day, "town": d.town, "kind": d.kind,
             "authority_id": d.authority_id}
            for d in corr.decisions],
        "settlement_decisions_formed": [
            {"day": d.day, "town": d.town,
             "authority_id": d.authority_id}
            for d in mig.settlement_corruption],
        "routed_permits": [
            {"id": p.entity_id, "facility": p.facility,
             "authority_id": p.authority_id, "status": p.status,
             "score": p.score, "trust_term": p.score_breakdown.get("trust"),
             "decision_day": p.decision_day}
            for p in govw.routed_permits],
        "gov_fine_revenue": dict(corr.gov_fine_revenue),
        "fines_paid_total": corr.fines_paid_total,
        "fines_unpaid_total": corr.fines_unpaid_total,
        "settlement_fines_paid": mig.fines_paid_total,
        "settlement_fines_unpaid": mig.fines_unpaid_total,
        "gov_events_trust": [
            {"day": e.day, "kind": e.kind, "name": e.name, "reason": e.reason}
            for e in govw.gov_events
            if e.kind in ("trust_fine_writeoff", "trust_cap_lifted")],
        "corruption_conviction_events": [
            e for e in corr.events if "CONVICTION" in e],
        "settlement_conviction_events": [
            e for e in mig.events if "CONVICTION" in e],
        "charter_events": ([e for e in exp.events if "CHARTER" in e]
                           if exp is not None else []),
        "grievance_baseline_day75": grievance_baseline(
            world, govw, integ, mig, traits),
    }
    (VAULT / "figures.json").write_text(
        json.dumps(figures, indent=1, sort_keys=True, default=str))
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Trust rule (D16) + unconditional sanction\n\n"
        f"- Run: 75 days, seed {SEED}, mode population_growth, "
        f"capital the iron town, the first entry only.\n"
        f"- One labelled run-scenario event only: day-22 the iron town "
        f"coal seam thinning 300 -> 100.\n"
        f"- Operations: {figures['ops']}, construction investment "
        f"capital: ${figures['capital']:,.2f}.\n"
        f"- Demographics total: "
        f"{figures['totals']['demo_pkg_total_population']:.1f}, "
        f"settlements operating: "
        f"{figures['totals']['settlements_operating']:.0f}.\n"
        f"- Bail: set {figures['totals'].get('bail_set', 0):.0f}, "
        f"posted {figures['totals'].get('bail_posted', 0):.0f}.\n"
        f"- Prison register "
        f"{figures['totals'].get('register_prison', 0):.0f} = security "
        f"{figures['totals'].get('security_prison', 0):.0f}.\n"
        f"- Validation: passed: {valid}; gaps: {gaps}.\n"
        f"- Standalone convictions: "
        f"{len(figures['convictions'])}; settlement convictions: "
        f"{len(figures['settlement_convictions'])}.\n"
        f"- No god-mode interventions, no LLM calls, no voting, "
        f"no rollback, no second country.\n"
        f"- Grievance audit NOT built here; grievance baseline "
        f"measurement is in figures.json (grievance_baseline_day75) "
        f"and Reports/Grievance_Baseline.md.\n")
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation -- Trust run\n\n"
        f"- world.validate(): passed={valid}, gaps={gaps}\n"
        f"- Prison register gap: "
        f"{figures['totals'].get('register_prison', 0):.0f} vs security "
        f"{figures['totals'].get('security_prison', 0):.0f}\n")
    (VAULT / "Reports" / "Grievance_Baseline.md").write_text(
        "# Grievance baseline (audit starting point, NOT a fix)\n\n"
        "Recorded, not changed: no grievance reader or fallback was "
        "modified in this build. The audit build starts from these "
        "day-75 reader values.\n\n"
        + json.dumps(figures["grievance_baseline_day75"], indent=1,
                     sort_keys=True, default=str)
        + "\n")
    print(f"ops {figures['ops']} capital {figures['capital']:,.2f} "
          f"validate {valid} gaps {gaps} "
          f"convictions {len(figures['convictions'])}+"
          f"{len(figures['settlement_convictions'])}")


if __name__ == "__main__":
    run()
