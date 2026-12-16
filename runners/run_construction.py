"""Construction-loop proof run, with a general permit layer.

NEW script and NEW vault only. It does NOT overwrite Detailed_Vault/,
vault/, SupplyChain_Vault/, Demand_Vault/,
Security_Vault/, LLM_Vault/, Generator_Vault/, or any run_*.py.

Same 3 towns / primitives / seed as run_generator.py, 60 days
(60, not 30, because permits + build durations + academia staging
push a university past day 30), imports disabled, and the same
day-22 the iron town coal thinning event (coal potential 300 -> 100),
logged as a primitive change, not a scripted closure.

What is proved here, in order per facility:
  1. PERMIT: every site first enters a permit application.  No
     materials are consumed and no building starts until approval.
     Review time = 1 day + 1 day per 4 pending applications in
     the town (queue/backlog).  The approval score is deterministic
     (see Run_Summary.md for the formula and thresholds): baseline
     0.50 + economic benefit + safety risk + applicant influence
     - identity/constituency distance + reputation + net
     interested-party influence + authority trust + saturation.
     >=0.70 approve, >=0.55 approve with conditions (capacity x0.8
     + $500 fee in site cost), >=0.40 delay for further review
     (+3 days, max 2 delays), else deny.  Denial raises applicant
     grievance (+0.25) and resentment (+0.15, decays x0.98/day),
     raises same-sector faction influence (+0.10), lowers
     authority trust, and leaves the denied good scarce.
     Interested parties are GENERAL: same-sector incumbents
     oppose, downstream buyers support, factions support/oppose
     by sector, high-risk sites draw resident opposition.
     Competitor lobbying is ONE channel, not the system.
     Illegal building is NOT implemented: denied applicants do
     not build; they may appeal/reapply after a 5-day cooldown.
  2. CONSTRUCTION: approved sites consume materials/tools/labour
     and capital over their build duration, stall (no progress)
     when materials/tools/capital are short, and open only when
     all inputs are delivered and the duration has elapsed.
  3. OPERATION: tool stock wears (0.02/capacity/day), is
     replenished from toolmakers, and output falls to x0.50 at
     zero tool stock.  The first toolmaker is bootstrapped with
     primitive hand tools (5 tools, training x0.75).
  4. MINES/ENERGY: iron_ore/coal/timber supply is mine capacity
     capped by geological potential; energy usable supply is
     50 primitive units + 20 per unit of energy-enterprise
     capacity in the town.  Water, grain, herbs and fibre remain
     potential-capped (stated honestly in the summary).

Run:  python run_construction.py
Vault: Construction_Vault/ (next to this script)
Days:  60
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from runners.run_evidence_common import fmt_auto2 as fmt
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)


import argparse
import csv

from world_sim.construction import ConstructionWorld
from world_sim.emergent_generation import LogEntry, Town
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Construction_Vault"
DAYS = 60  # 60, not 40: generators open ~day 38 (tool chain), lines need permit+construction after that, and grid maintenance threshold needs ~16 days of generator operation
SEED = 20261024


def build_world() -> ConstructionWorld:
    towns = [
        Town(TOWN_IRON, 12000,
             {"iron_ore": 400, "coal": 300, "timber": 50, "grain": 30,
              "herbs": 0, "fibre": 20}, water_supply=400),
        Town(TOWN_GRAIN, 9000,
             {"iron_ore": 20, "coal": 20, "timber": 100, "grain": 400,
              "herbs": 20, "fibre": 80}, water_supply=600),
        Town(TOWN_TIMBER, 6000,
             {"iron_ore": 50, "coal": 50, "timber": 300, "grain": 200,
              "herbs": 100, "fibre": 50}, water_supply=400),
    ]
    distances = {(TOWN_IRON, TOWN_GRAIN): 2.0,
                 (TOWN_IRON, TOWN_TIMBER): 3.0,
                 (TOWN_GRAIN, TOWN_TIMBER): 2.0}
    return ConstructionWorld(towns, seed=SEED, distances=distances,
                             import_enabled=False)


def run(days: int = DAYS, tc1_pre_fix_control: bool = False) -> None:
    world = build_world()
    # TC1 diagnostic flag, never a default, never shipped
    # behaviour. --tc1-pre-fix-control restores the old pool-draw
    # replenishment and pool-add production (the bypass this lane
    # replaces). Set before the first step.
    if tc1_pre_fix_control:
        world._tc1_pre_fix_control = True
    (VAULT / "Entities").mkdir(parents=True, exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(parents=True, exist_ok=True)
    rewritten = 0
    for town in world.towns.values():
        (VAULT / "Entities" / f"town_{town.name.lower()}.md").write_text(
            f"# {town.name}\n\n- Population: {fmt(town.population)}\n"
            f"- Resources (per day, geological potential): "
            f"{', '.join(f'{k} {fmt(v)}' for k, v in town.resources.items())}\n"
            f"water supply (potential cap): {fmt(town.water_supply)}\n")
        rewritten += 1
    print("Day | Ops | Sites | Permits pend | Capital | Materials stock")
    grid_max_shortfall = {}
    for day in range(1, days + 1):
        before_timeline = len(world.timeline)
        if day == 22:
            world.towns[TOWN_IRON].resources["coal"] = 100
            world.timeline.append(LogEntry(
                day, "resource_event", "the iron town coal seam thinning",
                "primitive resource change: the iron town coal potential 300 -> 100/day. "
                "No enterprise closure is scripted; closures follow from the "
                "starvation rule if allocation falls below 50% for 3 days.",
                "", TOWN_IRON))
        world.step()
        # Incremental export: only entities opened / decided today.
        for entry in world.timeline[before_timeline:]:
            if entry.kind == "construction_opened" and entry.entity_id in world.operations:
                op = world.operations[entry.entity_id]
                (VAULT / "Entities" / f"{entry.entity_id}.md").write_text(
                    f"# {op.name}\n\n- Entity: `{op.entity_id}`\n- Town: {op.town}\n"
                    f"- Output: {op.output} ({op.sector}), kind {op.kind}, capacity {fmt(op.capacity)}/day\n"
                    f"- Workforce: {fmt(op.workforce)} workers (labourers {fmt(op.labourers)}, skilled {fmt(op.skilled)})\n"
                    f"- Tool stock: {fmt(op.tool_stock)} / required {fmt(op.tool_required)}, tool factor {op.tool_factor:.2f}\n"
                    f"- Price: ${fmt(op.price)}/unit, margin: ${fmt(op.margin)}/unit\n"
                    f"- Inputs: {', '.join(f'{q:g} x {k}' for k, q in op.inputs.items())}\n"
                    f"- Suppliers: {'; '.join(f'{k} via {v}' for k, v in op.suppliers.items())}\n"
                    f"- Opened day {op.opened_day}: {op.formed_reason}\n")
                rewritten += 1
            elif entry.kind == "power_line_opened" and entry.entity_id in world.lines:
                ln = world.lines[entry.entity_id]
                (VAULT / "Entities" / f"{entry.entity_id}.md").write_text(
                    f"# {ln.name}\n\n- Line: `{ln.entity_id}`\n- {ln.source_town} -> {ln.dest_town}\n"
                    f"- Capacity: {fmt(ln.capacity)}/day, loss {ln.loss:.0%}, condition {ln.condition:.2f}\n"
                    f"- Opened day {ln.opened_day}\n")
                rewritten += 1
            elif entry.kind in ("permit_approved", "permit_conditions",
                                "permit_denied", "permit_delayed") and entry.entity_id:
                (VAULT / "Entities" / f"{entry.entity_id}.md").write_text(
                    f"# Permit {entry.entity_id}\n\n- Decision: {entry.kind}\n- {entry.name}\n- {entry.reason}\n")
                rewritten += 1
        permits = world.permits
        pend = sum(1 for a in permits if a.status in ("pending", "delayed"))
        lines = [f"# Day {day:04d} — construction + permits", ""]
        for entry in world.timeline[before_timeline:]:
            lines.append(f"- [{entry.kind}] {entry.name}: {entry.reason}")
        if len(world.timeline) == before_timeline:
            lines.append("- No events today.")
        mines = [o for o in world.operations.values() if o.kind == "mine"]
        energy_ops = [o for o in world.operations.values() if o.kind == "generator"]
        dist_ops = [o for o in world.operations.values() if o.kind == "distributor"]
        for _t, _st in world.grid_state.items():
            _prev = grid_max_shortfall.get(_t, 0.0)
            grid_max_shortfall[_t] = max(_prev, _st.get("shortfall", 0.0))
        grid_lines = [f"{_t}: demand {fmt(_st['demand'])}, delivered {fmt(_st['delivered'])}, "
                      f"shortfall {fmt(_st['shortfall'])}, power factor {_st['power_factor']:.2f}, "
                      f"town grievance {world.town_grievance(_t):.2f}"
                      for _t, _st in sorted(world.grid_state.items())]
        lines += ["", "## Headline state",
                  f"- Operating enterprises: {len(world.operations)} "
                  f"(mines: {len(mines)}, generators: {len(energy_ops)}, distributors: {len(dist_ops)}, lines: {len(world.lines)})",
                  f"- Grid per town: {'; '.join(grid_lines) if grid_lines else 'no grid state yet'}",
                  f"- Generators: {[(o.town, o.generator_type, round(o.capacity, 1), round(getattr(o, '_grid_output', 0.0), 1), round(o.condition, 2), round(o.cash, 0)) for o in energy_ops]}",
                  f"- Lines: {[(ln.source_town, ln.dest_town, round(ln.capacity, 1), round(ln.loss, 2), round(ln.condition, 2), round(ln.flow, 1)) for ln in world.lines.values()]}",
                  f"- Distributors: {[(o.town, round(o.cash, 0)) for o in dist_ops]}",
                  f"- Power prices: wholesale $4.00, retail $6.00 per energy unit",
                  f"- Construction sites pending: {len(world.sites)}",
                  f"- Permits: {len(permits)} total, {pend} pending/delayed, "
                  f"{sum(1 for a in permits if a.status == 'approved')} approved, "
                  f"{sum(1 for a in permits if a.status == 'approved_with_conditions')} with conditions, "
                  f"{sum(1 for a in permits if a.status == 'denied')} denied",
                  f"- Sites started: {world.sites_started}, opened: {world.sites_opened}, "
                  f"stalled site-days: {world.sites_stalled_days}",
                  f"- Capital: ${fmt(world.capital)} (earned ${fmt(world.capital_earned_total)}, "
                  f"spent ${fmt(world.capital_spent_total)})",
                  f"- Materials stock (facility): {', '.join(f'{k} {fmt(v)}' for k, v in {g: sum(float(f.stock.get(g, 0.0)) for f in world.facilities.values()) for g in ("lumber", "metal", "housing_material", "tools")}.items())}",
                  f"- Materials consumed: {', '.join(f'{k} {fmt(v)}' for k, v in {g: sum(float(d.get(g, 0.0)) for d in world.materials_consumed_by_country.values()) for g in ("lumber", "metal", "housing_material", "tools")}.items())}",
                  f"- Tools consumed in construction: {fmt(world.tools_consumed_total)}, "
                  f"tools replenished to operations: {fmt(world.tools_replenished_total)}",
                  f"- Total workforce: {fmt(world.total_workforce())}",
                  f"- Academia stage: {world.academia_stage} in {world.academia_town or '—'}, "
                  f"students {fmt(world.academia_students)}, faculty {fmt(world.academia_faculty)}",
                  f"- Factions: {len(world.factions)}",
                  f"- Displaced workers: {fmt(sum(g.size for g in world.displaced))}",
                  f"- Applicant grievance/resentment: "
                  f"{ {f'{k[0]} {k[1]}': (round(v[0], 2), round(v[1], 2)) for k, v in world.applicant_grievance.items()} }"]
        (VAULT / "Reports" / "Days" / f"Day_{day:04d}.md").write_text("\n".join(lines) + "\n")
        print(f"{day:3d} | {len(world.operations):3d} | {len(world.sites):5d} | "
              f"{pend:12d} | ${world.capital:10,.0f} | "
              f"{', '.join(f'{k} {v:.0f}' for k, v in {g: sum(float(f.stock.get(g, 0.0)) for f in world.facilities.values()) for g in ("lumber", "metal", "housing_material", "tools")}.items())}")
    # Timeline, validation, summary.
    tl = ["# Timeline (permit, construction, operation, academia, in order)", ""]
    for e in world.timeline:
        tl.append(f"- Day {e.day:02d} [{e.kind}] {e.name} ({e.town}): {e.reason}")
    (VAULT / "Reports" / "Timeline.md").write_text("\n".join(tl) + "\n")
    val = world.validate()
    emit_vault_conservation(VAULT, world)
    by_output = {}
    for op in world.operations.values():
        by_output[op.output] = by_output.get(op.output, 0) + 1
    (VAULT / "Reports" / "Validation.md").write_text("\n".join([
        "# Validation / causal closure report", "",
        f"- Passed: {val.passed}", "",
        "## Checks", *[f"- {c}" for c in val.checks], "",
        "## Operations by output",
        *[f"- {k}: {v}" for k, v in sorted(by_output.items())], "",
        "## Gaps",
        *([f"- {g}" for g in val.gaps] if val.gaps else ["- None"]),
    ]) + "\n")
    permits = world.permits
    def first(kind):
        return next((a for a in permits if a.status == kind), None)
    approved = first("approved")
    conditioned = next((a for a in permits if a.status == "approved_with_conditions" and a.delay_count == 0), None) or first("approved_with_conditions")
    delayed = next((a for a in permits if a.delay_count > 0), None)
    denied = first("denied")
    def permit_line(label, app):
        if app is None:
            return f"- {label}: none in this run"
        return (f"- {label}: {app.town} {app.output} (submitted day {app.submitted_day}, "
                f"review {app.review_days} days, decision day {app.decision_day}), "
                f"score {app.score:.2f}, breakdown {app.score_breakdown}, "
                f"support {app.support:.2f}, opposition {app.opposition:.2f}, "
                f"conditions {app.conditions or 'none'}")
    stalled_sites = sorted({e.name for e in world.timeline if e.kind == "construction_stalled"})
    mines = [o for o in world.operations.values() if o.kind == "mine"]
    energy_ops = [o for o in world.operations.values() if o.kind == "generator"]
    dist_ops = [o for o in world.operations.values() if o.kind == "distributor"]
    summary = ["# Construction + permit run summary "
               f"({days} days)", "",
               "## Formulas and thresholds chosen (also in world_sim/construction.py)",
               "- Construction materials per unit planned capacity: lumber 0.40, metal 0.30, "
               "housing_material 0.50.  Tools: 0.50 per planned worker.  Construction labour: "
               "planned workforce, 70% labourers / 30% skilled, displaced workers first.",
               "- Build duration by planned capacity: <=10 -> 2 days, <=20 -> 4 days, >20 -> 6 days. "
               "Each day a site takes its daily share of materials/tools and pays materials + "
               "wages ($2/worker/day); if materials/tools/capital are short, it STALLS (progress pauses).",
               "- Capital: starts $10,000 (community savings, a primitive).  Earned: operating "
               "margins (capacity x margin, margin already nets the $2 wage).  Spent: construction "
               "materials (lumber $7, metal $8, housing_material $16, tools $25), construction wages, "
               "operating tool replenishment ($25/tool), and condition fees ($500, in site cost). "
               "Capital is a real pool that is spent, not only a threshold; academia stage thresholds "
               "still check capital level (see below) but construction spending reduces it.",
               "- Tools: operating tool requirement 0.50/worker; wear 0.02/capacity/day; tool factor "
               "1.0 at >=25% of required, 0.75 if positive but below that, 0.50 at zero; replenished "
               "daily from the country tools stock, limited by capital.  Bootstrap: the first "
               "toolmaker needs no construction tools and opens with 5 primitive tools at training x0.75.",
               "- Training ramp: newly opened enterprises start at x0.50 productivity and gain "
               "+0.15/day to 1.0 (about 4 days).  First toolmaker starts at x0.75 instead.",
               "- Academia thresholds (construction world, lower than the old generator's 15 enterprises / 300 workforce, because building takes days): tutoring at 8 enterprises, 150 workforce, capital $5,000; school at stage age 3; college at stage age 3 + skilled demand 50; university at stage age 3 + 2 research problems.  Capital level is NOT a gate for stages 2-4 in the construction world, because capital is spent on construction (a capital gate would block schools while building is under way); tutoring still requires capital $5,000 at stage 1.  Academia sites get first priority for tools/materials (public works priority).  "
               "- Academia sites: per student lumber 0.05, metal 0.02, housing_material 0.08; tools "
               "faculty x0.50 + students x0.01; construction workers 20/30/50 and durations 4/6/8 days "
               "for school/college/university.  Students drawn from non-labour population, faculty "
               "from the skilled pool (displaced skilled first, then free skilled, then graduates).",
               "- Primitive construction bootstrap: the first lumber and first metal works in a country require no stock materials/tools (built from raw timber/iron directly); otherwise lumber/metal sites stall for stock only they can replenish.  "
               "- Seed stockpile (primitive, finite, consumed, not replenished except by enterprises): "
               "lumber 150, metal 120, housing_material 150, tools 50.  "
               "- Housing bootstrap: a housing-material works does not require housing_material "
               "as a construction input (built from lumber + metal only); otherwise housing "
               "production could never start once the seed stockpile is spent.  First mine and "
               "first toolmaker are likewise exempt from construction tools, opening with 5 primitive tools.  "
               "- Site advance priority: mines, then material producers (lumber/metal/housing/tools), "
               "then energy, then other sites, so final-goods sites cannot consume the last stock "
               "a material site needs to open and replenish it.  "
               "- Mines are camps: they require lumber + metal, not housing_material, as construction inputs.  "
               "- Mines/energy: mine supply = operating mine capacity, capped by geological potential; "
               "energy usable supply = 50 primitive units + 20 per unit of energy-enterprise capacity "
               "in the town.  Mines and energy sites are exempt from the energy-cap check themselves.",
               "- Energy grid (ownership model): generator companies own generators and are paid wholesale ($4) "
               "for power actually allocated; distributors (one per town, when formed) own lines to their town, "
               "buy wholesale, sell retail ($6).  Construction sites are paid from world capital; generator/distributor "
               "cash is operating cash only (wholesale/retail/fuel/wages/maintenance), seeded $1,000 for a distributor, "
               "$0 for a generator.  Within-town distribution is simplified: local generation supplies its own town "
               "without a line; inter-town power requires a line with enough remaining capacity.",
               "- Generator types: coal (non-renewable, fuel 0.5 coal/output, capacity factor 1.0, fuel-limited by "
               "country coal mine supply), solar (renewable, capacity factor 0.55 + 0.25*sin(day*0.9), range 0.30-0.80), "
               "wind (0.50 + 0.30*cos(day*0.6), range 0.20-0.80), hydro (0.50 + water/1000 capped 0.90, + 0.10*sin(day*0.4), "
               "range 0.50-0.95), gas (never viable here: no gas potential).  All generator types are evaluated by score; "
               "the highest-scoring type with score > 0 forms, not a hardcoded favoured type.",
               "- Power lines: permit (destination town council, general permit score), construction (metal 1.0/MW, "
               "lumber 0.20/MW, tools 0.50/worker, duration 2 + length days, labour capacity/2), capacity in MW/day, "
               "loss = min(25%, length x 5%) (length 2 => 10%, length 3 => 15%).  No line = no power from that source town.",
               "- Grid allocation: pro-rata -- a town's generation is shared between local demand and export "
               "commitments in proportion to demand vs line capacity, so a line never starves its home town to zero "
               "and never gets zero when source generation and destination demand both exist; local pool is reserved "
               "first for every town, lines draw only from the export pool.  Surplus generation not allocated is "
               "curtailed and not paid.",
               "- Grid power factor: enterprises (not mines/generators/distributors) operate at "
               "0.5 + 0.5 * (delivered/demand) in their town; at 0 delivered they still run at 0.5 on primitive power, "
               "at full delivery they run at 1.0.  Town consumer demand = population x 0.001/day; enterprise demand = "
               "capacity x 0.5/day.  Shortfall raises town grievance by shortfall share x 0.30.",
               "- Grid maintenance: generator condition falls 0.04/day, line condition 0.02/day; output/capacity factor "
               "= 0.5 + 0.5 x condition.  At condition <= 0.35, maintenance is attempted: tools = deficit x capacity x 0.05, "
               "metal = deficit x capacity x 0.02, cost at material prices, paid from generator cash (generators) or "
               "distributor cash / world capital (lines); on success condition returns to 1.0, on failure (tools/cash short) "
               "it stays degraded and is logged as neglected.",
               "- Permit review: 1 day + 1 day per 4 pending applications in the town.",
               "- Permit score = 0.50 + economic_benefit x economic_weight x 0.30 "
               "- risk x safety_weight x 1.20 + applicant_influence x political_weight x 0.40 "
               "- identity_distance x political_weight x 0.20 + (reputation - 0.5) x 0.40 "
               "+ net_interested (support - opposition, clamped +-0.30) + (authority_trust - 0.5) x 0.20 "
               "+ saturation (-precedent_fear x 0.05 if >=5 same-sector sites in town) + appeal bonus. "
               "Thresholds: >=0.70 approve, >=0.55 approve with conditions, >=0.40 delay (+3 days, "
               "max 2 delays, then >=0.40 becomes conditions), else deny.  Authority trust mean-reverts "
               "toward 0.60 (+0.02/day) and applicant reputation floors at 0.30 on denials, so denials "
               "lower trust temporarily without permanently locking a town out.  Risk: 0.30 for metal/fuel/"
               "mine/energy, 0.15 for tools/housing/furniture, 0.05 otherwise.  Economic benefit: "
               "min(1, workforce/50) x 0.5 + min(1, margin/10) x 0.5.  Applicant influence: same-sector "
               "operating workforce / 500 (sector scale, not whole labour pool).  Interested-party "
               "support/opposition likewise scaled by /500, capped 0.30.  Identity distance: largest different-sector "
               "faction influence in town x 0.5, plus 0.40 if the applicant comes from another town "
               "(sector-constituency tension, NOT an ethnic list).  Authority traits by town: "
               "the iron town economic 0.75 / safety 0.50, the grain town 0.65 / 0.60, the timber town 0.55 / 0.70, "
               "all political 0.60, trust 0.60, precedent fear 0.40.",
               "",
               "## Permit outcomes in this run",
               f"- Permits total: {len(permits)}; approved: {sum(1 for a in permits if a.status == 'approved')}, "
               f"approved with conditions: {sum(1 for a in permits if a.status == 'approved_with_conditions')}, "
               f"delayed (at least once): {sum(1 for a in permits if a.delay_count > 0)}, "
               f"denied: {sum(1 for a in permits if a.status == 'denied')}, "
               f"still pending: {sum(1 for a in permits if a.status in ('pending', 'delayed'))}",
               permit_line("Approved example", approved),
               permit_line("Approved-with-conditions example", conditioned),
               permit_line("Delayed example", delayed),
               permit_line("Denied example", denied),
               f"- Denial ripples (applicant grievance/resentment, long-lived): "
               f"{ {f'{k[0]} {k[1]}': (round(v[0], 2), round(v[1], 2)) for k, v in world.applicant_grievance.items()} }",
               f"- Rival-group grievance from approvals (identity distance > 0.2): "
               f"{ {f'{k[0]} {k[1]}': round(v, 2) for k, v in world.rival_grievance.items()} }",
               f"- Authority trust at end: { {t: round(a.trust, 2) for t, a in world.authorities.items()} }",
               f"- Stalled sites (by name, from timeline): {stalled_sites[:10] or 'none'}",
               "",
               "## Construction and operation totals",
               f"- Sites started: {world.sites_started}, opened: {world.sites_opened}, "
               f"still under construction: {len(world.sites)}, stalled site-days: {world.sites_stalled_days}",
               f"- Capital: ${fmt(world.capital)} at end (earned ${fmt(world.capital_earned_total)}, "
               f"spent ${fmt(world.capital_spent_total)})",
               f"- Materials consumed: { {k: round(v, 1) for k, v in {g: sum(float(d.get(g, 0.0)) for d in world.materials_consumed_by_country.values()) for g in ("lumber", "metal", "housing_material", "tools")}.items()} }",
               f"- Tools consumed in construction: {fmt(world.tools_consumed_total)}, "
               f"tools replenished to operations: {fmt(world.tools_replenished_total)}",
               f"- Materials stock at end (facility): { {k: round(v, 1) for k, v in {g: sum(float(f.stock.get(g, 0.0)) for f in world.facilities.values()) for g in ("lumber", "metal", "housing_material", "tools")}.items()} }",
               f"- Operating enterprises at end: {len(world.operations)} across {len(by_output)} outputs: {by_output}",
               f"- Mines operating: {len(mines)}: {[(o.town, o.output, round(o.capacity, 1)) for o in mines]}",
               f"- Generators operating: {len(energy_ops)}: {[(o.town, o.generator_type, round(o.capacity, 1), round(o.condition, 2), round(o.cash, 0)) for o in energy_ops]}",
               f"- Power lines operating: {len(world.lines)}: {[(ln.source_town, ln.dest_town, round(ln.capacity, 1), round(ln.loss, 2), round(ln.condition, 2)) for ln in world.lines.values()]}",
               f"- Distributors operating: {len(dist_ops)}: {[(o.town, round(o.cash, 0)) for o in dist_ops]}",
               f"- Grid delivered vs demand at end: { {t: (round(st['demand'], 1), round(st['delivered'], 1), round(st['shortfall'], 1), round(st['power_factor'], 2)) for t, st in world.grid_state.items()} }",
               f"- Maximum grid shortfall during run per town: { {t: round(v, 1) for t, v in grid_max_shortfall.items()} }",
               f"- Grid maintenance events: {sum(1 for e in world.timeline if e.kind == 'grid_maintenance')} successful, "
               f"{sum(1 for e in world.timeline if e.kind == 'grid_maintenance_failed')} failed (neglected, tools/cash short)",
               f"- Wholesale price: $4.00, retail price: $6.00 per energy unit; generator types scored by "
               f"(wholesale - fuel cost - wage) x average capacity factor - construction cost / 50, with coal fuel "
               f"transport distance x $0.40; hydro requires water >= 400, coal requires a coal mine in the country, "
               f"gas requires gas potential (none in these towns, so gas never scores)",
               f"- Grid delivered by town at end: { {t: round(world.grid_state.get(t, {}).get('delivered', 0.0), 1) for t in world.towns} }",
               f"- Total workforce: {fmt(world.total_workforce())}",
               f"- Academia stage: {world.academia_stage} in {world.academia_town or '—'}; "
               f"students {fmt(world.academia_students)}, faculty {fmt(world.academia_faculty)}, "
               f"departments: {[d.name for d in world.academia_departments] or 'none'}",
               f"- Graduates: {fmt(world.graduates_total)}, destinations: {world.graduate_destinations}",
               f"- Factions: {len(world.factions)}: {', '.join(f.name for f in world.factions) or 'none'}",
               f"- Displaced workers: {fmt(sum(g.size for g in world.displaced))}",
               f"- Validation passed: {val.passed}; gaps: {val.gaps or 'none'}",
               f"- Entity/permit notes written incrementally: {rewritten}",
               "",
               "## What was NOT built / honest caveats",
               "- No LLM, no voting system, no hardcoded ethnic/union/faction names.",
               "- Illegal building is NOT implemented: denied applicants do not build; they may "
               "appeal/reapply after a 5-day cooldown (tested, not forced in this run).",
               "- Water remains a town potential cap, and grain/herbs/fibre remain potential-capped "
               "(farms/foraging), not produced by enterprises.  Mines and energy are enterprises; "
               "other resources are not yet.",
               "- Research productivity effect is Engineering -> tools only, as in the old generator; "
               "other departments record output and a funding consequence if unused.",
               "- Academia stage thresholds for stages 2-4 do NOT check capital level (see above); tutoring checks capital $5,000.  Capital is "
               "both spent and a threshold, and that dual role is documented here, not hidden.",
               "- Grid caveats: within-town distribution is simplified (no intra-town lines); gas generators never formed "
               "(no gas potential in these towns, scored -1); solar/wind were evaluated every generator formation but scored "
               "below hydro/coal in these towns (hydro water availability, coal fuel cost), so they did not form in this run -- "
               "not a scripted exclusion.  Distributor cash can go negative (debt, not bankruptcy, in this milestone); "
               "generator/distributor margins are NOT also counted in world capital (to avoid double-counting wholesale/retail).",
               "- End-state enterprise count is lower than the old generator's 118 at day 30: permits, "
               "build durations, material/tool stocks, and capital spending are real constraints, "
               "so formation is slower by design, not a regression in emergence."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(summary) + "\n")
    (VAULT / "World Index.md").write_text(
        "# Construction + permit world\n\nSee Reports/Timeline.md, Reports/Validation.md, "
        "and Reports/Run_Summary.md.\n")
    # TC1 §2.1: ToolsChain.csv for the bare construction world.
    # No market exists here, so the market columns are 0.0 by
    # definition (bought, producer cash, filled-minus-physical);
    # the meaningful columns are worn and pool-drawn. Post-fix the
    # pool-drawn column must be 0.0 on every day (the §2.2 alarm
    # in cw.validate() fires on any draw).
    _tc1_rows = []
    for _day in range(1, days + 1):
        _rec = (getattr(world, "tools_day", {}) or {}).get(_day, {}) or {}
        for _town in sorted(world.towns.keys()):
            _tc1_rows.append({
                "day": _day, "town": _town,
                "tools_worn": float(
                    (_rec.get("worn_by_town", {}) or {}).get(_town, 0.0)),
                "tools_bought_via_market": 0.0,
                "tools_pool_drawn": float(
                    (_rec.get("pool_drawn_by_town", {}) or {}).get(
                        _town, 0.0)),
                "tools_producer_cash_from_sales": 0.0,
                "tools_lantern_drawn": 0.0,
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
    _tc1_pool = sum(r["tools_pool_drawn"] for r in _tc1_rows)
    _tc1_worn = sum(r["tools_worn"] for r in _tc1_rows)
    print(f"Vault: {VAULT} ({len(world.operations)} operations, "
          f"{len(permits)} permits, validation passed={val.passed})")
    print(f"tc1: days={days} worn={_tc1_worn:.2f} "
          f"pool_drawn={_tc1_pool:.2f} "
          f"replenished_total={world.tools_replenished_total:.2f}")


if __name__ == "__main__":
    _ap = argparse.ArgumentParser()
    _ap.add_argument("--days", type=int, default=DAYS)
    _ap.add_argument("--tc1-pre-fix-control", action="store_true",
                     help="TC1 diagnostic control only: restore the old "
                          "pool-draw replenishment and pool-add production.")
    _args = _ap.parse_args()
    run(days=_args.days,
        tc1_pre_fix_control=_args.tc1_pre_fix_control)
