"""Heavy machinery layer -- 75-day run.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py, it does NOT touch LongRun_Vault/
or any checkpoint file, and it does NOT attempt a 360-day
pilot or a 3,600-day run (those are the main agent's
sequencing, after verification).

Run:  python run_machinery.py
Vault: Machinery_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.

ONE labelled run-scenario event only: day-22 the iron town
coal seam thinning 300 -> 100, as in previous runs.  No
god-mode interventions are re-applied.  No specific
machine, manufacturer, enterprise, or delivery is
scripted for a specific day.

Machinery is a layer ledger, stated plainly in the
Machinery report: manufacturers, owner accounts, town
pools, the supplier, and the haul fund are this layer's
cash, never added to a backbone total, and no backbone
operation capacity, workforce, or cash is mutated.  The
machine factor per enterprise is a layer index, not a
backbone write.  Vehicles are untouched in this milestone
(see Machinery.md for the named delivery-leg follow-on).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from runners.run_evidence_common import _slug
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)


from world_sim.machinery import (SPECS, MachineryWorld, build_price,
                               is_oversize, loads_for)
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Machinery_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = MachineryWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Eligible | Mfr | Manufactured | Delivered | In transit | Live")
    for day in range(1, DAYS + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day. "
                "No closure is scripted; closures follow from the "
                "starvation rule.")
        world.step()
        tot = world.totals()
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone): {len(cw.operations)}, construction "
                 f"investment capital: ${cw.capital:,.2f}, academia stage: "
                 f"{cw.academia_stage} (graduates {cw.graduates_total:.0f})\n",
                 f"- Demographics total: {tot['demographics_total']:.1f}; "
                 f"expansion-ledger total: {tot['expansion_population_total']:.1f}\n",
                 f"- Settlements operating: {tot['settlements_operating']:.0f}, "
                 f"settlement population {tot['settlements_population']:.1f}, "
                 f"capital fund ${tot['capital_fund_balance']:,.2f}\n",
                 f"- Eligible enterprises: {tot['mach_eligible_enterprises']:.0f}; "
                 f"machinery manufacturers operating: {tot['mach_manufacturers']:.0f}\n",
                 f"- Machines manufactured: {tot['mach_manufactured']:.0f}, "
                 f"delivered: {tot['mach_delivered']:.0f}, in transit: "
                 f"{tot['mach_in_transit']:.0f}, live: {tot['mach_live']:.0f} "
                 f"(operating {tot['mach_operating']:.0f}, broken "
                 f"{tot['mach_broken']:.0f}), scrapped: {tot['mach_scrapped']:.0f}, "
                 f"resales: {tot['mach_resales']:.0f}\n",
                 f"- By class (live): earthmoving {tot['mach_earthmoving']:.0f}, "
                 f"extraction {tot['mach_extraction']:.0f}, agricultural "
                 f"{tot['mach_agricultural']:.0f}, plant {tot['mach_plant']:.0f}\n",
                 f"- Haul fund: ${tot['mach_haul_fund']:,.2f}, supplier cash: "
                 f"${tot['mach_supplier_cash']:,.2f}, fuel consumed: "
                 f"{tot['mach_fuel_consumed']:.1f} units\n"]
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {tot['mach_eligible_enterprises']:.0f} | "
                  f"{tot['mach_manufacturers']:.0f} | {tot['mach_manufactured']:.0f} | "
                  f"{tot['mach_delivered']:.0f} | {tot['mach_in_transit']:.0f} | "
                  f"{tot['mach_live']:.0f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    # Cross-town deliveries: dispatched events with origin != dest.
    cross = 0
    same = 0
    for e in world.events:
        if "machine dispatched from" in e:
            rest = e.split("dispatched from ", 1)[1]
            origin, dest = rest.split(" to ", 1)
            dest = dest.split(" (", 1)[0]
            if origin == dest:
                same += 1
            else:
                cross += 1
    by_town_mfr = {}
    for mfr in world.manufacturers.values():
        by_town_mfr.setdefault(mfr.town, []).append(mfr)
    mfr_lines = []
    for town in sorted(by_town_mfr):
        for mfr in by_town_mfr[town]:
            mfr_lines.append(
                f"- {town}: {mfr.manufacturer_id}, formed day {mfr.formed_day}, "
                f"status {mfr.status}, cash ${mfr.cash:,.2f}, builds completed "
                f"{mfr.builds_completed}, queue {len(mfr.queue)}\n")
    machine_lines = []
    for m in sorted(world.machines.values(), key=lambda x: x.machine_id):
        machine_lines.append(
            f"- {m.machine_id}: {m.cls}, owner {m.owner_kind}:{m.owner_id}, "
            f"town {m.town}, location {m.location}, status {m.status}, "
            f"condition {m.condition:.2f}, age {m.age_days:.0f}d, "
            f"odometer {m.odometer_km:.0f} km, loads {m.loads}, "
            f"haul {m.haul_kind or '-'}, delivered day {m.delivered_day}\n")
    (VAULT / "Entities" / "machines.md").write_text(
        "# Machines at end of run\n\n" + "".join(machine_lines))
    (VAULT / "Entities" / "manufacturers.md").write_text(
        "# Machinery manufacturers at end of run\n\n" + "".join(mfr_lines))

    (VAULT / "Reports" / "Machinery.md").write_text(
        "# Heavy machinery -- design, rules, and what is real vs ledger-only\n\n"
        "Full design is in the header of world_sim/machinery.py; this report "
        "states the same rules in run form.\n\n"
        "## Machine classes (derived from owner work, not a brand catalogue)\n\n"
        "- kind == mine -> extraction (digs / cuts).\n"
        "- sector == Construction -> earthmoving.\n"
        "- sector == Food -> agricultural (the sim's farms: backbone food enterprises).\n"
        "- kind == enterprise in any other transforming sector -> plant (factory machine).\n"
        "- kind == generator / distributor / energy -> NO machine (the plant itself is "
        "already a backbone entity with its own condition; a second machine would "
        "double-count it).\n\n"
        "## Specs (build price = (metal x $5 + lumber x $3 + $100 labour) x 1.20, "
        "the vehicle formula)\n\n"
        + "".join(
            f"- {cls}: metal {SPECS[cls]['metal']:.0f}, lumber {SPECS[cls]['lumber']:.0f}, "
            f"weight {SPECS[cls]['weight']:.0f} t, loads {loads_for(cls)}, "
            f"oversize {'yes' if is_oversize(cls) else 'no'}, speed "
            f"{SPECS[cls]['speed']:.0f} km/day, build {SPECS[cls]['build']:.0f} days, "
            f"maint ${SPECS[cls]['maint']:.0f}/day, fuel {SPECS[cls]['fuel']:.2f}/km, "
            f"repair ${SPECS[cls]['repair']:.0f}, wear {SPECS[cls]['wear']:.3f}/day, "
            f"build price ${build_price(cls):,.2f}\n" for cls in
            ("earthmoving", "extraction", "agricultural", "plant"))
        + "\n## Production, ownership, wear, delivery\n\n"
        "- Manufacturers form per town when at least 3 eligible enterprises still need "
        "a machine (3 proto days, seed $1,000, staff 5, wage $2/day, queue max 3). "
        "Materials are procured from a layer supplier ($5 metal, $3 lumber, seed $10,000) "
        "and consumed at build start; the buyer pays the build price at completion.\n"
        "- Ownership is per enterprise, individually tracked: target 1 machine, +1 per "
        "50 workforce above 50.  Owner accounts are a layer ledger (seed $1,000 per "
        "eligible enterprise; backbone non-generator operations carry $0.00 cash, so "
        "there is no backbone cash to draw on).  Orders go first to a same-town "
        "manufacturer, then to the nearest other town's manufacturer -- cross-town "
        "ordering is what creates delivery legs.\n"
        "- Wear 0.003-0.005/day by class; breakdown probability clamp((1 - condition) "
        "x 0.25, 0, 0.30) (the vehicle formula); broken machines are out 2 days, pay "
        "the class repair cost, and return at condition 0.85.  Scrap (never silent "
        "deletion) at age >= 1,000 days or condition <= 0.10, for weight x $2.00/tonne, "
        "and a scrapped machine creates replacement demand by the same target rule.\n"
        "- Delivery is a leg, never instant placement: on completion the machine goes "
        "in transit from manufacturer town to buyer town, arrival = today + "
        "ceil(distance / (speed x (0.75 + 0.25 x road condition))); same-town delivery "
        "is a 1-day local haul.  While in transit a machine is not present in either "
        "town, not usable, and not resalable.  Delivery fee = loads x distance x "
        "$0.20/load-km (buyer -> haul fund); fuel = distance x fuel/km x $0.50 (haul "
        "fund -> fuel).  Roads are this layer's own segments (condition 0.90 start, "
        "-0.001 per trip/day, $20 maintenance below 0.85 for +0.05).\n"
        "- Oversize = weight > 20 t (normal truck load): earthmoving 2 loads, extraction "
        "3 loads, plant 2 loads, agricultural 1 load.  Oversize machines travel at "
        "heavy-haul speed 30 km/day.  Reference case (tests, not in-run): a 19,250 t "
        "tungsten cube needs ceil(19250/20) = 963 loads.  The cube itself is NOT hauled "
        "in-run: it is a god-mode spawned object, not a machine, and this layer owns "
        "no god-mode object registry.\n"
        "- Resale: operating, age > 20 days, condition < 0.92, same town, buyer account "
        "can pay the depreciated price, with a 30-day cooldown per machine so a "
        "machine cannot churn daily between owners.  Orphaned machines (owner left "
        "backbone operations) move to the town's depot and may be bought there via the "
        "resale listing; they are never deleted.\n\n"
        "## What is ledger-only, and what is left open\n\n"
        "- Machine factor per enterprise (1 + 0.05 per operating present machine, "
        "capped 1.20) is a LAYER INDEX, not a backbone write: wiring it into backbone "
        "capacity would be a backbone rule change and is not claimed here.\n"
        "- All machinery cash (manufacturers, owner accounts, pools, supplier, haul "
        "fund) is this layer's ledger, seeded as documented primitives, never added "
        "to a backbone total; backbone materials and cash are never drawn.\n"
        "- Settlements: machinery does NOT reach a settlement in-run, because owner "
        "enterprises are backbone operations and backbone operations exist only in "
        "the iron town / the grain town / the timber town (the second-audit rank-2 limitation). "
        "The code iterates places() including settlements, but with no eligible "
        "enterprise there, no manufacturer forms and no machine is ordered.\n"
        "- VEHICLE delivery leg: NOT done in this milestone, as a NAMED FOLLOW-ON. "
        "Corrected MF1 headline: VehiclesWorld steps on BOTH the BailWorld wrap "
        "chain AND the earth chain.  The earth chain builds EconomyWorld, "
        "run_d20.py:308 steps it, EconomyWorld.step at economy.py:849 calls "
        "self.base.step() at :851, cascading through vehicles.py:487 and "
        "security_forces.py:1249, and WarLayer steps daily but no-ops without "
        "radicals or parents.  The remaining blocker is inside world_sim/vehicles.py: "
        "orders are same-town-only (a manufacturer is chosen only when "
        "manufacturer.town == buyer town), so there is no cross-town vehicle order "
        "for a leg to attach to.  Fixing it means changing vehicles.py ordering + "
        "manufacturing semantics (a rule change to a different milestone's system, "
        "with its own test updates).  world_sim/vehicles.py is untouched here.\n\n"
        f"## End-of-run figures\n\n"
        f"- Manufacturers operating: {tot['mach_manufacturers']:.0f} of "
        f"{tot['mach_manufacturers_total']:.0f} formed.\n"
        f"- Machines manufactured: {tot['mach_manufactured']:.0f}, delivered: "
        f"{tot['mach_delivered']:.0f}, in transit at end: {tot['mach_in_transit']:.0f}, "
        f"live: {tot['mach_live']:.0f} (operating {tot['mach_operating']:.0f}, broken "
        f"{tot['mach_broken']:.0f}), scrapped: {tot['mach_scrapped']:.0f}, resales: "
        f"{tot['mach_resales']:.0f} (${tot['mach_resale_total']:,.2f}), scrap total "
        f"${tot['mach_scrap_total']:,.2f}, replacements ordered: "
        f"{tot['mach_replacements_ordered']:.0f}.\n"
        f"- Deliveries dispatched: cross-town {cross}, same-town {same} (same-town is "
        f"still a 1-day leg, not instant placement).\n"
        f"- Breakdowns: {tot['mach_breakdowns']:.0f}, repairs: {tot['mach_repairs']:.0f}, "
        f"out-of-service days: {tot['mach_out_of_service_days']:.0f}.\n"
        f"- Haul fund: ${tot['mach_haul_fund']:,.2f}, supplier cash: "
        f"${tot['mach_supplier_cash']:,.2f}, fuel consumed: "
        f"{tot['mach_fuel_consumed']:.1f} units.\n"
        f"- By class (live): earthmoving {tot['mach_earthmoving']:.0f}, extraction "
        f"{tot['mach_extraction']:.0f}, agricultural {tot['mach_agricultural']:.0f}, "
        f"plant {tot['mach_plant']:.0f}.\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Heavy machinery\n\n"
        f"- Run: {DAYS} days, seed {SEED}, mode population_growth, capital the iron town, "
        f"single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning "
        "300 -> 100.  No god-mode interventions were re-applied in this run.\n"
        "- No specific machine, manufacturer, enterprise, or delivery was scripted "
        "for a specific day.\n\n"
        "## Backbone end state (for the old-vs-new comparison)\n\n"
        f"- Operations: {len(cw.operations)}, construction investment capital "
        f"${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates "
        f"{cw.graduates_total:.0f}).\n"
        f"- Settlements operating: {tot['settlements_operating']:.0f}, settlement "
        f"population {tot['settlements_population']:.1f}, migrants total "
        f"{tot['total_migrants']:.1f}, candidate in progress "
        f"{tot['candidate_in_progress']:.0f}, counties promoted {tot['counties_promoted']:.0f}.\n"
        f"- Demographics total: {tot['demographics_total']:.1f}; expansion-ledger total: "
        f"{tot['expansion_population_total']:.1f} (must be 27,000, separate ledger, "
        f"never summed with demographics).\n"
        f"- Capital fund: ${tot['capital_fund_balance']:,.2f} (staff {tot['capital_staff']:.0f}).\n"
        f"- Traits (town mean): fear {tot['trait_fear_mean']:.4f}, radicalisation "
        f"{tot['trait_radicalisation_pressure_mean']:.4f}.\n\n"
        "## Machinery end state\n\n"
        f"- Eligible enterprises: {tot['mach_eligible_enterprises']:.0f}; owner "
        f"accounts: {tot['mach_owner_accounts']:.0f}.\n"
        f"- Manufacturers operating: {tot['mach_manufacturers']:.0f} of "
        f"{tot['mach_manufacturers_total']:.0f} formed.\n"
        f"- Machines manufactured: {tot['mach_manufactured']:.0f}, delivered: "
        f"{tot['mach_delivered']:.0f}, in transit at end: {tot['mach_in_transit']:.0f}, "
        f"live: {tot['mach_live']:.0f} (operating {tot['mach_operating']:.0f}, broken "
        f"{tot['mach_broken']:.0f}), scrapped: {tot['mach_scrapped']:.0f}, resales: "
        f"{tot['mach_resales']:.0f} (${tot['mach_resale_total']:,.2f}).\n"
        f"- Deliveries dispatched: cross-town {cross}, same-town {same}.\n"
        f"- By class (live): earthmoving {tot['mach_earthmoving']:.0f}, extraction "
        f"{tot['mach_extraction']:.0f}, agricultural {tot['mach_agricultural']:.0f}, "
        f"plant {tot['mach_plant']:.0f}.\n"
        f"- Breakdowns: {tot['mach_breakdowns']:.0f}, repairs: {tot['mach_repairs']:.0f}, "
        f"out-of-service days: {tot['mach_out_of_service_days']:.0f}.\n"
        f"- Haul fund: ${tot['mach_haul_fund']:,.2f}, supplier cash: "
        f"${tot['mach_supplier_cash']:,.2f}, fuel consumed: "
        f"{tot['mach_fuel_consumed']:.1f} units.\n\n"
        "## Honest caveats\n\n"
        "- Machinery is a layer ledger: it does NOT write into backbone operation "
        "capacity, workforce, or cash, and its machine factor is a layer index only.\n"
        "- Machinery does NOT reach settlements in-run (backbone operations exist only "
        "in the three backbone towns).\n"
        "- The vehicle delivery leg is NOT done here (named follow-on with the exact "
        "blocker in Machinery.md); world_sim/vehicles.py is untouched.\n"
        "- Scrapped machines are expected to be 0 in a 75-day run (scrap bounds are "
        "age 1,000 days / condition 0.10); scrap and replacement are proved in unit "
        "tests by forced wear, not by waiting.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, no rollback, "
        "no second country, no hardcoded ethnic identities.\n")

    print(f"Validation: passed={passed}, gaps={len(gaps)}")


if __name__ == "__main__":
    run()
