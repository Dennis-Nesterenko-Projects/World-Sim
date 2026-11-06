"""Security institutions — on top of the god-mode backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no police formation, military deployment,
arrest, prison opening, or misconduct case is scripted for a
specific entity.  Forces, cases, deployments, and oversight
cases all form by the documented thresholds in
world_sim/security_forces.py.

Run:  python run_security_forces.py
Vault: SecurityForces_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)

from pathlib import Path

from world_sim.security_forces import SecurityForcesWorld
from world_sim.services import TOWNS

VAULT = VAULTS_ROOT / "SecurityForces_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = SecurityForcesWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    print("Day | Ops | Forces | Cases | Prison | Deployments | Oversight")
    for day in range(1, DAYS + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day. "
                "No closure is scripted; closures follow from the "
                "starvation rule.")
        world.step()
        operating = world.operating_forces
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage, "graduates": cw.graduates_total,
            "forces": len(world.forces),
            "operating": len(operating),
            "staff": sum(f.staff_total for f in world.forces.values()),
            "trained": sum(f.trained for f in world.forces.values()),
            "cases": len(world.cases),
            "stages": dict(world.cases_by_stage),
            "prison": world.total_prison_population,
            "deployments": len(world.deployments),
            "oversight": len(world.oversight_cases),
            "shipments": len(world.shipments),
            "delivered": sum(1 for s in world.shipments
                             if s.status == "delivered"),
        }
        daily.append(snap)
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {snap['ops']}, "
                 f"construction investment capital: ${snap['capital']:,.2f}, "
                 f"academia stage: {snap['academia']} (graduates "
                 f"{snap['graduates']:.0f})\n",
                 f"- Forces: {snap['forces']} formed, {snap['operating']} "
                 f"operating/distressed, staff {snap['staff']:.0f} "
                 f"(trained {snap['trained']:.0f})\n",
                 f"- Cases: {snap['cases']} total, by stage {snap['stages']}; "
                 f"prison population {snap['prison']}\n",
                 f"- Deployments: {snap['deployments']}; oversight cases: "
                 f"{snap['oversight']}; shipments {snap['shipments']} "
                 f"({snap['delivered']} delivered)\n\n"]
        for force in sorted(world.forces.values(),
                            key=lambda f: (f.kind, f.town)):
            base = world.bases.get(force.force_id)
            lines.append(
                f"- {force.kind} {force.town}: {force.status}, staff "
                f"{force.staff_total:.0f} (trained {force.trained:.0f}), "
                f"effectiveness {force.effectiveness(base):.1f}, patrol "
                f"{force.patrol_effectiveness(base):.1f}, cash "
                f"${force.cash:,.2f}, base "
                f"{'capacity ' + format(base.capacity, '.0f') if base else 'none'}, "
                f"shortage factor {force.shortage_factor_today:.2f}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            "".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['operating']} | "
                  f"{snap['cases']} | {snap['prison']} | "
                  f"{snap['deployments']} | {snap['oversight']}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Entities.
    for force in world.forces.values():
        base = world.bases.get(force.force_id)
        prison = world.prisons.get(force.force_id)
        (VAULT / "Entities" / f"force_{_slug(force.force_id)}.md").write_text(
            f"# Force — {force.kind} {force.town}\n\n"
            f"- Status: {force.status}; formed day: {force.formed_day}\n"
            f"- Target staff: {force.target_staff:.0f}; staff: "
            f"{force.staff_total:.0f} (trained {force.trained:.0f}, "
            f"trainees {sum(c.count for c in force.trainees):.0f})\n"
            f"- Roles (trained): {force.roles()}\n"
            f"- Loyalty: {force.loyalty:.2f}; readiness: {force.readiness:.2f}; "
            f"equipment condition: {force.equipment_condition:.2f}\n"
            f"- Effectiveness: {force.effectiveness(base):.1f}; patrol: "
            f"{force.patrol_effectiveness(base):.1f}\n"
            f"- Cash: ${force.cash:,.2f} (seed ${force.seed:,.0f}, "
            f"allocations ${force.allocations_total:,.2f}, wages "
            f"${force.wages_total:,.2f}, procurement "
            f"${force.procurement_total:,.2f}, base maintenance "
            f"${force.base_maint_total:,.2f}, deployment "
            f"${force.deployment_total:,.2f}, prison "
            f"${force.prison_total:,.2f}, investigation "
            f"${force.investigation_total:,.2f}, sanctions "
            f"${force.sanction_total:,.2f})\n"
            f"- Graduates: {force.graduates_total}; training quality avg: "
            f"{force.training_quality_avg:.2f}; distress days: "
            f"{force.distress_days}\n"
            f"- Stocks: { {k: round(v, 1) for k, v in force.stocks.items()} }\n"
            f"- Shortage days: {force.shortage_days}\n"
            + (f"- Base: capacity {base.capacity:.0f}, condition "
               f"{base.condition:.2f}, overcapacity days "
               f"{base.overcapacity_days}\n" if base else "- Base: none\n")
            + (f"- Prison: capacity {prison.capacity:.0f}, population "
               f"{world.prison_population(force.force_id)}, admissions "
               f"{prison.admissions}, releases {prison.releases}, cost "
               f"${prison.cost_total:,.2f}, overcrowding days "
               f"{prison.overcrowding_days}\n" if prison else ""))
    for case in world.cases.values():
        (VAULT / "Entities" / f"case_{_slug(case.case_id)}.md").write_text(
            f"# Case — {case.case_id}\n\n"
            f"- Town: {case.town}; kind: {case.kind}; source: {case.source}\n"
            f"- Filed day: {case.filed_day}; stage: {case.stage}; outcome: "
            f"{case.outcome or '-'}\n"
            f"- Backbone dispute: {case.backbone_dispute_id or '-'}\n"
            f"- Sentence: {case.sentence_days} days; release day: "
            f"{case.release_day}; dismissed by bribe: {case.dismissed_bribe}\n")
    for dep in world.deployments:
        (VAULT / "Entities" / f"deployment_{_slug(dep.deployment_id)}.md").write_text(
            f"# Deployment — {dep.deployment_id}\n\n"
            f"- Kind: {dep.kind}; town: {dep.town}; start day: {dep.start_day}\n"
            f"- Staff: {dep.staff:.0f}; cost: ${dep.cost_total:,.2f}; "
            f"tasks completed: {dep.tasks_completed:.0f}; status: {dep.status}\n")
    for oc in world.oversight_cases:
        (VAULT / "Entities" / f"oversight_{_slug(oc.oversight_id)}.md").write_text(
            f"# Oversight — {oc.oversight_id}\n\n"
            f"- Town: {oc.town}; kind: {oc.kind}; filed day: {oc.filed_day}\n"
            f"- Outcome: {oc.outcome}; bribe payment (layer ledger): "
            f"${oc.payment:,.2f}; fine: ${oc.fine:,.2f}\n"
            f"- Associated case: {oc.associated_case_id or '-'}\n")
    for ship in world.shipments:
        (VAULT / "Entities" / f"shipment_{_slug(ship.shipment_id)}.md").write_text(
            f"# Shipment — {ship.shipment_id}\n\n"
            f"- {ship.supply}: {ship.quantity:.1f} units, dispatched day "
            f"{ship.dispatched_day}, status: {ship.status}\n"
            f"- Via operating transport company in origin town: "
            f"{ship.via_transport_company}\n")

    # SecurityForces.md — the full layer report, including the
    # supply / training / resources backbone, reported separately.
    lines = ["# Security forces\n\n",
             "This layer WRAPS world_sim/security.py (it reuses its "
             "patrol fraction and response-level framing) and adds "
             "the institution around a force.  Force cash, supply "
             "stocks, prison costs, and oversight fines are this "
             "layer's ledgers, seeded as documented primitives; "
             "they are never added to a backbone total, and "
             "backbone ledgers are never mutated.  Staff are "
             "allocated from (capped by) the demographics labour "
             "supply but are NOT subtracted from backbone "
             "construction labour ledgers, which validate on their "
             "own identities.  Layer prison population and "
             "backbone court detention overlap by design (layer "
             "cases include imported backbone crime disputes) and "
             "must NEVER be summed into a single total.\n\n",
             "## Forces by town\n\n"]
    for force in sorted(world.forces.values(), key=lambda f: (f.kind, f.town)):
        base = world.bases.get(force.force_id)
        lines.append(
            f"- {force.kind} {force.town}: {force.status}, formed day "
            f"{force.formed_day}, staff {force.staff_total:.0f} "
            f"(trained {force.trained:.0f}, trainees "
            f"{sum(c.count for c in force.trainees):.0f}), target "
            f"{force.target_staff:.0f}, loyalty {force.loyalty:.2f}, "
            f"readiness {force.readiness:.2f}, effectiveness "
            f"{force.effectiveness(base):.1f}, patrol "
            f"{force.patrol_effectiveness(base):.1f}, cash "
            f"${force.cash:,.2f}\n")
    lines.append("\n## Supply backbone (per force, end of run)\n\n")
    for force in sorted(world.forces.values(), key=lambda f: (f.kind, f.town)):
        lines.append(
            f"- {force.kind} {force.town}: stocks "
            f"{ {k: round(v, 1) for k, v in force.stocks.items()} }, "
            f"procured "
            f"{ {k: round(v, 1) for k, v in force.procured.items()} }, "
            f"consumed "
            f"{ {k: round(v, 1) for k, v in force.consumed.items()} }, "
            f"procurement cost ${force.procurement_total:,.2f}, "
            f"shortage days {force.shortage_days}, shortage factor "
            f"today {force.shortage_factor_today:.2f}\n")
    lines.append("\n## Training pipeline\n\n")
    for force in sorted(world.forces.values(), key=lambda f: (f.kind, f.town)):
        lines.append(
            f"- {force.kind} {force.town}: graduates "
            f"{force.graduates_total}, training quality avg "
            f"{force.training_quality_avg:.2f}, training capacity "
            f"{force.training_capacity}, instructors "
            f"{force.instructors}, trainees in pipeline "
            f"{sum(c.count for c in force.trainees):.0f} "
            f"(effectiveness 0.25 each, vs trained at quality)\n")
    lines.append("\n## Bases and prisons\n\n")
    for force in sorted(world.forces.values(), key=lambda f: (f.kind, f.town)):
        base = world.bases.get(force.force_id)
        prison = world.prisons.get(force.force_id)
        if base:
            lines.append(
                f"- Base {force.town}: capacity {base.capacity:.0f}, "
                f"condition {base.condition:.2f}, maintenance "
                f"${base.maintenance_total:,.2f}, overcapacity days "
                f"{base.overcapacity_days}\n")
        if prison:
            lines.append(
                f"- Prison {force.town}: capacity {prison.capacity:.0f}, "
                f"population {world.prison_population(force.force_id)}, "
                f"admissions {prison.admissions}, releases "
                f"{prison.releases}, cost ${prison.cost_total:,.2f}, "
                f"overcrowding days {prison.overcrowding_days}\n")
    lines.append("\n## Cases by stage\n\n")
    for stage, count in sorted(world.cases_by_stage.items()):
        lines.append(f"- {stage}: {count}\n")
    lines.append(f"\n- Cases total: {len(world.cases)}; by source: "
                 f"backbone_dispute "
                 f"{sum(1 for c in world.cases.values() if c.source == 'backbone_dispute')}, "
                 f"patrol "
                 f"{sum(1 for c in world.cases.values() if c.source == 'patrol')}\n")
    lines.append("\n## Military deployments\n\n")
    for dep in world.deployments:
        lines.append(
            f"- Day {dep.start_day}: {dep.kind} to {dep.town}, staff "
            f"{dep.staff:.0f}, cost ${dep.cost_total:,.2f}, tasks "
            f"{dep.tasks_completed:.0f}, status {dep.status}\n")
    lines.append("\n## Oversight\n\n")
    for oc in world.oversight_cases:
        lines.append(
            f"- Day {oc.filed_day}: {oc.kind} in {oc.town}, outcome "
            f"{oc.outcome}, bribe payment (layer ledger) "
            f"${oc.payment:,.2f}, fine ${oc.fine:,.2f}, associated "
            f"case {oc.associated_case_id or '-'}\n")
    lines.append("\n## Logistics\n\n")
    delivered = [s for s in world.shipments if s.status == "delivered"]
    in_transit = [s for s in world.shipments if s.status == "in_transit"]
    lines.append(
        f"- Shipments: {len(world.shipments)} total, {len(delivered)} "
        f"delivered, {len(in_transit)} in transit; quantity shipped "
        f"{sum(s.quantity for s in world.shipments):,.1f} units\n"
        f"- Via an operating transport company in the origin town: "
        f"{sum(1 for s in world.shipments if s.via_transport_company)} "
        f"shipments (the rest used the documented logistics ledger; "
        f"the transport system is read, never mutated)\n")
    lines.append("\n## Measured interactions\n\n")
    # Interaction 1: patrol effectiveness vs cases by town.
    for town in TOWNS:
        force = next((f for f in world.forces.values()
                      if f.kind == "police" and f.town == town), None)
        if force is None:
            continue
        base = world.bases.get(force.force_id)
        town_cases = sum(1 for c in world.cases.values() if c.town == town)
        lines.append(
            f"- {town}: patrol effectiveness "
            f"{force.patrol_effectiveness(base):.1f}, cases filed "
            f"{town_cases}, prison population "
            f"{world.prison_population(force.force_id)}\n")
    lines.append(
        f"- Layer grievance effect from crackdowns: "
        f"{world.layer_grievance_effect:.2f} (layer ledger, NOT a "
        f"backbone grievance change); layer trust effect from "
        f"sanctions: {world.layer_trust_effect:.2f} (layer ledger)\n")
    lines.append("\n## Caveats\n\n"
                 "- Police corruption is modelled in this layer's "
                 "oversight system, with payments as layer-ledger "
                 "amounts, not as CorruptionWorld payments and not "
                 "as backbone cash.\n"
                 "- Supply procurement is a procurement ledger, "
                 "not a backbone company cash transfer, because "
                 "backbone companies do not sell these specific "
                 "stocks in the company system.\n"
                 "- A force with no base, and inter-town logistics "
                 "for a supply type with no surplus donor, are "
                 "proved in tests only where the run does not "
                 "produce them; the run report states its zeros, "
                 "it does not fill them.\n"
                 "- Bail is NOT built in this milestone: the "
                 "existing court/prison prerequisites do not make "
                 "it trivial, and it is not claimed.\n")
    (VAULT / "Reports" / "SecurityForces.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, forces "
                     f"{snap['operating']} operating, cases {snap['cases']}, "
                     f"prison {snap['prison']}, deployments "
                     f"{snap['deployments']}, oversight {snap['oversight']}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    first_police = {}
    for force in sorted(world.forces.values(), key=lambda f: f.formed_day or 999):
        if force.kind == "police" and force.town not in first_police:
            first_police[force.town] = force.formed_day
    first_deploy = world.deployments[0] if world.deployments else None
    first_prison_case = next(
        (c for c in world.cases.values() if c.stage == "prison"
         or c.outcome == "convicted"), None)
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Security institutions\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No police formation, military deployment, arrest, prison "
        "opening, or misconduct case was scripted for a specific entity.\n\n"
        "## Security proof\n\n"
        f"- Forces formed: {len(world.forces)}; operating/distressed at "
        f"end: {len(world.operating_forces)}\n"
        f"- Police forces by town (formed day): {first_police}\n"
        f"- Staff at end: {sum(f.staff_total for f in world.forces.values()):.0f} "
        f"(trained {sum(f.trained for f in world.forces.values()):.0f}); "
        f"graduates total: {sum(f.graduates_total for f in world.forces.values())}\n"
        f"- Cases: {len(world.cases)} total, by stage {world.cases_by_stage}; "
        f"by source backbone_dispute "
        f"{sum(1 for c in world.cases.values() if c.source == 'backbone_dispute')}, "
        f"patrol {sum(1 for c in world.cases.values() if c.source == 'patrol')}\n"
        f"- Prison population at end: {world.total_prison_population}; "
        f"prison admissions: {sum(p.admissions for p in world.prisons.values())}; "
        f"releases: {sum(p.releases for p in world.prisons.values())}\n"
        f"- Military deployments: {len(world.deployments)} "
        f"({ {k: sum(1 for d in world.deployments if d.kind == k) for k in ('crackdown', 'relief', 'engineering')} }); "
        f"first: {first_deploy.kind + ' to ' + first_deploy.town + ' day ' + str(first_deploy.start_day) if first_deploy else 'none'}\n"
        f"- Oversight cases: {len(world.oversight_cases)}; sanctioned: "
        f"{sum(1 for o in world.oversight_cases if o.outcome == 'sanctioned')}; "
        f"cleared: {sum(1 for o in world.oversight_cases if o.outcome == 'cleared')}; "
        f"pending: {sum(1 for o in world.oversight_cases if o.outcome == 'pending')}; "
        f"bribe-influence cases: "
        f"{sum(1 for o in world.oversight_cases if o.kind == 'bribe_influence')}\n"
        f"- Shipments: {len(world.shipments)} ({sum(1 for s in world.shipments if s.status == 'delivered')} delivered, "
        f"{sum(1 for s in world.shipments if s.status == 'in_transit')} in transit); "
        f"quantity shipped {sum(s.quantity for s in world.shipments):,.1f} units\n"
        f"- Layer grievance effect (crackdowns): {world.layer_grievance_effect:.2f}; "
        f"layer trust effect (sanctions): {world.layer_trust_effect:.2f}\n\n"
        "## Construction vs god-mode run\n\n"
        f"- Construction end state: {ops} operations, construction "
        f"investment capital ${cw.capital:,.2f}, academia stage "
        f"{cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- God-mode run (comparison): 137 operations, stage 4, "
        "capital $38,697.48, graduates 160.\n\n"
        "## Honest caveats\n\n"
        "- Force cash, supply stocks, prison costs, and oversight fines "
        "are this layer's ledgers, not backbone totals; backbone "
        "ledgers are never mutated.\n"
        "- Layer prison population and backbone court detention overlap "
        "by design and must never be summed.\n"
        "- Police corruption is modelled in this layer's oversight "
        "system (layer-ledger payments), not through CorruptionWorld.\n"
        "- Bail is NOT built in this milestone.\n"
        "- Any force, pipeline stage, deployment kind, or supply type "
        "that did not occur in the run is proved in tests only and "
        "reported as a zero in SecurityForces.md, not filled.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode interventions in this "
        "run, no rollback, no second country, no hardcoded ethnic "
        "identities, family names, company names, or force names.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia "
          f"{cw.academia_stage}, forces {len(world.forces)}, cases "
          f"{len(world.cases)}, prison {world.total_prison_population}, "
          f"deployments {len(world.deployments)}, validate {passed}")


if __name__ == "__main__":
    run()
