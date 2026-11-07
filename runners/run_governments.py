"""Governments proof run: counties, a state/province, and the
country as REAL actors on top of the unified world.

NEW script and NEW vault only.  It does NOT overwrite
Detailed_Vault/, SupplyChain_Vault/, Demand_Vault/,
Security_Vault/, LLM_Vault/, Generator_Vault/,
Construction_Vault/, Unified_Vault/, or any existing run_*.py.

Hierarchy (see world_sim/governments.py for the full design):
  the continent (continent, geography only)
    the region (region, geography/weather only -- NOT a state)
      the first entry (country, Government of the first entry, Chancellor Voss)
        the state (NEW state/province, Governor Marsh)
          the iron county (Executive Whitfield) -> the iron town, the timber town
          the grain county (Executive Fontaine) -> the grain town
            towns (mayors Keller / Nair / Ortiz) -> suburbs (geography only)

What is new here, versus the unified run:
  * Budgets that step daily at every level (taxes on operating
    margins: country 5%, state 3%, county 2%, town 1% = 11% total,
    deducted from construction capital; spending: army, grid,
    subsidy, state infrastructure/services, county roads/sheriff/
    services, town services).
  * Laws/policies that change behaviour: state env_standard
    enters routed permit scores; country safety floor; county
    road/sheriff policies change grievance and patrol.
  * Permit routing by scale: town-only -> town council,
    cross-town in one county -> county, cross-county -> state,
    national -> country.  Routed permits are generated on days
    1, 15, 30, 45, 60 (town workshop, county road, state power
    line, national grid backbone) with a 3-day review.
  * Policy change by faction influence, never by voting: when
    the green faction influence reaches 0.20 (from denied high-risk
    sites), the state env_standard tightens 0.10 -> 0.25.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in the unified run.  No
government outcome is scripted: permits, budgets and policy
changes all come from the score / fiscal / influence rules.

NO ROLLBACK (per Dennis, 2026-10-24), no LLM call, no voting,
no families/dynasties, no god-mode force/spawn notes, no
second country, no quarterly/yearly reports in this milestone.

Run:  python run_governments.py
Vault: Governments_Vault/
Days:  75 (unified backbone needs ~60-75 to show university,
grid lines and graduates; routed permits and the policy
change appear well before day 75)
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    CONTINENT_NAME,
    COUNTRY_NAME,
    COUNTY_GRAIN_ID,
    COUNTY_IRON_ID,
    COUNTY_IRON_NAME,
    COUNTY_GRAIN_NAME,
    REGION_NAME,
    STATE_NAME,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)
from world_sim.country_registry import FIRST_ENTRY

from pathlib import Path

from world_sim.governments import (
    COUNTY_TOWNS, STATE_ID, GovernmentsWorld,
)
from world_sim.unified_world import (
    CHARACTERS, GEOGRAPHY, MAYOR_OF_TOWN, NAMED_PLACES, TOWNS,
    PRIMARY_FACTIONS, UnifiedEvent,
)

VAULT = VAULTS_ROOT / "Governments_Vault"
DAYS = 75
SEED = 20261024


def fmt(x):
    return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"


def run() -> None:
    world = GovernmentsWorld(seed=SEED)
    uw = world.unified
    (VAULT / "Entities").mkdir(parents=True, exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(parents=True, exist_ok=True)
    rewritten = 0
    for eid, kind, name, parent in GEOGRAPHY:
        (VAULT / "Entities" / f"{eid}.md").write_text(
            f"# {name}\n\n- Entity: `{eid}`\n- Kind: {kind}\n"
            + (f"- Parent: [[{parent}]]\n" if parent else ""))
        rewritten += 1
    for eid, name, parent, influence, approval in CHARACTERS:
        (VAULT / "Entities" / f"{eid}.md").write_text(
            f"# {name}\n\n- Entity: `{eid}`\n- Parent: [[{parent}]]\n"
            f"- Influence: {influence}, approval: {approval}\n")
        rewritten += 1
    for fac in PRIMARY_FACTIONS:
        (VAULT / "Entities" / f"{fac.entity_id}.md").write_text(
            f"# {fac.name}\n\n- Entity: `{fac.entity_id}`\n"
            f"- Influence: {fac.influence}\n"
            f"- Supports sectors: {', '.join(fac.supported_sectors) or 'none'}\n")
        rewritten += 1
    for eid, kind, name, parent in NAMED_PLACES:
        (VAULT / "Entities" / f"{eid}.md").write_text(
            f"# {name}\n\n- Entity: `{eid}`\n- Kind: {kind}\n- Parent: [[{parent}]]\n")
        rewritten += 1
    for gid, gov in world.governments.items():
        (VAULT / "Entities" / f"{gid}.md").write_text(
            f"# {gov.name}\n\n- Entity: `{gid}`\n- Level: {gov.level}\n"
            f"- Jurisdiction: {', '.join(gov.towns)}\n"
            f"- Office-holder: {gov.holder.name} ({gov.holder.office}), "
            f"influence {gov.holder.influence}, approval {gov.holder.approval}\n"
            f"- Starting treasury: ${gov.start_treasury:,.0f}\n"
            f"- Tax rate: {gov.tax_rate:.0%}\n"
            f"- Policies: {gov.policies}\n")
        rewritten += 1
    # New office-holders as their own entity notes.
    for gid, gov in world.governments.items():
        if gov.holder.entity_id not in {c[0] for c in CHARACTERS}:
            (VAULT / "Entities" / f"{gov.holder.entity_id}.md").write_text(
                f"# {gov.holder.name}\n\n- Entity: `{gov.holder.entity_id}`\n"
                f"- Office: {gov.holder.office}\n"
                f"- Influence: {gov.holder.influence}, approval: {gov.holder.approval}\n")
            rewritten += 1

    print("Day | CWops | LanternOut | StorePrice | Country$ | GreenInf | EnvStd | RoutedDecided")
    for day in range(1, DAYS + 1):
        cw_before = len(uw.cw.timeline)
        gov_before = len(world.gov_events)
        routed_before = len(world.routed_permits)
        if day == 22:
            uw.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        # Incremental export: routed permits decided today.
        for app in world.routed_permits[routed_before:]:
            pass  # applications are written when decided, below
        for app in world.routed_permits:
            if app.status in ("approved", "approved_with_conditions", "denied") \
                    and app.decision_day == day:
                (VAULT / "Entities" / f"{app.entity_id}.md").write_text(
                    f"# Routed permit {app.entity_id}: {app.facility}\n\n"
                    f"- Routing level: {app.routing_level}\n"
                    f"- Authority: {app.authority_name}\n"
                    f"- Towns: {', '.join(app.towns)}\n"
                    f"- Decision: {app.status}, score {app.score:.2f}\n"
                    f"- Breakdown: {app.score_breakdown}\n")
                rewritten += 1
        rec = uw._last_lantern_record
        asm_out = rec.production.get("node_assembly", 0.0) if rec else 0.0
        store_price = rec.prices.get("node_store", 0.0) if rec else 0.0
        budgets = world.budgets()
        lines = [f"# Day {day:04d} — governments on the unified world", "",
                 "## Government events today"]
        for ev in world.gov_events[gov_before:]:
            lines.append(f"- [{ev.kind}] {ev.name}: {ev.reason}")
        if len(world.gov_events) == gov_before:
            lines.append("- No government events today.")
        lines += ["", "## Headline state",
                  f"- Budgets: " + "; ".join(
                      f"{b['name']} ${b['end']:,.0f} "
                      f"(start ${b['start']:,.0f}, revenue ${b['revenue']:,.0f}, "
                      f"spending ${b['spending']:,.0f})"
                      for b in budgets.values()),
                  f"- Faction influences: " + ", ".join(
                      f"{f['name']} {f['influence']:.2f}"
                      for f in world.factions.values()),
                  f"- State env_standard: {world.governments[STATE_ID].policies['env_standard']:.2f}; "
                  f"policy changes: {world.policy_changes or 'none'}",
                  f"- Town grievance (governments layer): " + ", ".join(
                      f"{t}: {world.town_grievance(t):.2f}" for t in
                      (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)),
                  f"- County grievance: " + ", ".join(
                      f"{cid}: {world.county_grievance(cid):.2f}" for cid in COUNTY_TOWNS),
                  f"- Country grievance: {world.country_grievance():.2f}, "
                  f"subsidy active: {world.subsidy_active}",
                  f"- Services: road factors {world.road_factor}, "
                  f"sheriff factors {world.sheriff_factor}, "
                  f"state service factor {world.state_service_factor:.2f}, "
                  f"{TOWN_IRON} police effective patrol "
                  f"{uw.police.patrol_effectiveness() * world.sheriff_factor[COUNTY_IRON_ID]:.1f}",
                  f"- Routed permits: {len(world.routed_permits)} total, "
                  f"{sum(1 for a in world.routed_permits if a.status in ('approved', 'approved_with_conditions'))} approved/conditions, "
                  f"{sum(1 for a in world.routed_permits if a.status == 'denied')} denied, "
                  f"{sum(1 for a in world.routed_permits if a.status in ('pending', 'delayed'))} pending/delayed",
                  f"- Construction operations: {len(uw.cw.operations)}, "
                  f"grid lines: {len(uw.cw.lines)}, "
                  f"lantern output: {fmt(asm_out)} (quota {fmt(uw.quota)}), "
                  f"store price: ${fmt(store_price)}",
                  f"- Construction capital (after government taxes): ${fmt(uw.cw.capital)}",
                  f"- Unified workforce: {fmt(uw.cw.total_workforce())}, "
                  f"graduates: {fmt(uw.cw.graduates_total)}"]
        (VAULT / "Reports" / "Days" / f"Day_{day:04d}.md").write_text("\n".join(lines) + "\n")
        print(f"{day:3d} | {len(uw.cw.operations):5d} | {asm_out:10.0f} | "
              f"${store_price:9.0f} | ${budgets[FIRST_ENTRY.government_id]['end']:9,.0f} | "
              f"{world.factions['faction_green']['influence']:.2f} | "
              f"{world.governments[STATE_ID].policies['env_standard']:.2f} | "
              f"{sum(1 for a in world.routed_permits if a.status in ('approved', 'approved_with_conditions', 'denied')):13d}")

    merged = []
    for e in uw.cw.timeline:
        merged.append((e.day, f"[{e.kind}] {e.name} ({e.town}): {e.reason}"))
    for ev in world.gov_events:
        merged.append((ev.day, f"[{ev.kind}] {ev.name}: {ev.reason}"))
    merged.sort(key=lambda x: x[0])
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline (governments + unified construction/lantern)\n\n"
        + "\n".join(f"- Day {d:02d} {text}" for d, text in merged) + "\n")

    passed, checks, gaps = world.validate()
    by_output = {}
    for op in uw.cw.operations.values():
        by_output[op.output] = by_output.get(op.output, 0) + 1

    def routed_example(level):
        for a in world.routed_permits:
            if a.routing_level == level and a.status in (
                    "approved", "approved_with_conditions", "denied"):
                return a
        return None

    def routed_line(label, app):
        if app is None:
            return f"- {label}: none decided in this run"
        return (f"- {label}: {app.facility} ({', '.join(app.towns)}), "
                f"authority {app.authority_name}, score {app.score:.2f}, "
                f"status {app.status}, breakdown {app.score_breakdown}")

    budgets = world.budgets()
    _exec_iron = FIRST_ENTRY.county_holders[COUNTY_IRON_ID][1]
    _exec_grain = FIRST_ENTRY.county_holders[COUNTY_GRAIN_ID][1]
    _mayor_surnames = " / ".join(
        FIRST_ENTRY.town_holders[t][1].split()[-1]
        for t in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER))
    summary = [f"# Governments run summary ({DAYS} days)", "",
               "## Hierarchy (see world_sim/governments.py)",
               f"- {CONTINENT_NAME} (continent, geography only) > {REGION_NAME} "
               f"(region, geography/weather only, NOT a state) > {COUNTRY_NAME} "
               f"(country, Government of {COUNTRY_NAME}, the Chancellor) > "
               f"{STATE_NAME} (NEW state/province, the Governor, "
               f"both counties) > {COUNTY_IRON_NAME} (Executive {_exec_iron}: "
               f"{TOWN_IRON}, {TOWN_TIMBER}) and {COUNTY_GRAIN_NAME} (Executive "
               f"{_exec_grain}: {TOWN_GRAIN}) > towns (Mayors {_mayor_surnames}) "
               f"> suburbs (geography only).",
               "- State choice: one province covering both counties, "
               "because a two-county single-country world does not need "
               "two state governments, and cross-county facilities then "
               f"route to exactly one state.  It is named {STATE_NAME}, "
               f"deliberately distinct from {REGION_NAME}.",
               "",
               "## Fiscal system",
               "- Country treasury start $120,000: the detailed world's "
               "emergency-reserves figure (120, in million-USD units) "
               "reconciled to the unified dollar scale (construction "
               "capital starts at $10,000, daily margins are a few "
               "thousand dollars), NOT $120,000,000.",
               "- State start $30,000, each county $15,000, each town $5,000.",
               "- Taxes per day on construction operating margins "
               "(capacity x margin, non-generator/distributor): country "
               "5%, state 3%, county 2% (its towns only), town 1% (its "
               "town only) = 11% total burden, deducted from construction "
               "capital; plus $200 per routed permit approval to the "
               "routing government.",
               "- Spending per day: country $200 army + $100 grid if a "
               "line operates + $400 subsidy when country grievance "
               "(before subsidy) > 0.65; state $250; county $120; town $30. "
               "Negative treasury = debt, not bankruptcy; spending is "
               "halved under austerity.",
               "",
               "## Budgets at end"]
    for b in budgets.values():
        summary.append(f"- {b['name']} ({b['level']}, holder {b['holder']}, "
                       f"influence {b['holder_influence']:.2f}, approval "
                       f"{b['holder_approval']:.2f}): start ${b['start']:,.0f}, "
                       f"revenue ${b['revenue']:,.0f}, spending "
                       f"${b['spending']:,.0f}, end ${b['end']:,.0f}, "
                       f"trust {b['trust']:.2f}")
    summary += ["",
                "## Routed permits by level (core proof)"]
    for level, label in (("town", "Town level"), ("county", "County level"),
                         ("state", "State level"), ("country", "Country level")):
        summary.append(routed_line(label, routed_example(level)))
    summary.append(
        f"- Routed permits total: {len(world.routed_permits)}; approved: "
        f"{sum(1 for a in world.routed_permits if a.status == 'approved')}, "
        f"approved with conditions: "
        f"{sum(1 for a in world.routed_permits if a.status == 'approved_with_conditions')}, "
        f"delayed (at least once): "
        f"{sum(1 for a in world.routed_permits if a.delay_count > 0)}, "
        f"denied: {sum(1 for a in world.routed_permits if a.status == 'denied')}, "
        f"still pending: {sum(1 for a in world.routed_permits if a.status in ('pending', 'delayed'))}")
    summary += ["",
                "## Policy change (faction influence, never voting)"]
    if world.policy_changes:
        for ch in world.policy_changes:
            # Only the env_standard trigger carries a reference
            # high-risk score (governments.py _apply_policy_change:
            # no reference score exists for a package-enacted dial).
            # A non-env change prints without the score clause.
            if "reference_score_before" in ch:
                summary.append(f"- Day {ch['day']}: {ch['policy']} {ch['old']} -> "
                               f"{ch['new']} ({ch['trigger']}); reference "
                               f"high-risk score {ch['reference_score_before']} -> "
                               f"{ch['reference_score_after']}; {ch['effect']}")
            else:
                summary.append(f"- Day {ch['day']}: {ch['policy']} {ch['old']} -> "
                               f"{ch['new']} ({ch['trigger']}); {ch['effect']}")
    else:
        summary.append("- No policy change in this run (see caveats).")
    summary += ["",
                "## Services and grievance",
                f"- Road factors: {world.road_factor}; sheriff factors: "
                f"{world.sheriff_factor}; state service factor: "
                f"{world.state_service_factor:.2f}",
                f"- the iron town police effective patrol (base x the iron county "
                f"sheriff factor): "
                f"{uw.police.patrol_effectiveness() * world.sheriff_factor[COUNTY_IRON_ID]:.1f} "
                f"(base {uw.police.patrol_effectiveness():.1f})",
                f"- Town grievance (governments layer): " + ", ".join(
                    f"{t}: {world.town_grievance(t):.2f}" for t in
                    (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)),
                f"- County grievance: " + ", ".join(
                    f"{cid}: {world.county_grievance(cid):.2f}" for cid in COUNTY_TOWNS),
                f"- Country grievance: {world.country_grievance():.2f}",
                f"- Subsidy days (country grievance > 0.65 before subsidy): "
                f"{sum(1 for ev in world.gov_events if ev.kind == 'country_subsidy')}",
                f"- Faction influences at end: " + ", ".join(
                    f"{f['name']} {f['influence']:.2f}" for f in world.factions.values()),
                "",
                "## Unified end state (backbone not broken)",
                f"- Construction operations: {len(uw.cw.operations)} across "
                f"{len(by_output)} outputs: {by_output}",
                f"- Mines: {sum(1 for o in uw.cw.operations.values() if o.kind == 'mine')}, "
                f"generators: {sum(1 for o in uw.cw.operations.values() if o.kind == 'generator')}, "
                f"distributors: {sum(1 for o in uw.cw.operations.values() if o.kind == 'distributor')}, "
                f"lines: {len(uw.cw.lines)}",
                f"- Grid delivered vs demand at end: "
                f"{ {t: (round(st['demand'], 1), round(st['delivered'], 1), round(st['shortfall'], 1), round(st['power_factor'], 2)) for t, st in uw.cw.grid_state.items()} }",
                f"- Lantern assembly output (last day): "
                f"{fmt(uw._last_lantern_record.production.get('node_assembly', 0.0)) if uw._last_lantern_record else 'n/a'} "
                f"(quota {fmt(uw.quota)}), store price: "
                f"${fmt(uw._last_lantern_record.prices.get('node_store', 0.0)) if uw._last_lantern_record else 'n/a'}",
                f"- Construction capital (after government taxes): ${fmt(uw.cw.capital)}",
                f"- Unified workforce: {fmt(uw.cw.total_workforce())}, "
                f"graduates: {fmt(uw.cw.graduates_total)}, "
                f"academia stage: {uw.cw.academia_stage}",
                f"- Construction permits (town system, unchanged): "
                f"{len(uw.cw.permits)} total",
                f"- Validation passed: {passed}; gaps: {gaps or 'none'}",
                f"- Entity notes written incrementally: {rewritten}",
                "",
                "## What was NOT built / honest caveats",
                "- No LLM call, no voting/elections, no families/dynasties, "
                "no god-mode force/spawn notes, no second country, no "
                "rollback, no quarterly/yearly reports.",
                "- No continent government (the continent is geography only) "
                "and no suburb councils.",
                "- Government tax revenue is deducted from construction "
                "capital, not from individual enterprise cash: the "
                "governments layer is a fiscal accounting layer on top "
                "of the unified backbone, and enterprise-level cash "
                "(lantern companies, generator/distributor cash) is not "
                "debited by these taxes in this milestone.",
                "- Routed permits are governments-layer decisions for "
                "facilities at each scale; the construction world's own "
                "town permits continue separately for its enterprises. "
                "A routed approval's physical effect is in the "
                "governments layer (road factor, grid backing, budget), "
                "not a second construction site in the construction "
                "world -- otherwise the same facility would be built "
                "twice and counted twice.",
                "- Water, grain, herbs and fibre remain potential-capped "
                "in the construction backbone; within-town distribution "
                "is simplified, as in the unified run.",
                "- If a routed permit was never decided at some level "
                "in this run, that level's example above says so "
                "plainly rather than inventing one."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(summary) + "\n")
    (VAULT / "Reports" / "Validation.md").write_text("\n".join([
        "# Validation / causal closure report (governments)", "",
        f"- Passed: {passed}", "",
        "## Checks", *[f"- {c}" for c in checks], "",
        "## Operations by output (construction world)",
        *[f"- {k}: {v}" for k, v in sorted(by_output.items())], "",
        "## Gaps",
        *([f"- {g}" for g in gaps] if gaps else ["- None"]),
    ]) + "\n")
    (VAULT / "World Index.md").write_text(
        "# Governments on the unified World-Sim world\n\n"
        "Counties, the state, and the Government of the first entry "
        "as real actors with budgets, policies, services and "
        "scale-routed permits, on top of the unified world.\n\n"
        "See Reports/Timeline.md, Reports/Validation.md, and Reports/Run_Summary.md.\n")
    print(f"Vault: {VAULT} ({len(uw.cw.operations)} construction operations, "
          f"{len(world.routed_permits)} routed permits, validation passed={passed})")


if __name__ == "__main__":
    run()
