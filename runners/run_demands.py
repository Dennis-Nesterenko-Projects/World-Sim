"""Demands, conflict, replacement and resentment, proved on the
the region Field Lantern chain. NEW script and NEW vault only.

It does NOT overwrite Detailed_Vault/, vault/, Vespera_Vault/,
SupplyChain_Vault/ (the previous run's record, left intact) or
run_supply_chain.py. It REUSES run_supply_chain.build_world() for
the chain itself (same nodes, companies, workforce, links) so the
two runs do not become incompatible implementations; only the
conflict layer and the vault writing are new here. It does NOT call
LegacyDemoOrchestrator.sync_to_obsidian().

Arc (all steps are rules, not scripted day-X outcomes):
  days 1-4 baseline; days 5-6 Spring Maker halted; day 7 the
  the assembly workforce emergent group forms by the threshold rule
  (see world_sim/population_groups.py) as in the previous run, makes
  demands generated from its tags the same day, and a stubborn
  manager (stubbornness 0.95) refuses by the documented decision
  rule in world_sim/conflict.py; refusal deepens the slowdown, the
  group strikes on day 9 (output near zero on day 10), and the
  manager attempts replacement on day 10 from a finite labour
  pool; the displaced workers persist with resentment that decays
  far slower than grievance, spill over into the town, and
  re-organise through the same threshold engine on day 10.

No voting system, no LLM call. Political spillover is recorded as
scores only; full official/HOA behaviour is NOT modelled.

Run:  python run_demands.py
Vault: Demand_Vault/ (next to this script)
Days:  20
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    REGION_NAME,
    TOWN_IRON,
)

from pathlib import Path

from runners.run_supply_chain import build_world
from world_sim.conflict import (
    Authority, ConflictState, LabourPool, attempt_replacement,
    generate_demands, make_displaced_group, political_spillover,
    solidarity_bump, town_spillover, training_factor,
)
from world_sim.population_groups import (
    DISPLACEMENT_RESENTMENT, EmergentGroupEngine, PopulationGroup,
)
from world_sim.supply_chain import SupplyChainWorld, WorkforceGroup

VAULT = VAULTS_ROOT / "Demand_Vault"
DAYS = 20
HALT_DAYS = {5, 6}
HALT_NODE = "node_spring"
QUOTA = 55.0
# Stubborn manager + cash pressure: the documented refusal outcome.
MANAGER_STUBBORNNESS = 0.95
# Finite the iron town labour pool for replacement (labourers only are
# replaced here; technicians/management stay). 32 < 48 needed, so
# replacement is partial by arithmetic, not by script.
POOL_LABOURERS = 32.0
# Reference population for town spillover: the chain's the iron town
# workforce (327 workers across all nodes), documented in the
# summary. This is a workforce share, not a census share.
TOWN_REFERENCE = 327.0


def fmt(x):
    return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"


# ---------------------------------------------------------------- vault
def node_note(world, nd, engine, authority):
    lines = [f"# {nd.name}", "", f"- Entity: `{nd.entity_id}`",
             f"- Kind: `{nd.kind}`", f"- Operated by: [[{nd.company_id}]]",
             f"- Location: the iron town, the first entry"]
    if nd.recipe is not None:
        ins = ", ".join(f"{q:g} x {item}" for item, q in nd.recipe.inputs.items()) or "none (raw production)"
        lines += ["", f"- Recipe: {ins} -> {nd.recipe.output_qty:g} x {nd.recipe.output_item}"]
    lines += ["", "## Inventory"]
    for item, qty in sorted(nd.inventory.snapshot().items()):
        lines.append(f"- {item}: {fmt(qty)}")
    lines += ["", "## Workforce (employed_by this node)"]
    for g in world.workforce:
        if g.node_id == nd.entity_id:
            lines.append(f"- [[{g.entity_id}]]: {g.workers:g} workers at ${g.wage_per_day:g}/day")
    if nd.entity_id == "node_assembly" and authority is not None:
        lines += ["", f"## Management (authority)",
                  f"- Stubbornness: {authority.stubbornness:.2f}",
                  f"- Labour reputation: {authority.labour_reputation:.2f}"]
    subs = [g for g in engine.active.values() if g.employer_node_id == nd.entity_id]
    if subs:
        lines += ["", "## Emergent subgroups"]
        for g in subs:
            lines.append(f"- [[{g.entity_id}]]: {g.name} ({g.size:.0f} members, "
                         f"influence {g.influence:.2f}, output factor {g.output_factor:.2f}, "
                         f"resentment {g.resentment:.2f})")
    return "\n".join(lines) + "\n"


def company_note(world, co, authority=None):
    text = f"# {co.name}\n\n- Entity: `{co.entity_id}`\n- Cash: ${fmt(co.cash)}\n"
    if authority is not None and co.entity_id == "co_assembly":
        text += f"- Labour reputation: {authority.labour_reputation:.2f}\n"
    return text


def group_note(g, extra=""):
    lines = [f"# {g.name}", "", f"- Entity: `{g.entity_id}`",
             f"- Status: `{g.status}`", f"- Members: {g.size:.0f}",
             f"- Grievance: {g.grievance:.2f} (effective, with resentment: {g.effective_grievance():.2f})",
             f"- Resentment: {g.resentment:.2f} (decays x0.98/day; grievance x0.90/day)",
             f"- Cohesion: {g.cohesion:.2f}",
             f"- Tags: {', '.join(sorted(g.tags))}",
             f"- Location: {g.location}",
             f"- Influence: {g.influence:.2f}",
             f"- Output factor: {g.output_factor:.2f}, wage demand: x{g.wage_demand:.2f}",
             f"- Affiliations: {', '.join(g.affiliations)}"]
    if extra:
        lines += ["", extra]
    return "\n".join(lines) + "\n"


def write_all_entities(world, authority):
    (VAULT / "Entities").mkdir(parents=True, exist_ok=True)
    for nd in world.nodes.values():
        (VAULT / "Entities" / f"{nd.entity_id}.md").write_text(
            node_note(world, nd, _EMPTY_ENGINE, authority))
    for co in world.companies.values():
        (VAULT / "Entities" / f"{co.entity_id}.md").write_text(company_note(world, co, authority))
    for g in world.workforce:
        (VAULT / "Entities" / f"{g.entity_id}.md").write_text(
            f"# {g.name}\n\n- Entity: `{g.entity_id}`\n"
            f"- Employed by: [[{g.node_id}]] (`employed_by`)\n"
            f"- Workers: {g.workers:g}\n- Wage: ${g.wage_per_day:g}/day\n")
    (VAULT / "World Index.md").write_text(
        f"# {REGION_NAME} Field Lantern chain — demands & conflict run\n\n"
        "Same chain as SupplyChain_Vault, new run: demands generated from "
        "emergent-group tags, stubborn management, refusal, strike, "
        "replacement, displaced workers with long-lived resentment.\n\n"
        "See Reports/Days/ for daily reports.\n")
    rel_lines = ["# Relationships", ""]
    for g in world.workforce:
        rel_lines.append(f"- {g.entity_id} --employed_by--> {g.node_id}")
    for nd in world.nodes.values():
        rel_lines.append(f"- {nd.company_id} --owns--> {nd.entity_id}")
    for link in world.links:
        rel_lines.append(f"- {link.source_id} --ships_to--> {link.dest_id} ({link.item})")
    (VAULT / "Relationships.md").write_text("\n".join(rel_lines) + "\n")


class _EmptyEngine:
    active = {}


_EMPTY_ENGINE = _EmptyEngine()


def rewrite_changed(world, changed, engine, authority, extra_groups):
    count = 0
    for eid in changed:
        if eid in world.nodes:
            (VAULT / "Entities" / f"{eid}.md").write_text(
                node_note(world, world.nodes[eid], engine, authority))
            count += 1
        elif eid in world.companies:
            (VAULT / "Entities" / f"{eid}.md").write_text(
                company_note(world, world.companies[eid], authority))
            count += 1
    for g in extra_groups:
        (VAULT / "Entities" / f"{g.entity_id}.md").write_text(group_note(g))
        count += 1
    return count


# ---------------------------------------------------------------- run
def run() -> None:
    world = build_world()
    authority = Authority("auth_assembly_mgmt", "Assembly Plant Management",
                          stubbornness=MANAGER_STUBBORNNESS,
                          cash=world.companies["co_assembly"].cash)
    write_all_entities(world, authority)
    total_entities = len(world.nodes) + len(world.companies) + len(world.workforce)
    (VAULT / "Reports" / "Days").mkdir(parents=True, exist_ok=True)

    engine = EmergentGroupEngine()
    parent = PopulationGroup(
        entity_id="pop_assembly_workforce", name="assembly workforce",
        size=48.0, grievance=0.35, cohesion=0.60, location=TOWN_IRON,
        employer_node_id="node_assembly",
        affiliations=["employed_by:node_assembly", f"resides_in:{TOWN_IRON}"])
    consecutive = 0
    last_tags = set()

    conflict: ConflictState | None = None
    pool = LabourPool(labourers=POOL_LABOURERS)
    replacement = None  # ReplacementResult, once attempted
    replacement_day = None
    replacement_role = "labourers"
    replacement_hired = 0.0
    displaced: PopulationGroup | None = None
    displaced_group = None  # emergent subgroup formed from displaced
    town_grievance = 0.10
    tech_grievance = 0.10  # scalar for other assembly workforce groups
    conflict_log = []  # (day, text) for summary
    displaced_log = []

    print("Day | AsmOut | StoreStock | StorePrice | Conflict stage | Displaced | Resentment")
    rewritten_total = 0
    for day in range(1, DAYS + 1):
        # --- Apply yesterday's effects before production ---
        for nd in world.nodes.values():
            nd.output_multiplier = 1.0
            nd.wage_multiplier = 1.0
        for group in engine.active.values():
            if group.employer_node_id in world.nodes:
                nd = world.nodes[group.employer_node_id]
                nd.output_multiplier *= group.output_factor
                nd.wage_multiplier *= group.wage_demand
        conflict_multiplier = conflict.output_multiplier() if conflict else 1.0
        if conflict and conflict.stage in ("refused", "strike"):
            world.nodes["node_assembly"].output_multiplier *= conflict_multiplier
        # Replacement training: effective workers rise with training.
        if replacement is not None and replacement_day is not None:
            days_since = day - replacement_day
            factor = training_factor(replacement_role, days_since)
            effective = replacement_hired * factor
            for g in world.workforce:
                if g.entity_id == "pop_assembly_replacements":
                    g.workers = round(effective, 2)

        halted = {HALT_NODE} if day in HALT_DAYS else set()
        record = world.step_day(day, halted_ids=halted)
        output = record.production.get("node_assembly", 0.0)

        # --- Quota pressure on the original workforce (while employed) ---
        pressure = None
        if replacement is None:
            shortfall = max(0.0, (QUOTA - output) / QUOTA) if QUOTA else 0.0
            if shortfall > 0:
                consecutive += 1
                parent.grievance = min(0.90, parent.grievance + 0.12 + 0.18 * shortfall)
            else:
                consecutive = 0
                parent.grievance = max(0.30, parent.grievance - 0.08)
            parent.cohesion = min(0.85, 0.60 + 0.10 * consecutive)
            tags = set()
            if shortfall > 0.20:
                tags = {"quota_push", "shortage"}
            elif shortfall > 0:
                tags = {"quota_push"}
            candidate = int(parent.size * parent.grievance * parent.cohesion)
            if tags:
                last_tags = set(tags)
            tags_for_eval = set(tags) if tags else set(last_tags)
            before = {g.entity_id for g in engine.active.values()}
            engine.evaluate(parent, float(candidate), tags_for_eval, day)
            pressure = {"quota": QUOTA, "output": output, "shortfall": shortfall,
                        "grievance": parent.grievance, "cohesion": parent.cohesion,
                        "consecutive": consecutive, "tags": tags}
            # New emergent group at assembly -> conflict opens.
            for g in engine.active.values():
                if g.employer_node_id == "node_assembly" and conflict is None:
                    demand = generate_demands(g)
                    conflict = ConflictState(group_id=g.entity_id, group_name=g.name,
                                             demand=demand)
                    conflict_log.append((day, f"Group formed: {g.name} ({g.size:.0f} members, "
                                              f"influence {g.influence:.2f})"))
                    conflict_log.append((day, f"Demand made from tags {demand.tags}: "
                                              f"{'; '.join(i.description + f' (${i.cost:,.0f})' for i in demand.items)}; "
                                              f"total ${demand.total_cost:,.0f}"))
        # --- Conflict handling (one decision per stage, then escalation) ---
        conflict_events = []
        if conflict is not None and conflict.stage == "demand":
            authority.cash = world.companies["co_assembly"].cash
            # Regenerate the demand from the group's CURRENT size/influence
            # so the decision is over measured state, not day-7 state.
            active_group = next((g for g in engine.active.values()
                                 if g.entity_id == conflict.group_id), None)
            if active_group is not None:
                conflict.demand = generate_demands(active_group)
            decision = authority.decide(conflict.demand)
            conflict.advance(decision, active_group or parent)
            if active_group is not None:
                parent.resentment = active_group.resentment
            conflict_events.append(f"Authority decision: {decision.action.upper()} — {decision.reason}")
            conflict_log.append((day, f"Demand decided: {decision.action} — {decision.reason}"))
        elif conflict is not None and conflict.stage == "refused":
            old_stage = conflict.stage
            active_group = next((g for g in engine.active.values()
                                 if g.entity_id == conflict.group_id), None)
            if active_group is not None:
                conflict.advance(None, active_group)
                parent.resentment = active_group.resentment
            conflict_events.append(f"No new decision; refusal stands (stage {old_stage} -> {conflict.stage}, "
                                   f"resentment now {active_group.resentment:.2f})" if active_group else "Refusal stands")
            if conflict.stage == "strike":
                conflict_log.append((day, f"Escalated to STRIKE (output multiplier {conflict.output_multiplier()})"))
        elif conflict is not None and conflict.stage == "strike":
            authority.cash = world.companies["co_assembly"].cash
            decision = authority.decide_after_strike(conflict.demand)
            conflict_events.append(f"After strike, authority decision: {decision.action.upper()} — {decision.reason}")
            conflict_log.append((day, f"After strike: {decision.action} — {decision.reason}"))
            if decision.action == "replace":
                active_group = next((g for g in engine.active.values()
                                     if g.entity_id == conflict.group_id), None)
                needed = active_group.size if active_group else parent.size
                replacement = attempt_replacement(authority, pool, needed, role=replacement_role)
                replacement_day = day
                replacement_hired = replacement.hired
                # Displaced workers persist as their own group.
                displaced = make_displaced_group(
                    active_group if active_group else parent, size=needed)
                displaced_log.append((day, f"Displaced group created: {displaced.name}, "
                                           f"{displaced.size:.0f} members, resentment {displaced.resentment:.2f}"))
                conflict_log.append((day, f"Replacement attempted: needed {replacement.needed:.0f}, "
                                          f"hired {replacement.hired:.0f}, vacant {replacement.vacant:.0f}, "
                                          f"cost ${replacement.total_cost:,.0f}, reputation "
                                          f"{replacement.reputation_before:.2f} -> {replacement.reputation_after:.2f}"))
                # Workforce change from tomorrow's production: original
                # labourers go to 0, replacements start at training day 0.
                for g in world.workforce:
                    if g.entity_id == "pop_assembly_workforce":
                        g.workers = 0.0
                world.workforce.append(WorkforceGroup(
                    "pop_assembly_replacements", "Assembly Replacement Labourers",
                    "node_assembly", replacement_hired * training_factor(replacement_role, 0), 10.0))
                # Deduct hiring/training cost from the assembly company.
                co = world.companies["co_assembly"]
                world._set_cash("co_assembly", co.cash - replacement.total_cost, day,
                                "replacement hiring + training cost")
                # Original emergent group dissolves as an employed group;
                # its members persist in the displaced group, above.
                if active_group is not None:
                    engine.dissolve(active_group)
                conflict.stage = "replacement"
                conflict_events.append(
                    f"Replacement: hired {replacement.hired:.0f} of {replacement.needed:.0f} needed, "
                    f"{replacement.vacant:.0f} positions vacant, cost ${replacement.total_cost:,.0f}, "
                    f"reputation {replacement.reputation_before:.2f} -> {replacement.reputation_after:.2f}")
            else:
                conflict.advance(decision, parent)
        # --- Displaced group: decay, spillover, re-organisation ---
        displaced_events = []
        if displaced is not None:
            # Decay is applied once per day, before evaluation, so the
            # daily report shows the decayed values for that day.
            if day > replacement_day:
                displaced.decay_day()
            town_grievance = round(0.10 + town_spillover(
                displaced.size, TOWN_REFERENCE, displaced.resentment), 4)
            tech_grievance = round(0.10 + solidarity_bump(displaced.resentment), 4)
            # The displaced group itself is not an emergent group, so
            # it never gets update_effects(); give it an influence
            # from cohesion x effective grievance so the day-10
            # political scores are measured, not a default 0.00.
            displaced.influence = round(
                displaced.cohesion * displaced.effective_grievance(), 4)
            scores = political_spillover(displaced_group or displaced)
            displaced_events.append(
                f"Displaced: {displaced.name}, {displaced.size:.0f} members, "
                f"grievance {displaced.grievance:.2f}, resentment {displaced.resentment:.2f}, "
                f"effective grievance {displaced.effective_grievance():.2f}, status displaced, "
                f"no wage (benefit NOT modelled)")
            displaced_events.append(
                f"Town grievance index: {town_grievance:.2f} (spillover "
                f"{town_spillover(displaced.size, TOWN_REFERENCE, displaced.resentment):.2f}); "
                f"other assembly workers solidarity grievance: {tech_grievance:.2f} "
                f"(bump {solidarity_bump(displaced.resentment):.2f})")
            displaced_events.append(
                f"Political scores only (not modelled behaviour): town council pressure "
                f"{scores['town_council_pressure']:.2f}, faction pressure {scores['faction_pressure']:.2f}, "
                f"management pressure {scores['management_pressure']:.2f}")
            # Re-organisation through the SAME threshold engine.
            candidate = int(displaced.size * displaced.effective_grievance() * displaced.cohesion)
            before = {g.entity_id for g in engine.active.values()}
            formed = engine.evaluate(displaced, float(candidate), {"displaced"}, day)
            if formed is not None and formed.entity_id not in before:
                displaced_group = formed
                displaced_events.append(f"Displaced workers RE-ORGANISED by threshold rule: "
                                        f"{formed.name} ({formed.size:.0f} members, influence {formed.influence:.2f})")
                displaced_log.append((day, f"Displaced re-organised: {formed.name}, "
                                           f"{formed.size:.0f} members, influence {formed.influence:.2f}"))
            elif formed is not None:
                displaced_group = formed
                displaced_events.append(f"Displaced emergent group active: {formed.name} "
                                        f"({formed.size:.0f} members, influence {formed.influence:.2f})")
        # --- Replacement training wages for non-productive workers ---
        if replacement is not None and replacement_day is not None and day > replacement_day:
            factor = training_factor(replacement_role, day - replacement_day)
            unpaid_productive_gap = replacement_hired * (1.0 - factor)
            # Hired workers are paid in full even while training; the
            # supply-chain wage bill only covers effective workers, so
            # deduct the gap here and note it honestly.
            gap_wage = unpaid_productive_gap * 10.0
            if gap_wage > 0:
                co = world.companies["co_assembly"]
                world._set_cash("co_assembly", co.cash - gap_wage, day,
                                "replacement training wages (hired but not yet productive)")

        delta = world.current_day_delta()
        extra = []
        for g in engine.active.values():
            extra.append(g)
        if displaced is not None:
            extra.append(displaced)
        rewritten = rewrite_changed(world, record.changed_entities, engine, authority, extra)
        rewritten_total += rewritten

        # --- Daily report ---
        inv = record.node_inventory
        lines = [f"# Day {day:04d} — Demands & conflict (the region Field Lantern)", ""]
        if record.notes:
            lines += [f"**Event:** {'; '.join(record.notes)}", ""]
        if pressure is not None:
            lines += ["## Workforce pressure & emergent groups", "",
                      f"- Assembly quota: {pressure['quota']:.0f}, output: {pressure['output']:.0f}, "
                      f"shortfall: {pressure['shortfall']:.0%}",
                      f"- the assembly workforce grievance: {pressure['grievance']:.2f}, "
                      f"cohesion: {pressure['cohesion']:.2f}, consecutive shortfall days: {pressure['consecutive']}",
                      f"- Tags today: {', '.join(sorted(pressure['tags'])) or 'none'}", ""]
        lines += ["## Conflict", ""]
        if conflict is not None:
            lines.append(f"- Stage: `{conflict.stage}`")
            if conflict.demand is not None:
                lines.append(f"- Demand (from tags {conflict.demand.tags}): "
                             + "; ".join(f"{i.description} (${i.cost:,.0f})" for i in conflict.demand.items)
                             + f"; total ${conflict.demand.total_cost:,.0f}, urgency/influence {conflict.demand.influence:.2f}")
            if conflict.decision is not None:
                lines.append(f"- Last decision: {conflict.decision.action} — {conflict.decision.reason}")
            lines.append(f"- Conflict output multiplier today: {conflict_multiplier:.2f}")
            for event in conflict_events:
                lines.append(f"- {event}")
        else:
            lines.append("- No conflict yet (no emergent group has made a demand).")
        lines += ["", "## Replacement", ""]
        if replacement is not None:
            factor = training_factor(replacement_role, day - replacement_day) if replacement_day else 0.0
            lines += [f"- Needed: {replacement.needed:.0f}, hired: {replacement.hired:.0f}, "
                      f"vacant: {replacement.vacant:.0f}",
                      f"- Training day: {day - replacement_day}, training factor ({replacement_role}): {factor:.2f}, "
                      f"effective replacement workers: {replacement.hired * factor:.1f}",
                      f"- Hiring + training cost: ${replacement.total_cost:,.0f}",
                      f"- Labour reputation: {replacement.reputation_before:.2f} -> {replacement.reputation_after:.2f} "
                      f"(future hiring scaled by reputation)",
                      f"- Labour pool remaining (labourers): {pool.labourers:.0f}"]
        else:
            lines.append("- No replacement attempted yet.")
        lines += ["", "## Displaced workers & resentment", ""]
        if displaced_events:
            for event in displaced_events:
                lines.append(f"- {event}")
        else:
            lines.append("- No displaced group yet.")
        lines += ["", "## Headline numbers (end of day)", "",
                  f"- Assembly spring stock: {fmt(inv['node_assembly'].get('spring', 0))}",
                  f"- Assembly output today: {fmt(output)} packaged lanterns",
                  f"- Distribution Centre stock: {fmt(inv['node_distribution'].get('packaged_lantern', 0))}",
                  f"- Store stock: {fmt(inv['node_store'].get('packaged_lantern', 0))}",
                  f"- Store sales today: {fmt(record.sales.get('node_store', 0))}",
                  f"- Store price today: ${fmt(record.prices.get('node_store', 0))} (base $110)",
                  "", "## Company cash (end of day, production step)",
                  ]
        for cid, cash in sorted(record.company_cash.items()):
            lines.append(f"- {world.companies[cid].name}: ${fmt(cash)}")
        lines += ["", "## Changes today (from that day's delta only)"]
        for eid in sorted(delta):
            for change in delta[eid]:
                lines.append(f"- {eid}: {change.field} {fmt(change.old)} -> {fmt(change.new)} ({change.note})")
        (VAULT / "Reports" / "Days" / f"Day_{day:04d}.md").write_text("\n".join(lines) + "\n")
        inv2 = record.node_inventory
        print(f"{day:3d} | {output:6.0f} | "
              f"{inv2['node_store'].get('packaged_lantern', 0):10.0f} | "
              f"${record.prices.get('node_store', 0):9.0f} | "
              f"{conflict.stage if conflict else 'none':>12s} | "
              f"{displaced.size if displaced else 0:9.0f} | "
              f"{displaced.resentment if displaced else 0:10.2f}")

    # --- Summary ---
    lines = ["# Demands & conflict run summary (20 days)", "",
             f"Product: {REGION_NAME} Field Lantern. Spring Maker halted days 5-6. "
             "Assembly quota 55 lanterns/day; shortfall raises the assembly workforce' grievance.",
             "", "## Decision rule (world_sim/conflict.py, documented in code)",
             "",
             f"- Authority: Assembly Plant Management, stubbornness {MANAGER_STUBBORNNESS:.2f}, "
             "cash taken from the assembly company each decision day.",
             "- Refusal cost estimate = influence x $20,000, discounted by (1 - 0.60 x stubbornness).",
             "- Concede if cash covers the demand cost AND effective refusal cost >= demand cost "
             "AND stubbornness < 0.75; negotiate (50%) if cash/refusal cover at least half; otherwise refuse.",
             "- After a strike, stubbornness >= 0.70 attempts replacement; otherwise it capitulates.",
             "- Replacement: hiring $300 + training $150 per hire; labourers train "
             "0.40/0.60/0.80/0.95 over days 0-3, technicians slower (0.30/0.50/0.70/0.85/0.95); "
             "reputation falls 0.30 per attempt and scales future hiring.",
             "- Resentment: grievance decays x0.90/day, resentment x0.98/day; +0.15 per refused day, "
             "+0.35 on displacement; effective grievance = grievance + 0.50 x resentment; "
             "resentment carries unchanged on split.",
             "", "| Day | Assembly output | Distributor stock | Store stock | Store price | Conflict stage |",
             "|----:|----------------:|------------------:|------------:|------------:|:---------------|"]
    for record in world.day_records:
        inv = record.node_inventory
        lines.append(f"| {record.day} | {record.production.get('node_assembly', 0):.0f} | "
                     f"{inv['node_distribution'].get('packaged_lantern', 0):.0f} | "
                     f"{inv['node_store'].get('packaged_lantern', 0):.0f} | "
                     f"${record.prices.get('node_store', 0):.0f} | (see daily reports) |")
    lines += ["", "## Conflict arc", ""]
    for day, event in conflict_log:
        lines.append(f"- Day {day}: {event}")
    lines += ["", "## Displaced workers & resentment", ""]
    if displaced_log:
        for day, event in displaced_log:
            lines.append(f"- Day {day}: {event}")
    else:
        lines.append("- None.")
    if displaced is not None:
        lines.append(f"- Final displaced group: {displaced.name}, {displaced.size:.0f} members, "
                     f"grievance {displaced.grievance:.2f}, resentment {displaced.resentment:.2f}, "
                     f"effective grievance {displaced.effective_grievance():.2f}, status displaced, "
                     f"town grievance index {town_grievance:.2f}.")
    if displaced_group is not None:
        lines.append(f"- Final displaced emergent group: {displaced_group.name}, "
                     f"{displaced_group.size:.0f} members, influence {displaced_group.influence:.2f}.")
    if replacement is not None:
        lines.append(f"- Final replacement: hired {replacement.hired:.0f} of {replacement.needed:.0f}, "
                     f"{replacement.vacant:.0f} vacant, reputation {replacement.reputation_after:.2f}.")
    final_output = world.day_records[-1].production.get("node_assembly", 0.0)
    lines += ["", f"## End state (day {DAYS})",
              "",
              f"- Assembly output day {DAYS}: {final_output:.0f} vs quota {QUOTA:.0f} — "
              f"{'recovered' if final_output >= QUOTA else 'still depressed (vacancies + training + resentment pressure)'}; "
              "management has NOT capitulated, and the displaced group's pressure remains open.",
              f"- Entities in vault at setup: {total_entities} (plus emergent/displaced groups "
              f"written only after they form). Entity notes rewritten across the run (changed only): "
              f"{rewritten_total} vs {total_entities * DAYS} for a full rewrite every day.",
              "",
              "Not built in this milestone: no LLM, no voting system, no full official/HOA "
              "behaviour (political spillover is scores only), no benefit for displaced workers "
              "(income loss is modelled as lost wages, not as a benefit payment). "
              "The concession branch (flexible authority concedes, grievance falls, group shrinks) "
              "is proved in tests/test_conflict.py, not in this vault run, whose manager is "
              "deliberately stubborn so the refusal/replacement arc is the one shown.",
              "",
              "Caveat: replacement wage accounting — the supply-chain wage bill is charged on "
              "effective (trained) workers; the gap for hired-but-not-yet-productive workers is "
              "deducted separately each day in this script and noted in the daily reports."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(lines) + "\n")
    print(f"Vault: {VAULT} ({total_entities} setup entities, {rewritten_total} incremental rewrites)")


if __name__ == "__main__":
    run()
