"""Emergent world generation, proved on one country / three towns.

NEW script and NEW vault only. It does NOT overwrite Detailed_Vault/,
vault/, Vespera_Vault/, SupplyChain_Vault/, Demand_Vault/,
Security_Vault/, LLM_Vault/, or any run_*.py.

Starting primitives ONLY (see world_sim/emergent_generation.py):
town populations, per-town resource cells, energy/water supply,
human needs, transform primitives, and thresholds. No sector
counts, no pre-named faction list, no pre-placed university.
Enterprises, factions and academia emerge from conditions, and
enterprises that become input-starved close, displacing workers.

One primitive resource event is included, and is logged as such:
on day 22 the iron town coal supply falls 300 -> 100 (seam thinning).
No enterprise closure is scripted on that day; closures follow
from the starvation rule (allocation < 50% for 3 days).

Run:  python run_generator.py
Vault: Generator_Vault/ (next to this script)
Days:  30
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

from pathlib import Path

from world_sim.emergent_generation import EmergentWorld, Town

VAULT = VAULTS_ROOT / "Generator_Vault"
DAYS = 30
SEED = 20261024


def build_world() -> EmergentWorld:
    towns = [
        Town(TOWN_IRON, 12000,
             {"iron_ore": 400, "coal": 300, "timber": 50, "grain": 30,
              "herbs": 0, "fibre": 20},
             energy_supply=600, water_supply=400),
        Town(TOWN_GRAIN, 9000,
             {"iron_ore": 20, "coal": 20, "timber": 100, "grain": 400,
              "herbs": 20, "fibre": 80},
             energy_supply=500, water_supply=600),
        Town(TOWN_TIMBER, 6000,
             {"iron_ore": 50, "coal": 50, "timber": 300, "grain": 200,
              "herbs": 100, "fibre": 50},
             energy_supply=400, water_supply=400),
    ]
    distances = {(TOWN_IRON, TOWN_GRAIN): 2.0,
                 (TOWN_IRON, TOWN_TIMBER): 3.0,
                 (TOWN_GRAIN, TOWN_TIMBER): 2.0}
    return EmergentWorld(towns, seed=SEED, distances=distances, import_enabled=False)


def fmt(x):
    return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"


def ent_note(kind: str, obj) -> str:
    if kind == "enterprise":
        return (f"# {obj.name}\n\n- Entity: `{obj.entity_id}`\n- Town: {obj.town}\n"
                f"- Output: {obj.output} ({obj.sector}), capacity {fmt(obj.capacity)}/day, "
                f"productivity x{obj.productivity_factor:.2f}\n"
                f"- Workforce: {fmt(obj.workforce)} workers\n"
                f"- Price: ${fmt(obj.price)}/unit, margin: ${fmt(obj.margin)}/unit\n"
                f"- Inputs: {', '.join(f'{q:g} x {k}' for k, q in obj.inputs.items())}\n"
                f"- Suppliers: {'; '.join(f'{k} via {v}' for k, v in obj.suppliers.items())}\n"
                f"- Transport: {obj.transport}\n"
                f"- Formed day {obj.formed_day}: {obj.formed_reason}\n")
    if kind == "faction":
        return (f"# {obj.name}\n\n- Entity: `{obj.entity_id}`\n- Constituency: {fmt(obj.constituency_size)} {obj.sector} workers in {obj.town} "
                f"(share {obj.share:.2f} of labour pool)\n"
                f"- Influence: {obj.influence:.2f}\n- Demands: {', '.join(obj.demands)}\n"
                f"- Formed day {obj.formed_day}\n")
    if kind == "displaced":
        return (f"# {obj.name}\n\n- Entity: `{obj.entity_id}`\n- Status: displaced, size {fmt(obj.size)}\n"
                f"- Location: {obj.location}, grievance {obj.grievance:.2f}, "
                f"resentment {obj.resentment:.2f}\n- Tags: {', '.join(sorted(obj.tags))}\n")
    return f"# {obj}\n"


def run() -> None:
    world = build_world()
    (VAULT / "Entities").mkdir(parents=True, exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(parents=True, exist_ok=True)
    rewritten = 0
    # Initial town notes (primitives, not generated facilities).
    for town in world.towns.values():
        (VAULT / "Entities" / f"town_{town.name.lower()}.md").write_text(
            f"# {town.name}\n\n- Population: {fmt(town.population)}\n"
            f"- Resources (per day): {', '.join(f'{k} {fmt(v)}' for k, v in town.resources.items())}\n"
            f"- Energy supply: {fmt(town.energy_supply)}, water supply: {fmt(town.water_supply)}\n")
        rewritten += 1
    print("Day | Enterprises | Factions | Academia | Wealth | Displaced")
    for day in range(1, DAYS + 1):
        before_timeline = len(world.timeline)
        if day == 22:
            world.towns[TOWN_IRON].resources["coal"] = 100
            from world_sim.emergent_generation import LogEntry
            world.timeline.append(LogEntry(
                day, "resource_event", "the iron town coal seam thinning",
                "primitive resource change: the iron town coal supply 300 -> 100/day. "
                "No enterprise closure is scripted; closures follow from the "
                "starvation rule if allocation falls below 50% for 3 days.",
                "", TOWN_IRON))
        world.step()
        # Incremental export: only entities formed / changed today.
        for entry in world.timeline[before_timeline:]:
            if entry.kind == "formation" and entry.entity_id in world.enterprises:
                (VAULT / "Entities" / f"{entry.entity_id}.md").write_text(
                    ent_note("enterprise", world.enterprises[entry.entity_id]))
                rewritten += 1
            elif entry.kind == "faction":
                fac = next((f for f in world.factions if f.entity_id == entry.entity_id), None)
                if fac:
                    (VAULT / "Entities" / f"{fac.entity_id}.md").write_text(ent_note("faction", fac))
                    rewritten += 1
            elif entry.kind == "closure" and entry.entity_id:
                # Displaced group note for the closed enterprise.
                disp = next((g for g in world.displaced if g.entity_id == f"pop_displaced_{entry.entity_id}"), None)
                if disp:
                    (VAULT / "Entities" / f"{disp.entity_id}.md").write_text(ent_note("displaced", disp))
                    rewritten += 1
            elif entry.kind == "academia":
                (VAULT / "Entities" / f"{entry.entity_id}.md").write_text(
                    f"# {entry.name}\n\n- Stage reached day {day}: {entry.reason}\n")
                rewritten += 1
        # Daily report: today's timeline + headline state.
        lines = [f"# Day {day:04d} — emergent generation", ""]
        for entry in world.timeline[before_timeline:]:
            lines.append(f"- [{entry.kind}] {entry.name}: {entry.reason}")
        if len(world.timeline) == before_timeline:
            lines.append("- No formations today.")
        lines += ["", "## Headline state",
                  f"- Enterprises: {len(world.enterprises)}",
                  f"- Total workforce: {fmt(world.total_workforce())}",
                  f"- Factions: {len(world.factions)}",
                  f"- Academia stage: {world.academia.stage_name}",
                  f"- Wealth (accumulated margins): ${fmt(world.wealth)}",
                  f"- Displaced workers: {fmt(sum(g.size for g in world.displaced))}",
                  f"- Blocked formations logged so far: {len(world._blocked_log)}"]
        (VAULT / "Reports" / "Days" / f"Day_{day:04d}.md").write_text("\n".join(lines) + "\n")
        print(f"{day:3d} | {len(world.enterprises):11d} | {len(world.factions):8d} | "
              f"{world.academia.stage_name:8s} | ${world.wealth:10,.0f} | "
              f"{sum(g.size for g in world.displaced):9.0f}")
    # Academia entities (departments / research groups) at end of run.
    a = world.academia
    if a.university_id:
        (VAULT / "Entities" / f"{a.university_id}.md").write_text(
            f"# {a.town} University\n\n- Students: {fmt(a.students)}, faculty: {fmt(a.faculty)}\n"
            f"- Departments: {', '.join(d.name for d in a.departments)}\n"
            f"- Graduates total: {fmt(a.graduates_total)}, destinations: {a.graduate_destinations}\n")
        rewritten += 1
        for dep in a.departments:
            (VAULT / "Entities" / f"{dep.entity_id}.md").write_text(
                f"# {dep.name}\n\n- University: {a.university_id}, problem: {dep.problem}\n"
                f"- Students: {fmt(dep.students)}, faculty: {fmt(dep.faculty)}\n")
            rewritten += 1
        for rg in a.research_groups:
            (VAULT / "Entities" / f"{rg.entity_id}.md").write_text(
                f"# {rg.name}\n\n- Field: {rg.field}, problem: {rg.problem}\n"
                f"- Funding: ${fmt(rg.funding)}, output: {fmt(rg.output)}, applied: {rg.applied}\n"
                f"- Funding consequence: {rg.funding_consequence or 'none yet'}\n")
            rewritten += 1
    # Timeline, validation, summary.
    tl = ["# Formation timeline (causal reasons, in order)", ""]
    for e in world.timeline:
        tl.append(f"- Day {e.day:02d} [{e.kind}] {e.name} ({e.town}): {e.reason}")
    (VAULT / "Reports" / "Timeline.md").write_text("\n".join(tl) + "\n")
    val = world.validate()
    by_output: Dict[str, int] = {}
    for ent in world.enterprises.values():
        by_output[ent.output] = by_output.get(ent.output, 0) + 1
    val_lines = ["# Validation / causal closure report", "",
                 f"- Passed: {val.passed}", "",
                 "## Enterprises by output",
                 *[f"- {k}: {v}" for k, v in sorted(by_output.items())],
                 "", "## Closure checks (sample; full list in code output)",
                 f"- Enterprises checked: {len(world.enterprises)}",
                 f"- Factions checked: {len(world.factions)}",
                 f"- Graduates: {fmt(a.graduates_total)} with destinations {a.graduate_destinations}",
                 f"- Research groups: {len(a.research_groups)}",
                 "", "## Gaps"]
    val_lines += [f"- {g}" for g in val.gaps] if val.gaps else ["- None"]
    val_lines += ["", "## Blocked formations (not created as decoration)",
                  f"- Count: {len(world._blocked_log)}"]
    val_lines += [f"- {b}" for b in world._blocked_log[:50]]
    (VAULT / "Reports" / "Validation.md").write_text("\n".join(val_lines) + "\n")
    total_entities = len(world.enterprises) + len(world.factions) + len(a.departments) + len(a.research_groups) + len(world.towns)
    summary = ["# Emergent generation run summary (30 days)", "",
               f"- Starting primitives: 3 towns, populations 12,000 / 9,000 / 6,000, "
               f"resources as in town notes, seed {SEED}, imports disabled.",
               f"- Enterprises at end: {len(world.enterprises)} across {len(by_output)} outputs: {by_output}",
               f"- Total workforce: {fmt(world.total_workforce())}",
               f"- Factions: {len(world.factions)}: {', '.join(f.name for f in world.factions) or 'none'}",
               f"- Academia stage: {a.stage_name} in {a.town or '—'}; "
               f"departments: {', '.join(d.name for d in a.departments) or 'none'}",
               f"- Graduates: {fmt(a.graduates_total)}, destinations: {a.graduate_destinations}",
               f"- Research groups: {len(a.research_groups)}, applied: {[r.name for r in a.research_groups if r.applied]}",
               f"- Displaced workers: {fmt(sum(g.size for g in world.displaced))}",
               f"- Closures/splits in timeline: "
               f"{sum(1 for e in world.timeline if e.kind == 'closure')} closures, "
               f"{sum(1 for e in world.timeline if e.kind == 'split')} splits",
               f"- Validation passed: {val.passed}; gaps: {val.gaps or 'none'}",
               f"- Entity notes written incrementally: {rewritten} vs "
               f"{total_entities * DAYS} for a full rewrite every day.",
               "", "Not built: no LLM, no voting system, no predetermined sector/faction/university lists. "
               "Research productivity effect is implemented for Engineering -> tools; other departments "
               "record output and a funding consequence if unused."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(summary) + "\n")
    (VAULT / "World Index.md").write_text(
        "# Emergent generation world\n\nSee Reports/Timeline.md for causal reasons, "
        "Reports/Validation.md for closure, and Reports/Run_Summary.md for totals.\n")
    print(f"Vault: {VAULT} ({len(world.enterprises)} enterprises, validation passed={val.passed})")


if __name__ == "__main__":
    run()
