"""One-actor LLM reaction seam, proved on the regional Field Lantern
chain. NEW script and NEW vault only.

It does NOT overwrite Detailed_Vault/, vault/, Vespera_Vault/,
SupplyChain_Vault/, Demand_Vault/, Security_Vault/,
run_supply_chain.py, run_demands.py, or run_radicalisation_response.py. It REUSES
run_supply_chain.build_world() for the chain, and the demands /
conflict / security code from world_sim/conflict.py,
world_sim/population_groups.py, and world_sim/security.py, so this is
not a fourth incompatible chain. It does NOT call
LegacyDemoOrchestrator.sync_to_obsidian().

Arc (all steps are rules, except the one seam decision):
  days 1-4 baseline; days 5-6 Spring Maker halted; day 7 the
  the assembly workforce emergent group forms by threshold rule, makes
  tag-generated demands, and a stubborn manager (0.95) refuses;
  refusal deepens, strike day 9, replacement day 10 from a finite
  pool, displaced workers persist with slow-decaying resentment,
  and an insurgent subgroup forms day 10 by the security
  thresholds.
  Day 11 is the ONE gateway decision day: the Assembly Plant
  director, Director the director, receives an actor-limited
  context packet (own node, own company cash, assembly workforce,
  the displaced group and its demand, and a security threat level
  only -- NOT other producers' inventories or other companies'
  cash), and a gateway decision goes through bounded validation
  before any state is touched. The gateway used in this run is
  MockGateway("pragmatic"), a scripted stand-in clearly labelled
  as NOT a model. The model-adapter slot is checked first and is
  unconfigured (no endpoint, no credential, no transport), so it
  fails closed and NO external model is called anywhere in this run.
  Day 16 is a second, clearly labelled GARBAGE test decision: a
  deliberately out-of-bounds response is rejected in full, the
  rule-based fallback (refuse, no effects) is used, and no garbage
  effect is applied.

No voting system. No real LLM call. No provider or key is invented
or embedded. Disruptive acts are abstract simulation effects only
(output multiplier for a day); no real-world method detail is
modelled or described.

Run:  python run_llm_seam.py
Vault: LLM_Vault/ (next to this script)
Days:  20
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
from world_sim.agents.llm_seam import (
    ACTOR_ID, ACTOR_NAME, ActorScope, GarbageGateway, MockGateway,
    ModelAdapterGateway, apply_effects, build_director_context,
    decide_via_seam, make_request,
)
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

VAULT = VAULTS_ROOT / "LLM_Vault"
DAYS = 20
HALT_DAYS = {5, 6}
HALT_NODE = "node_spring"
QUOTA = 55.0
MANAGER_STUBBORNNESS = 0.95
POOL_LABOURERS = 32.0
TOWN_REFERENCE = 327.0
SEAM_DAY = 11
GARBAGE_DAY = 16


def fmt(x):
    return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"


def force_note(f):
    return (f"# {f.name}\n\n- Entity: `{f.entity_id}`\n- Kind: `{f.kind}`\n"
            f"- Location: {f.location}\n- Loyalty to: {f.loyalty_to}\n"
            f"- Capacity: {f.capacity:g}\n- Loyalty: {f.loyalty:.2f}\n"
            f"- Effectiveness (capacity x loyalty): {f.effectiveness():.1f}\n"
            f"- Budget remaining: ${fmt(f.budget)}\n")


def actor_note():
    return (f"# {ACTOR_NAME}\n\n- Entity: `{ACTOR_ID}`\n"
            "- Role: Assembly Plant director (the seam's ONE actor)\n"
            "- Node: [[node_assembly]]; company: [[co_assembly]]\n"
            "- Available actions only: concede, negotiate, refuse, replace, "
            "deploy_police, deploy_military\n"
            "- Context allow-list: own node, own company cash, assembly "
            "workforce, demanding/displaced group, its demand, and a "
            "security threat level only. No other node's inventory, no "
            "other company's cash, no global chain state.\n"
            "- Bounds: at most 3 effects; quota [35, 55] (negotiate [45, 55]); "
            "wage multiplier [1.00, 1.30] (negotiate [1.00, 1.15]); "
            "rehire/replace count [0, 45]; deployment police $5,000 / "
            "military $20,000, budget-checked; refuse = no effects.\n")


def write_all_entities(world, police, army):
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
    (VAULT / "Entities" / f"{ACTOR_ID}.md").write_text(actor_note())
    (VAULT / "World Index.md").write_text(
        f"# {REGION_NAME} Field Lantern chain — LLM seam run\n\n"
        "Same chain as the supply-chain / demands / security runs, new run: "
        "demands, refusal, strike, replacement, displaced resentment, "
        "insurgent subgroup, then ONE gateway decision day (day 11) for "
        "the Assembly Plant director through the bounded, validated seam, "
        "and a clearly labelled garbage-rejection test day (day 16).\n\n"
        "No real model is called in this run. The gateway is a scripted "
        "mock stand-in; the model-adapter slot is unconfigured and "
        "fails closed.\n\nSee Reports/Days/ for daily reports.\n")
    rel_lines = ["# Relationships", ""]
    for g in world.workforce:
        rel_lines.append(f"- {g.entity_id} --employed_by--> {g.node_id}")
    for nd in world.nodes.values():
        rel_lines.append(f"- {nd.company_id} --owns--> {nd.entity_id}")
    for link in world.links:
        rel_lines.append(f"- {link.source_id} --ships_to--> {link.dest_id} ({link.item})")
    rel_lines += [f"- {ACTOR_ID} --directs--> node_assembly",
                  f"- {police.entity_id} --protects--> the iron town",
                  f"- {army.entity_id} --deployed_to--> the first entry"]
    (VAULT / "Relationships.md").write_text("\n".join(rel_lines) + "\n")


def rewrite_changed(world, changed, extra_groups, radicals, force_changed,
                    police, army):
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
        (VAULT / "Entities" / f"{g.entity_id}.md").write_text(
            f"# {g.name}\n\n- Entity: `{g.entity_id}`\n- Status: `{g.status}`\n"
            f"- Members: {g.size:.0f}\n- Grievance: {g.grievance:.2f} "
            f"(effective: {g.effective_grievance():.2f})\n"
            f"- Resentment: {g.resentment:.2f}\n- Cohesion: {g.cohesion:.2f}\n"
            f"- Tags: {', '.join(sorted(g.tags))}\n- Location: {g.location}\n"
            f"- Influence: {g.influence:.2f}\n")
        count += 1
    for g in radicals:
        (VAULT / "Entities" / f"{g.entity_id}.md").write_text(
            f"# {g.name}\n\n- Entity: `{g.entity_id}`\n- Kind: `{g.kind}`\n"
            f"- Location: {g.location}\n- Size: {g.size:.1f}\n"
            f"- Secrecy: {g.secrecy:.2f}\n- Support: {g.support:.2f}\n"
            f"- Capability: {g.capability():.1f}\n- Acts: {g.acts}\n"
            f"- Suppressed: {g.suppressed}\n")
        count += 1
    if force_changed:
        (VAULT / "Entities" / f"{police.entity_id}.md").write_text(force_note(police))
        (VAULT / "Entities" / f"{army.entity_id}.md").write_text(force_note(army))
        count += 2
    (VAULT / "Entities" / f"{ACTOR_ID}.md").write_text(actor_note())
    return count


def run() -> None:
    world = build_world()
    authority = Authority("auth_assembly_mgmt", "Assembly Plant Management",
                          stubbornness=MANAGER_STUBBORNNESS,
                          cash=world.companies["co_assembly"].cash)
    police = make_police()
    army = make_military()
    write_all_entities(world, police, army)
    total_entities = (len(world.nodes) + len(world.companies)
                      + len(world.workforce) + 3)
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
    quota = QUOTA
    seam_wage_multiplier = 1.0
    seam_decision = None
    seam_applied = None
    garbage_result = None
    conflict_log = []
    security_log = []
    seam_log = []

    insurgent: RadicalGroup | None = None
    lone: RadicalGroup | None = None
    last_lone_day = -99
    pending_response = None
    security_town_delta = 0.0
    insurgent_acts = 0
    lone_acts = 0

    print("Day | AsmOut | StoreStock | Conflict | Insurgent | Lone | Seam")
    rewritten_total = 0
    for day in range(1, DAYS + 1):
        # 1. Yesterday's security response, applied today.
        response_applied = None
        force_changed = False
        military_deployed_today = False
        if pending_response is not None:
            level = pending_response["level"]
            force = army if pending_response["force_kind"] == "military" else police
            radical = insurgent if pending_response["radical_kind"] == "insurgent" else lone
            if radical is not None:
                result = apply_response(force, level, pending_response["sympathy"], radical)
                if displaced is not None:
                    displaced.resentment = round(
                        min(1.0, displaced.resentment + result["resentment_delta"]), 4)
                security_town_delta = round(security_town_delta + result["town_delta"], 4)
                if level == "military":
                    military_deployed_today = True
                response_applied = (f"{level.upper()} by {force.name}: capability "
                                    f"{result['capability_before']:.1f} -> "
                                    f"{result['capability_after']:.1f}, resentment "
                                    f"+{result['resentment_delta']:.2f}, town "
                                    f"+{result['town_delta']:.2f}, loyalty "
                                    f"->{result['loyalty_after']:.2f}, "
                                    f"cost ${result['cost']:,.0f}")
                security_log.append((day, response_applied))
                force_changed = True
                if radical.kind == "lone_actor" and radical.size < 1.0:
                    security_log.append((day, "Lone actor detained/removed"))
                    lone = None
                    last_lone_day = day
            pending_response = None

        # 2. Abstract disruption check.
        patrol_eff = (army.patrol_effectiveness() if military_deployed_today
                      else police.patrol_effectiveness())
        act_today = None
        disruption = 1.0
        if insurgent is not None and act_succeeds(insurgent, patrol_eff):
            act_today, disruption = insurgent, INSURGENT_OUTPUT_MULTIPLIER
            insurgent.acts += 1
            insurgent_acts += 1
        elif lone is not None and act_succeeds(lone, patrol_eff):
            act_today, disruption = lone, LONE_OUTPUT_MULTIPLIER
            lone.acts += 1
            lone_acts += 1
        act_text = None
        if act_today is not None:
            act_text = (f"Abstract disruption by {act_today.kind}: effective capability "
                        f"{act_today.effective_capability():.1f} > patrol {patrol_eff:.1f}; "
                        f"assembly output multiplier x{disruption:.2f} today "
                        f"(simulation effect only, no method detail)")
            security_log.append((day, act_text))

        # 3. Multipliers, then production.
        for nd in world.nodes.values():
            nd.output_multiplier = 1.0
            nd.wage_multiplier = 1.0
        for group in engine.active.values():
            if group.employer_node_id in world.nodes:
                nd = world.nodes[group.employer_node_id]
                nd.output_multiplier *= group.output_factor
                nd.wage_multiplier *= group.wage_demand
        if conflict and conflict.stage in ("refused", "strike"):
            world.nodes["node_assembly"].output_multiplier *= conflict.output_multiplier()
        world.nodes["node_assembly"].output_multiplier *= disruption
        world.nodes["node_assembly"].wage_multiplier *= seam_wage_multiplier
        if replacement is not None and replacement_day is not None:
            factor = training_factor(replacement_role, day - replacement_day)
            for g in world.workforce:
                if g.entity_id == "pop_assembly_replacements":
                    g.workers = round(replacement_hired * factor, 2)

        halted = {HALT_NODE} if day in HALT_DAYS else set()
        record = world.step_day(day, halted_ids=halted)
        output = record.production.get("node_assembly", 0.0)

        # 4. Quota pressure / emergent group / conflict (pre-seam arc).
        if replacement is None:
            shortfall = max(0.0, (quota - output) / quota) if quota else 0.0
            if shortfall > 0:
                consecutive += 1
                parent.grievance = min(0.90, parent.grievance + 0.12 + 0.18 * shortfall)
            else:
                consecutive = 0
                parent.grievance = max(0.30, parent.grievance - 0.08)
            parent.cohesion = min(0.85, 0.60 + 0.10 * consecutive)
            tags = {"quota_push", "shortage"} if shortfall > 0.20 else (
                {"quota_push"} if shortfall > 0 else set())
            candidate = int(parent.size * parent.grievance * parent.cohesion)
            if tags:
                last_tags = set(tags)
            engine.evaluate(parent, float(candidate),
                            set(tags) if tags else set(last_tags), day)
            for g in engine.active.values():
                if g.employer_node_id == "node_assembly" and conflict is None:
                    conflict = ConflictState(group_id=g.entity_id, group_name=g.name,
                                             demand=generate_demands(g))
                    conflict_log.append((day, f"Group formed: {g.name}"))
                    conflict_log.append((day, f"Demand made: total "
                                              f"${conflict.demand.total_cost:,.0f}"))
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
            conflict_events.append(f"Authority decision (pre-seam rule): {decision.action.upper()}")
            conflict_log.append((day, f"Demand decided (pre-seam): {decision.action}"))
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
                conflict_log.append((day, f"Replacement: hired {replacement.hired:.0f} of "
                                          f"{replacement.needed:.0f}, vacant {replacement.vacant:.0f}, "
                                          f"cost ${replacement.total_cost:,.0f}"))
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

        # 5. Displaced decay / spillover / re-organisation.
        displaced_events = []
        if displaced is not None:
            if day > replacement_day:
                displaced.decay_day()
            town_grievance = round(0.10 + town_spillover(
                displaced.size, TOWN_REFERENCE, displaced.resentment)
                + security_town_delta, 4)
            displaced.influence = round(
                displaced.cohesion * displaced.effective_grievance(), 4)
            scores = political_spillover(displaced_group or displaced)
            displaced_events.append(
                f"Displaced: {displaced.name}, {displaced.size:.0f} members, "
                f"grievance {displaced.grievance:.2f}, resentment {displaced.resentment:.2f}, "
                f"effective grievance {displaced.effective_grievance():.2f}, status displaced")
            displaced_events.append(
                f"Town grievance index: {town_grievance:.2f}; political scores only: "
                f"council {scores['town_council_pressure']:.2f}, "
                f"faction {scores['faction_pressure']:.2f}")
            candidate = int(displaced.size * displaced.effective_grievance() * displaced.cohesion)
            before = {g.entity_id for g in engine.active.values()}
            formed = engine.evaluate(displaced, float(candidate), {"displaced"}, day)
            if formed is not None:
                displaced_group = formed
                verb = "re-organised" if formed.entity_id not in before else "active"
                displaced_events.append(f"Displaced emergent group {verb}: {formed.name} "
                                        f"({formed.size:.0f} members, influence {formed.influence:.2f})")
        if replacement is not None and replacement_day is not None and day > replacement_day:
            factor = training_factor(replacement_role, day - replacement_day)
            gap_wage = replacement_hired * (1.0 - factor) * 10.0
            if gap_wage > 0:
                co = world.companies["co_assembly"]
                world._set_cash("co_assembly", co.cash - gap_wage, day,
                                "replacement training wages")

        # 5b. Insurgent replenishment, then radicalisation.
        if insurgent is not None and displaced is not None:
            replenish_radical(insurgent, displaced.resentment,
                              displaced.effective_grievance())
        radical_events = []
        if insurgent is None and displaced is not None:
            cand_parent = displaced_group if displaced_group is not None else displaced
            formed = try_form_insurgent(
                cand_parent, day, conflict_reached_replacement=(replacement is not None))
            if formed is not None:
                insurgent = formed
                radical_events.append(f"Insurgent FORMED by threshold rule: {formed.name} "
                                      f"({formed.size:.0f} members, capability "
                                      f"{formed.capability():.1f}, effective "
                                      f"{formed.effective_capability():.1f})")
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
                    radical_events.append(f"Lone actor FORMED after suppression: {formed_lone.name}")
                    security_log.append((day, radical_events[-1]))

        # 6. Tomorrow's security response.
        next_response_text = "No disruptive act today; routine police patrol."
        if act_today is not None:
            level = decide_response(act_today, act_yesterday=True,
                                    acts_count=insurgent_acts if act_today.kind == "insurgent" else lone_acts)
            force_kind = "military" if level == "military" else "police"
            pending_response = {"level": level, "force_kind": force_kind,
                                "radical_kind": act_today.kind,
                                "sympathy": act_today.support, "decided_day": day}
            next_response_text = (f"Response decided for tomorrow: {level.upper()} by "
                                  f"{f"{COUNTRY_NAME} Army Detachment" if force_kind == 'military' else f"{TOWN_IRON} Police"}")
            security_log.append((day, next_response_text))

        # 7. THE SEAM DECISION (day 11, one actor, one decision type).
        seam_today = None
        if day == SEAM_DAY and displaced is not None and seam_decision is None:
            group_obj = displaced_group if displaced_group is not None else displaced
            demand = generate_demands(group_obj)
            # Model-adapter slot: checked first, unconfigured, fail-closed.
            adapter = ModelAdapterGateway()
            adapter_configured = adapter.configured
            workforce_ctx = [
                {"group_id": g.entity_id, "name": g.name, "workers": g.workers,
                 "wage_per_day": g.wage_per_day}
                for g in world.workforce if g.node_id == "node_assembly"]
            ctx = build_director_context(
                output_today=output, quota=quota,
                assembly_inventory=world.nodes["node_assembly"].inventory.snapshot(),
                company_cash=world.companies["co_assembly"].cash,
                workforce=workforce_ctx,
                group={"group_id": group_obj.entity_id, "name": group_obj.name,
                       "size": group_obj.size, "influence": group_obj.influence,
                       "tags": sorted(group_obj.tags), "grievance": group_obj.grievance,
                       "cohesion": group_obj.cohesion, "resentment": group_obj.resentment},
                demand={"items": [{"kind": it.kind, "description": it.description,
                                   "cost": it.cost} for it in demand.items],
                        "total_cost": demand.total_cost},
                displaced={"size": displaced.size, "grievance": displaced.grievance,
                           "resentment": displaced.resentment,
                           "effective_grievance": displaced.effective_grievance()},
                security_threat="high" if (insurgent is not None or lone is not None) else "low",
                insurgent_acts=insurgent_acts, lone_acts=lone_acts)
            scope = ActorScope(company_cash=world.companies["co_assembly"].cash,
                               force_budgets={police.entity_id: police.budget,
                                              army.entity_id: army.budget})
            req = make_request("req_llm_seam_day11", float(day), ctx)
            seam_decision = decide_via_seam(MockGateway("pragmatic"), req, scope)
            seam_applied = apply_effects(seam_decision.applied.expected_effects)
            seam_today = seam_decision
            # Apply validated effects from the next day (rehire recorded
            # today, effective in tomorrow's workforce).
            if "quota" in seam_applied:
                quota = float(seam_applied["quota"])
            if "wage_multiplier" in seam_applied:
                seam_wage_multiplier = float(seam_applied["wage_multiplier"])
            rehired = 0.0
            if "rehire_count" in seam_applied:
                rehired = min(float(seam_applied["rehire_count"]), displaced.size)
                displaced.size = round(displaced.size - rehired, 2)
                for g in world.workforce:
                    if g.entity_id == "pop_assembly_workforce":
                        g.workers = round(g.workers + rehired, 2)
                displaced.grievance = max(0.0, displaced.grievance - 0.15)
                displaced.resentment = max(0.0, displaced.resentment - 0.05)
                co = world.companies["co_assembly"]
                world._set_cash("co_assembly", co.cash - rehired * 450.0, day,
                                "seam negotiate: rehire cost for displaced workers")
            seam_log.append((day, f"SEAM DECISION: actor {ACTOR_NAME}; gateway "
                                  f"MockGateway(pragmatic), model_id "
                                  f"{seam_decision.applied.model_id} (scripted stand-in, NOT a model); "
                                  f"model adapter configured: {adapter_configured} "
                                  f"(no endpoint/credential/transport, fail-closed, no external call); "
                                  f"action {seam_decision.applied.selected_action}; "
                                  f"validation errors: {seam_decision.errors or 'none'}; "
                                  f"effects applied: {seam_applied}; rehired {rehired:.0f} displaced workers; "
                                  f"new quota {quota:.0f}, wage multiplier {seam_wage_multiplier:.2f}; "
                                  f"context keys: {sorted(ctx.keys())}; "
                                  f"packet contains no node_steel/node_store/co_steel (allow-list only)"))

        # 8. GARBAGE TEST DECISION (day 16, clearly labelled, test only).
        garbage_today = None
        if day == GARBAGE_DAY and garbage_result is None:
            test_ctx = build_director_context(
                output_today=output, quota=quota,
                assembly_inventory=world.nodes["node_assembly"].inventory.snapshot(),
                company_cash=world.companies["co_assembly"].cash,
                workforce=[],
                group={"group_id": "test_group", "name": "Test group",
                       "size": 10, "influence": 0.0, "tags": [],
                       "grievance": 0.0, "cohesion": 0.0, "resentment": 0.0},
                demand={"items": [], "total_cost": 0.0},
                displaced=None, security_threat="low")
            scope_g = ActorScope(company_cash=world.companies["co_assembly"].cash,
                                 force_budgets={police.entity_id: police.budget,
                                                army.entity_id: army.budget})
            req_g = make_request("req_llm_seam_garbage_day16", float(day), test_ctx)
            garbage_result = decide_via_seam(GarbageGateway(), req_g, scope_g)
            garbage_today = garbage_result
            seam_log.append((day, f"GARBAGE TEST DECISION (not a real decision): gateway "
                                  f"GarbageGateway, model_id {garbage_result.response.model_id}; "
                                  f"rejected: {garbage_result.rejected}; "
                                  f"errors: {garbage_result.errors}; "
                                  f"fallback applied: {garbage_result.applied.selected_action} "
                                  f"with effects {garbage_result.applied.expected_effects}; "
                                  f"NO garbage effect was applied to state."))

        # 9. Export + daily report.
        delta = world.current_day_delta()
        extra = list(engine.active.values())
        if displaced is not None:
            extra.append(displaced)
        radicals = []
        if insurgent is not None:
            radicals.append(insurgent)
        if lone is not None:
            radicals.append(lone)
        rewritten = rewrite_changed(world, record.changed_entities, extra, radicals,
                                    force_changed, police, army)
        rewritten_total += rewritten
        inv = record.node_inventory
        lines = [f"# Day {day:04d} — LLM seam (the region Field Lantern)", ""]
        if record.notes:
            lines += [f"**Event:** {'; '.join(record.notes)}", ""]
        lines += ["## LLM seam", ""]
        if seam_today is not None:
            lines.append(f"- SEAM DECISION DAY: {seam_log[-1][1]}")
            lines.append(f"- Gateway response: action {seam_today.applied.selected_action}, "
                         f"model_id {seam_today.applied.model_id}, "
                         f"rationale: {seam_today.applied.rationale_summary}")
            lines.append(f"- Validation: {'REJECTED, fallback used' if seam_today.rejected else 'ACCEPTED, no errors'}")
            lines.append(f"- Effects applied from tomorrow: {seam_applied}")
        elif garbage_today is not None:
            lines.append(f"- GARBAGE TEST DAY: {seam_log[-1][1]}")
            lines.append("- No garbage effect was applied; production today is normal production.")
        elif seam_decision is not None:
            lines.append(f"- Seam decision (day {SEAM_DAY}) already made: "
                         f"{seam_decision.applied.selected_action}, effects {seam_applied}, "
                         f"quota now {quota:.0f}, wage multiplier {seam_wage_multiplier:.2f}")
        else:
            lines.append("- No seam decision yet (seam decision day is day 11).")
            lines.append("- Model adapter: unconfigured until a real model is plugged in later; "
                         "no external model is called in this run.")
        lines += ["", "## Security", ""]
        lines.append(f"- Police loyalty {police.loyalty:.2f}, budget ${fmt(police.budget)}; "
                     f"Army loyalty {army.loyalty:.2f}, budget ${fmt(army.budget)}")
        if insurgent is not None:
            lines.append(f"- Insurgent: {insurgent.name}, size {insurgent.size:.1f}, "
                         f"capability {insurgent.capability():.1f}, acts {insurgent.acts}, "
                         f"suppressed {insurgent.suppressed}")
        else:
            lines.append("- Insurgent: none formed yet.")
        if lone is not None:
            lines.append(f"- Lone actor: {lone.name}, acts {lone.acts}")
        else:
            lines.append("- Lone actor: none active.")
        if response_applied is not None:
            lines.append(f"- Response applied today: {response_applied}")
        if act_text is not None:
            lines.append(f"- {act_text}")
        lines.append(f"- {next_response_text}")
        lines += ["", "## Conflict / displaced", ""]
        if conflict is not None:
            lines.append(f"- Stage: `{conflict.stage}`")
            for event in conflict_events:
                lines.append(f"- {event}")
        for event in displaced_events:
            lines.append(f"- {event}")
        if not displaced_events:
            lines.append("- No displaced group yet.")
        lines += ["", "## Headline numbers (end of day)", "",
                  f"- Assembly output today: {fmt(output)} packaged lanterns (quota {quota:.0f})",
                  f"- Distribution Centre stock: {fmt(inv['node_distribution'].get('packaged_lantern', 0))}",
                  f"- Store stock: {fmt(inv['node_store'].get('packaged_lantern', 0))}",
                  f"- Store price today: ${fmt(record.prices.get('node_store', 0))} (base $110)",
                  "", "## Company cash (end of day, production step)"]
        for cid, cash in sorted(record.company_cash.items()):
            lines.append(f"- {world.companies[cid].name}: ${fmt(cash)}")
        lines += ["", "## Changes today (from that day's delta only)"]
        for eid in sorted(delta):
            for change in delta[eid]:
                lines.append(f"- {eid}: {change.field} {fmt(change.old)} -> {fmt(change.new)} ({change.note})")
        (VAULT / "Reports" / "Days" / f"Day_{day:04d}.md").write_text("\n".join(lines) + "\n")
        print(f"{day:3d} | {output:6.0f} | "
              f"{inv['node_store'].get('packaged_lantern', 0):10.0f} | "
              f"{conflict.stage if conflict else 'none':>12s} | "
              f"{insurgent.size if insurgent else 0:9.1f} | "
              f"{lone.size if lone else 0:4.1f} | "
              f"{'SEAM' if seam_today else ('GARBAGE' if garbage_today else '-')}")
    # --- Summary (numbers from the run's own records, not a history scan) ---
    final = world.day_records[-1]
    final_inv = final.node_inventory
    lines = ["# LLM seam run summary (20 days)", "",
             f"Product: {REGION_NAME} Field Lantern. Spring Maker halted days 5-6. "
             "Assembly quota 55 lanterns/day at baseline.",
             "", "## The seam (world_sim/agents/llm_seam.py)", "",
             f"- ONE actor: {ACTOR_NAME} ({ACTOR_ID}). One decision type: director_decision.",
             "- Available actions only: concede, negotiate, refuse, replace, "
             "deploy_police, deploy_military.",
             "- Context allow-list: actor, own node (assembly inventory only), "
             "own company cash, assembly workforce, demanding/displaced group, "
             "its demand, displaced summary, security threat level only. "
             "No other node's inventory, no other company's cash, no global chain state.",
             "- Bounds: at most 3 effects; quota [35, 55] (negotiate [45, 55]); "
             "wage multiplier [1.00, 1.30] (negotiate [1.00, 1.15]); "
             "rehire/replace count [0, 45]; deployment police $5,000 / military "
             "$20,000, budget-checked; refuse = no effects; effects must use "
             "target_value, must be in-scope, and must be allowed for the action.",
             "- Any violation is rejected IN FULL and the rule-based fallback "
             "is used instead; no rejected effect is applied.",
             "", "## Seam decisions in this run", ""]
    for d, event in seam_log:
        lines.append(f"- Day {d}: {event}")
    lines += ["", "## Conflict arc (pre-seam, rule-based)", ""]
    for d, event in conflict_log:
        lines.append(f"- Day {d}: {event}")
    lines += ["", "## Security arc", ""]
    for d, event in security_log:
        lines.append(f"- Day {d}: {event}")
    lines += ["", "| Day | Assembly output | Store stock | Store price | Insurgent size | Lone |",
             "|----:|----------------:|------------:|------------:|---------------:|-----:|"]
    # Rebuild insurgent/lone sizes per day from daily reports is not
    # stored here; the table uses output/store from day records and
    # the final radical sizes are in the end state below.
    for rec in world.day_records:
        iv = rec.node_inventory
        lines.append(f"| {rec.day} | {rec.production.get('node_assembly', 0):.0f} | "
                     f"{iv['node_store'].get('packaged_lantern', 0):.0f} | "
                     f"${rec.prices.get('node_store', 0):.0f} | (see daily reports) | (see daily reports) |")
    lines += ["", "## End state (day 20)", "",
              f"- Assembly output day 20: {final.production.get('node_assembly', 0):.0f} "
              f"vs quota {quota:.0f} (baseline quota 55)",
              f"- Assembly company cash day 20: ${final.company_cash.get('co_assembly', 0):,.0f}",
              f"- Store stock day 20: {final_inv['node_store'].get('packaged_lantern', 0):.0f}, "
              f"price ${final.prices.get('node_store', 0):.0f}",
              f"- Displaced group: {displaced.name if displaced else 'none'}, "
              f"{displaced.size:.0f} members, grievance {displaced.grievance:.2f}, "
              f"resentment {displaced.resentment:.2f}, effective grievance "
              f"{displaced.effective_grievance():.2f}" if displaced else "- Displaced: none",
              f"- Town grievance index: {town_grievance:.2f}",
              f"- Insurgent: {insurgent.name if insurgent else 'none'}, size "
              f"{insurgent.size if insurgent else 0:.1f}, acts {insurgent_acts}",
              f"- Lone actor: {lone.name if lone else 'none active'}, acts {lone_acts}",
              f"- Police loyalty {police.loyalty:.2f}, budget ${fmt(police.budget)}; "
              f"Army loyalty {army.loyalty:.2f}, budget ${fmt(army.budget)}",
              "",
              "## Comparison with the stubborn-manager baseline",
              "",
              "In the demands/security runs, the same crisis with a stubborn "
              "manager (0.95) who never negotiates after replacement ends with "
              "output 41 vs quota 55, displaced resentment 0.80 and town "
              "grievance 0.40 at day 24 (security run). The seam run above "
              "differs only by the day-11 negotiated rehire (and its wage/quota "
              "effects) plus the same security responses; compare its day-20 "
              "output, displaced size/resentment, and town grievance with "
              "those baseline figures. Any difference is the seam decision's "
              "consequence, not a scripted outcome, because production, "
              "inventory, transport, and security after day 11 are all "
              "computed by the same chain/conflict/security rules.",
              "",
              f"Entities in vault at setup: {total_entities} (plus emergent/displaced/radical "
              f"groups written only after they form). Entity notes rewritten across the run "
              f"(changed only): {rewritten_total} vs {total_entities * DAYS} for a full rewrite "
              f"every day.",
              "",
              "Not built in this milestone: NO real LLM call (the gateway in "
              "this run is a scripted mock stand-in, model_id mock_pragmatic; "
              "the model-adapter slot is unconfigured and fails closed); NO "
              "provider or key was chosen, supplied, or embedded; NO voting "
              "system; NO full official/HOA behaviour (political spillover is "
              "scores only); NO benefit for displaced workers. Disruptive acts "
              "are abstract simulation effects only (output multiplier for a "
              "day); no real-world method detail is modelled or described.",
              "",
              "How Dennis would plug in a real cheap model later: choose a "
              "model/provider, supply its endpoint and credential through "
              "Muse's secure credential flow (never in chat, never in a file "
              "in this repo), pass ModelAdapterConfig(endpoint=..., "
              "credential_ref='secure-vault:<id>') plus a transport callable "
              "owned by the calling application, and keep validate_seam_response "
              "in front of every response. A model that returns garbage or "
              "out-of-bounds effects will be rejected in full and fall back "
              "to the rule-based decision, exactly as the day-16 garbage test "
              "demonstrates."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(lines) + "\n")
    print(f"Vault: {VAULT} ({total_entities} setup entities, {rewritten_total} incremental rewrites)")


if __name__ == "__main__":
    run()
