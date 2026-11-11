"""Communication/tech trees (1995 start), budgets (all three),
and families/dynasties — on top of the companies backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

Backbone: FamiliesWorld (ExchangeWorld over CompaniesWorld:
unified + governments + institutions + services + courts/
trades/classes/cultures + companies/corporations + stock
exchange + bracket taxes + utilities + generalised waste
hauling + communication + budgets + families).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
family formation, tech unlock, communication build,
inheritance, or budget outcome is scripted for a specific
entity.

Starting technology: 1995 (landlines, early cell, early
internet, satellites already present).  Morse -> radio ->
cell -> internet -> satellite is the historical ladder, not
the starting point; this run progresses FORWARD from 1995.

Run:  python run_families_budgets_communication.py
Vault: Families_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode force/spawn notes,
no rollback, no second country (the first entry only), no ageing
(succession is by headship term / company closure / court
role removal, NOT by age).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)

from pathlib import Path

from world_sim.families import FamiliesWorld
from world_sim.services import TOWNS
from world_sim.unified_world import UnifiedEvent

VAULT = VAULTS_ROOT / "Families_Vault"
DAYS = 75
SEED = 20261024


def fmt(x):
    try:
        return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"
    except Exception:
        return str(x)


def run() -> None:
    world = FamiliesWorld(seed=SEED)
    comp = world.comp
    cw = world.cw
    uw = comp.base.uw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    seen_families = set()
    seen_telecom = set()
    firsts = {}

    def note_first(key, day, value):
        if key not in firsts:
            firsts[key] = (day, value)

    print("Day | Ops | Families | Telecom | Tech unlocked | Delay")
    for day in range(1, DAYS + 1):
        if day == 22:
            uw.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        # Firsts.
        for fam in world.families.values():
            if fam.origin == "important":
                note_first("family_important", fam.formed_day, fam.name)
            if fam.origin == "pop":
                note_first("family_pop", fam.formed_day, fam.name)
            if fam.succession_history:
                note_first("succession", day, fam.succession_history[0])
            if fam.controls:
                note_first("dynasty_control", day,
                           f"{fam.name} controls {fam.controls[0]}")
        for node in world.comm.nodes:
            if node.status == "operating":
                note_first("telecom", node.formed_day, node.town)
        for key, tech in world.comm.technologies.items():
            if tech.unlocked_day is not None:
                note_first(f"tech_{key}", tech.unlocked_day, tech.name)
        # Entities (first-seen only).
        for fam in world.families.values():
            if fam.entity_id not in seen_families:
                seen_families.add(fam.entity_id)
                members = ", ".join(
                    f"{m.name} (rel {m.relationship:.2f})"
                    for m in fam.members)
                (VAULT / "Entities" / f"{fam.entity_id}.md").write_text(
                    f"# {fam.name}\n\n- Entity: `{fam.entity_id}`\n"
                    f"- Origin: {fam.origin}, town: {fam.town}, tier: {fam.tier}\n"
                    f"- Founder: {fam.founder_name}, formed day {fam.formed_day}\n"
                    f"- Office: {fam.office or 'none'}, faction: {fam.faction or 'none'}\n"
                    f"- Members: {members}\n"
                    f"- Seed wealth (from pop pools): ${fam.cash_start:,.2f}\n")
        for node in world.comm.nodes:
            if node.company_id not in seen_telecom and node.status == "operating":
                seen_telecom.add(node.company_id)
                (VAULT / "Entities" / f"telecom_{node.town}.md").write_text(
                    f"# Telecom — {node.town}\n\n- Town: {node.town}, formed day {node.formed_day}\n")
        snap = {
            "day": day, "ops": len(cw.operations),
            "capital": cw.capital, "academia": cw.academia_stage,
            "companies": len([c for c in comp.registry.companies.values()
                              if c.status == "operating"]),
            "corps": len(comp.registry.corporations),
            "listings": len(world.base.operating_listings()),
            "trades": len(world.base.trades_list),
            "families": len(world.families),
            "families_important": len([f for f in world.families.values()
                                       if f.origin == "important"]),
            "families_pop": len([f for f in world.families.values()
                                 if f.origin == "pop"]),
            "successions": sum(f.succession_count
                               for f in world.families.values()),
            "telecom_op": len(world.comm.operating_nodes()),
            "tech": sum(1 for t in world.comm.technologies.values()
                        if t.unlocked_day is not None),
            "delay": dict(world.comm.delay_days),
            "income_factor": dict(world.budgets.income_factor_by_town),
            "family_wealth": sum(
                f.wealth(f.shares_value(world.base))
                for f in world.families.values()),
            "family_deposits": sum(f.deposit for f in world.families.values()),
            "pop_pool_cash": sum(p.cash for p in world.pop_pools),
        }
        daily.append(snap)
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations: {snap['ops']}, construction investment capital: "
            f"${snap['capital']:,.2f}, academia stage: {snap['academia']}\n"
            f"- Companies operating: {snap['companies']}, corporations: {snap['corps']}, "
            f"listings: {snap['listings']}, trades: {snap['trades']}\n"
            f"- Families: {snap['families']} (important {snap['families_important']}, "
            f"pop {snap['families_pop']}), successions: {snap['successions']}\n"
            f"- Telecom operating: {snap['telecom_op']}, tech tiers unlocked: {snap['tech']}\n"
            f"- Information delay by town: {snap['delay']}\n"
            f"- Income factor by town: {snap['income_factor']}\n"
            f"- Family wealth total: ${snap['family_wealth']:,.2f}, family bank deposits: "
            f"${snap['family_deposits']:,.2f}, pop-pool cash: ${snap['pop_pool_cash']:,.2f}\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['families']} | "
                  f"{snap['telecom_op']} | {snap['tech']} | {snap['delay']}")

    # ---- Reports ------------------------------------------------------
    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Families report.
    lines = ["# Families and Dynasties\n\n",
             "Names are generated from surnames/companies + towns, not a preset list. "
             "Wealth = cash + bank deposits + shares at last price. "
             "Succession is by headship term (45 days), home-company closure, or court "
             "role removal — NOT by ageing (age cohorts are not built).\n\n"]
    for fam in sorted(world.families.values(), key=lambda f: f.name):
        holdings = fam.holdings_detail(world.base)
        lines.append(
            f"- {fam.name} ({fam.origin}, {fam.town}, tier {fam.tier}, formed day "
            f"{fam.formed_day}, founder {fam.founder_name}, head {fam.head_name}): "
            f"cash ${fam.cash:,.2f}, deposits ${fam.deposit:,.2f}, shares "
            f"${fam.shares_value(world.base):,.2f} {holdings}, wealth "
            f"${fam.wealth(fam.shares_value(world.base)):,.2f}, seed "
            f"${fam.cash_start:,.2f}, dividends ${fam.dividends_total:,.2f}, "
            f"share purchases ${fam.share_purchases:,.2f}, share sales "
            f"${fam.share_sales:,.2f}, office {fam.office or 'none'}, "
            f"controls {fam.controls or 'none'}, successions "
            f"{fam.succession_count}\n")
        for record in fam.succession_history:
            lines.append(f"  - {record}\n")
    lines.append("\n## Pop-pool vs family holdings (separate)\n\n")
    lines.append(
        f"- Pop-pool cash at end: ${sum(p.cash for p in world.pop_pools):,.2f} "
        f"(seeded $54,000, minus family seeds transferred, plus trades/dividends).\n"
        f"- Family cash at end: ${sum(f.cash for f in world.families.values()):,.2f}, "
        f"family deposits: ${sum(f.deposit for f in world.families.values()):,.2f}.\n"
        "- Aggregate pop pools REMAIN for non-family pops; individual investing is "
        "therefore not claimed complete — families invest individually, non-family "
        "pops still invest only through aggregate pools.\n")
    (VAULT / "Reports" / "Families.md").write_text("".join(lines))

    # Communication report.
    lines = ["# Communication and Tech Trees\n\n",
             "Starting technology: 1995 (landlines, early cell, early internet, "
             "satellites already present). Morse -> radio -> cell -> internet -> "
             "satellite is the historical ladder, not the starting point; this run "
             "progresses FORWARD from 1995.\n\n",
             "## Baseline (1995, present at start)\n\n",
             "- landline_1995, early_cell_1995, early_internet_1995, satellite_1995\n\n",
             "## Telecom infrastructure by town\n\n"]
    for node in world.comm.nodes:
        comp_obj = comp.registry.companies[node.company_id]
        lines.append(
            f"- {node.town} ({node.status}, formed day {node.formed_day}): "
            f"delivered today {node.delivered_today:.1f} vs demand "
            f"{node.demand_today:.1f}, delivered total "
            f"{comp_obj.delivered_total:.1f}, demand total "
            f"{comp_obj.demand_total:.1f}, billed ${node.billed_total:,.2f}, "
            f"company cash ${comp_obj.cash:,.2f}\n")
    lines.append("\n## Tech tiers (general framework)\n\n")
    for key, tech in world.comm.technologies.items():
        proj = world.comm.projects[key]
        lines.append(
            f"- {tech.name} ({tech.branch}, threshold {tech.threshold}): "
            f"{'unlocked day ' + str(tech.unlocked_day) if tech.unlocked_day is not None else 'NOT unlocked, research output ' + f'{proj.output:.1f}'}; "
            f"effect: {tech.effect}\n")
    lines.append("\n## Information delay\n\n")
    lines.append(
        f"- Delay days by town at end: {world.comm.delay_days}\n"
        f"- Delay formula: clamp(1 - broadband bonus + shortfall penalty, 0, 3); "
        f"at the 1995 baseline delay is 1 day, after broadband it falls to 0 days "
        f"for a well-served town.\n"
        f"- Delayed signals delivered in run: {len(world.comm.signals_delivered)}, "
        f"still queued: {len(world.comm.signals_queued)}.\n"
        "- Families use DELIVERED signals only for relationship drift, so a "
        "worse-connected town genuinely reacts later.\n")
    lines.append("\n## Communication events\n\n")
    for e in world.comm.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Communication.md").write_text("".join(lines))

    # Budgets report.
    lines = ["# Budgets\n\n"]
    lines.append("## Household / family budgets\n\n")
    for fam in sorted(world.families.values(), key=lambda f: f.name):
        b = world.budgets.household.get(fam.entity_id)
        if b is None:
            continue
        lines.append(
            f"- {fam.name} ({fam.town}, tier {fam.tier}): income "
            f"${b.income_total:,.2f}, spending ${b.spending_total:,.2f} "
            f"({b.spending_by_kind}), tax ${b.tax_total:,.2f}, savings "
            f"${b.savings_total:,.2f}, deposited (gross) "
            f"${b.deposits_total:,.2f}, dividends ${fam.dividends_total:,.2f}\n")
    lines.append(
        f"\n- Bank deposits with a household-savings component: family deposits "
        f"${sum(f.deposit for f in world.families.values()):,.2f} at end, deposited "
        f"into operating banks in families' towns where a bank operates; where no "
        f"bank operates, savings stay as family cash (undeposited, reported as cash).\n"
        f"- Income factor by town at end: {world.budgets.income_factor_by_town} "
        f"(baseline per capita by town: {world.budgets.baseline_per_capita}). "
        f"Service demand is multiplied by this factor (floor 0.75); if the factor "
        f"stayed at 1.00 in a town, that town's spendable wealth did not fall below "
        f"its day-1 baseline.\n\n")
    lines.append("## Company budgets (planned vs actual, variance)\n\n")
    comp_var = world.budgets.company_variance(DAYS)
    for row in comp_var:
        c = row["company"]
        lines.append(
            f"- {c.name} ({c.town}, {c.status}): planned revenue/day "
            f"${row['planned_rev']:,.2f}, actual ${row['actual_rev']:,.2f}; planned "
            f"wages/day ${row['planned_wages']:,.2f}, actual "
            f"${row['actual_wages']:,.2f}; planned tax/day "
            f"${row['planned_tax']:,.2f}, actual ${row['actual_tax']:,.2f}; "
            f"decision: {row['decision']}\n")
    lines.append("\n## Government budget planning (planned vs actual)\n\n")
    for row in world.budgets.government_variance():
        gov = row["gov"]
        plan = row["plan"]
        lines.append(
            f"- {gov.name} ({gov.level}): planned revenue "
            f"${plan.planned_revenue:,.2f}, actual ${gov.revenue_total:,.2f} "
            f"(variance ${row['rev_var']:,.2f}); planned spending "
            f"${plan.planned_spending:,.2f}, actual ${gov.spending_total:,.2f} "
            f"(variance ${row['spend_var']:,.2f}); treasury "
            f"${gov.treasury:,.2f} reconciles: {gov.reconciles()}; response: "
            f"{row['response']}\n")
    (VAULT / "Reports" / "Budgets.md").write_text("".join(lines))

    # Timeline.
    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(
            f"- Day {snap['day']}: ops {snap['ops']}, capital "
            f"${snap['capital']:,.0f}, academia stage {snap['academia']}, "
            f"families {snap['families']} (important "
            f"{snap['families_important']}, pop {snap['families_pop']}), "
            f"successions {snap['successions']}, telecom "
            f"{snap['telecom_op']} operating, tech {snap['tech']} unlocked, "
            f"delay {snap['delay']}, income factor {snap['income_factor']}\n")
    lines.append("\n## Firsts\n\n")
    for key, (day, value) in sorted(firsts.items(), key=lambda kv: kv[1][0]):
        lines.append(f"- {key}: day {day}: {value}\n")
    lines.append("\n## Families / communication / budget events\n\n")
    for e in world.events + world.comm.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    # Run summary.
    ops = len(cw.operations)
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Communication/Tech Trees (1995), Budgets (all three), Families/Dynasties\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        f"- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n"
        f"- No family formation, tech unlock, communication build, inheritance, or budget outcome was scripted for a specific entity.\n\n"
        "## Families and dynasties\n\n"
        f"- Families total: {len(world.families)} (important "
        f"{len([f for f in world.families.values() if f.origin == 'important'])}, pop "
        f"{len([f for f in world.families.values() if f.origin == 'pop'])}).\n"
        f"- First important family: {firsts.get('family_important', ('?', '?'))}; "
        f"first pop family: {firsts.get('family_pop', ('?', '?'))}.\n"
        f"- Successions total: {sum(f.succession_count for f in world.families.values())}; "
        f"first: {firsts.get('succession', ('?', '?'))}.\n"
        f"- Dynasty corporate control: {firsts.get('dynasty_control', ('none in run', ''))}; "
        f"families controlling a corporation at end: "
        f"{[f.name + ' controls ' + ', '.join(f.controls) for f in world.families.values() if f.controls] or 'none'}.\n"
        f"- Families holding a government office at end: "
        f"{[f.name + ' — ' + f.office for f in world.families.values() if f.office] or 'none'}.\n"
        f"- Family wealth total: ${sum(f.wealth(f.shares_value(world.base)) for f in world.families.values()):,.2f} "
        f"(cash ${sum(f.cash for f in world.families.values()):,.2f}, deposits "
        f"${sum(f.deposit for f in world.families.values()):,.2f}, shares "
        f"${sum(f.shares_value(world.base) for f in world.families.values()):,.2f}).\n"
        f"- Pop-pool cash at end: ${sum(p.cash for p in world.pop_pools):,.2f} (seeded $54,000, minus family seeds, plus trades/dividends).\n"
        "- Individual pop investing moved from aggregate pools toward family accounts where families exist; "
        "aggregate pools REMAIN for non-family pops, so individual investing is NOT claimed complete.\n\n"
        "## Communication and tech trees\n\n"
        f"- Telecom operating at end: {len(world.comm.operating_nodes())} "
        f"({[(n.town, n.formed_day) for n in world.comm.operating_nodes()]}).\n"
        f"- Tech tiers unlocked: {[(t.name, t.unlocked_day) for t in world.comm.technologies.values() if t.unlocked_day is not None] or 'none'}.\n"
        f"- Tech tiers not unlocked: {[(t.name, world.comm.projects[k].output) for k, t in world.comm.technologies.items() if t.unlocked_day is None] or 'none'}.\n"
        f"- Information delay by town at end: {world.comm.delay_days}; delayed signals delivered: "
        f"{len(world.comm.signals_delivered)}, queued: {len(world.comm.signals_queued)}.\n"
        "- Starting technology is 1995, not morse; forward tiers are broadband, mobile internet, "
        "smartphone mobile, plus one non-communication tier (recycling efficiency) through the same framework.\n\n"
        "## Budgets\n\n"
        f"- Household/family budgets: {len(world.budgets.household)} families with income/spending/tax/savings reported in Budgets.md.\n"
        f"- Company budgets: {len(comp_var)} operating companies with planned vs actual and a decision in Budgets.md.\n"
        f"- Government budgets: {len(world.gov.governments)} governments with planned vs actual and a response in Budgets.md; "
        f"all reconcile: {all(g.reconciles() for g in world.gov.governments.values())}.\n"
        f"- Income factor by town at end: {world.budgets.income_factor_by_town} — service demand is multiplied by this factor (floor 0.75).\n"
        f"- Family bank deposits at end: ${sum(f.deposit for f in world.families.values()):,.2f} (household-savings component of bank deposits, where a bank operates in the family's town).\n\n"
        "## Construction vs companies run\n\n"
        f"- Construction end state: {ops} operations, construction investment capital "
        f"${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Companies run (comparison): 86 operations, stage 4.\n"
        f"- Exchange at end: {world.base.exchange.name if world.base.exchange else 'none'}, "
        f"listings {len(world.base.operating_listings())}, trades {len(world.base.trades_list)} "
        f"(plus {world.family_direct_trades} direct family trades and {world.family_trades_count} family appearances in exchange-round trades).\n\n"
        "## Honest caveats\n\n"
        "- Succession is NOT by ageing: age cohorts are not built. Succession triggers are headship term (45 days), "
        "home-company closure, or court role removal naming the home company.\n"
        "- Family office succession updates the backbone government holder to the heir; if the heir's relationship "
        "< 0.60, the office is recorded as lost to the family and the backbone holder is left unchanged.\n"
        "- Control stake is 10% + largest holder (documented sim proxy), not a claim that US law sets control at 10%.\n"
        "- Family income/spending are external flows documented like service revenue (the backbone wage is $2/day "
        "for all workers and does not contain office pay or dividend income); family tax, dividends, share trades, "
        "and bank deposits ARE real transfers and reconcile.\n"
        "- Aggregate pop pools remain for non-family pops; bank deposits for non-family pops are still the "
        "backbone's town-margin proxy, plus the new family-deposit component.\n"
        "- Within-town wiring detail is not modelled (as with within-town grid distribution).\n"
        "- Other tech branches beyond communication + recycling are framework-only in this milestone: a technology "
        "can be defined as a research problem, but only the tiers listed above were proved.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, "
        "family names, company names, or ticker lists.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia {cw.academia_stage}, "
          f"families {len(world.families)}, telecom "
          f"{len(world.comm.operating_nodes())}, tech "
          f"{sum(1 for t in world.comm.technologies.values() if t.unlocked_day is not None)}, "
          f"validate {passed}")


if __name__ == "__main__":
    run()
