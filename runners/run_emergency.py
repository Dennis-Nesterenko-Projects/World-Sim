"""Emergency services — on top of the wiring backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no fire, accident, rescue, or station
opening is scripted for a specific entity.  Stations form
by the documented thresholds in world_sim/emergency.py, and
incidents emerge by the documented risk probabilities.

Run:  python run_emergency.py
Vault: Emergency_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  Incidents and outcomes are abstract
simulation effects; no violent or graphic injury detail.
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

from world_sim.emergency import EmergencyWorld
from world_sim.services import TOWNS

VAULT = VAULTS_ROOT / "Emergency_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = EmergencyWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    first_station: dict = {}
    first_incident: dict = {}
    print("Day | Ops | Stations | Incidents | Fire dmg | Treated | Rescued")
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
        for st in world.stations.values():
            if st.status == "operating" and (st.service, st.town) not in first_station:
                first_station[(st.service, st.town)] = day
        for inc in world.incidents.values():
            if inc.kind not in first_incident:
                first_incident[inc.kind] = day
        by_kind = world.incidents_by_kind
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {len(cw.operations)}, "
                 f"construction investment capital: ${cw.capital:,.2f}, "
                 f"academia stage: {cw.academia_stage} (graduates "
                 f"{cw.graduates_total:.0f})\n",
                 f"- Stations: {len(world.stations)} formed, "
                 f"{len(world.operating_stations)} operating, staff "
                 f"{sum(s.staff_total for s in world.stations.values()):.0f} "
                 f"(trained {sum(s.trained for s in world.stations.values()):.0f})\n",
                 f"- Incidents: {len(world.incidents)} total, by kind "
                 f"{by_kind}, by outcome {world.incidents_by_outcome}, "
                 f"queued {world.queued_incidents}, avg response "
                 f"{world.avg_response_hours:.2f}h\n",
                 f"- Fire damage: {world.fire_damage_total:.1f} "
                 f"(prevented {world.fire_damage_prevented:.1f}); "
                 f"medical treated {world.medical_treated}, layer deaths "
                 f"{world.medical_layer_deaths}; accident delay "
                 f"{world.accident_delay_hours:.1f}h; rescued "
                 f"{world.rescued_persons}\n\n"]
        for st in sorted(world.stations.values(),
                         key=lambda s: (s.town, s.service)):
            lines.append(
                f"- {st.service} {st.town}: {st.status}, staff "
                f"{st.staff_total:.0f} (trained {st.trained:.0f}), "
                f"effectiveness {st.effectiveness():.2f}, cash "
                f"${st.cash:,.2f}, vehicles {st.vehicle_count} "
                f"(condition {st.vehicle_condition:.2f})\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            "".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | "
                  f"{len(world.operating_stations)} | "
                  f"{len(world.incidents)} | "
                  f"{world.fire_damage_total:.0f} | "
                  f"{world.medical_treated} | {world.rescued_persons}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Entities: stations, first incidents, fire history summary.
    for st in sorted(world.stations.values(), key=lambda s: (s.town, s.service)):
        (VAULT / "Entities" / f"station_{_slug(st.town)}_{st.service}.md").write_text(
            f"# Station — {st.service} in {st.town}\n\n"
            f"- Status: {st.status}; formed day: {st.formed_day}\n"
            f"- Staff: {st.staff_total:.0f} (trained {st.trained:.0f}, "
            f"target {st.target_staff:.0f}); effectiveness "
            f"{st.effectiveness():.2f}\n"
            f"- Cash: ${st.cash:,.2f} (seed ${st.seed:,.0f}, allocations "
            f"${st.allocations_total:,.2f}, wages "
            f"${st.wages_total:,.2f}, procurement "
            f"${st.procurement_total:,.2f})\n"
            f"- Vehicles: {st.vehicle_count} (condition "
            f"{st.vehicle_condition:.2f}); base capacity {st.capacity:.0f}, "
            f"condition {st.condition:.2f}\n"
            f"- Stocks: { {k: round(v, 1) for k, v in st.stocks.items()} }\n")
    for kind, day in sorted(first_incident.items()):
        (VAULT / "Entities" / f"first_{kind}.md").write_text(
            f"# First {kind} incident\n\n- Day: {day}\n")
    fire_by_town: dict = {}
    for rec in world.fire_history:
        fire_by_town.setdefault(rec.town, []).append(rec)
    for town, recs in sorted(fire_by_town.items()):
        (VAULT / "Entities" / f"fire_history_{_slug(town)}.md").write_text(
            f"# Fire history — {town} (created by this layer)\n\n"
            f"- Fires: {len(recs)}; damage: "
            f"{sum(r.damage for r in recs):.1f}; contained: "
            f"{sum(1 for r in recs if r.contained)}\n"
            + "\n".join(
                f"- Day {r.day}: severity {r.severity}, damage "
                f"{r.damage:.1f}, contained {r.contained}"
                for r in recs) + "\n")

    # Emergency.md
    elines = ["# Emergency services\n\n",
              "Stations, incidents, response, and outcomes are "
              "this layer's ledgers, never backbone totals.  "
              "Fire history is created here; it is NOT priced "
              "as insurance in this layer.  Layer medical deaths "
              "are abstract and must never be summed with "
              "backbone demographics deaths.\n\n",
              "## Stations by town\n\n"]
    for st in sorted(world.stations.values(), key=lambda s: (s.town, s.service)):
        elines.append(
            f"- {st.service} {st.town}: {st.status}, formed day "
            f"{st.formed_day}, staff {st.staff_total:.0f} (trained "
            f"{st.trained:.0f}, target {st.target_staff:.0f}), "
            f"effectiveness {st.effectiveness():.2f}, cash "
            f"${st.cash:,.2f}, vehicles {st.vehicle_count}, "
            f"distress days {st.distress_days}\n")
    elines.append("\n## Incidents\n\n"
                  f"- Total: {len(world.incidents)}; by kind "
                  f"{world.incidents_by_kind}; by town "
                  f"{world.incidents_by_town}; by outcome "
                  f"{world.incidents_by_outcome}\n"
                  f"- First incident by kind: {first_incident}\n"
                  f"- Queued at end: {world.queued_incidents}; "
                  f"avg response {world.avg_response_hours:.2f}h\n"
                  f"- Fire damage: {world.fire_damage_total:.1f} "
                  f"(prevented {world.fire_damage_prevented:.1f}); "
                  f"fire history records: {len(world.fire_history)}\n"
                  f"- Medical treated: {world.medical_treated}; "
                  f"layer deaths: {world.medical_layer_deaths}\n"
                  f"- Accident delay: {world.accident_delay_hours:.1f}h\n"
                  f"- Rescued persons: {world.rescued_persons}; "
                  f"failed rescue persons: {world.failed_rescue_persons}\n")
    elines.append("\n## Fire history by town\n\n")
    for town in sorted(fire_by_town):
        recs = fire_by_town[town]
        elines.append(
            f"- {town}: {len(recs)} fires, damage "
            f"{sum(r.damage for r in recs):.1f}, contained "
            f"{sum(1 for r in recs if r.contained)}\n")
    if not fire_by_town:
        elines.append("- No fires occurred in the run (proved in tests).\n")
    (VAULT / "Reports" / "Emergency.md").write_text("".join(elines))

    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    d75 = {"operations": len(cw.operations), "capital": cw.capital,
           "academia_stage": cw.academia_stage,
           "graduates": cw.graduates_total}
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Emergency services\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No fire, accident, rescue, or station opening was scripted "
        "for a specific entity.\n\n"
        "## Emergency proof\n\n"
        f"- Stations: {len(world.stations)} formed; operating at end: "
        f"{len(world.operating_stations)}; first stations: "
        f"{{ {', '.join(f'{s} {t} day {d}' for (s, t), d in sorted(first_station.items()))} }}\n"
        f"- Staff at end: {sum(s.staff_total for s in world.stations.values()):.0f} "
        f"(trained {sum(s.trained for s in world.stations.values()):.0f})\n"
        f"- Incidents: {len(world.incidents)} total, by kind "
        f"{world.incidents_by_kind}, by town {world.incidents_by_town}, "
        f"by outcome {world.incidents_by_outcome}\n"
        f"- First incident by kind: {first_incident}\n"
        f"- Queued at end: {world.queued_incidents}; avg response "
        f"{world.avg_response_hours:.2f}h\n"
        f"- Fire damage: {world.fire_damage_total:.1f} (prevented "
        f"{world.fire_damage_prevented:.1f}); fire history records: "
        f"{len(world.fire_history)}\n"
        f"- Medical treated: {world.medical_treated}; layer deaths: "
        f"{world.medical_layer_deaths}\n"
        f"- Accident delay: {world.accident_delay_hours:.1f}h\n"
        f"- Rescued persons: {world.rescued_persons}; failed rescue "
        f"persons: {world.failed_rescue_persons}\n\n"
        "## Construction vs wiring run\n\n"
        f"- Construction end state: {d75['operations']} operations, "
        f"construction investment capital ${d75['capital']:,.2f}, academia "
        f"stage {d75['academia_stage']} (graduates {d75['graduates']:.0f}).\n"
        "- Wiring run (comparison, day-75 checkpoint): 140 operations, "
        "stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Station cash, supply stocks, vehicle counts, and incident "
        "outcomes are this layer's ledgers, not backbone totals; "
        "backbone ledgers are never mutated.\n"
        "- Fire damage is a layer ledger, not a backbone housing-stock "
        "write-down; wiring it into backbone housing is a future hook.\n"
        "- Layer medical deaths are abstract and must never be summed "
        "with backbone demographics deaths.\n"
        "- Fire history is created here but NOT priced as insurance; "
        "pricing would be an insurance-layer decision.\n"
        "- Any station, incident type, or outcome that did not occur "
        "in the run is proved in tests only and reported as a zero "
        "in Emergency.md, not filled.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode interventions in this "
        "run, no rollback, no second country, no hardcoded ethnic "
        "identities, family names, company names, or station names.\n")

    print(f"Validation: passed={passed}, gaps={gaps}")
    print(f"End: ops={len(cw.operations)}, capital=${cw.capital:,.2f}")
    print(f"Stations: {len(world.stations)} formed, "
          f"{len(world.operating_stations)} operating")
    print(f"Incidents: {len(world.incidents)} {world.incidents_by_kind}")
    print(f"Fire damage: {world.fire_damage_total:.1f} "
          f"(prevented {world.fire_damage_prevented:.1f})")


if __name__ == "__main__":
    run()
