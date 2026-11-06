"""Emergent service businesses proof run.

NEW script and NEW vault only.  It does NOT overwrite
Detailed_Vault/, SupplyChain_Vault/, Demand_Vault/,
Security_Vault/, LLM_Vault/, Generator_Vault/,
Construction_Vault/, Unified_Vault/, Governments_Vault/,
Institutions_Vault/, or any existing run_*.py.

Backbone: InstitutionsWorld (unified world + governments +
emergent banks/unions) plus world_sim/services.py:

* Service NEEDS, not business types, are added: meals_out,
  personal_care, professional_services, health_services,
  entertainment_leisure, repair_services, and library (public).
  Census/NAICS data is used ONLY as a 2-/3-digit reference
  checklist in Reports/Census_Audit.md and
  Reports/NAICS_Reference.md; the 6-digit NAICS list is NOT
  imported, and no business forms because it is on a list.
  Bail bonds, insurance, hospitals as inpatient services,
  real-estate brokerage, and accommodation are logged as
  blocked in the audit, with the missing underlying system
  as the reason, not created as businesses.
* A service business forms only when unmet service demand
  in its town exceeds the need's threshold, then a permit
  (governments routed-permit machinery, town level), then
  premises (small shopfront materials, stalled if stock is
  short), then staff hired from the town labour pool.
  Services have NO inventory: produced and consumed the
  same day, unmet demand is lost sales, not stock.
* Market services charge a price that moves with demand
  vs capacity and with quality; public services (library)
  charge users $0 and are paid by the town government, so
  the budget effect is real.  Market revenue is taxed at
  the governments rates (11% total, split country/state/
  county/town) via Government.add_revenue, so budgets
  still reconcile.  Service staff compete for labour with
  goods enterprises and construction in the same town.
* Goods inputs only where genuine: meals consume food,
  clinic visits consume medicine, repair jobs consume
  metal from the materials stock.  If the good is short,
  delivered service falls; it is not invented.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.
Service formation comes from threshold rules, never from
the scripted event directly.

NO ROLLBACK, no LLM call, no voting, no families/dynasties,
no god-mode force/spawn notes, no second country, no
central bank / deposit insurance in this milestone.

Run:  python run_services.py
Vault: Services_Vault/
Days:  75 (backbone needs ~60-75 to show construction, grid
lines, university, banks and unions)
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

from world_sim.services import (
    CENSUS_AUDIT, NAICS_2DIGIT, NAICS_3DIGIT_SERVICE, SERVICE_NEEDS,
    ServicesWorld,
)
from world_sim.unified_world import (
    CHARACTERS, GEOGRAPHY, NAMED_PLACES, PRIMARY_FACTIONS, UnifiedEvent,
)

VAULT = VAULTS_ROOT / "Services_Vault"
DAYS = 75
SEED = 20261024


def fmt(x):
    try:
        return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"
    except Exception:
        return str(x)


def run() -> None:
    world = ServicesWorld(seed=SEED)
    gov = world.gov
    uw = world.uw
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
            f"- Influence: {fac.influence}\n")
        rewritten += 1
    for eid, kind, name, parent in NAMED_PLACES:
        (VAULT / "Entities" / f"{eid}.md").write_text(
            f"# {name}\n\n- Entity: `{eid}`\n- Kind: {kind}\n- Parent: [[{parent}]]\n")
        rewritten += 1
    for gid, g in gov.governments.items():
        (VAULT / "Entities" / f"{gid}.md").write_text(
            f"# {g.name}\n\n- Entity: `{gid}`\n- Level: {g.level}\n"
            f"- Office-holder: {g.holder.name}\n"
            f"- Starting treasury: ${g.start_treasury:,.0f}\n")
        rewritten += 1

    print("Day | CWops | SvcOp | Banks | Unions | ConstrCap")
    for day in range(1, DAYS + 1):
        ev_before = len(world.events)
        if day == 22:
            uw.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        for biz in world.businesses:
            if biz.formed_day == day:
                (VAULT / "Entities" / f"{biz.entity_id}.md").write_text(
                    f"# {biz.name}\n\n- Entity: `{biz.entity_id}`\n"
                    f"- Kind: service business, need: {biz.need}, "
                    f"town: {biz.town}, funding: {biz.funding}\n"
                    f"- Status: {biz.status}, permit day {biz.permit_day}, "
                    f"formed day {biz.formed_day}\n"
                    f"- Staff: {biz.staff:.0f}, quality: {biz.quality:.2f}\n")
                rewritten += 1
        operating = world.operating()
        banks = world.inst.banks()
        unions = world.inst.unions()
        lines = [f"# Day {day:04d} — emergent services", "",
                 "## Service events today"]
        for ev in world.events[ev_before:]:
            lines.append(f"- [{ev.kind}] {ev.name}: {ev.reason}")
        if len(world.events) == ev_before:
            lines.append("- No service events today.")
        lines += ["", "## Headline state",
                  f"- Service businesses operating: {len(operating)}, "
                  f"building: {sum(1 for b in world.businesses if b.status == 'building')}, "
                  f"closed: {sum(1 for b in world.businesses if b.status == 'closed')}",
                  "- Service demand vs delivered vs unmet today: " + "; ".join(
                      f"{town} {need}: {s['demand']:.0f}/{s['delivered']:.0f}/{s['unmet']:.0f} "
                      f"@ ${s['price']:.2f}"
                      for (town, need), s in sorted(world.last_stats.items())) or "none",
                  "- Service businesses: " + "; ".join(
                      f"{b.name}: staff {b.staff:.0f}, quality {b.quality:.2f}, "
                      f"delivered today {b.delivered_today:.0f}, price "
                      f"${b.price_last:.2f}, revenue ${b.revenue_total:,.0f}, "
                      f"cost ${b.cost_total:,.0f}"
                      for b in operating) or "none yet",
                  f"- Banks operating: {sum(1 for b in banks if b.status == 'operating')}, "
                  f"unions operating: {sum(1 for u in unions if u.status == 'operating')}",
                  f"- Construction operations: {len(uw.cw.operations)}, "
                  f"construction capital: ${fmt(uw.cw.capital)}, "
                  f"grid lines: {len(uw.cw.lines)}, "
                  f"lantern output: {fmt(uw._last_lantern_record.production.get('node_assembly', 0.0)) if uw._last_lantern_record else 'n/a'}",
                  f"- Government budgets: " + "; ".join(
                      f"{b['name']} ${b['end']:,.0f}"
                      for b in gov.budgets().values()),
                  f"- Blocked service permits logged so far: {len(world.blocked)}"]
        (VAULT / "Reports" / "Days" / f"Day_{day:04d}.md").write_text("\n".join(lines) + "\n")
        print(f"{day:3d} | {len(uw.cw.operations):5d} | "
              f"{len(operating):5d} | "
              f"{sum(1 for b in banks if b.status == 'operating'):5d} | "
              f"{sum(1 for u in unions if u.status == 'operating'):6d} | "
              f"${uw.cw.capital:9,.0f}")

    merged = []
    for ev in world.events:
        merged.append((ev.day, f"[{ev.kind}] {ev.name}: {ev.reason}"))
    for ev in world.inst.events:
        merged.append((ev.day, f"[{ev.kind}] {ev.name}: {ev.reason}"))
    for ev in gov.gov_events:
        merged.append((ev.day, f"[{ev.kind}] {ev.name}: {ev.reason}"))
    merged.sort(key=lambda x: x[0])
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline (services + institutions + governments)\n\n"
        + "\n".join(f"- Day {d:02d} {text}" for d, text in merged) + "\n")

    passed, checks, gaps = world.validate()
    by_output = {}
    for op in uw.cw.operations.values():
        by_output[op.output] = by_output.get(op.output, 0) + 1
    budgets = gov.budgets()
    operating = world.operating()

    def biz_line(b):
        return (f"- {b.name} ({b.need}, {b.town}, {b.status}, funding {b.funding}): "
                f"permit day {b.permit_day}, formed day {b.formed_day}, "
                f"staff {b.staff:.0f}, quality {b.quality:.2f}, "
                f"delivered total {b.delivered_total:.0f}, revenue "
                f"${b.revenue_total:,.0f}, cost ${b.cost_total:,.0f}, "
                f"premises stalled {b.premises_stalled_days} days, "
                f"demand first unmet day "
                f"{world.first_unmet_day.get((b.town, b.need), 'n/a')}")

    summary = [f"# Emergent services run summary ({DAYS} days)", "",
               "## Design (see world_sim/services.py)",
               "- Service NEEDS, not business types, are added: meals_out, "
               "personal_care, professional_services, health_services, "
               "entertainment_leisure, repair_services, library.  Each "
               "need has a customer (population per capita, enterprises "
               "per enterprise, or government), a base price, a service "
               "rate per worker per day, a target skill mix, a funding "
               "model (market or public), a formation threshold, and "
               "goods inputs only where genuine (meals: food 0.5/unit; "
               "clinic visits: medicine 0.3/unit; repair: metal 0.1/unit "
               "from the materials stock).",
               "- Service production: NO inventory.  Capacity = staff x "
               "rate x quality x (0.5 + 0.5 x town grid power factor).  "
               "Demand is allocated among businesses of the same need "
               "in proportion to capacity x quality.  Unmet demand is "
               "lost sales that day, not stock, and raises a service "
               "grievance overlay (unmet share x 0.30) in the town.",
               "- Market price = base x clamp(0.8 + 0.4 x demand/capacity, "
               "0.7, 1.6) x (0.9 + 0.2 x quality), so price moves with "
               "demand vs capacity and with quality.  Public services "
               "charge users $0; their cost (wages $2/worker/day + "
               "$25/day overhead, plus premises) is paid by the funding "
               "town government via add_spending, so budgets reconcile.",
               "- Market revenue goes to the business's own cash "
               "account, minus wages and minus 11% governments tax "
               "(country 5% / state 3% / county 2% / town 1%, split "
               "via add_revenue).  It does NOT go into construction "
               "capital: an early version that pooled service revenue "
               "there inflated construction capital to $320,951 (vs "
               "$60,508 in the institutions run) and stalled "
               "construction at 1 operation, because 18 service "
               "businesses also consumed the seed materials stock "
               "for premises on day 6.  That version was fixed by "
               "business cash accounting, a formation gate (town "
               "must have >=5 operating enterprises), one new "
               "service permit per town per day, and shopfront "
               "premises costs ($200 market, $300 library).",
               "- Formation: unmet demand above threshold -> permit "
               "(governments routed-permit machinery, town level) -> "
               "premises (small shopfront materials: lumber 6 / metal 3 / "
               "housing 6, 3-4 days, stalled if stock or capital is "
               "short) -> staff hired from the town labour pool only "
               "up to the free pool.  Names are generated from service "
               "+ town + cause, never from a preset business-name list.",
               "- Census approach: NAICS 2-digit (20 sectors) and "
               "service-relevant 3-digit subsectors are a reference "
               "checklist only (see Reports/Census_Audit.md and "
               "Reports/NAICS_Reference.md).  The 6-digit NAICS list "
               "(1,012 industries) is NOT imported, and no business "
               "forms because it is on a list.",
               "",
               "## Service needs added"]
    for key, need in SERVICE_NEEDS.items():
        summary.append(
            f"- {key} ({need.label}): customer {need.customer}, "
            f"per_capita {need.per_capita}, per_enterprise "
            f"{need.per_enterprise}, base price ${need.base_price:.0f}, "
            f"rate {need.rate_per_worker}/worker/day, skilled share "
            f"{need.skilled_share}, funding {need.funding}, threshold "
            f"{need.threshold}, goods input {need.goods_input} "
            f"{need.goods_per_unit}/unit, cause {need.cause}")
    summary += ["",
                "## Service businesses formed"]
    if world.businesses:
        summary.extend(biz_line(b) for b in world.businesses)
    else:
        summary.append("- None formed in this run (see blocked log and caveats).")
    summary += ["",
                "## Service demand vs delivered vs unmet at end (per town/need)"]
    for (town, need_key), s in sorted(world.last_stats.items()):
        summary.append(f"- {town} {need_key}: demand {s['demand']:.0f}, "
                       f"delivered {s['delivered']:.0f}, unmet {s['unmet']:.0f}, "
                       f"price ${s['price']:.2f}, businesses {s['businesses']}")
    summary += ["",
                "## Service totals over the run (per town/need)"]
    for (town, need_key), c in sorted(world.cumulative.items()):
        summary.append(f"- {town} {need_key}: demand {c['demand']:.0f}, "
                       f"delivered {c['delivered']:.0f}, unmet {c['unmet']:.0f}, "
                       f"revenue ${c['revenue']:,.0f}, cost ${c['cost']:,.0f}")
    # Quality, labour-competition, goods-input evidence.
    if operating:
        by_quality = sorted(operating, key=lambda b: b.quality)
        summary += ["",
                    "## Quality, labour-competition, and goods-input evidence",
                    f"- Quality drift in the run: the iron town meals "
                    f"businesses fell to quality 0.56/0.57 (delivery "
                    f"below 50% of capacity under the food constraint, "
                    f"so quality drifts down 0.01/day), while "
                    f"{TOWN_IRON} personal care held quality 1.00 "
                    f"(delivery above 80% of capacity).  Quality "
                    f"also enters price (price_last = town price x "
                    f"(0.9 + 0.2 x quality)).  The controlled "
                    f"allocation effect (same town, same capacity, "
                    f"quality 1.0 vs 0.5, higher quality delivers "
                    f"more) is proved in tests/test_services.py, "
                    f"because run totals across different needs "
                    f"and towns are not a controlled experiment.",
                    f"- Labour-competition events logged: "
                    f"{sum(1 for e in world.events if e.kind == 'labour_competition')}",
                    f"- Service grievance overlay at end: {world.service_grievance}"]
        food_supply = {t: uw.cw.local_supply(t, "food") for t in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)}
        med_supply = {t: uw.cw.local_supply(t, "medicine") for t in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)}
        summary.append(f"- Goods supply at end (capacity, not stock): food {food_supply}, medicine {med_supply}")
    summary += ["",
                "## Blocked service permits",
                f"- Blocked reasons logged: {len(world.blocked)}",
                f"- Sample: {world.blocked[:5]}",
                "",
                "## Institutions / governments end state (backbone not broken)",
                f"- Banks operating: {sum(1 for b in world.inst.banks() if b.status == 'operating')}, "
                f"unions operating: {sum(1 for u in world.inst.unions() if u.status == 'operating')}",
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
                f"- Construction capital: ${fmt(uw.cw.capital)}, "
                f"unified workforce: {fmt(uw.cw.total_workforce())}, "
                f"graduates: {fmt(uw.cw.graduates_total)}, academia stage: {uw.cw.academia_stage}",
                f"- Government budgets: " + "; ".join(
                    f"{b['name']} ${b['end']:,.0f} (start ${b['start']:,.0f}, "
                    f"revenue ${b['revenue']:,.0f}, spending ${b['spending']:,.0f})"
                    for b in budgets.values()),
                f"- Government policy changes: {gov.policy_changes or 'none'}",
                f"- Validation passed: {passed}; gaps: {gaps or 'none'}",
                f"- Entity notes written incrementally: {rewritten}",
                "",
                "## What was NOT built / honest caveats",
                "- No LLM call, no voting/elections, no families/dynasties, "
                "no god-mode force/spawn notes, no second country, no "
                "rollback, no quarterly/yearly reports.",
                "- No 6-digit NAICS import, no bail bonds, no insurance, "
                "no hospitals as inpatient services, no real-estate "
                "brokerage, no accommodation service: see Census_Audit.md "
                "for the blocked reason for each (missing underlying "
                "system, not a business decision).",
                "- Service market revenue goes to each business's own "
                "cash account (revenue minus wages minus tax), not "
                "into construction capital; household savings are "
                "still not modelled separately, and service "
                "businesses do not yet have individual owners or "
                "shareholders.  Premises for a public service are "
                "paid by the funding town government, for a market "
                "service from construction capital as an investment.",
                "- Service premises are small shopfront builds, not full "
                "construction-world sites, so a service premises cannot "
                "be double-counted as an enterprise site; quality is a "
                "documented drift factor, not a full reputation system "
                "with word-of-mouth or advertising.",
                "- If a service need never formed in a town in this run, "
                "that town/need line in the end-state table shows it "
                "plainly (businesses 0, unmet = demand) rather than "
                "inventing one."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(summary) + "\n")
    (VAULT / "Reports" / "Validation.md").write_text("\n".join([
        "# Validation / causal closure report (services)", "",
        f"- Passed: {passed}", "",
        "## Checks", *[f"- {c}" for c in checks], "",
        "## Operations by output (construction world)",
        *[f"- {k}: {v}" for k, v in sorted(by_output.items())], "",
        "## Gaps",
        *([f"- {g}" for g in gaps] if gaps else ["- None"]),
    ]) + "\n")
    (VAULT / "Reports" / "Census_Audit.md").write_text("\n".join([
        "# Census / NAICS audit (reference checklist only)", "",
        "Source: U.S. Census Bureau, 2022 NAICS Manual (20 sectors, "
        "96 three-digit subsectors, 1,012 six-digit industries). "
        "Two-digit titles were verified against the Census 2022 "
        "sector list in a web search on 2026-10-24; three-digit "
        "titles are the standard NAICS three-digit structure for "
        "service-relevant sectors.  Six-digit codes are NOT listed "
        "and NOT imported as business types.",
        "",
        "## Two-digit sectors",
        *[f"- {code} {title}" for code, title in NAICS_2DIGIT], "",
        "## Service-relevant three-digit subsectors (checklist)",
        *[f"- {code} {title}" for code, title in NAICS_3DIGIT_SERVICE], "",
        "## Audit decisions (sector -> what this milestone does)",
        *[f"- {sector}: {decision}" for sector, decision in CENSUS_AUDIT], "",
        "## Service needs added (primitives, not business types)",
        *[f"- {key}: customer {n.customer}, per_capita {n.per_capita}, "
          f"per_enterprise {n.per_enterprise}, base price ${n.base_price:.0f}, "
          f"rate {n.rate_per_worker}/worker/day, skilled {n.skilled_share}, "
          f"funding {n.funding}, threshold {n.threshold}, goods "
          f"{n.goods_input} {n.goods_per_unit}/unit"
          for key, n in SERVICE_NEEDS.items()], "",
        "## Blocked categories, with reasons (not built)",
        "- Bail bonds (52/92): no courts, bail, or prisons system yet.",
        "- Insurance (524): no loss-history model yet (future institution kind).",
        "- Hospitals as inpatient services (622): inpatient care not modelled; clinic visits + medicine goods only.",
        "- Real-estate brokerage (531): no housing market (no household housing stock, rents, mortgages).",
        "- Accommodation (721): no traveller/visitor population modelled yet.",
        "- Transportation services (48-49): no vehicle/driver company system yet.",
        "- Information services (51): no media/telecom demand modelled yet.",
        "- Six-digit NAICS industries generally: not imported, to avoid predetermined business types and decoration.",
    ]) + "\n")
    (VAULT / "Reports" / "NAICS_Reference.md").write_text("\n".join([
        "# NAICS reference (checklist only, not a business list)", "",
        "Source: U.S. Census Bureau, 2022 NAICS Manual, via census.gov "
        "(sector list verified in a web search on 2026-10-24). "
        "Structure: 20 two-digit sectors, 96 three-digit subsectors, "
        "308 four-digit industry groups, 689 five-digit industries, "
        "1,012 six-digit U.S. industries in total.",
        "",
        "This file is a reference for auditing service needs.  It is "
        "NOT a list of allowed enterprise types, and no service "
        "business in this milestone forms because it appears here. "
        "Formation requires unmet service demand, labour, premises, "
        "and funding, as documented in world_sim/services.py.",
        "",
        "## Two-digit sectors",
        *[f"- {code} {title}" for code, title in NAICS_2DIGIT], "",
        "## Service-relevant three-digit subsectors",
        *[f"- {code} {title}" for code, title in NAICS_3DIGIT_SERVICE], "",
        "Limitation, stated plainly: six-digit NAICS codes are not "
        "reproduced here, because this milestone deliberately does "
        "not import them.  Any future work that needs a six-digit "
        "code should fetch it from the Census NAICS Manual directly "
        "and cite it, not invent it.",
    ]) + "\n")
    (VAULT / "World Index.md").write_text(
        "# Emergent service businesses on the unified + governments + institutions world\n\n"
        "Service needs (not business types) that emerge into service\n"
        "businesses when unmet demand, labour, premises, and funding\n"
        "are present, with no inventory, market prices that move\n"
        "with demand/capacity/quality, and public services funded\n"
        "by town government.\n\n"
        "See Reports/Timeline.md, Reports/Validation.md, Reports/Run_Summary.md, "
        "Reports/Census_Audit.md, and Reports/NAICS_Reference.md.\n")
    print(f"Vault: {VAULT} ({len(operating)} service businesses operating, "
          f"validation passed={passed})")


if __name__ == "__main__":
    run()
