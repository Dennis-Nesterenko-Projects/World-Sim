"""Security forces, emergent radicalisation, and abstract disruption,
proved on the regional Field Lantern chain. NEW script and NEW vault
only.

It does NOT overwrite Detailed_Vault/, vault/, Vespera_Vault/,
SupplyChain_Vault/, Demand_Vault/, run_supply_chain.py, or
run_demands.py. It REUSES run_supply_chain.build_world() for the
chain itself, and the demands/conflict layer from world_sim/conflict.py
and world_sim/population_groups.py, so this is not a third
incompatible chain. It does NOT call LegacyDemoOrchestrator.sync_to_obsidian().

Arc (all steps are rules, not scripted day-X outcomes):
  days 1-4 baseline; days 5-6 Spring Maker halted; day 7 the
  the assembly workforce emergent group forms by threshold rule, makes
  tag-generated demands, and a stubborn manager (0.95) refuses;
  refusal deepens, strike day 9, replacement day 10 from a finite
  pool, displaced workers persist with slow-decaying resentment.
  From there, security takes over: a displaced/emergent parent
  crossing the HIGHER radicalisation thresholds (effective
  grievance >= 0.85, resentment >= 0.60, cohesion >= 0.70, after
  replacement) spawns an insurgent subgroup; its abstract capability
  beating local patrol effectiveness causes an abstract disruption
  (node output reduced for that day, no method detail); the
  response ladder escalates patrol -> investigate -> arrest ->
  military, and heavy responses reduce capability but raise
  resentment and town grievance. After the insurgent is suppressed,
  a lone actor can form from the still-resentful displaced
  population, act once, and be detained.

Fictional-world simulation only. Disruptive acts are abstract
simulation effects (output multiplier for a day). No instructions,
methods, or details for real-world wrongdoing are included.

No voting system, no LLM call. Political spillover beyond the
security response costs recorded here is scores only.

Run:  python run_radicalisation_response.py
Vault: Security_Vault/ (next to this script)
Days:  24
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    COUNTRY_NAME,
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
from world_sim.population_groups import EmergentGroupEngine, PopulationGroup
from world_sim.security import (
    INSURGENT_COHESION_MIN, INSURGENT_EFFECTIVE_GRIEVANCE,
    INSURGENT_OUTPUT_MULTIPLIER, INSURGENT_RESENTMENT_MIN,
    LONE_OUTPUT_MULTIPLIER, RadicalGroup, act_succeeds, apply_response,
    decide_response, make_military, make_police, replenish_radical,
    try_form_insurgent, try_form_lone_actor,
)
from world_sim.supply_chain import WorkforceGroup

VAULT = VAULTS_ROOT / "Security_Vault"
DAYS = 24
HALT_DAYS = {5, 6}
HALT_NODE = "node_spring"
QUOTA = 55.0
MANAGER_STUBBORNNESS = 0.95
POOL_LABOURERS = 32.0
TOWN_REFERENCE = 327.0


def fmt(x):
    return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"


# ---------------------------------------------------------------- vault
def force_note(f):
    return (f"# {f.name}\n\n- Entity: `{f.entity_id}`\n- Kind: `{f.kind}`\n"
            f"- Location: {f.location}\n- Loyalty to: {f.loyalty_to}\n"
            f"- Capacity: {f.capacity:g}\n- Loyalty: {f.loyalty:.2f}\n"
            f"- Effectiveness (capacity x loyalty): {f.effectiveness():.1f}\n"
            f"- Patrol effectiveness: {f.patrol_effectiveness():.1f}\n"
            f"- Budget remaining: ${fmt(f.budget)}\n"
            f"- Deployed: {f.deployed} ({f.deployed_level})\n"
            f"- Total deployment cost so far: ${fmt(f.total_cost)}\n"
            f"- Total political cost so far: {f.total_political_cost:.2f}\n")


def radical_note(g: RadicalGroup):
    return (f"# {g.name}\n\n- Entity: `{g.entity_id}`\n- Kind: `{g.kind}`\n"
            f"- Location: {g.location}\n- Parent: {', '.join(g.parent_ids)}\n"
            f"- Tags: {', '.join(sorted(g.tags))}\n- Size: {g.size:.1f}\n"
            f"- Secrecy: {g.secrecy:.2f}\n- Population support: {g.support:.2f}\n"
            f"- Abstract capability: {g.capability():.1f} "
            f"(effective vs patrol: {g.effective_capability():.1f})\n"
            f"- Disruptive acts so far: {g.acts}\n- Suppressed: {g.suppressed}\n"
            "\nFormed by the threshold rule in world_sim/security.py, not "
            "by a scripted event. Effects are abstract simulation "
            "disruption only (output multiplier for a day).\n")


def group_note(g):
    return (f"# {g.name}\n\n- Entity: `{g.entity_id}`\n- Status: `{g.status}`\n"
            f"- Members: {g.size:.0f}\n"
            f"- Grievance: {g.grievance:.2f} (effective: {g.effective_grievance():.2f})\n"
            f"- Resentment: {g.resentment:.2f}\n- Cohesion: {g.cohesion:.2f}\n"
            f"- Tags: {', '.join(sorted(g.tags))}\n- Location: {g.location}\n"
            f"- Influence: {g.influence:.2f}\n")


def write_all_entities(world, authority, police, army):
    (VAULT / "Entities").mkdir(parents=True, exist_ok=True)
    for nd in world.nodes.values():
        lines = [f"# {nd.name}", "", f"- Entity: `{nd.entity_id}`",
                 f"- Kind: `{nd.kind}`", f"- Operated by: [[{nd.company_id}]]",
                 f"- Location: {TOWN_IRON}, {COUNTRY_NAME}", "", "## Inventory"]
        for item, qty in sorted(nd.inventory.snapshot().items()):
            lines.append(f"- {item}: {fmt(qty)}")
        (VAULT / "Entities" / f"{nd.entity_id}.md").write_text("\n".join(lines) + "\n")
    for co in world.companies.values():
        (VAULT / "Entities" / f"{co.entity_id}.md").write_text(
            f"# {co.name}\n\n- Entity: `{co.entity_id}`\n- Cash: ${fmt(co.cash)}\n")
    for g in world.workforce:
        (VAULT / "Entities" / f"{g.entity_id}.md").write_text(
            f"# {g.name}\n\n- Entity: `{g.entity_id}`\n"
            f"- Employed by: [[{g.node_id}]] (`employed_by`)\n"
            f"- Workers: {g.workers:g}\n- Wage: ${g.wage_per_day:g}/day\n")
    (VAULT / "Entities" / f"{police.entity_id}.md").write_text(force_note(police))
    (VAULT / "Entities" / f"{army.entity_id}.md").write_text(force_note(army))
    (VAULT / "World Index.md").write_text(
        f"# {REGION_NAME} Field Lantern chain — security run\n\n"
        "Same chain as SupplyChain_Vault and Demand_Vault, new run: "
        "demands, refusal, strike, replacement, displaced resentment, "
        "then police and military response, emergent insurgent "
        "subgroup, lone actor, and crackdown backlash.\n\n"
        "See Reports/Days/ for daily reports.\n")
    rel_lines = ["# Relationships", ""]
    for g in world.workforce:
        rel_lines.append(f"- {g.entity_id} --employed_by--> {g.node_id}")
    for nd in world.nodes.values():
        rel_lines.append(f"- {nd.company_id} --owns--> {nd.entity_id}")
    for link in world.links:
        rel_lines.append(f"- {link.source_id} --ships_to--> {link.dest_id} ({link.item})")
    rel_lines += [
        f"- {police.entity_id} --protects--> the iron town",
        f"- {army.entity_id} --deployed_to--> the first entry",
    ]
    (VAULT / "Relationships.md").write_text("\n".join(rel_lines) + "\n")


class _EmptyEngine:
    active = {}


def rewrite_changed(world, changed, engine, authority, police, army,
                    extra_groups, radicals, force_changed):
    count = 0
    for eid in changed:
        if eid in world.nodes:
            nd = world.nodes[eid]
            lines = [f"# {nd.name}", "", f"- Entity: `{nd.entity_id}`",
                     f"- Kind: `{nd.kind}`", f"- Operated by: [[{nd.company_id}]]",
                     f"- Location: {TOWN_IRON}, {COUNTRY_NAME}", "", "## Inventory"]
            for item, qty in sorted(nd.inventory.snapshot().items()):
                lines.append(f"- {item}: {fmt(qty)}")
            (VAULT / "Entities" / f"{eid}.md").write_text("\n".join(lines) + "\n")
            count += 1
        elif eid in world.companies:
            (VAULT / "Entities" / f"{eid}.md").write_text(
                f"# {world.companies[eid].name}\n\n- Entity: `{eid}`\n"
                f"- Cash: ${fmt(world.companies[eid].cash)}\n")
            count += 1
    for g in extra_groups:
        (VAULT / "Entities" / f"{g.entity_id}.md").write_text(group_note(g))
        count += 1
    for g in radicals:
        (VAULT / "Entities" / f"{g.entity_id}.md").write_text(radical_note(g))
        count += 1
    if force_changed:
        (VAULT / "Entities" / f"{police.entity_id}.md").write_text(force_note(police))
        (VAULT / "Entities" / f"{army.entity_id}.md").write_text(force_note(army))
        count += 2
    return count


# ---------------------------------------------------------------- run
def run() -> None:
    world = build_world()
    authority = Authority("auth_assembly_mgmt", "Assembly Plant Management",
                          stubbornness=MANAGER_STUBBORNNESS,
                          cash=world.companies["co_assembly"].cash)
    police = make_police()
    army = make_military()
    write_all_entities(world, authority, police, army)
    total_entities = (len(world.nodes) + len(world.companies)
                      + len(world.workforce) + 2)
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
    replacement = None
    replacement_day = None
    replacement_role = "labourers"
    replacement_hired = 0.0
    displaced: PopulationGroup | None = None
    displaced_group = None
    town_grievance = 0.10
    tech_grievance = 0.10
    conflict_log = []
    displaced_log = []
    security_log = []

    insurgent: RadicalGroup | None = None
    lone: RadicalGroup | None = None
    last_lone_day = -99
    security_snapshots = []  # (day, insurgent size, lone size) for the summary table
    pending_response = None  # decided yesterday, applied today
    security_town_delta = 0.0
    insurgent_acts = 0
    lone_acts = 0

    print("Day | AsmOut | StoreStock | Conflict | Insurgent | Lone | Security")
    rewritten_total = 0
    for day in range(1, DAYS + 1):
        # --- 1. Apply yesterday's security response (today's deployment) ---
        response_applied = None
        town_before_response = town_grievance
        resent_before_response = displaced.resentment if displaced else 0.0
        force_changed = False
        military_deployed_today = False
        if pending_response is not None:
            level = pending_response["level"]
            force = army if pending_response["force_kind"] == "military" else police
            radical = insurgent if pending_response["radical_kind"] == "insurgent" else lone
            sympathy = pending_response["sympathy"]
            if radical is not None:
                result = apply_response(force, level, sympathy, radical)
                if displaced is not None:
                    displaced.resentment = round(
                        min(1.0, displaced.resentment + result["resentment_delta"]), 4)
                security_town_delta = round(
                    security_town_delta + result["town_delta"], 4)
                if level == "military":
                    military_deployed_today = True
                response_applied = (f"{level.upper()} by {force.name}: capability "
                                    f"{result['capability_before']:.1f} -> "
                                    f"{result['capability_after']:.1f}, resentment "
                                    f"+{result['resentment_delta']:.2f}, town "
                                    f"+{result['town_delta']:.2f}, loyalty "
                                    f"-{result['loyalty_drop']:.2f} -> {result['loyalty_after']:.2f}, "
                                    f"cost ${result['cost']:,.0f}, political "
                                    f"{result['political_cost']:.2f}")
                security_log.append((day, response_applied))
                force_changed = True
                # Lone actor detained once an arrest reduces it below 1.
                if radical.kind == "lone_actor" and radical.size < 1.0:
                    security_log.append((day, f"Lone actor detained/removed after {level} "
                                              f"(size {radical.size:.2f})"))
                    lone = None
                    last_lone_day = day
            pending_response = None

        # --- 2. Abstract disruption check for today ---
        patrol_eff = (army.patrol_effectiveness() if military_deployed_today
                      else police.patrol_effectiveness())
        act_today = None
        disruption = 1.0
        if insurgent is not None and act_succeeds(insurgent, patrol_eff):
            act_today = insurgent
            disruption = INSURGENT_OUTPUT_MULTIPLIER
            insurgent.acts += 1
            insurgent_acts += 1
        elif lone is not None and act_succeeds(lone, patrol_eff):
            act_today = lone
            disruption = LONE_OUTPUT_MULTIPLIER
            lone.acts += 1
            lone_acts += 1
        act_text = None
        if act_today is not None:
            act_text = (f"Abstract disruption by {act_today.kind} "
                        f"({act_today.name}): effective capability "
                        f"{act_today.effective_capability():.1f} > patrol "
                        f"effectiveness {patrol_eff:.1f}; assembly output "
                        f"multiplier x{disruption:.2f} today (simulation "
                        f"effect only, no method detail)")
            security_log.append((day, act_text))

        # --- 3. Apply yesterday's multipliers + today's disruption ---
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
        world.nodes["node_assembly"].output_multiplier *= disruption
        if replacement is not None and replacement_day is not None:
            days_since = day - replacement_day
            factor = training_factor(replacement_role, days_since)
            for g in world.workforce:
                if g.entity_id == "pop_assembly_replacements":
                    g.workers = round(replacement_hired * factor, 2)

        halted = {HALT_NODE} if day in HALT_DAYS else set()
        record = world.step_day(day, halted_ids=halted)
        output = record.production.get("node_assembly", 0.0)

        # --- 4. Quota pressure / emergent group / conflict (as in demands run) ---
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
            engine.evaluate(parent, float(candidate), tags_for_eval, day)
            pressure = {"quota": QUOTA, "output": output, "shortfall": shortfall,
                        "grievance": parent.grievance, "cohesion": parent.cohesion,
                        "consecutive": consecutive, "tags": tags}
            for g in engine.active.values():
                if g.employer_node_id == "node_assembly" and conflict is None:
                    demand = generate_demands(g)
                    conflict = ConflictState(group_id=g.entity_id, group_name=g.name,
                                             demand=demand)
                    conflict_log.append((day, f"Group formed: {g.name} ({g.size:.0f} members, "
                                              f"influence {g.influence:.2f})"))
                    conflict_log.append((day, f"Demand made from tags {demand.tags}: total "
                                              f"${demand.total_cost:,.0f}"))
        conflict_events = []
        if conflict is not None and conflict.stage == "demand":
            authority.cash = world.companies["co_assembly"].cash
            active_group = next((g for g in engine.active.values()
                                 if g.entity_id == conflict.group_id), None)
            if active_group is not None:
                conflict.demand = generate_demands(active_group)
            decision = authority.decide(conflict.demand)
            conflict.advance(decision, active_group or parent)
            if active_group is not None:
                parent.resentment = active_group.resentment
            conflict_events.append(f"Authority decision: {decision.action.upper()} — {decision.reason}")
            conflict_log.append((day, f"Demand decided: {decision.action}"))
        elif conflict is not None and conflict.stage == "refused":
            active_group = next((g for g in engine.active.values()
                                 if g.entity_id == conflict.group_id), None)
            if active_group is not None:
                conflict.advance(None, active_group)
                parent.resentment = active_group.resentment
            conflict_events.append(f"Refusal stands -> stage {conflict.stage}")
            if conflict.stage == "strike":
                conflict_log.append((day, "Escalated to STRIKE"))
        elif conflict is not None and conflict.stage == "strike":
            authority.cash = world.companies["co_assembly"].cash
            decision = authority.decide_after_strike(conflict.demand)
            conflict_events.append(f"After strike, authority decision: {decision.action.upper()}")
            conflict_log.append((day, f"After strike: {decision.action}"))
            if decision.action == "replace":
                active_group = next((g for g in engine.active.values()
                                     if g.entity_id == conflict.group_id), None)
                needed = active_group.size if active_group else parent.size
                replacement = attempt_replacement(authority, pool, needed, role=replacement_role)
                replacement_day = day
                replacement_hired = replacement.hired
                displaced = make_displaced_group(
                    active_group if active_group else parent, size=needed)
                displaced_log.append((day, f"Displaced group created: {displaced.name}, "
                                           f"{displaced.size:.0f} members, resentment {displaced.resentment:.2f}"))
                conflict_log.append((day, f"Replacement: hired {replacement.hired:.0f} of "
                                          f"{replacement.needed:.0f}, vacant {replacement.vacant:.0f}, "
                                          f"cost ${replacement.total_cost:,.0f}, reputation "
                                          f"{replacement.reputation_before:.2f} -> {replacement.reputation_after:.2f}"))
                for g in world.workforce:
                    if g.entity_id == "pop_assembly_workforce":
                        g.workers = 0.0
                world.workforce.append(WorkforceGroup(
                    "pop_assembly_replacements", "Assembly Replacement Labourers",
                    "node_assembly", replacement_hired * training_factor(replacement_role, 0), 10.0))
                co = world.companies["co_assembly"]
                world._set_cash("co_assembly", co.cash - replacement.total_cost, day,
                                "replacement hiring + training cost")
                if active_group is not None:
                    engine.dissolve(active_group)
                conflict.stage = "replacement"
            else:
                conflict.advance(decision, parent)

        # --- 5. Displaced: decay, spillover, re-organisation ---
        displaced_events = []
        if displaced is not None:
            if day > replacement_day:
                displaced.decay_day()
            town_grievance = round(0.10 + town_spillover(
                displaced.size, TOWN_REFERENCE, displaced.resentment)
                + security_town_delta, 4)
            tech_grievance = round(0.10 + solidarity_bump(displaced.resentment), 4)
            displaced.influence = round(
                displaced.cohesion * displaced.effective_grievance(), 4)
            scores = political_spillover(displaced_group or displaced)
            displaced_events.append(
                f"Displaced: {displaced.name}, {displaced.size:.0f} members, "
                f"grievance {displaced.grievance:.2f}, resentment {displaced.resentment:.2f}, "
                f"effective grievance {displaced.effective_grievance():.2f}, status displaced")
            displaced_events.append(
                f"Town grievance index: {town_grievance:.2f} (spillover "
                f"{town_spillover(displaced.size, TOWN_REFERENCE, displaced.resentment):.2f} + "
                f"security backlash {security_town_delta:.2f}); solidarity grievance: {tech_grievance:.2f}")
            displaced_events.append(
                f"Political scores only: council {scores['town_council_pressure']:.2f}, "
                f"faction {scores['faction_pressure']:.2f}, management {scores['management_pressure']:.2f}")
            candidate = int(displaced.size * displaced.effective_grievance() * displaced.cohesion)
            before = {g.entity_id for g in engine.active.values()}
            formed = engine.evaluate(displaced, float(candidate), {"displaced"}, day)
            if formed is not None and formed.entity_id not in before:
                displaced_group = formed
                displaced_events.append(f"Displaced re-organised: {formed.name} "
                                        f"({formed.size:.0f} members, influence {formed.influence:.2f})")
                displaced_log.append((day, f"Displaced re-organised: {formed.name}"))
            elif formed is not None:
                displaced_group = formed
                displaced_events.append(f"Displaced emergent group active: {formed.name} "
                                        f"({formed.size:.0f} members, influence {formed.influence:.2f})")
        if replacement is not None and replacement_day is not None and day > replacement_day:
            factor = training_factor(replacement_role, day - replacement_day)
            gap_wage = replacement_hired * (1.0 - factor) * 10.0
            if gap_wage > 0:
                co = world.companies["co_assembly"]
                world._set_cash("co_assembly", co.cash - gap_wage, day,
                                "replacement training wages (hired but not yet productive)")

        # --- 5b. Backlash replenishment: an unsuppressed insurgent
        # group regrows while its parent stays above the thresholds
        # (see world_sim/security.py replenish_radical). This is what
        # can turn one arrest into a repeat act and a military
        # decision, instead of a single act followed by silence.
        if insurgent is not None and displaced is not None:
            replenish_radical(insurgent, displaced.resentment,
                              displaced.effective_grievance())

        # --- 6. Radicalisation evaluation (threshold rules only) ---
        radical_events = []
        if insurgent is None and displaced is not None:
            candidate_parent = displaced_group if displaced_group is not None else displaced
            formed = try_form_insurgent(
                candidate_parent, day, conflict_reached_replacement=(replacement is not None))
            if formed is not None:
                insurgent = formed
                radical_events.append(
                    f"Insurgent subgroup FORMED by threshold rule: {formed.name} "
                    f"({formed.size:.0f} members, secrecy {formed.secrecy:.2f}, support "
                    f"{formed.support:.2f}, capability {formed.capability():.1f}, effective "
                    f"{formed.effective_capability():.1f}); parent effective grievance "
                    f"{candidate_parent.effective_grievance():.2f} >= {INSURGENT_EFFECTIVE_GRIEVANCE}, "
                    f"resentment {candidate_parent.resentment:.2f} >= {INSURGENT_RESENTMENT_MIN}, "
                    f"cohesion {candidate_parent.cohesion:.2f} >= {INSURGENT_COHESION_MIN}, "
                    f"after replacement")
                security_log.append((day, radical_events[-1]))
        if lone is None and displaced is not None:
            suppressed = insurgent is not None and (
                insurgent.suppressed or insurgent.size < 5.0)
            if suppressed:
                formed_lone = try_form_lone_actor(
                    displaced, day, last_lone_day, suppressed_parent=True)
                if formed_lone is not None:
                    lone = formed_lone
                    last_lone_day = day
                    radical_events.append(
                        f"Lone actor FORMED by threshold rule after insurgent suppression: "
                        f"{formed_lone.name} (size 1, secrecy {formed_lone.secrecy:.2f}, "
                        f"support {formed_lone.support:.2f}, effective capability "
                        f"{formed_lone.effective_capability():.1f}); displaced resentment "
                        f"{displaced.resentment:.2f} still high")
                    security_log.append((day, radical_events[-1]))

        # --- 7. Decide tomorrow's security response ---
        next_response_text = "No disruptive act today; routine police patrol."
        if act_today is not None:
            if act_today.kind == "insurgent":
                level = decide_response(act_today, act_yesterday=True, acts_count=insurgent_acts)
            else:
                level = decide_response(act_today, act_yesterday=True, acts_count=lone_acts)
            force_kind = "military" if level == "military" else "police"
            pending_response = {"level": level, "force_kind": force_kind,
                                "radical_kind": act_today.kind,
                                "sympathy": act_today.support, "decided_day": day}
            next_response_text = (f"Response decided for tomorrow: {level.upper()} by "
                                  f"{f"{COUNTRY_NAME} Army Detachment" if force_kind == 'military' else f"{TOWN_IRON} Police"} "
                                  f"in response to today's {act_today.kind} disruption "
                                  f"(capability {act_today.capability():.1f}, support {act_today.support:.2f})")
            security_log.append((day, next_response_text))

        security_snapshots.append((day, insurgent.size if insurgent else 0.0,
                                   lone.size if lone else 0.0))
        delta = world.current_day_delta()
        extra = list(engine.active.values())
        if displaced is not None:
            extra.append(displaced)
        radicals = []
        if insurgent is not None:
            radicals.append(insurgent)
        if lone is not None:
            radicals.append(lone)
        rewritten = rewrite_changed(world, record.changed_entities, engine, authority,
                                    police, army, extra, radicals, force_changed)
        rewritten_total += rewritten

        # --- Daily report ---
        inv = record.node_inventory
        lines = [f"# Day {day:04d} — Security (the region Field Lantern)", ""]
        if record.notes:
            lines += [f"**Event:** {'; '.join(record.notes)}", ""]
        lines += ["## Security forces", "",
                  f"- the iron town Police: capacity {police.capacity:g}, loyalty {police.loyalty:.2f}, "
                  f"effectiveness {police.effectiveness():.1f}, patrol {police.patrol_effectiveness():.1f}, "
                  f"budget ${fmt(police.budget)}, deployed {police.deployed} ({police.deployed_level})",
                  f"- the first entry Army Detachment: capacity {army.capacity:g}, loyalty {army.loyalty:.2f}, "
                  f"effectiveness {army.effectiveness():.1f}, patrol {army.patrol_effectiveness():.1f}, "
                  f"budget ${fmt(army.budget)}, deployed {army.deployed} ({army.deployed_level})",
                  f"- Military deployed today: {military_deployed_today}; "
                  f"patrol effectiveness used today: {patrol_eff:.1f}", ""]
        lines += ["## Radicalisation thresholds", "",
                  f"- Insurgent thresholds: effective grievance >= {INSURGENT_EFFECTIVE_GRIEVANCE}, "
                  f"resentment >= {INSURGENT_RESENTMENT_MIN}, cohesion >= {INSURGENT_COHESION_MIN}, "
                  f"after replacement (not a scripted day)",
                  f"- Lone-actor thresholds: extreme grievance with LOW cohesion, or suppressed parent "
                  f"with resentment still high; cooldown 5 days", ""]
        if displaced is not None:
            cand = displaced_group if displaced_group is not None else displaced
            lines.append(f"- Parent for radicalisation today: {cand.name}, effective grievance "
                         f"{cand.effective_grievance():.2f}, resentment {cand.resentment:.2f}, "
                         f"cohesion {cand.cohesion:.2f}, replacement reached: {replacement is not None}")
        else:
            lines.append("- No displaced parent yet; radicalisation cannot form.")
        lines += ["", "## Insurgent / lone actor", ""]
        if insurgent is not None:
            lines.append(f"- Insurgent: {insurgent.name}, size {insurgent.size:.1f}, secrecy "
                         f"{insurgent.secrecy:.2f}, support {insurgent.support:.2f}, capability "
                         f"{insurgent.capability():.1f}, effective {insurgent.effective_capability():.1f}, "
                         f"acts {insurgent.acts}, suppressed {insurgent.suppressed}, formed day {insurgent.formed_day}")
        else:
            lines.append("- Insurgent: none formed yet.")
        if lone is not None:
            lines.append(f"- Lone actor: {lone.name}, size 1, secrecy {lone.secrecy:.2f}, support "
                         f"{lone.support:.2f}, effective capability {lone.effective_capability():.1f}, "
                         f"acts {lone.acts}, formed day {lone.formed_day}")
        else:
            lines.append("- Lone actor: none active.")
        for event in radical_events:
            lines.append(f"- {event}")
        lines += ["", "## Disruption and response today", ""]
        if response_applied is not None:
            lines.append(f"- Response applied today (decided yesterday): {response_applied}")
            lines.append(f"- Resentment before response: {resent_before_response:.2f} -> "
                         f"after: {displaced.resentment if displaced else 0:.2f} "
                         f"(backlash is included in today's displaced resentment before decay; "
                         f"see displaced section for end-of-day value)")
            lines.append(f"- Town grievance before response: {town_before_response:.2f}; "
                         f"end-of-day town grievance (spillover + accumulated backlash): "
                         f"{town_grievance:.2f}")
        else:
            lines.append("- No security response applied today (routine patrol).")
        if act_text is not None:
            lines.append(f"- {act_text}")
        else:
            lines.append("- No disruptive act today (capability did not beat patrol effectiveness, "
                         "or no radical group is active).")
        lines.append(f"- {next_response_text}")
        lines += ["", "## Conflict", ""]
        if conflict is not None:
            lines.append(f"- Stage: `{conflict.stage}`")
            if conflict.demand is not None:
                lines.append(f"- Demand total: ${conflict.demand.total_cost:,.0f}")
            for event in conflict_events:
                lines.append(f"- {event}")
        else:
            lines.append("- No conflict yet.")
        lines += ["", "## Replacement / displaced", ""]
        if replacement is not None:
            lines.append(f"- Replacement: hired {replacement.hired:.0f} of {replacement.needed:.0f}, "
                         f"vacant {replacement.vacant:.0f}, reputation {replacement.reputation_after:.2f}")
        else:
            lines.append("- No replacement attempted yet.")
        for event in displaced_events:
            lines.append(f"- {event}")
        if not displaced_events:
            lines.append("- No displaced group yet.")
        lines += ["", "## Headline numbers (end of day)", "",
                  f"- Assembly output today: {fmt(output)} packaged lanterns",
                  f"- Distribution Centre stock: {fmt(inv['node_distribution'].get('packaged_lantern', 0))}",
                  f"- Store stock: {fmt(inv['node_store'].get('packaged_lantern', 0))}",
                  f"- Store price today: ${fmt(record.prices.get('node_store', 0))} (base $110)",
                  f"- Security deployment cost so far: police ${fmt(police.total_cost)} + "
                  f"army ${fmt(army.total_cost)}",
                  "", "## Company cash (end of day, production step)"]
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
              f"{conflict.stage if conflict else 'none':>12s} | "
              f"{insurgent.size if insurgent else 0:9.1f} | "
              f"{lone.size if lone else 0:4.1f} | "
              f"{response_applied[:40] if response_applied else 'patrol'}")

    # --- Summary ---
    lines = ["# Security run summary (24 days)", "",
             f"Product: {REGION_NAME} Field Lantern. Spring Maker halted days 5-6. "
             "Assembly quota 55 lanterns/day.",
             "", "## Security rules (world_sim/security.py, documented in code)", "",
             f"- {TOWN_IRON} Police: capacity {police.capacity:g}, loyalty to {TOWN_IRON} town government; "
             f"{COUNTRY_NAME} Army Detachment: capacity {army.capacity:g}, loyalty to central government. "
             "Effectiveness = capacity x loyalty; patrol = 25% of effectiveness.",
             "- Response ladder: monitor -> patrol -> investigate -> arrest -> military, by capability, "
             "support, and repeat acts. Deployment has cost and political cost; it is not a free win.",
             f"- Insurgent thresholds: effective grievance >= {INSURGENT_EFFECTIVE_GRIEVANCE}, "
             f"resentment >= {INSURGENT_RESENTMENT_MIN}, cohesion >= {INSURGENT_COHESION_MIN}, "
             "after replacement/displacement. No scripted formation day.",
             "- Lone actor: extreme grievance with low cohesion, or a suppressed parent with resentment "
             "still high; cooldown 5 days; size 1.",
             "- Crackdown backlash: heavier responses reduce capability more but raise resentment and "
             "town grievance more, scaled by sympathy; loyalty falls on high-sympathy crackdowns.",
             "", "| Day | Assembly output | Store stock | Store price | Conflict stage | Insurgent size | Lone |",
             "|----:|----------------:|------------:|------------:|:---------------|---------------:|-----:|"]
    snap = {d: (i, l) for d, i, l in security_snapshots}
    for record in world.day_records:
        inv = record.node_inventory
        i_size, l_size = snap.get(record.day, (0.0, 0.0))
        lines.append(f"| {record.day} | {record.production.get('node_assembly', 0):.0f} | "
                     f"{inv['node_store'].get('packaged_lantern', 0):.0f} | "
                     f"${record.prices.get('node_store', 0):.0f} | (see daily reports) | "
                     f"{i_size:.1f} | {l_size:.1f} |")
    lines += ["", "## Conflict arc", ""]
    for day, event in conflict_log:
        lines.append(f"- Day {day}: {event}")
    lines += ["", "## Displaced workers & resentment", ""]
    for day, event in displaced_log:
        lines.append(f"- Day {day}: {event}")
    if displaced is not None:
        lines.append(f"- Final displaced group: {displaced.name}, {displaced.size:.0f} members, "
                     f"grievance {displaced.grievance:.2f}, resentment {displaced.resentment:.2f}, "
                     f"effective grievance {displaced.effective_grievance():.2f}, town grievance {town_grievance:.2f}.")
    lines += ["", "## Security arc", ""]
    for day, event in security_log:
        lines.append(f"- Day {day}: {event}")
    lines += ["", f"## End state (day {DAYS})", "",
              f"- Assembly output day {DAYS}: {world.day_records[-1].production.get('node_assembly', 0):.0f} "
              f"vs quota {QUOTA:.0f}",
              f"- the iron town Police: loyalty {police.loyalty:.2f}, effectiveness {police.effectiveness():.1f}, "
              f"budget ${fmt(police.budget)}, total cost ${fmt(police.total_cost)}, political {police.total_political_cost:.2f}",
              f"- the first entry Army Detachment: loyalty {army.loyalty:.2f}, effectiveness {army.effectiveness():.1f}, "
              f"budget ${fmt(army.budget)}, total cost ${fmt(army.total_cost)}, political {army.total_political_cost:.2f}",
              f"- Insurgent: {insurgent.name if insurgent else 'none'}, size "
              f"{insurgent.size if insurgent else 0:.1f}, capability "
              f"{insurgent.capability() if insurgent else 0:.1f}, suppressed "
              f"{insurgent.suppressed if insurgent else 'n/a'}, acts {insurgent_acts}",
              f"- Lone actor: {'active: ' + lone.name if lone else 'none active (see arc for any detained actor)'}, "
              f"acts {lone_acts}",
              f"- Displaced resentment: {displaced.resentment if displaced else 0:.2f}, "
              f"town grievance: {town_grievance:.2f}, accumulated security backlash on town: {security_town_delta:.2f}",
              f"- Entities in vault at setup: {total_entities} (plus emergent/displaced/radical groups "
              f"written only after they form). Entity notes rewritten across the run (changed only): "
              f"{rewritten_total} vs {total_entities * DAYS} for a full rewrite every day.",
              "",
              "Not built in this milestone: no LLM, no voting system, no full official/HOA "
              "behaviour (political spillover is scores only), no benefit for displaced workers. "
              "Disruptive acts are abstract simulation effects only (output multiplier for a day); "
              "no real-world method detail is modelled or described."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(lines) + "\n")
    print(f"Vault: {VAULT} ({total_entities} setup entities, {rewritten_total} incremental rewrites)")


if __name__ == "__main__":
    run()
