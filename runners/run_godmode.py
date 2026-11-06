"""God-mode operator interventions — on top of the central
bank backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.
PLUS documented god-mode interventions, applied at
documented days and logged separately as GOD-MODE (not
organic): day 25 storm in the iron town only (severity 0.80,
3 days), day 30 tungsten cube spawned in the iron town
(side 10 m), day 35 forced cash transfer of $500 between
two backbone companies, day 40 forced policy change on
the state government, day 45 spawned warehouse facility
in the iron town (staff 8, cost $2,000 from the operator
fund).  No downstream cascade is scripted: after each
intervention the simulation runs organically from the
forced state.

Run:  python run_godmode.py
Vault: GodMode_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no rollback / branch-
restore (god-mode forces forward), no second country
(the first entry only).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    STATE_ID,
    TOWN_IRON,
)

from pathlib import Path

from world_sim.godmode import GodModeWorld
from world_sim.services import TOWNS
from world_sim.unified_world import UnifiedEvent

VAULT = VAULTS_ROOT / "GodMode_Vault"
DAYS = 75
SEED = 20261024


def _pick_transfer_pair(world):
    """Deterministic donor/recipient pair for the day-35 transfer.

    Donor: operating company with the most cash (ties by
    entity_id), provided it holds at least $1,000.
    Recipient: operating company in a different town with
    the least cash (ties by entity_id).  Returns None if
    no such pair exists; the transfer is then skipped and
    reported as such, not forced onto an unsuitable pair.
    """
    companies = [c for c in (world.registry.companies or {}).values()
                 if c.status == "operating"]
    if len(companies) < 2:
        return None
    donor = max(companies, key=lambda c: (float(c.cash), c.entity_id))
    if float(donor.cash) < 1000.0:
        return None
    others = [c for c in companies
              if c.entity_id != donor.entity_id and c.town != donor.town]
    if not others:
        return None
    recipient = min(others, key=lambda c: (float(c.cash), c.entity_id))
    return donor, recipient


def _pick_policy_target(world):
    """State government env_standard if present, else the first
    government with a policy.  Returns (gov_id, key, old) or None."""
    govs = world.gov.governments or {}
    state = govs.get(STATE_ID)
    if state is not None and "env_standard" in (state.policies or {}):
        return state.entity_id, "env_standard", float(
            state.policies["env_standard"])
    for gov in sorted(govs.values(), key=lambda g: g.entity_id):
        if gov.policies:
            key = sorted(gov.policies.keys())[0]
            return gov.entity_id, key, float(gov.policies[key])
    return None


def run() -> None:
    world = GodModeWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    print("Day | Ops | God-mode applied | Weather | Fund")
    for day in range(1, DAYS + 1):
        if day == 22:
            world.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw = world.base.prop.ins.housing.fam.comp.base.uw
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        # God-mode interventions, applied AFTER the backbone
        # step on their day, so the forced day is recorded
        # and the next backbone days run organically from it.
        if day == 25:
            world.apply_weather(TOWN_IRON, "storm", 0.80, 3, day=day)
        if day == 30:
            world.apply_spawn_object(TOWN_IRON, "tungsten", 10.0, day=day)
        if day == 35:
            pair = _pick_transfer_pair(world)
            if pair is not None:
                donor, recipient = pair
                world.apply_transfer(donor.entity_id, recipient.entity_id,
                                     500.0, day=day)
            else:
                world.events.append(
                    f"Day {day}: GOD-MODE transfer skipped: no suitable "
                    f"donor/recipient pair (reported, not forced)")
        if day == 40:
            target = _pick_policy_target(world)
            if target is not None:
                gov_id, key, old = target
                new_value = min(2.0, old + 0.05)
                world.apply_force_policy(gov_id, key, new_value, day=day)
        if day == 45:
            world.apply_spawn_facility(TOWN_IRON, "warehouse", 8.0,
                                       2000.0, day=day)
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage,
            "graduates": cw.graduates_total,
            "applied": len(world.interventions),
            "rejected": len(world.rejected_interventions),
            "objects": len(world.spawned_objects),
            "mass": world.total_spawned_mass_tonnes,
            "loads": world.total_hauling_loads,
            "facilities": len(world.operating_facilities),
            "fund": world.operator_fund,
            "transfers": world.transfer_total,
            "weather": {t: (s.kind, s.severity, s.days_remaining)
                        for t, s in world.active_weather.items()},
            "debris": dict(world.debris_tonnes),
        }
        daily.append(snap)
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {snap['ops']}, "
                 f"construction investment capital: "
                 f"${snap['capital']:,.2f}, academia stage: "
                 f"{snap['academia']} (graduates {snap['graduates']:.0f})\n",
                 f"- God-mode applied: {snap['applied']}, rejected: "
                 f"{snap['rejected']}, operator fund: "
                 f"${snap['fund']:,.2f}\n",
                 f"- Spawned objects: {snap['objects']}, mass: "
                 f"{snap['mass']:,.0f} tonnes, hauling loads: "
                 f"{snap['loads']}\n",
                 f"- Operating spawned facilities: {snap['facilities']}; "
                 f"transfers total: ${snap['transfers']:,.2f}\n",
                 f"- Active weather: {snap['weather'] or 'none'}; "
                 f"debris: {snap['debris'] or 'none'}\n\n"]
        if world.interventions:
            lines.append("## God-mode interventions (audit trail)\n\n")
            for inv in world.interventions:
                lines.append(f"- Day {inv.day}: {inv.kind} in "
                             f"{inv.town}: {inv.immediate_change}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            "".join(lines))
        if day % 15 == 0 or day == DAYS or day in (25, 30, 35, 40, 45):
            print(f"{day} | {snap['ops']} | {snap['applied']} applied | "
                  f"{snap['weather'] or 'no weather'} | "
                  f"${snap['fund']:,.2f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    for obj in world.spawned_objects.values():
        (VAULT / "Entities" / f"object_{obj.object_id}.md").write_text(
            f"# Spawned object — {obj.object_id}\n\n"
            f"- Material: {obj.material}; side: {obj.side_m} m; town: "
            f"{obj.town}; spawned day: {obj.day}\n"
            f"- Volume: {obj.volume_m3:,.0f} m3; mass: "
            f"{obj.mass_tonnes:,.0f} tonnes; site area: "
            f"{obj.site_area_m2:,.0f} m2\n"
            f"- Hauling demand: {obj.loads_total} loads; remaining: "
            f"{obj.loads_remaining}; status: {obj.status}\n"
            "- Spawned matter is a spawn primitive: it is not "
            "purchased from backbone cash and is not counted as "
            "backbone construction material.\n")

    for fac in world.spawned_facilities.values():
        (VAULT / "Entities" / f"facility_{fac.facility_id}.md").write_text(
            f"# Spawned facility — {fac.facility_id}\n\n"
            f"- Kind: {fac.kind}; town: {fac.town}; spawned day: "
            f"{fac.day}; status: {fac.status}\n"
            f"- Staff (ledger): {fac.staff:.0f}; capacity: "
            f"{fac.capacity:.0f}; cost: ${fac.cost:,.2f}\n"
            "- This facility is a godmode-layer ledger record, "
            "NOT a backbone operation, so it is never counted "
            "in the backbone operations total.\n")

    # Weather effect comparison: storm town vs other towns.
    storm_rows = [r for r in world.weather_history
                  if r["kind"] == "storm"]
    storm_towns = sorted({r["town"] for r in storm_rows})
    lines = ["# God-mode\n\n",
             "God-mode is an operator API, not a simulation system. "
             "Interventions below are labelled GOD-MODE and are "
             "reported separately from organic formations, failures, "
             "and decisions; nothing forced is added to a backbone "
             "total.  Downstream effects after an intervention run "
             "organically; no cascade is scripted.\n\n",
             "## Audit trail\n\n"]
    for inv in world.interventions:
        lines.append(f"- Day {inv.day}: {inv.kind} in {inv.town or '-'} "
                     f"({inv.target}): {inv.immediate_change}\n")
    if world.rejected_interventions:
        lines.append("\n## Rejected interventions\n\n")
        for inv in world.rejected_interventions:
            lines.append(f"- Day {inv.day}: {inv.kind}: "
                         f"{inv.immediate_change}\n")
    lines.append("\n## Weather (town-scoped)\n\n")
    for town in TOWNS:
        rows = world.weather_rows_for_town(town)
        if rows:
            lines.append(f"- {town}: {len(rows)} storm-effect days, "
                         f"construction factor "
                         f"{rows[0]['construction_factor']:.2f}, "
                         f"transport factor "
                         f"{rows[0]['transport_factor']:.2f}, "
                         f"utility factor "
                         f"{rows[0]['utility_factor']:.2f}, debris "
                         f"{world.debris_tonnes.get(town, 0.0):.1f} "
                         f"tonnes\n")
        else:
            lines.append(f"- {town}: 0 weather-effect days "
                         f"(unaffected by the forced storm)\n")
    lines.append("\n## Spawned objects\n\n")
    for obj in world.spawned_objects.values():
        lines.append(f"- {obj.object_id}: {obj.material} cube, side "
                     f"{obj.side_m} m, {obj.town}, day {obj.day}, "
                     f"mass {obj.mass_tonnes:,.0f} tonnes, hauling "
                     f"demand {obj.loads_total} loads, remaining "
                     f"{obj.loads_remaining}, status {obj.status}\n")
    lines.append("\n## Forced transfers and policy\n\n")
    lines.append(f"- Transfers: {world.transfer_count} totalling "
                 f"${world.transfer_total:,.2f} (total registry cash "
                 f"unchanged by each transfer)\n")
    lines.append(f"- Operator fund at end: ${world.operator_fund:,.2f} "
                 f"(seed $10,000 - facility costs "
                 f"${world.total_facility_cost:,.2f})\n")
    lines.append("\n## Forced vs organic\n\n")
    lines.append(f"- Backbone operations at end (organic count): "
                 f"{len(cw.operations)}\n")
    lines.append(f"- Spawned facilities operating at end (forced "
                 f"count, NOT in operations): "
                 f"{len(world.operating_facilities)}\n")
    lines.append(f"- Spawned objects (forced count, NOT backbone "
                 f"material): {len(world.spawned_objects)}\n")
    lines.append("\n## Caveats\n\n"
                 "- Weather construction/transport/utility factors "
                 "are measured in this layer; the wired backbone "
                 "effect is the housing-condition channel (effective "
                 "rent and the housing service-demand factor on "
                 "later days).  Wiring the factors into backbone "
                 "multipliers would rewrite backbone ledgers that "
                 "validate on their own identities.\n"
                 "- The spawned cube's hauling demand is reported "
                 "but no hauling actually moves it in the run; "
                 "hauling movement is proved in tests.\n"
                 "- Spawned facility staff is a ledger count, not "
                 "a draw on the backbone labour pool.\n"
                 "- A forced policy change runs organically "
                 "afterwards through backbone permit/policy "
                 "scoring; its downstream effect is not claimed "
                 "as a single-day outcome.\n")
    (VAULT / "Reports" / "GodMode.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, capital "
                     f"${snap['capital']:,.0f}, god-mode applied "
                     f"{snap['applied']}, objects {snap['objects']}, "
                     f"facilities {snap['facilities']}, fund "
                     f"${snap['fund']:,.2f}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    storm_days = len(storm_rows)
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — God-mode operator interventions\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100, plus the documented god-mode "
        "interventions below (labelled GOD-MODE, not organic).\n"
        "- No downstream cascade was scripted for any intervention.\n\n"
        "## God-mode proof\n\n"
        f"- Interventions applied: {len(world.interventions)}; "
        f"rejected: {len(world.rejected_interventions)}\n"
        f"- Storm: {storm_days} storm-effect days in "
        + (", ".join(storm_towns) if storm_towns else "none")
        + " (the iron town storm day 25, severity 0.80, 3 days; "
        "other towns 0 storm-effect days)\n"
        f"- Spawned objects: {len(world.spawned_objects)}, mass "
        f"{world.total_spawned_mass_tonnes:,.0f} tonnes, hauling "
        f"loads {world.total_hauling_loads}\n"
        f"- Transfers: {world.transfer_count} totalling "
        f"${world.transfer_total:,.2f}\n"
        f"- Spawned facilities operating at end: "
        f"{len(world.operating_facilities)}; operator fund at end: "
        f"${world.operator_fund:,.2f}\n"
        f"- Debris by town: {world.debris_tonnes or 'none'}\n\n"
        "## Audit trail\n\n"
        + "".join(f"- Day {inv.day}: {inv.kind} in {inv.town}: "
                  f"{inv.immediate_change}\n" for inv in world.interventions) +
        "\n## Construction vs central bank run\n\n"
        f"- Construction end state: {ops} operations, construction "
        f"investment capital ${cw.capital:,.2f}, academia stage "
        f"{cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Central bank run (comparison): 137 operations, stage 4, "
        "capital $39,207.06, graduates 160.\n\n"
        "## Honest caveats\n\n"
        "- Weather factors are measured in this layer; the wired "
        "backbone effect is the housing-condition channel.\n"
        "- The spawned cube's hauling demand is reported but no "
        "hauling actually moves it in the run; hauling movement "
        "is proved in tests.\n"
        "- Spawned facility staff is a ledger count, not a draw "
        "on the backbone labour pool.\n"
        "- A forced policy change's downstream effect is not "
        "claimed as a single-day outcome.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no rollback, no second "
        "country, no hardcoded ethnic identities, family names, "
        "company names, or town names in the god-mode API.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia "
          f"{cw.academia_stage}, god-mode applied "
          f"{len(world.interventions)}, objects "
          f"{len(world.spawned_objects)}, mass "
          f"{world.total_spawned_mass_tonnes:,.0f} tonnes, fund "
          f"${world.operator_fund:,.2f}, validate {passed}")


if __name__ == "__main__":
    run()
