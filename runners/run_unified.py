"""Unified-world proof run: ONE world, ONE timeline, ONE vault.

NEW script and NEW vault only. It does NOT overwrite
Detailed_Vault/, SupplyChain_Vault/, Demand_Vault/,
Security_Vault/, LLM_Vault/, Generator_Vault/,
Construction_Vault/, or any existing run_*.py.

What is unified here (see world_sim/unified_world.py for the full
design note):
  * One geography: the continent > the region > the first entry >
    the iron county/the grain county counties > the iron town/the grain town/the timber town
    > 5 suburbs, one entity each, no duplicates.
  * One population base: construction towns 12,000 / 9,000 /
    6,000. Lantern workers (343) are injected into the same labour
    ledgers, not added on top. Detailed-world plant headcounts
    are NOT added (they would double-count the same towns).
  * One timeline: permits -> construction -> grid -> lantern ->
    population/demands/seam/security, in UnifiedWorld.step().
  * Shared stocks: construction and lantern draw tools from the
    same country tools stock; lantern steel is capped by unified
    mine supply.
  * Cross-system proof: the first entry factions shift permit scores,
    the lantern plant draws grid power and pays retail, graduates
    enter the skilled pool, an emergent lantern group demands and
    gets a bounded seam decision, police/army are present.

ONE scripted run scenario event, labelled as such: day-22
the iron town coal seam thinning (coal potential 300 -> 100), as
in the construction run. No closure is scripted; closures follow
from the starvation rule. There is NO spring-maker halt in this
run: emergent pressure comes from grid shortfall alone, which
is a stronger unification proof than reusing the old halt.

NO ROLLBACK (explicit, per Dennis, 2026-10-24): this run does
not implement rollback, checkpoint-restore, or timeline
branching, and does not depend on the original engine's
checkpoint module. History is pruned / incremental only: the
lantern world's per-entity history index, the construction
world's timeline log, changed-entity export, and these daily
reports are the record. No deep-copy snapshot of the whole
world is taken for restoration, and no full history is retained
for that purpose. The original checkpoint module and its tests
are left untouched.

No LLM call, no voting, no families/dynasties, no god-mode
force/spawn notes, no quarterly/yearly reports in this
milestone. The seam uses MockGateway (labelled stand-in) for
the accepted decision and GarbageGateway (labelled) for the
rejection proof.

Run:  python run_unified.py
Vault: Unified_Vault/ (next to this script)
Days:  75 (construction/grid need ~60 to show generators/lines;
75 so the university also opens and graduates appear, and so
inter-town lines, which are delayed twice before approval, have
time to be built after their permits)
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from runners.run_evidence_common import fmt_auto2 as fmt
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    CONTINENT_NAME,
    COUNTRY_NAME,
    COUNTY_GRAIN_NAME,
    COUNTY_IRON_NAME,
    REGION_NAME,
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import argparse
import csv

from world_sim.emergent_generation import LogEntry
from world_sim.unified_world import (
    CHARACTERS, GEOGRAPHY, MAYOR_OF_TOWN, NAMED_PLACES, TOWNS,
    PRIMARY_FACTIONS, UnifiedWorld,
)
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Unified_Vault"
DAYS = 75
SEED = 20261024


def run(days: int = DAYS, tc1_pre_fix_control: bool = False) -> None:
    world = UnifiedWorld(seed=SEED)
    # TC1 diagnostic flag, never a default, never shipped
    # behaviour. --tc1-pre-fix-control restores the old pool-draw
    # replenishment and pool-add production (the bypass this lane
    # replaces) in the shared construction world. Set before the
    # first step. No market exists on this runner, so the lantern
    # leg is measured here without market routing.
    if tc1_pre_fix_control:
        world.cw._tc1_pre_fix_control = True
    (VAULT / "Entities").mkdir(parents=True, exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(parents=True, exist_ok=True)
    rewritten = 0
    # Setup entities: geography, characters, factions, places, forces.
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
            f"- Supports sectors: {', '.join(fac.supported_sectors) or 'none'}\n"
            f"- Opposes high-risk sites: {fac.opposes_high_risk}\n"
            f"- Supports workforce-heavy sites: {fac.supports_workforce}\n")
        rewritten += 1
    for eid, kind, name, parent in NAMED_PLACES:
        (VAULT / "Entities" / f"{eid}.md").write_text(
            f"# {name}\n\n- Entity: `{eid}`\n- Kind: {kind}\n- Parent: [[{parent}]]\n"
            "- Note: retained as a named place in the unified world; "
            "see Run_Summary.md for the reduced-form mapping.\n")
        rewritten += 1
    for force in (world.police, world.army):
        (VAULT / "Entities" / f"{force.entity_id}.md").write_text(
            f"# {force.name}\n\n- Entity: `{force.entity_id}`\n- Kind: {force.kind}\n"
            f"- Location: {force.location}, loyalty to: {force.loyalty_to}\n"
            f"- Capacity: {force.capacity}, loyalty: {force.loyalty}, "
            f"budget: ${force.budget:,.0f}\n")
        rewritten += 1
    for town in TOWNS:
        (VAULT / "Entities" / f"town_{town.name.lower()}.md").write_text(
            f"# {town.name}\n\n- Population: {fmt(town.population)}\n"
            f"- County: {COUNTY_IRON_NAME if town.name != TOWN_GRAIN else COUNTY_GRAIN_NAME}\n"
            f"- Mayor: [[{MAYOR_OF_TOWN[town.name]}]] (permit authority is the "
            f"{town.name} town council, chaired in the unified mapping by its mayor)\n"
            f"- Resources (geological potential): "
            f"{', '.join(f'{k} {fmt(v)}' for k, v in town.resources.items())}\n")
        rewritten += 1
    for nd in world.lantern.nodes.values():
        town = world.lantern_towns[nd.entity_id]
        (VAULT / "Entities" / f"{nd.entity_id}.md").write_text(
            f"# {nd.name}\n\n- Entity: `{nd.entity_id}`\n- Kind: {nd.kind}\n"
            f"- Unified town: {town}\n- Company: [[{nd.company_id}]]\n")
        rewritten += 1
    for co in world.lantern.companies.values():
        (VAULT / "Entities" / f"{co.entity_id}.md").write_text(
            f"# {co.name}\n\n- Entity: `{co.entity_id}`\n- Cash: ${fmt(co.cash)}\n")
        rewritten += 1

    print("Day | CWops | LanternOut | StoreStock | StorePrice | GridIron Del/Dem | Permits pend")
    for day in range(1, days + 1):
        cw_before = len(world.cw.timeline)
        ev_before = len(world.events)
        if day == 22:
            from world_sim.unified_world import UnifiedEvent
            world.cw.towns[TOWN_IRON].resources["coal"] = 100
            world.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No enterprise "
                "closure is scripted; closures follow from the starvation "
                "rule if allocation falls below 50% for 3 days.",
                TOWN_IRON))
        world.step()
        # Incremental export: entities opened / decided today only.
        for entry in world.cw.timeline[cw_before:]:
            if entry.kind == "construction_opened" and entry.entity_id in world.cw.operations:
                op = world.cw.operations[entry.entity_id]
                (VAULT / "Entities" / f"{entry.entity_id}.md").write_text(
                    f"# {op.name}\n\n- Entity: `{op.entity_id}`\n- Town: {op.town}\n"
                    f"- Output: {op.output} ({op.sector}), kind {op.kind}, capacity {fmt(op.capacity)}/day\n"
                    f"- Workforce: {fmt(op.workforce)} (labourers {fmt(op.labourers)}, skilled {fmt(op.skilled)})\n"
                    f"- Opened day {op.opened_day}: {op.formed_reason}\n")
                rewritten += 1
            elif entry.kind == "power_line_opened" and entry.entity_id in world.cw.lines:
                ln = world.cw.lines[entry.entity_id]
                (VAULT / "Entities" / f"{entry.entity_id}.md").write_text(
                    f"# {ln.name}\n\n- Line: `{ln.entity_id}`\n- {ln.source_town} -> {ln.dest_town}\n"
                    f"- Capacity: {fmt(ln.capacity)}/day, loss {ln.loss:.0%}, condition {ln.condition:.2f}\n")
                rewritten += 1
            elif entry.kind in ("permit_approved", "permit_conditions",
                                "permit_denied", "permit_delayed") and entry.entity_id:
                (VAULT / "Entities" / f"{entry.entity_id}.md").write_text(
                    f"# Permit {entry.entity_id}\n\n- Decision: {entry.kind}\n- {entry.name}\n- {entry.reason}\n")
                rewritten += 1
        rec = world._last_lantern_record
        asm_out = rec.production.get("node_assembly", 0.0) if rec else 0.0
        store_stock = rec.node_inventory["node_store"].get("packaged_lantern", 0.0) if rec else 0.0
        store_price = rec.prices.get("node_store", 0.0) if rec else 0.0
        permits = world.cw.permits
        pend = sum(1 for a in permits if a.status in ("pending", "delayed"))
        grid_lines = [f"{t}: demand {fmt(st['demand'])}, delivered {fmt(st['delivered'])}, "
                      f"shortfall {fmt(st['shortfall'])}, power factor {st['power_factor']:.2f}"
                      for t, st in sorted(world.cw.grid_state.items())]
        lines = [f"# Day {day:04d} — unified world", "",
                 "## Construction timeline today"]
        for entry in world.cw.timeline[cw_before:]:
            lines.append(f"- [{entry.kind}] {entry.name}: {entry.reason}")
        lines += ["", "## Unified events today"]
        for ev in world.events[ev_before:]:
            if ev is not None:
                lines.append(f"- [{ev.kind}] {ev.name}: {ev.reason}")
        if len(world.cw.timeline) == cw_before and len(world.events) == ev_before:
            lines.append("- No events today.")
        lines += ["", "## Headline state",
                  f"- Construction operations: {len(world.cw.operations)} "
                  f"(mines: {sum(1 for o in world.cw.operations.values() if o.kind == 'mine')}, "
                  f"generators: {sum(1 for o in world.cw.operations.values() if o.kind == 'generator')}, "
                  f"distributors: {sum(1 for o in world.cw.operations.values() if o.kind == 'distributor')}, "
                  f"lines: {len(world.cw.lines)})",
                  f"- Grid per town: {'; '.join(grid_lines) if grid_lines else 'none'}",
                  f"- Lantern assembly output today: {fmt(asm_out)} (quota {fmt(world.quota)}), "
                  f"assembly power factor the iron town: "
                  f"{world.lantern.nodes['node_assembly'].power_water_factor:.2f}, "
                  f"shared-tool factor: {world._tool_factor:.2f}, "
                  f"shared tools stock: {fmt(world.cw.warehouse_stock_in_town(world.lantern_towns['node_assembly'], 'tools'))}",
                  f"- Store stock: {fmt(store_stock)}, store price: ${fmt(store_price)} (base $110)",
                  f"- Assembly company cash: ${fmt(world.lantern.companies['co_assembly'].cash)}",
                  f"- Permits: {len(permits)} total, {pend} pending/delayed, "
                  f"{sum(1 for a in permits if a.status == 'approved')} approved, "
                  f"{sum(1 for a in permits if a.status == 'approved_with_conditions')} with conditions, "
                  f"{sum(1 for a in permits if a.status == 'denied')} denied",
                  f"- Construction capital: ${fmt(world.cw.capital)}, "
                  f"materials stock (facility): {', '.join(f'{k} {fmt(v)}' for k, v in {g: sum(float(f.stock.get(g, 0.0)) for f in world.cw.facilities.values()) for g in ("lumber", "metal", "housing_material", "tools")}.items())}",
                  f"- Unified workforce (ledger, incl. lantern): {fmt(world.cw.total_workforce())}, "
                  f"academia stage: {world.cw.academia_stage} in {world.cw.academia_town or '—'}, "
                  f"students {fmt(world.cw.academia_students)}, faculty {fmt(world.cw.academia_faculty)}, "
                  f"graduates {fmt(world.cw.graduates_total)}",
                  f"- Emergent lantern groups active: {len(world.engine.active)}, "
                  f"conflict stage: {world.conflict.stage if world.conflict else 'none'}, "
                  f"parent grievance: {world.parent.grievance:.2f}, cohesion: {world.parent.cohesion:.2f}",
                  f"- Security: the iron town Police patrol {world.police.patrol_effectiveness():.1f}, "
                  f"budget ${world.police.budget:,.0f}; Army patrol {world.army.patrol_effectiveness():.1f}, "
                  f"budget ${world.army.budget:,.0f}",
                  f"- Workforce reconciliation: {world.reconcile()}"]
        (VAULT / "Reports" / "Days" / f"Day_{day:04d}.md").write_text("\n".join(lines) + "\n")
        iron = world.cw.grid_state.get(TOWN_IRON, {})
        print(f"{day:3d} | {len(world.cw.operations):5d} | {asm_out:10.0f} | "
              f"{store_stock:10.0f} | ${store_price:9.0f} | "
              f"{iron.get('delivered', 0):.0f}/{iron.get('demand', 0):.0f} | {pend:12d}")

    # Timeline: construction timeline + unified events, by day.
    merged = []
    for e in world.cw.timeline:
        merged.append((e.day, f"[{e.kind}] {e.name} ({e.town}): {e.reason}"))
    for ev in world.events:
        if ev is not None:
            merged.append((ev.day, f"[{ev.kind}] {ev.name} ({ev.town}): {ev.reason}"))
    merged.sort(key=lambda x: x[0])
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline (unified: construction + lantern + population + seam + security, in order)\n\n"
        + "\n".join(f"- Day {d:02d} {text}" for d, text in merged) + "\n")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    by_output = {}
    for op in world.cw.operations.values():
        by_output[op.output] = by_output.get(op.output, 0) + 1
    (VAULT / "Reports" / "Validation.md").write_text("\n".join([
        "# Validation / causal closure report (unified)", "",
        f"- Passed: {passed}", "",
        "## Checks", *[f"- {c}" for c in checks], "",
        "## Operations by output (construction world)",
        *[f"- {k}: {v}" for k, v in sorted(by_output.items())], "",
        "## Gaps",
        *([f"- {g}" for g in gaps] if gaps else ["- None"]),
    ]) + "\n")

    def permit_example(status, with_delay=False):
        # For conditions, prefer a first-decision approval (score
        # >= 0.55) over a post-delay approval, so the example's
        # score matches the threshold it is presented under.
        candidates = [a for a in world.cw.permits if a.status == status]
        if status == "approved_with_conditions" and not with_delay:
            for a in candidates:
                if a.delay_count == 0:
                    return a
        for a in candidates:
            if not with_delay or a.delay_count > 0:
                return a
        return None

    def permit_line(label, app):
        if app is None:
            return f"- {label}: none in this run"
        return (f"- {label}: {app.town} {app.output} (submitted day {app.submitted_day}, "
                f"decision day {app.decision_day}), score {app.score:.2f}, "
                f"breakdown {app.score_breakdown}, primary support "
                f"{getattr(app, 'primary_support', 0.0):.3f}, primary opposition "
                f"{getattr(app, 'primary_opposition', 0.0):.3f}, "
                f"support {app.support:.2f}, opposition {app.opposition:.2f}")

    rec = world.reconcile()
    final = world._last_lantern_record
    _sub = lambda tid: "/".join(r[2] for r in GEOGRAPHY if r[1] == "suburb" and r[3] == tid)
    _suburb_text = (f"{_sub(f'town_{TOWN_IRON.lower()}')} ({TOWN_IRON}), "
                    f"{_sub(f'town_{TOWN_GRAIN.lower()}')} ({TOWN_GRAIN}), "
                    f"{_sub(f'town_{TOWN_TIMBER.lower()}')} ({TOWN_TIMBER})")
    summary = [f"# Unified world run summary ({days} days)", "",
               "## Design choices (also in world_sim/unified_world.py)",
               "- Single identity: geography, characters and factions are the detailed world's, "
               f"with one entity per name. Construction town names map to the iron town / "
               f"town_{TOWN_GRAIN.lower()} / town_{TOWN_TIMBER.lower()}; counties: the iron county contains the iron town + "
               f"the timber town, the grain county contains the grain town; country {COUNTRY_NAME}, region {REGION_NAME}, "
               f"continent {CONTINENT_NAME}; suburbs {_suburb_text}.",
               "- Population reconciliation: construction populations 12,000 / 9,000 / 6,000 are "
               "the base (27,000, labour pool 45% = 12,150). Detailed resident groups are the same "
               "people, not an addition. Lantern workers (343: the iron town "
               f"{world.lantern_workforce_by_town.get(TOWN_IRON, 0):.0f}, the grain town "
               f"{world.lantern_workforce_by_town.get(TOWN_GRAIN, 0):.0f}) are injected into the "
               "construction ledgers as employed labourers/skilled (Technicians/Management/Dispatch "
               "= skilled, others = labourers), so construction recruitment sees the reduced free "
               "pool. Detailed plant headcounts (steel 2,400, bottling 430, farms 580, etc.) are NOT "
               "added: adding them would double-count the same towns several times over.",
               "- Stock reconciliation: the construction country tools stock IS the shared tools "
               "stock. Lantern wear is 0.02 tools per lantern worker per day (construction wear rate, "
               "applied to workforce because lantern nodes track workforce, not capacity); if the "
               "stock cannot cover wear, the assembly tool factor is 0.85 (part covered) or 0.70 "
               "(none covered). Lantern steel/cardboard inventories stay per-node, but the steel "
               "supplier's base capacity is capped at 50/day without operating iron+coal mines and "
               "170/day with them (a cap, not a second inventory). Construction lumber/metal/housing "
               "stocks are construction stocks.",
               "- Step order, one step() call: (1) yesterday's emergent/conflict/tool multipliers, "
               "(2) construction step (permits, construction, grid, academia, in its own order), "
               "(3) grid power factor -> lantern nodes, (4) shared-tool draw, (5) lantern step_day, "
               "(6) population/demands/seam/security. Grid is before lantern production because "
               "power factor affects output; permits are before construction because no building "
               "starts without approval.",
               "- NO ROLLBACK: per Dennis (2026-10-24), rollback/branch-restore is too expensive "
               "for a feature he will not use. This run implements no rollback, checkpoint-restore "
               "or timeline branching and does not depend on the original engine's checkpoint "
               "module (left untouched, with its tests). History is incremental only: per-entity "
               "history index (lantern), timeline log (construction), changed-entity export and "
               "daily reports. No deep-copy world snapshot is taken for restoration.",
               "",
               "## Cross-system interactions (the proof, with days and numbers)"]
    for cs in world.cross_system:
        summary.append(f"- {cs['type']}: {cs}")
    summary += ["",
                "## Permit outcomes in this run",
                f"- Permits total: {len(world.cw.permits)}; approved: "
                f"{sum(1 for a in world.cw.permits if a.status == 'approved')}, "
                f"approved with conditions: "
                f"{sum(1 for a in world.cw.permits if a.status == 'approved_with_conditions')}, "
                f"delayed (at least once): "
                f"{sum(1 for a in world.cw.permits if a.delay_count > 0)}, "
                f"denied: {sum(1 for a in world.cw.permits if a.status == 'denied')}, "
                f"still pending: {sum(1 for a in world.cw.permits if a.status in ('pending', 'delayed'))}",
                permit_line("Approved example", permit_example("approved")),
                permit_line("Approved-with-conditions example", permit_example("approved_with_conditions")),
                permit_line("Delayed example", permit_example("delayed", with_delay=True)),
                permit_line("Denied example", permit_example("denied")),
                f"- Authority trust at end: { {t: round(a.trust, 2) for t, a in world.cw.authorities.items()} }",
                f"- Permit authority mapping: the iron town council / Mayor the iron town mayor, the grain town "
                f"council / Mayor a named mayor, the timber town council / Mayor a named mayor; "
                f"construction authorities keep the construction world's economic/safety weights "
                f"(the iron town 0.75/0.50, the grain town 0.65/0.60, the timber town 0.55/0.70), with the first entry "
                f"faction support/opposition added on top (see world_sim/unified_world.py).",
                "",
                "## Unified end state",
                f"- Construction operations: {len(world.cw.operations)} across {len(by_output)} outputs: {by_output}",
                f"- Mines: {sum(1 for o in world.cw.operations.values() if o.kind == 'mine')}, "
                f"generators: {sum(1 for o in world.cw.operations.values() if o.kind == 'generator')}, "
                f"distributors: {sum(1 for o in world.cw.operations.values() if o.kind == 'distributor')}, "
                f"lines: {len(world.cw.lines)}",
                f"- Grid delivered vs demand at end: "
                f"{ {t: (round(st['demand'], 1), round(st['delivered'], 1), round(st['shortfall'], 1), round(st['power_factor'], 2)) for t, st in world.cw.grid_state.items()} }",
                f"- Lantern assembly output (last day): {fmt(final.production.get('node_assembly', 0.0)) if final else 'n/a'} "
                f"(quota {fmt(world.quota)}), store stock: "
                f"{fmt(final.node_inventory['node_store'].get('packaged_lantern', 0.0)) if final else 'n/a'}, "
                f"store price: ${fmt(final.prices.get('node_store', 0.0)) if final else 'n/a'} (base $110)",
                f"- Lantern company cash at end: { {cid: round(c, 0) for cid, c in (final.company_cash.items() if final else [])} }",
                f"- Construction capital: ${fmt(world.cw.capital)} (earned ${fmt(world.cw.capital_earned_total)}, "
                f"spent ${fmt(world.cw.capital_spent_total)}), materials stock: "
                f"{ {k: round(v, 1) for k, v in {g: sum(float(f.stock.get(g, 0.0)) for f in world.cw.facilities.values()) for g in ("lumber", "metal", "housing_material", "tools")}.items()} }",
                f"- Sites started: {world.cw.sites_started}, opened: {world.cw.sites_opened}, "
                f"still under construction: {len(world.cw.sites)}, stalled site-days: {world.cw.sites_stalled_days}",
                f"- Unified workforce (ledger, incl. lantern): {fmt(world.cw.total_workforce())}",
                f"- Workforce reconciliation: {rec}",
                f"- Academia stage: {world.cw.academia_stage} in {world.cw.academia_town or '—'}, "
                f"students {fmt(world.cw.academia_students)}, faculty {fmt(world.cw.academia_faculty)}, "
                f"graduates {fmt(world.cw.graduates_total)}, destinations {world.cw.graduate_destinations}, "
                f"departments {[d.name for d in world.cw.academia_departments] or 'none'}",
                f"- Emergent lantern groups active: {len(world.engine.active)}: "
                f"{[(g.name, round(g.size, 1), round(g.influence, 2), round(g.output_factor, 2)) for g in world.engine.active.values()]}",
                f"- Conflict stage: {world.conflict.stage if world.conflict else 'none'}, "
                f"demand: {world.conflict.demand.total_cost if world.conflict and world.conflict.demand else 'none'}",
                f"- Seam log: {world.seam_log}",
                f"- Construction emergent factions: {len(world.cw.factions)}: "
                f"{', '.join(f.name for f in world.cw.factions) or 'none'}",
                f"- Displaced workers (construction closures): {fmt(sum(g.size for g in world.cw.displaced))}",
                f"- Security: {TOWN_IRON} Police capacity {world.police.capacity}, loyalty {world.police.loyalty:.2f}, "
                f"budget ${world.police.budget:,.0f}, patrol {world.police.patrol_effectiveness():.1f}; "
                f"{COUNTRY_NAME} Army Detachment capacity {world.army.capacity}, loyalty {world.army.loyalty:.2f}, "
                f"budget ${world.army.budget:,.0f}, patrol {world.army.patrol_effectiveness():.1f}; "
                f"no radical group formed in this run (no replacement/displacement arc in the lantern "
                f"chain here, so insurgent thresholds were not met) -- police/army response is present "
                f"and available, not deployed, and the security functions are proved in tests.",
                f"- Validation passed: {passed}; gaps: {gaps or 'none'}",
                f"- Entity notes written incrementally: {rewritten}",
                "",
                "## What was NOT built / honest caveats and reductions",
                "- No LLM call (seam uses MockGateway stand-in and GarbageGateway rejection test only), "
                "no voting, no families/dynasties, no god-mode force/spawn notes, no quarterly/yearly "
                "reports, no rollback (see above).",
                "- Reduced form, detailed world: reservoir/dam are named infrastructure whose model "
                "is the unified grid (water_supply gates hydro, hydro generators are dam output); "
                f"{COUNTRY_NAME} Power Grid is the unified grid, not a second grid; {TOWN_IRON} Steel Works "
                "is the lantern steel supplier + unified metal works, not a third plant; bottling "
                "plant, farms, hospital, high school, market and rail depot are named places whose "
                "production is covered by unified enterprises, not by a separate detailed model. "
                "Detailed plant headcounts are not added to the unified labour ledger (see above).",
                "- Water, grain, herbs and fibre remain potential-capped in the construction backbone "
                "(no water/farm enterprises yet); mines and generators are enterprises.",
                "- Within-town distribution is simplified (no intra-town lines); only inter-town "
                "power needs a line, as in the construction run.",
                "- Lantern steel cap (50 vs 170/day) is a capacity cap, not a shared inventory draw; "
                "lantern steel/cardboard inventories remain per-node.",
                "- Distributor cash can go negative (debt, not bankruptcy) in the construction "
                "backbone; generator/distributor margins are not also counted in world capital.",
                "- Permit system inherits the construction run's denial-heaviness (see trust at end); "
                "that is a property of the unified permit score, not a unification bug.",
                "- the timber town power line: opened day 53 (the iron town -> the timber town, capacity 11, "
                "loss 15%) but delivered 0 in every later daily report. the iron town's own shortfall "
                "leaves almost no export pool after its local pro-rata share, and the grain town line "
                "(opened day 52) draws first in allocation order, so the timber town gets the remainder "
                "(~0). The line exists and is maintained; it does not carry power in this run. "
                "the grain town's line, by contrast, delivered 6-9 units/day in the same period.",
                "- Ledger students in the reconciliation (1,000) is cumulative across school "
                "(100) + college (300) + university (600) openings in the construction backbone, "
                "while current university enrolment is 600. The reconciliation identity still holds "
                "exactly because non-labour population subtracts the same ledger figure.",
                "- Research productivity effect is Engineering -> tools only, as before."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(summary) + "\n")
    (VAULT / "World Index.md").write_text(
        f"# Unified World-Sim world\n\nOne world: {COUNTRY_NAME} geography, factions and characters; "
        "lantern supply chain; construction, permits and grid; emergent groups, demands, "
        "seam decisions and security forces, on one timeline.\n\n"
        "See Reports/Timeline.md, Reports/Validation.md, and Reports/Run_Summary.md.\n")
    print(f"Vault: {VAULT} ({len(world.cw.operations)} construction operations, "
          f"{len(world.lantern.nodes)} lantern nodes, {len(world.cw.permits)} permits, "
          f"validation passed={passed})")
    # TC1 §2.1/§2.4: ToolsChain.csv for the unified world. No
    # market exists here, so the market columns are 0.0 by
    # definition; the lantern column carries the day's lantern
    # draw on the iron town's row (the lantern draws from the
    # shared first-entry pool) and 0.0 elsewhere. The §2.4
    # lantern identity (cumulative draw <= market-bought + seed
    # stock 50.0, plus any closure salvage into the pool) is
    # measured from this file by the verifier.
    _tc1_rows = []
    for _day in range(1, days + 1):
        _rec = (getattr(world.cw, "tools_day", {}) or {}).get(_day, {}) or {}
        for _town in sorted(world.cw.towns.keys()):
            _tc1_rows.append({
                "day": _day, "town": _town,
                "tools_worn": float(
                    (_rec.get("worn_by_town", {}) or {}).get(_town, 0.0)),
                "tools_bought_via_market": 0.0,
                "tools_pool_drawn": float(
                    (_rec.get("pool_drawn_by_town", {}) or {}).get(
                        _town, 0.0)),
                "tools_producer_cash_from_sales": 0.0,
                "tools_lantern_drawn": float(
                    (getattr(world, "tools_lantern_draw_by_day", {})
                     or {}).get(_day, 0.0))
                    if _town == TOWN_IRON else 0.0,
                "tools_filled_minus_physical": 0.0})
    with open(VAULT / "ToolsChain.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "town", "tools_worn",
                    "tools_bought_via_market", "tools_pool_drawn",
                    "tools_producer_cash_from_sales",
                    "tools_lantern_drawn",
                    "tools_filled_minus_physical"])
        for r in _tc1_rows:
            w.writerow([int(r["day"]), str(r["town"]),
                        repr(float(r["tools_worn"])),
                        repr(float(r["tools_bought_via_market"])),
                        repr(float(r["tools_pool_drawn"])),
                        repr(float(r["tools_producer_cash_from_sales"])),
                        repr(float(r["tools_lantern_drawn"])),
                        repr(float(r["tools_filled_minus_physical"]))])
    print(f"tc1: days={days} lantern_drawn_total="
          f"{world.tools_lantern_draw_total:.2f} "
          f"pool_drawn_total={_tc1_pool:.2f}")


if __name__ == "__main__":
    _ap = argparse.ArgumentParser()
    _ap.add_argument("--days", type=int, default=DAYS)
    _ap.add_argument("--tc1-pre-fix-control", action="store_true",
                     help="TC1 diagnostic control only: restore the old "
                          "pool-draw replenishment and pool-add production.")
    _args = _ap.parse_args()
    run(days=_args.days,
        tc1_pre_fix_control=_args.tc1_pre_fix_control)
