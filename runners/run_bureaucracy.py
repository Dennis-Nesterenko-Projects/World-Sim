"""Bureaucratic capacity + multi-policy bargaining (D8 step 7, Class R).

NEW script and NEW vault only. It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file, and it does NOT attempt a 360-day pilot or a
3,600-day run.

Run:  python run_bureaucracy.py [--days N]
Vault: Bureaucracy_Vault/
Days:  75 (default), seed 20261024, mode population_growth, capital
       the iron town.
Chain: BailWorld -- the backbone chain itself, no wrapper:
       capacity, staffing, bargaining and the policy connections
       live in world_sim/governments.py, inside the chain.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the media run, so this run is
comparable to the media baseline (ops 145, capital $45,329.96,
demographics 27,018.79, settlements 1/964.0, bail 40/15, prison
5 = 5, validation passed, gaps []).

This is a CLASS R build: figures INTENTIONALLY diverge from the
media baseline where capacity/bargaining move them (queue delays
re-roll routed-permit timing, which re-rolls faction influence,
courts and construction; wages leave government treasuries;
bargained policies move tax/fee revenue, road/sheriff factors and
the subsidy trigger). The gate is the attributed diff, not
exact-match -- exact-match is FORBIDDEN as a criterion here,
except for the queue identity itself (enqueued == executed +
queued per authority), the package identity (whole-or-nothing,
package_id traceable), and backbone figures the build must not
move (demographics, settlements).

No god-mode interventions. No LLM calls. No voting. No rollback.
The trust scar machine and the audited single grievance are
inputs, not reworked here.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)

import argparse
import json
from pathlib import Path

from world_sim.bail_prison import BailWorld
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Bureaucracy_Vault"
SEED = 20261024
SNAP_DAYS = (15, 30, 45, 60, 75)


def bureau_snapshot(govw):
    """Per-government capacity state + bargaining log tail."""
    reg = govw.bureaucracy_register()
    queued_permits = []
    for app in govw.routed_permits:
        if app.status in ("pending", "delayed"):
            queued_permits.append({
                "facility": app.facility, "authority": app.authority_id,
                "status": app.status, "decision_day": app.decision_day,
                "delay_count": app.delay_count})
    return {
        "register": reg,
        "queued_permits": queued_permits,
        "packages": [{
            "package_id": p.package_id, "gov": p.gov_id,
            "unilateral": p.unilateral, "status": p.status,
            "day_agreed": p.day_agreed, "day_enacted": p.day_enacted,
            "entries": [{"kind": e["kind"], "policy": e["policy"],
                         "old": e["old"], "new": e["new"]}
                        for e in p.entries],
        } for p in govw.packages],
        "bargaining_log_tail": govw.bargaining_log[-20:],
        # Copy, not the live list: figures.json is serialised at the
        # end, so a live reference would show final state in every
        # snapshot (found when the 180-day day-15 snapshot disagreed
        # with the 75-day one on policy_changes length alone).
        "policy_changes": [dict(c) for c in govw.policy_changes],
        "policies": {gid: dict(g.policies)
                     for gid, g in govw.governments.items()},
    }


def run(days: int, vault: Path = VAULT) -> None:
    world = BailWorld(seed=SEED)
    govw = world._find_obj("GovernmentsWorld")
    cw = world.cw
    VAULT = vault
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    snaps = {}
    for day in range(1, days + 1):
        if day == 22:
            try:
                cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day.")
        world.step()
        if day in SNAP_DAYS and day <= days:
            snaps[day] = bureau_snapshot(govw)
            with open(VAULT / "Reports" / "Days" / f"Day_{day:03d}.md",
                      "w") as fh:
                fh.write(f"# Day {day} bureaucracy snapshot\n\n```json\n"
                         f"{json.dumps(snaps[day], indent=1)}\n```\n")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    totals = world.totals()
    figures = {
        "days": days,
        "ops": len(cw.operations),
        "capital": round(cw.capital, 2),
        "demographics": totals.get("demographics_total", None),
        "settlements_operating": totals.get("settlements_operating", None),
        "settlements_population": totals.get("settlements_population", None),
        "bail_set": totals.get("bail_set", None),
        "bail_posted": totals.get("bail_posted", None),
        "prison_register": round(totals.get("register_prison", 0.0), 0),
        "prison_security": round(totals.get("security_prison", 0.0), 0),
        "validate": passed, "gaps": gaps,
        "register": govw.bureaucracy_register(),
        "packages": [{
            "package_id": p.package_id, "gov": p.gov_id,
            "unilateral": p.unilateral, "status": p.status,
            "day_agreed": p.day_agreed, "day_enacted": p.day_enacted,
            "entries": [{"kind": e["kind"], "policy": e["policy"],
                         "old": e["old"], "new": e["new"]}
                        for e in p.entries],
        } for p in govw.packages],
        "bargaining_log": govw.bargaining_log,
        "policy_changes": govw.policy_changes,
        "policies": {gid: dict(g.policies)
                     for gid, g in govw.governments.items()},
        "routed_permits": [{
            "facility": a.facility, "authority": a.authority_id,
            "status": a.status, "submitted_day": a.submitted_day,
            "decision_day": a.decision_day, "delay_count": a.delay_count,
            "score": round(a.score, 3),
        } for a in govw.routed_permits],
        "snapshots": snaps,
    }
    with open(VAULT / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, sort_keys=True)
    with open(VAULT / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write("# Run Summary -- bureaucracy + bargaining (D8 step 7)\n\n"
                 f"- {days} days, seed {SEED}, BailWorld chain, "
                 f"day-22 coal event.\n"
                 f"- Ops: {figures['ops']}, capital: {figures['capital']}.\n"
                 f"- Demographics: {figures['demographics']}.\n"
                 f"- Settlements: {figures['settlements_operating']} / "
                 f"{figures['settlements_population']}.\n"
                 f"- Bail: {figures['bail_set']} / {figures['bail_posted']}.\n"
                 f"- Prison: {figures['prison_register']} = "
                 f"{figures['prison_security']}.\n"
                 f"- Validation: passed {passed}; gaps: {gaps}.\n"
                 f"- Packages: {len(figures['packages'])} "
                 f"({sum(1 for p in figures['packages'] if p['status'] == 'enacted')} enacted, "
                 f"{sum(1 for p in figures['packages'] if p['unilateral'])} unilateral).\n"
                 f"- Policy changes: {len(figures['policy_changes'])}.\n"
                 f"- Total wages: ${sum(r['wages_total'] for r in figures['register'].values()):,.2f}.\n")
    with open(VAULT / "Reports" / "Validation.md", "w") as fh:
        fh.write("# Validation -- bureaucracy + bargaining\n\n"
                 f"Passed: {passed}\n\nGaps: {gaps}\n\n"
                 "Checks (last 40):\n\n"
                 + "\n".join(f"- {c}" for c in checks[-40:]) + "\n")
    print(f"done: ops={figures['ops']} capital={figures['capital']} "
          f"validate={passed} gaps={gaps} "
          f"packages={len(figures['packages'])} "
          f"policy_changes={len(figures['policy_changes'])}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=75)
    parser.add_argument("--vault", type=str, default=None)
    args = parser.parse_args()
    run(args.days, Path(args.vault) if args.vault else VAULT)
