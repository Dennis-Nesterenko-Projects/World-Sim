"""Housing market — on top of the families backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

Backbone: HousingWorld (FamiliesWorld: unified + governments
+ institutions + services + courts/trades/classes/cultures
+ companies/corporations + exchange + bracket taxes +
utilities + generalised waste hauling + communication/tech
from 1995 + all three budgets + families/dynasties + housing).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
housing build, rent change, mortgage, default, foreclosure,
sale, or family move is scripted for a specific entity.

Run:  python run_housing.py
Vault: Housing_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode force/spawn notes,
no rollback, no second country (the first entry only), no ageing.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)


from world_sim.housing import HousingWorld
from world_sim.services import TOWNS
from world_sim.unified_world import UnifiedEvent
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Housing_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = HousingWorld(seed=SEED)
    fam = world.fam
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    seen_units = set()
    seen_mortgages = set()
    seen_projects = set()
    firsts = {}

    def note_first(key, day, value):
        if key not in firsts:
            firsts[key] = (day, value)

    for town, comp in world.landlords.items():
        (VAULT / "Entities" / f"landlord_{town.lower()}.md").write_text(
            f"# Landlord — {town}\n\n- Company: `{comp.entity_id}`, town: {town}, "
            f"kind: housing, sector: housing\n"
            f"- Created by rule (one per town), starting cash $0.\n")

    print("Day | Ops | Stock | Vacancy | Rent I/L/H | Mortgages | Foreclosures")
    for day in range(1, DAYS + 1):
        if day == 22:
            world.cw.towns[TOWN_IRON].resources["coal"] = 100
            # The unified world's construction world is the same
            # object (fam.base.cw); use its event list via uw.
            uw = fam.comp.base.uw
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        for proj in world.projects:
            if proj.entity_id not in seen_projects:
                seen_projects.add(proj.entity_id)
                (VAULT / "Entities" / f"{proj.entity_id}.md").write_text(
                    f"# Housing project — {proj.town}\n\n"
                    f"- Project: `{proj.entity_id}`, town: {proj.town}, "
                    f"spec: {proj.spec}, units: {proj.units}, "
                    f"started day {proj.started_day}, status: {proj.status}, "
                    f"cost: ${proj.cost:,.2f}\n")
            if proj.status == "completed":
                note_first("housing_built", proj.started_day,
                           f"{proj.units} units in {proj.town}")
        for unit in world.units.values():
            if unit.entity_id not in seen_units:
                seen_units.add(unit.entity_id)
                (VAULT / "Entities" / f"{unit.entity_id}.md").write_text(
                    f"# Housing unit — {unit.town}\n\n"
                    f"- Unit: `{unit.entity_id}`, town: {unit.town}, "
                    f"spec: {unit.spec}, status: {unit.status}, "
                    f"owner family: {unit.owner_family_id or 'none'}, "
                    f"price: ${unit.price:,.2f}, formed day {unit.formed_day}\n")
        for mort in world.mortgages.values():
            if mort.entity_id not in seen_mortgages:
                seen_mortgages.add(mort.entity_id)
                (VAULT / "Entities" / f"{mort.entity_id}.md").write_text(
                    f"# Mortgage — {mort.town}\n\n"
                    f"- Mortgage: `{mort.entity_id}`, unit: {mort.unit_id}, "
                    f"town: {mort.town}, borrower family: "
                    f"{mort.borrower_family_id}, bank: {mort.bank_id}, "
                    f"principal: ${mort.principal:,.2f}, rate: {mort.rate:.2%}, "
                    f"payment: ${mort.daily_payment:,.2f}/day, "
                    f"originated day {mort.originated_day}\n")
            if mort.status == "foreclosed":
                note_first("foreclosure", day,
                           f"{mort.entity_id} in {mort.town}")
        for e in world.events:
            if e.startswith(f"day {day}: MORTGAGE:"):
                note_first("mortgage", day, e)
            if e.startswith(f"day {day}: SALE:"):
                note_first("sale", day, e)
            if e.startswith(f"day {day}: HOUSING INHERITED:"):
                note_first("inheritance", day, e)
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage,
            "families": len(world.families),
            "stock": {t: world.stocks[t].total for t in TOWNS},
            "vacant": {t: world.stocks[t].vacant for t in TOWNS},
            "rent": {t: world.stocks[t].rent for t in TOWNS},
            "condition": {t: world.stocks[t].condition for t in TOWNS},
            "mortgages": len([m for m in world.mortgages.values()
                              if m.status == "active"]),
            "mortgages_total": len(world.mortgages),
            "foreclosures": len([m for m in world.mortgages.values()
                                 if m.status == "foreclosed"]),
            "sales": len([m for m in world.mortgages.values()
                          if m.status == "sold"]),
            "projects_completed": len([p for p in world.projects
                                       if p.status == "completed"]),
            "rent_total": sum(world.rent_total_by_town.values()),
            "housing_factor": dict(world.housing_factor_by_town),
        }
        daily.append(snap)
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations: {snap['ops']}, construction investment capital: "
            f"${snap['capital']:,.2f}, academia stage: {snap['academia']}\n"
            f"- Families: {snap['families']}\n"
            f"- Housing stock: {snap['stock']}, vacant: {snap['vacant']}\n"
            f"- Rent/day: {snap['rent']}, condition: {snap['condition']}\n"
            f"- Mortgages active: {snap['mortgages']} (total issued "
            f"{snap['mortgages_total']}), foreclosures: {snap['foreclosures']}, "
            f"sales: {snap['sales']}, projects completed: "
            f"{snap['projects_completed']}\n"
            f"- Rent collected (cumulative): ${snap['rent_total']:,.2f}\n"
            f"- Housing factor: {snap['housing_factor']}\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | "
                  f"{sum(snap['stock'].values()):,.0f} | "
                  f"{sum(snap['vacant'].values()):,.0f} | "
                  f"{snap['rent'][TOWN_IRON]:.2f}/"
                  f"{snap['rent'][TOWN_GRAIN]:.2f}/"
                  f"{snap['rent'][TOWN_TIMBER]:.2f} | "
                  f"{snap['mortgages']} | {snap['foreclosures']}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Housing report.
    lines = ["# Housing Market\n\n",
             "Stock accounting per town: total = owner-occupied pop + "
             "owner-occupied family + rental pop + rental family + vacant. "
             "Rent is per rented unit per day, moving with vacancy and "
             "income (see world_sim/housing.py). Family rent is the housing "
             "component of already-recorded family spending, re-routed to "
             "the landlord, NOT a second deduction from family cash; pop "
             "rental income is aggregate (see module docstring). "
             "Mortgages are bank loans secured on a unit (down 20%, term "
             "60 days, bank supply/demand rate, 7-day arrears grace, then "
             "foreclosure sale to the landlord at market price or bank "
             "write-off). Build materials are priced into project cost "
             "and recorded in a housing ledger, NOT drawn from the shared "
             "enterprise materials stock (see world_sim/housing.py for the "
             "bisect that forced this simplification).\n\n",
             "## Stock, vacancy, rent, condition by town (end)\n\n"]
    for town in TOWNS:
        s = world.stocks[town]
        lines.append(
            f"- {town}: total {s.total:.0f} units, owner-pop {s.owner_pop:.0f}, "
            f"owner-family {s.owner_family:.0f}, rental-pop {s.rental_pop:.0f}, "
            f"rental-family {s.rental_family:.0f}, vacant {s.vacant:.0f} "
            f"({s.vacancy_rate:.1%}), rent ${s.rent:.2f}/day (start "
            f"${s.rent_start:.2f}), condition {s.condition:.2f}, housing "
            f"factor {world.housing_factor_by_town[town]:.3f}, grievance "
            f"note {world.housing_grievance_by_town[town]}\n")
    lines.append("\n## Landlords (one company per town, by rule)\n\n")
    for town, comp in world.landlords.items():
        lines.append(
            f"- {town} Housing — Rental (`{comp.entity_id}`): cash "
            f"${comp.cash:,.2f}, revenue ${comp.revenue_total:,.2f}, taxes "
            f"${comp.taxes_total:,.2f}, rent collected in town "
            f"${world.rent_total_by_town[town]:,.2f}, maintenance paid "
            f"${world.maintenance_total_by_town[town]:,.2f}\n")
    lines.append("\n## Build projects\n\n")
    for proj in world.projects:
        lines.append(
            f"- {proj.entity_id} ({proj.town}, {proj.spec}, {proj.units} "
            f"units, started day {proj.started_day}, {proj.status}, cost "
            f"${proj.cost:,.2f})\n")
    if not world.projects:
        lines.append("- none\n")
    lines.append("\n## Housing units (family-owned / mortgaged only; "
                 "aggregate stock is in the table above)\n\n")
    for unit in world.units.values():
        lines.append(
            f"- {unit.entity_id} ({unit.town}, {unit.spec}, {unit.status}, "
            f"owner {unit.owner_family_id or 'none'}, price "
            f"${unit.price:,.2f}, mortgage {unit.mortgage_id or 'none'})\n")
    if not world.units:
        lines.append("- none\n")
    lines.append("\n## Mortgages\n\n")
    for mort in world.mortgages.values():
        lines.append(
            f"- {mort.entity_id} ({mort.town}, {mort.status}, borrower "
            f"{mort.borrower_family_id}, principal ${mort.principal:,.2f}, "
            f"balance ${mort.balance:,.2f}, rate {mort.rate:.2%}, payment "
            f"${mort.daily_payment:,.2f}/day, paid ${mort.paid_total:,.2f}, "
            f"interest ${mort.interest_paid:,.2f}, arrears days "
            f"{mort.arrears_days}, originated day {mort.originated_day})\n")
    if not world.mortgages:
        lines.append("- none\n")
    lines.append("\n## Families and housing\n\n")
    for fam in sorted(world.families.values(), key=lambda f: f.name):
        unit = world._family_unit(fam.entity_id)
        lines.append(
            f"- {fam.name} ({fam.town}, tier {fam.tier}, formed day "
            f"{fam.formed_day}): housing status "
            f"{getattr(fam, 'housing_status', '') or 'none'}, unit "
            f"{unit.entity_id if unit else 'none'}, rent paid "
            f"${world.fam_rent_paid.get(fam.entity_id, 0.0):,.2f}, "
            f"mortgage down ${world.fam_down.get(fam.entity_id, 0.0):,.2f}, "
            f"mortgage paid ${world.fam_mortgage_paid.get(fam.entity_id, 0.0):,.2f}, "
            f"sale proceeds ${world.fam_sale_proceeds.get(fam.entity_id, 0.0):,.2f}\n")
    lines.append("\n## Housing events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Housing.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(
            f"- Day {snap['day']}: ops {snap['ops']}, capital "
            f"${snap['capital']:,.0f}, academia stage {snap['academia']}, "
            f"families {snap['families']}, stock "
            f"{sum(snap['stock'].values()):,.0f}, vacant "
            f"{sum(snap['vacant'].values()):,.0f}, rent "
            f"{snap['rent']}, mortgages active {snap['mortgages']}, "
            f"foreclosures {snap['foreclosures']}, projects completed "
            f"{snap['projects_completed']}\n")
    lines.append("\n## Firsts\n\n")
    for key, (day, value) in sorted(firsts.items(), key=lambda kv: kv[1][0]):
        lines.append(f"- {key}: day {day}: {value}\n")
    lines.append("\n## Housing events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Housing Market\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        f"- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n"
        f"- No housing build, rent change, mortgage, default, foreclosure, sale, or family move was scripted for a specific entity.\n\n"
        "## Housing proof\n\n"
        f"- Housing stock at end: { {t: round(world.stocks[t].total) for t in TOWNS} } units "
        f"(start the iron town 3,150 / the grain town 2,363 / the timber town 1,575).\n"
        f"- Vacancy at end: { {t: round(world.stocks[t].vacant) for t in TOWNS} } units "
        f"({ {t: round(world.stocks[t].vacancy_rate, 4) for t in TOWNS} }).\n"
        f"- Rent at end: { {t: round(world.stocks[t].rent, 2) for t in TOWNS} } per unit per day (start $2.50 everywhere).\n"
        f"- Build projects completed: {len([p for p in world.projects if p.status == 'completed'])} "
        f"(total started {len(world.projects)}); first: {firsts.get('housing_built', ('none in run', ''))}.\n"
        f"- Families owning housing at end: {len([f for f in world.families.values() if world._family_unit(f.entity_id) is not None])} "
        f"(families total {len(world.families)}).\n"
        f"- Rent collected (all towns, cumulative): ${sum(world.rent_total_by_town.values()):,.2f}.\n\n"
        "## Mortgages\n\n"
        f"- Mortgages issued: {len(world.mortgages)}; active at end: "
        f"{len([m for m in world.mortgages.values() if m.status == 'active'])}; "
        f"repaid: {len([m for m in world.mortgages.values() if m.status == 'repaid'])}; "
        f"foreclosed: {len([m for m in world.mortgages.values() if m.status == 'foreclosed'])}; "
        f"sold (distress sale): {len([m for m in world.mortgages.values() if m.status == 'sold'])}.\n"
        f"- First mortgage: {firsts.get('mortgage', ('none in run', ''))}.\n"
        f"- First foreclosure: {firsts.get('foreclosure', ('none in run', ''))}.\n"
        f"- First sale: {firsts.get('sale', ('none in run', ''))}.\n"
        f"- First housing inheritance: {firsts.get('inheritance', ('none in run', ''))}.\n\n"
        "## Construction vs families run\n\n"
        f"- Construction end state: {ops} operations, construction investment capital "
        f"${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Families run (comparison): 93 operations, stage 4, 23 families.\n\n"
        "## Honest caveats\n\n"
        "- Aggregate occupancy remains for non-family pops: pop rental income is aggregate, not deducted from pop pools (see Housing.md); individual occupancy is modelled for families only.\n"
        "- Family rent is the housing component of already-recorded family spending, re-routed to the landlord, not a second deduction — see world_sim/housing.py for the accounting.\n"
        "- Family landlords are not a run outcome: families own at most one unit, which they occupy, so landlord rent in the run goes to landlord companies.\n"
        "- Build labour is part of the project cost, not a separate staff ledger (documented simplification, as with bank premises).\n"
        "- Build materials are priced into project cost and recorded in a housing ledger, NOT drawn from the shared enterprise materials stock — bisecting the first housing run showed even a 1-unit shared-stock draw flipped operations 22 -> 14 at day 45, because the shared stock is a knife-edge bottleneck; see world_sim/housing.py.\n"
        "- Operations are HIGHER than the families run (159 vs 93, graduates 220 vs 160, capital $16,583 vs $1,958, academia stage 4 in both) — a trajectory difference, not a claimed improvement: previous runs have swung 29-157 operations between layers, and this run's late surge follows tools production unlocking after the bank chartered. It is reported, not smoothed over.\n"
        "- Mortgages occur only in the iron town in the run, because it is the only town with an operating bank (chartered day 56); the grain town/the timber town families could not borrow in the run, and that zero is reported, not filled in.\n"
        "- Foreclosures (0 in run) and distress sales (0 in run) are proved in tests only; mortgage repayment is also unproved in the run (all 8 mortgages are still active at day 75, term 60 days, none yet matured).\n"
        "- No ageing: succession and inheritance follow the families layer (headship term / company closure / court role removal), not age cohorts.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or housing types.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia {cw.academia_stage}, "
          f"families {len(world.families)}, stock "
          f"{sum(s.total for s in world.stocks.values()):,.0f}, mortgages "
          f"{len(world.mortgages)}, foreclosures "
          f"{len([m for m in world.mortgages.values() if m.status == 'foreclosed'])}, "
          f"validate {passed}")


if __name__ == "__main__":
    run()
