"""Supply-chain core, proved with one complete chain. NEW script and
NEW vault only. It does not touch Detailed_Vault/, vault/,
Vespera_Vault/, run_legacy_detailed_world.py, run_legacy_demo.py, or
run_demo_weather_vault.py, and it does NOT call
LegacyDemoOrchestrator.sync_to_obsidian() (full-vault rewrite every day).

Product (chosen for this run; the stapler was only an example):
the regional Field Lantern, a portable lantern assembled from a
housing, a switch spring, and fasteners, packed in a cardboard box.

Chain, upstream first:
  Steel Supplier -> Housing Maker, Spring Maker, Fastener Maker
  Cardboard Supplier -> Packaging Company (boxes)
  Housing + Spring + Fasteners + Boxes -> Assembly Plant
  Assembly Plant -> Distribution Centre -> General Store

Every productive node has its own workforce population group(s),
tied to the node with an employed_by relationship. A subgroup_of
relationship type exists in the core as a hook for a future split
of a workforce group; no subgroup, union, ethnic-community, voting
or LLM system is built here.

Disruption (emergence, not a scripted percentage): the Spring Maker
is halted on days 5-6 only. Nothing else is scripted: assembly
output, distributor stock, store stock and store price must all move
because of inventory arithmetic and transport lead times.

Emergent groups (same milestone, world_sim/population_groups.py):
management pushes Assembly Plant workers to meet the 55-lantern
daily quota. When assembly output falls short of quota, Assembly
Labourers' grievance rises and cohesion rises with consecutive
shortfall days. If grievance/cohesion/size cross the engine's
documented thresholds, a subgroup spawns -- its name generated from
parent + condition tags + location, never from a fixed list -- and
it slows assembly output and raises its wage demand from the next
day. No "create Union Y on day X" event exists anywhere in this
script; formation is purely the threshold rule firing.

Run:  python run_supply_chain.py
Vault: SupplyChain_Vault/ (next to this script)
Days:  12 (baseline, disruption, lagged recovery)
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    REGION_NAME,
    TOWN_GRAIN,
    TOWN_IRON,
)

from pathlib import Path

from world_sim.population_groups import EmergentGroupEngine, PopulationGroup
from world_sim.supply_chain import (
    Company, Inventory, Node, Recipe, SupplyChainWorld, TransportLink,
    WorkforceGroup,
)

VAULT = VAULTS_ROOT / "SupplyChain_Vault"
DAYS = 12
HALT_DAYS = {5, 6}
HALT_NODE = "node_spring"


def inv(stock, cap):
    return Inventory(dict(stock), dict(cap))


def node(eid, name, kind, company, inventory, recipe=None, base=0.0,
         required=0.0, **kw):
    return Node(eid, name, kind, company, inventory, recipe, base, required, **kw)


def build_world() -> SupplyChainWorld:
    companies = [
        Company("co_steel", f"{TOWN_IRON} Steel Supply", 500000.0),
        Company("co_cardboard", f"{REGION_NAME} Cardboard Supply", 500000.0),
        Company("co_housing", f"{TOWN_IRON} Housing Works", 500000.0),
        Company("co_spring", f"{REGION_NAME} Spring Works", 500000.0),
        Company("co_fastener", f"{TOWN_IRON} Fastener Works", 500000.0),
        Company("co_packaging", f"{REGION_NAME} Packaging Company", 500000.0),
        Company("co_assembly", f"{TOWN_IRON} Assembly Plant", 500000.0),
        Company("co_distribution", f"{REGION_NAME} Distribution", 500000.0),
        Company("co_store", f"{TOWN_GRAIN} General Store", 500000.0),
    ]
    nodes = [
        node("node_steel", "Steel Supplier", "raw_supplier", "co_steel",
             inv({"steel_stock": 400.0}, {"steel_stock": 1000.0}),
             Recipe({}, "steel_stock", 1.0), base=170.0, required=40.0),
        node("node_cardboard", "Cardboard Supplier", "raw_supplier", "co_cardboard",
             inv({"cardboard": 200.0}, {"cardboard": 1000.0}),
             Recipe({}, "cardboard", 1.0), base=60.0, required=16.0),
        node("node_housing", "Housing Maker", "producer", "co_housing",
             inv({"steel_stock": 110.0, "housing": 0.0},
                 {"steel_stock": 500.0, "housing": 500.0}),
             Recipe({"steel_stock": 1.0}, "housing", 1.0), base=55.0, required=52.0),
        node("node_spring", "Spring Maker", "producer", "co_spring",
             inv({"steel_stock": 110.0, "spring": 0.0},
                 {"steel_stock": 500.0, "spring": 500.0}),
             Recipe({"steel_stock": 1.0}, "spring", 1.0), base=55.0, required=43.0),
        node("node_fastener", "Fastener Maker", "producer", "co_fastener",
             inv({"steel_stock": 110.0, "fastener": 0.0},
                 {"steel_stock": 500.0, "fastener": 2000.0}),
             Recipe({"steel_stock": 1.0}, "fastener", 4.0), base=55.0, required=39.0),
        node("node_packaging", "Packaging Company", "packaging", "co_packaging",
             inv({"cardboard": 110.0, "box": 0.0},
                 {"cardboard": 500.0, "box": 500.0}),
             Recipe({"cardboard": 1.0}, "box", 1.0), base=55.0, required=34.0),
        node("node_assembly", "Assembly Plant", "assembly", "co_assembly",
             inv({"housing": 110.0, "spring": 80.0, "fastener": 440.0,
                  "box": 110.0, "packaged_lantern": 0.0},
                 {"housing": 500.0, "spring": 500.0, "fastener": 2000.0,
                  "box": 500.0, "packaged_lantern": 500.0}),
             Recipe({"housing": 1.0, "spring": 1.0, "fastener": 4.0, "box": 1.0},
                    "packaged_lantern", 1.0), base=55.0, required=69.0),
        node("node_distribution", "Distribution Centre", "distribution", "co_distribution",
             inv({"packaged_lantern": 80.0}, {"packaged_lantern": 600.0})),
        node("node_store", "General Store", "store", "co_store",
             inv({"packaged_lantern": 120.0}, {"packaged_lantern": 600.0}),
             base_price=110.0, demand_per_day=50.0, price_reference_stock=80.0),
    ]

    # Workforce groups: every productive node gets its own group(s).
    # wage_per_day is in simulation dollars; transfer prices below are
    # set so each step roughly covers wages plus input costs.
    groups = []

    def w(eid, name, node_id, workers, wage):
        groups.append(WorkforceGroup(eid, name, node_id, float(workers), float(wage)))

    w("pop_steel_labourers", "Steel Labourers", "node_steel", 30, 10)
    w("pop_steel_technicians", "Steel Technicians", "node_steel", 7, 14)
    w("pop_steel_management", "Steel Management", "node_steel", 3, 18)
    w("pop_cardboard_labourers", "Cardboard Labourers", "node_cardboard", 14, 10)
    w("pop_cardboard_management", "Cardboard Management", "node_cardboard", 2, 18)
    w("pop_housing_labourers", "Housing Labourers", "node_housing", 36, 10)
    w("pop_housing_technicians", "Housing Technicians", "node_housing", 12, 14)
    w("pop_housing_management", "Housing Management", "node_housing", 4, 18)
    w("pop_spring_labourers", "Spring Labourers", "node_spring", 30, 10)
    w("pop_spring_technicians", "Spring Technicians", "node_spring", 10, 14)
    w("pop_spring_management", "Spring Management", "node_spring", 3, 18)
    w("pop_fastener_labourers", "Fastener Labourers", "node_fastener", 28, 10)
    w("pop_fastener_technicians", "Fastener Technicians", "node_fastener", 8, 14)
    w("pop_fastener_management", "Fastener Management", "node_fastener", 3, 18)
    w("pop_packaging_labourers", "Packaging Labourers", "node_packaging", 24, 10)
    w("pop_packaging_technicians", "Packaging Technicians", "node_packaging", 8, 14)
    w("pop_packaging_management", "Packaging Management", "node_packaging", 2, 18)
    w("pop_assembly_workforce", "assembly workforce", "node_assembly", 48, 10)
    w("pop_assembly_technicians", "Assembly Technicians", "node_assembly", 16, 14)
    w("pop_assembly_management", "Assembly Management", "node_assembly", 5, 18)
    w("pop_dist_loaders", "Distribution Loaders", "node_distribution", 20, 10)
    w("pop_dist_drivers", "Distribution Drivers", "node_distribution", 12, 12)
    w("pop_dist_dispatch", "Distribution Dispatch", "node_distribution", 4, 18)
    w("pop_store_sales", "Store Sales Staff", "node_store", 12, 11)
    w("pop_store_management", "Store Management", "node_store", 2, 18)

    def link(eid, src, dst, item, cap, lead, price, target):
        return TransportLink(eid, src, dst, item, float(cap), int(lead),
                             float(price), float(target))

    links = [
        link("link_steel_housing", "node_steel", "node_housing", "steel_stock", 80, 1, 8, 220),
        link("link_steel_spring", "node_steel", "node_spring", "steel_stock", 80, 1, 8, 220),
        link("link_steel_fastener", "node_steel", "node_fastener", "steel_stock", 80, 1, 8, 220),
        link("link_cardboard_packaging", "node_cardboard", "node_packaging", "cardboard", 80, 1, 4, 220),
        link("link_housing_assembly", "node_housing", "node_assembly", "housing", 80, 1, 20, 165),
        link("link_spring_assembly", "node_spring", "node_assembly", "spring", 80, 1, 18, 165),
        link("link_fastener_assembly", "node_fastener", "node_assembly", "fastener", 320, 1, 4, 660),
        link("link_box_assembly", "node_packaging", "node_assembly", "box", 80, 1, 9, 165),
        link("link_assembly_distribution", "node_assembly", "node_distribution", "packaged_lantern", 80, 1, 80, 150),
        link("link_distribution_store", "node_distribution", "node_store", "packaged_lantern", 70, 2, 90, 200),
    ]
    return SupplyChainWorld(nodes, companies, groups, links)


# ---------------------------------------------------------------- vault
def fmt(x):
    return f"{x:,.2f}" if abs(x - round(x)) > 0.01 else f"{x:,.0f}"


def node_note(world: SupplyChainWorld, nd: Node, engine=None) -> str:
    lines = [f"# {nd.name}", "", f"- Entity: `{nd.entity_id}`",
             f"- Kind: `{nd.kind}`",
             f"- Operated by: [[{nd.company_id}]]",
             f"- Location: the iron town, the first entry"]
    if nd.recipe is not None:
        ins = ", ".join(f"{q:g} x {item}" for item, q in nd.recipe.inputs.items()) or "none (raw production)"
        lines += ["", f"- Recipe: {ins} -> {nd.recipe.output_qty:g} x {nd.recipe.output_item}",
                  f"- Base capacity: {nd.base_capacity:g} batches/day",
                  f"- Required workforce: {nd.required_workers:g} workers",
                  f"- Power/water factor: {nd.power_water_factor}"]
    if nd.kind == "store":
        lines += ["", f"- Base price: ${nd.base_price:g}",
                  f"- Demand: {nd.demand_per_day:g} lanterns/day"]
    lines += ["", "## Inventory"]
    for item, qty in sorted(nd.inventory.snapshot().items()):
        cap = nd.inventory.capacity.get(item)
        lines.append(f"- {item}: {fmt(qty)}" + (f" / {fmt(cap)} capacity" if cap is not None else ""))
    lines += ["", "## Workforce (employed_by this node)"]
    for g in world.workforce:
        if g.node_id == nd.entity_id:
            lines.append(f"- [[{g.entity_id}]]: {g.workers:g} workers at ${g.wage_per_day:g}/day")
    if engine is not None:
        subs = [g for g in engine.active.values()
                if g.employer_node_id == nd.entity_id]
        if subs:
            lines += ["", "## Emergent subgroups (formed by threshold rule)"]
            for g in subs:
                lines.append(f"- [[{g.entity_id}]]: {g.name} ({g.size:.0f} members, "
                             f"influence {g.influence:.2f}, output factor {g.output_factor:.2f})")
    return "\n".join(lines) + "\n"


def company_note(world: SupplyChainWorld, co: Company) -> str:
    facility = next((n.name for n in world.nodes.values() if n.company_id == co.entity_id), "")
    return (f"# {co.name}\n\n- Entity: `{co.entity_id}`\n"
            f"- Facility: [[{facility}]]\n- Cash: ${fmt(co.cash)}\n")


def emergent_note(g) -> str:
    return (f"# {g.name}\n\n- Entity: `{g.entity_id}`\n"
            f"- Emergent subgroup of: [[{g.parent_ids[0]}]] (`subgroup_of`)\n"
            f"- Location: {g.location}\n"
            f"- Shared-condition tags: {', '.join(sorted(g.tags))}\n"
            f"- Members: {g.size:.0f}\n"
            f"- Grievance: {g.grievance:.2f}, cohesion: {g.cohesion:.2f}\n"
            f"- Influence (for management / officials / institutions later): {g.influence:.2f}\n"
            f"- Effect now: output factor {g.output_factor:.2f} on its employer's node, "
            f"wage demand x{g.wage_demand:.2f}\n"
            f"- Affiliations (overlapping membership allowed): {', '.join(g.affiliations)}\n"
            "\nFormed by the threshold rule in world_sim/population_groups.py, "
            "not by a scripted event and not from a fixed name list.\n")


def group_note(g: WorkforceGroup) -> str:
    return (f"# {g.name}\n\n- Entity: `{g.entity_id}`\n"
            f"- Employed by: [[{g.node_id}]] (`employed_by`)\n"
            f"- Workers: {g.workers:g}\n- Wage: ${g.wage_per_day:g}/day\n"
            "\nA future split of this group would link the new group with "
            "a `subgroup_of` relationship to this group. No such subgroup "
            "is created in this milestone.\n")


def write_all_entities(world: SupplyChainWorld) -> None:
    (VAULT / "Entities").mkdir(parents=True, exist_ok=True)
    for nd in world.nodes.values():
        (VAULT / "Entities" / f"{nd.entity_id}.md").write_text(node_note(world, nd))
    for co in world.companies.values():
        (VAULT / "Entities" / f"{co.entity_id}.md").write_text(company_note(world, co))
    for g in world.workforce:
        (VAULT / "Entities" / f"{g.entity_id}.md").write_text(group_note(g))
    (VAULT / "World Index.md").write_text(
        f"# {REGION_NAME} Field Lantern supply chain\n\n"
        "Chain: Steel Supplier -> Housing / Spring / Fastener Makers, "
        "Cardboard Supplier -> Packaging Company, all -> Assembly Plant "
        "-> Distribution Centre -> General Store.\n\n"
        "See Reports/Days/ for daily reports built from each day's delta.\n")
    rel_lines = ["# Relationships", ""]
    for g in world.workforce:
        rel_lines.append(f"- {g.entity_id} --employed_by--> {g.node_id}")
    for nd in world.nodes.values():
        rel_lines.append(f"- {nd.company_id} --owns--> {nd.entity_id}")
    for link in world.links:
        rel_lines.append(f"- {link.source_id} --ships_to--> {link.dest_id} ({link.item})")
    (VAULT / "Relationships.md").write_text("\n".join(rel_lines) + "\n")


def rewrite_changed(world: SupplyChainWorld, changed: list, engine=None) -> int:
    """Incremental export: rewrite ONLY entities that changed today."""
    count = 0
    for eid in changed:
        if eid in world.nodes:
            (VAULT / "Entities" / f"{eid}.md").write_text(
                node_note(world, world.nodes[eid], engine))
            count += 1
        elif eid in world.companies:
            (VAULT / "Entities" / f"{eid}.md").write_text(company_note(world, world.companies[eid]))
            count += 1
    return count


def daily_report(world: SupplyChainWorld, record, delta, pressure=None,
                 emergent_events=None) -> str:
    inv = record.node_inventory
    lines = [f"# Day {record.day:04d} — the region Field Lantern chain", ""]
    if record.notes:
        lines += [f"**Event:** {'; '.join(record.notes)}", ""]
    if pressure is not None:
        lines += ["## Workforce pressure & emergent groups",
                  "",
                  f"- Assembly quota: {pressure['quota']:.0f} lanterns, "
                  f"output: {pressure['output']:.0f}, "
                  f"shortfall: {pressure['shortfall']:.0%}",
                  f"- the assembly workforce grievance: {pressure['grievance']:.2f} "
                  f"(formation threshold 0.55), cohesion: {pressure['cohesion']:.2f} "
                  f"(minimum 0.60), consecutive shortfall days: {pressure['consecutive']}",
                  f"- Condition tags today: {', '.join(sorted(pressure['tags'])) or 'none'}",
                  ""]
        if emergent_events:
            for event in emergent_events:
                lines.append(f"- Emergent group: {event}")
        else:
            lines.append("- Emergent groups active: none")
        lines.append("")
    lines += ["## Headline numbers (end of day)", "",
              f"- Assembly spring stock: {fmt(inv['node_assembly'].get('spring', 0))}",
              f"- Assembly housing stock: {fmt(inv['node_assembly'].get('housing', 0))}",
              f"- Assembly fastener stock: {fmt(inv['node_assembly'].get('fastener', 0))}",
              f"- Assembly output today: {fmt(record.production.get('node_assembly', 0))} packaged lanterns",
              f"- Spring Maker output today: {fmt(record.production.get('node_spring', 0))} springs",
              f"- Distribution Centre stock: {fmt(inv['node_distribution'].get('packaged_lantern', 0))}",
              f"- Store stock: {fmt(inv['node_store'].get('packaged_lantern', 0))}",
              f"- Store sales today: {fmt(record.sales.get('node_store', 0))}",
              f"- Store price today: ${fmt(record.prices.get('node_store', 0))} (base $110)",
              f"- In transit: {sum(s.qty for s in world.in_transit):.0f} units",
              "", "## Production today"]
    for nid, qty in sorted(record.production.items()):
        lines.append(f"- {world.nodes[nid].name}: {fmt(qty)}")
    lines += ["", "## Changes today (from that day's delta only)"]
    for eid in sorted(delta):
        for change in delta[eid]:
            lines.append(f"- {eid}: {change.field} {fmt(change.old)} -> {fmt(change.new)} ({change.note})")
    lines += ["", "## Company cash (end of day)"]
    for cid, cash in sorted(record.company_cash.items()):
        lines.append(f"- {world.companies[cid].name}: ${fmt(cash)}")
    return "\n".join(lines) + "\n"


def run() -> None:
    world = build_world()
    write_all_entities(world)
    total_entities = len(world.nodes) + len(world.companies) + len(world.workforce)
    (VAULT / "Reports" / "Days").mkdir(parents=True, exist_ok=True)

    # --- Emergent-group pressure state (assembly workforce only) ---
    # This is a mechanism, not a scripted group: grievance moves only
    # with measured quota shortfall, and formation is the engine's
    # threshold rule. Thresholds: grievance >= 0.55, cohesion >= 0.60,
    # candidate size >= 20 (see world_sim/population_groups.py).
    engine = EmergentGroupEngine()
    parent = PopulationGroup(
        entity_id="pop_assembly_workforce", name="assembly workforce",
        size=48.0, grievance=0.35, cohesion=0.60, location=TOWN_IRON,
        employer_node_id="node_assembly",
        affiliations=["employed_by:node_assembly", f"resides_in:{TOWN_IRON}"])
    quota = 55.0
    consecutive = 0
    last_tags = set()
    emergent_log = []  # (day, description) for the summary

    print(f"Day | AsmSpring | AsmOut | DistStock | StoreStock | StorePrice | Emergent | Rewritten")
    rewritten_total = 0
    for day in range(1, DAYS + 1):
        # Apply last day's emergent effects before this day's production.
        for nd in world.nodes.values():
            nd.output_multiplier = 1.0
            nd.wage_multiplier = 1.0
        for group in engine.active.values():
            if group.employer_node_id in world.nodes:
                nd = world.nodes[group.employer_node_id]
                nd.output_multiplier *= group.output_factor
                nd.wage_multiplier *= group.wage_demand

        halted = {HALT_NODE} if day in HALT_DAYS else set()
        record = world.step_day(day, halted_ids=halted)

        # Quota pressure: grievance rises only with measured shortfall.
        output = record.production.get("node_assembly", 0.0)
        shortfall = max(0.0, (quota - output) / quota) if quota else 0.0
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
        # Evaluate with the last active condition tags when the current
        # day has none, so an existing group is still put through the
        # below-threshold shrink/dissolve path instead of being orphaned.
        if tags:
            last_tags = set(tags)
        tags_for_eval = set(tags) if tags else set(last_tags)
        before = {g.entity_id for g in engine.active.values()}
        group = engine.evaluate(parent, float(candidate), tags_for_eval, day)
        after = {g.entity_id for g in engine.active.values()}
        emergent_events = []
        for g in engine.active.values():
            verb = "formed" if g.entity_id not in before else "active"
            if g.formed_day == day:
                verb = "FORMED by threshold rule"
            emergent_events.append(
                f"{g.name} ({g.entity_id}): {verb}, {g.size:.0f} members, "
                f"tags {', '.join(sorted(g.tags))}, influence {g.influence:.2f}, "
                f"output factor {g.output_factor:.2f}, wage demand x{g.wage_demand:.2f}; "
                f"effect applies to {g.employer_node_id} from the next day")
            emergent_log.append((day, emergent_events[-1]))
        for eid in before - after:
            emergent_events.append(f"Group {eid} dissolved (grievance fell below threshold)")
            emergent_log.append((day, emergent_events[-1]))
        if not emergent_events:
            emergent_events.append("none (no group crossed the thresholds today)")

        delta = world.current_day_delta()
        rewritten = rewrite_changed(world, record.changed_entities, engine)
        # Incremental export for emergent groups active today.
        for g in engine.active.values():
            # A group is (re)written only on days it was evaluated:
            # formation day, or any day it remains active after evaluation.
            (VAULT / "Entities" / f"{g.entity_id}.md").write_text(emergent_note(g))
            rewritten += 1
        rewritten_total += rewritten
        pressure = {"quota": quota, "output": output, "shortfall": shortfall,
                    "grievance": parent.grievance, "cohesion": parent.cohesion,
                    "consecutive": consecutive, "tags": tags}
        (VAULT / "Reports" / "Days" / f"Day_{day:04d}.md").write_text(
            daily_report(world, record, delta, pressure, emergent_events))
        inv = record.node_inventory
        print(f"{day:3d} | {inv['node_assembly'].get('spring', 0):9.0f} | "
              f"{output:6.0f} | "
              f"{inv['node_distribution'].get('packaged_lantern', 0):9.0f} | "
              f"{inv['node_store'].get('packaged_lantern', 0):10.0f} | "
              f"${record.prices.get('node_store', 0):9.0f} | "
              f"{len(engine.active):8d} | {rewritten}")
    # Summary, built from the stored day records, not a history scan.
    lines = ["# Supply-chain run summary (12 days)", "",
             f"Product: {REGION_NAME} Field Lantern. Spring Maker halted days 5-6.",
             "Quota pressure: Assembly Plant quota 55 lanterns/day; "
             "shortfall raises the assembly workforce' grievance (see daily reports).",
             "", "| Day | Assembly spring stock | Assembly output | Distributor stock | Store stock | Store price |",
             "|----:|----------------------:|----------------:|------------------:|------------:|------------:|"]
    for record in world.day_records:
        inv = record.node_inventory
        lines.append(f"| {record.day} | {inv['node_assembly'].get('spring', 0):.0f} | "
                     f"{record.production.get('node_assembly', 0):.0f} | "
                     f"{inv['node_distribution'].get('packaged_lantern', 0):.0f} | "
                     f"{inv['node_store'].get('packaged_lantern', 0):.0f} | "
                     f"${record.prices.get('node_store', 0):.0f} |")
    lines += ["", "## Emergent groups (threshold rule, not scripted)",
              "",
              "Thresholds: grievance >= 0.55, cohesion >= 0.60, candidate size >= 20. "
              "Growth +10% of parent size/day while above threshold; "
              "shrink x0.75/day below threshold, dissolve below minimum size.",
              ""]
    if emergent_log:
        for day, event in emergent_log:
            lines.append(f"- Day {day}: {event}")
    else:
        lines.append("- None formed.")
    if engine.active:
        for g in engine.active.values():
            lines.append(f"- Final active group: {g.name} ({g.entity_id}), "
                         f"{g.size:.0f} members, influence {g.influence:.2f}, "
                         f"output factor {g.output_factor:.2f}, wage demand x{g.wage_demand:.2f}.")
    lines += ["",
              f"Entities in vault at setup: {total_entities} (plus emergent groups "
              f"written only after they form). "
              f"Entity notes rewritten across the run (changed only): {rewritten_total} "
              f"vs {total_entities * DAYS} for a full rewrite every day.",
              "",
              "Not built in this milestone: no LLM, no voting system, "
              "no fixed union template, no ethnic-community system, "
              "no hardcoded ethnic identities. Influence is recorded on the "
              "subgroup for later management / official / institution use; "
              "that influence path is not modelled yet."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(lines) + "\n")
    print(f"Vault: {VAULT} ({total_entities} setup entities, {rewritten_total} incremental rewrites)")


if __name__ == "__main__":
    run()
