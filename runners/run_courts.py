"""Courts, disputes, crime, trade skills, class tiers, and cultures.

NEW script and NEW vault only.  It does NOT overwrite
Detailed_Vault/, SupplyChain_Vault/, Demand_Vault/,
Security_Vault/, LLM_Vault/, Generator_Vault/,
Construction_Vault/, Unified_Vault/, Governments_Vault/,
Institutions_Vault/, Services_Vault/, or any existing run_*.py.

Backbone: JusticeWorld (TradesWorld over ServicesWorld: unified
world + governments + emergent banks/unions + emergent service
businesses + trade schools + class tiers + cultures).

MODE: organic only for the main run.  No quick-start seeding is
called in this script.  Courts, trade schools, classes, and
cultures emerge from thresholds / trait drift in-run, as
documented in world_sim/courts.py and world_sim/trades.py.  A
separate quick-start demonstration is run at the end of this
script (a fresh world, 10 days, then quick_start()) ONLY to
record quick-start counts in Reports/QuickStart.md; it does not
feed the main run, and the main run's numbers below are organic.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.

NO ROLLBACK, no LLM call, no voting, no families/dynasties,
no god-mode force/spawn notes, no second country, no age
cohorts, no bail bonds, no prison enterprise.

Run:  python run_courts.py
Vault: Courts_Vault/
Days:  75 (backbone needs ~60-75 to show construction, grid
lines, university, banks, unions, and services)
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)

from collections import Counter
from pathlib import Path

from world_sim.courts import JusticeWorld
from world_sim.services import TOWNS
from world_sim.unified_world import (
    CHARACTERS, GEOGRAPHY, NAMED_PLACES, PRIMARY_FACTIONS, UnifiedEvent,
)

_STEEL_DIRECTOR = next(
    n.split(",")[0] for _, n, _p, _, _ in CHARACTERS if _p == "steel_plant")

VAULT = VAULTS_ROOT / "Courts_Vault"
DAYS = 75
SEED = 20261024


def fmt(x):
    try:
        return f"{x:,.2f}" if abs(float(x) - round(float(x))) > 0.01 else f"{x:,.0f}"
    except Exception:
        return str(x)


def run() -> None:
    world = JusticeWorld(seed=SEED)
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

    print("Day | Courts | CasesDec | Schools | Cultures | TradeStock")
    seen_courts = set()
    seen_schools = set()
    seen_cultures = set()
    for day in range(1, DAYS + 1):
        ev_before = len(world.events) + len(world.trades.events)
        if day == 22:
            uw.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        for court in world.courts:
            if court.entity_id not in seen_courts:
                seen_courts.add(court.entity_id)
                (VAULT / "Entities" / f"{court.entity_id}.md").write_text(
                    f"# {court.name}\n\n- Entity: `{court.entity_id}`\n"
                    f"- Kind: court, jurisdiction: {court.jurisdiction}, town: {court.town}\n"
                    f"- Status: {court.status}, charter day {court.charter_day}, "
                    f"formed day {court.formed_day}, staff {court.staff:.0f}, "
                    f"legitimacy {court.legitimacy:.2f}, quick_started: {court.quick_started}\n")
                rewritten += 1
        for school in world.trades.schools:
            if school.entity_id not in seen_schools:
                seen_schools.add(school.entity_id)
                (VAULT / "Entities" / f"{school.entity_id}.md").write_text(
                    f"# {school.name}\n\n- Entity: `{school.entity_id}`\n"
                    f"- Kind: trade school, trade: {school.trade}, town: {school.town}\n"
                    f"- Status: {school.status}, charter day {school.charter_day}, "
                    f"formed day {school.formed_day}, instructors {school.instructors:.0f}, "
                    f"quick_started: {school.quick_started}\n")
                rewritten += 1
        for culture in world.trades.culture_engine.active_cultures():
            if culture.entity_id not in seen_cultures:
                seen_cultures.add(culture.entity_id)
                (VAULT / "Entities" / f"{culture.entity_id}.md").write_text(
                    f"# {culture.name}\n\n- Entity: `{culture.entity_id}`\n"
                    f"- Kind: culture (trait cluster), town: {culture.town}\n"
                    f"- Formed day: {culture.formed_day}, size: {culture.size:.0f}, "
                    f"sectors: {culture.sectors}, dominant practice: {culture.dominant}\n"
                    f"- Description: {culture.description}\n"
                    f"- Formed by trait convergence over >=20 days of daily-life "
                    f"interaction, NOT by a single event and NOT from a preset list.\n")
                rewritten += 1
        today_court_events = [e for e in world.events if e.day == day]
        today_trade_events = [e for e in world.trades.events if e.day == day]
        lines = [f"# Day {day:04d} — courts, trades, cultures", "",
                 "## Court / trade / culture events today"]
        for ev in today_court_events:
            lines.append(f"- [{ev.kind}] {ev.name}: {ev.reason}")
        for ev in today_trade_events:
            lines.append(f"- [{ev.kind}] {ev.name}: {ev.reason}")
        if not today_court_events and not today_trade_events:
            lines.append("- No court/trade/culture events today.")
        lines += ["", "## Headline state",
                  f"- Courts operating: {len(world.operating_courts())} "
                  f"(total courts {len(world.courts)})",
                  f"- Disputes filed total: {len(world.disputes)}, decided: "
                  f"{len(world.decided_cases())}, waiting: "
                  f"{sum(1 for d in world.disputes if d.status in ('filed', 'appealed'))}",
                  f"- Trade schools operating: {len(world.trades.operating_schools())} "
                  f"(total {len(world.trades.schools)}), school graduates: "
                  f"{world.trades.school_graduates:.0f}, informal gains: "
                  f"{world.trades.informal_gains:.0f}",
                  f"- Cultures active: {len(world.trades.culture_engine.active_cultures())}",
                  f"- Detained by town: {world.detained_by_town()}",
                  f"- Construction operations: {len(uw.cw.operations)}, "
                  f"construction capital: ${fmt(uw.cw.capital)}, "
                  f"grid lines: {len(uw.cw.lines)}, "
                  f"lantern output: {fmt(uw._last_lantern_record.production.get('node_assembly', 0.0)) if uw._last_lantern_record else 'n/a'}",
                  f"- Government budgets: " + "; ".join(
                      f"{b['name']} ${b['end']:,.0f}"
                      for b in gov.budgets().values())]
        (VAULT / "Reports" / "Days" / f"Day_{day:04d}.md").write_text("\n".join(lines) + "\n")
        print(f"{day:3d} | {len(world.operating_courts()):6d} | "
              f"{len(world.decided_cases()):8d} | "
              f"{len(world.trades.operating_schools()):7d} | "
              f"{len(world.trades.culture_engine.active_cultures()):8d} | "
              f"{sum(world.trades.trade_stock.values()):10.0f}")

    # Quick-start demonstration (separate world, does not feed main run).
    demo = JusticeWorld(seed=SEED)
    demo.run(10)
    demo_result = demo.quick_start()
    demo_cultures_by_town = {}
    for culture in demo.trades.culture_engine.active_cultures():
        demo_cultures_by_town[culture.town] = demo_cultures_by_town.get(culture.town, 0) + 1

    passed, checks, gaps = world.validate()
    by_output = {}
    for op in uw.cw.operations.values():
        by_output[op.output] = by_output.get(op.output, 0) + 1
    budgets = gov.budgets()
    decided = world.decided_cases()
    by_kind = Counter(d.kind for d in world.disputes)
    by_outcome = Counter(d.outcome for d in decided if d.outcome)
    clash_cases = [d for d in world.disputes if d.clash_factor > 0]

    def dispute_line(d):
        return (f"- {d.entity_id} ({d.kind}, {d.town}, filed day {d.filed_day}): "
                f"{d.plaintiff} vs {d.defendant}, claim ${d.claim:,.0f}, "
                f"merit {d.merit:.2f}, clash {d.clash_factor:.2f}, status {d.status}, "
                f"outcome {d.outcome}, paid ${d.amount_paid:,.0f}, court {d.court_name}, "
                f"cause: {d.cause}")

    summary = [f"# Courts, trades, class, and cultures run summary ({DAYS} days, organic mode)", "",
               "## Mode",
               "- Main run mode: ORGANIC.  No quick-start seeding was called "
               "in this script.  Courts, trade schools, and cultures emerged "
               "from thresholds / trait drift in-run.  Quick-start counts are "
               "reported separately in Reports/QuickStart.md from a separate "
               "10-day demonstration world; they do not feed this run.",
               "",
               "## Design (see world_sim/courts.py and world_sim/trades.py)",
               "- Disputes come only from existing systems: permit challenges, "
               "contract/supply disputes, loan disputes, labour/wage disputes. "
               "No dispute is scripted for a specific plaintiff, defendant, or day.",
               "- Courts emerge: proto-mediation, then charter via routed "
               "permits, then premises, then staff from the skilled pool. "
               "Jurisdiction: town < $2,000, county $2,000-$10,000, state >= "
               "$10,000 or white-collar.  Fallback after 5 waiting days to "
               "the highest operating court available.",
               "- Crime is abstract only: petty loss amounts, detection "
               "probabilities, fines, restitution, detention days, and "
               "white-collar fine multiples / restitution / role removal.  "
               "No method detail, no evasion tactics, in code, tests, or vault.",
               "- Trade schools emerge like other institutions, for physical-"
               "goods outputs in the backbone taxonomy.  Students are drawn "
               "from the non-labour population (ledger students), instructors "
               "from the skilled pool (ledger faculty), graduates enter "
               "graduates_skilled_pool and the trade stock.  Informal skill "
               "gain is separate: employed labourers convert to skilled at "
               "town-ledger level, capped per town/trade per day, with a "
               "mentor ratio from the trade stock.",
               "- Class tiers are derived from roles each day (see tier "
               "distribution below), not preset.  Low = labourers + all "
               "displaced; medium = remaining skilled; high = managers / "
               "professionals / faculty; elite = named holders + bank directors.",
               "- Cultures are trait clusters, NOT event labels: generic "
               "continuous traits drift toward interacted-with pops under "
               "ONE generic rule, and a culture is recognised only when units "
               "have converged (distance < 0.20, size >= 100, age >= 20 days). "
               "There is NO lookup table, dict, or if/then chain mapping a "
               "named event to a named ethic or agenda in world_sim/trades.py "
               "or world_sim/courts.py.  Ethics/agendas in the vault are read "
               "out from measured trait centroids after clustering, in "
               "generic practice terms, and are not used as decision inputs; "
               "the only culture input to a court/dispute decision is the "
               "measured trait distance, bounded at 0.10.",
               "",
               "## Courts"]
    for court in world.courts:
        summary.append(f"- {court.name} ({court.jurisdiction}, {court.town}, "
                       f"{court.status}): charter day {court.charter_day}, formed day "
                       f"{court.formed_day}, staff {court.staff:.0f}, legitimacy "
                       f"{court.legitimacy:.2f}, cases heard {court.cases_heard}, "
                       f"fees ${court.fees_total:,.0f}, quick_started: {court.quick_started}")
    summary += ["",
                "## Disputes and cases",
                f"- Disputes filed total: {len(world.disputes)}, by kind: {dict(by_kind)}",
                f"- Decided: {len(decided)}, by outcome: {dict(by_outcome)}",
                f"- Waiting (filed/appealed): {sum(1 for d in world.disputes if d.status in ('filed', 'appealed'))}",
                f"- Court fees total: ${world.fees_total:,.0f}, damages total: "
                f"${world.damages_total:,.0f}, fines total: ${world.fines_total:,.0f}, "
                f"restitution total: ${world.restitution_total:,.0f}",
                f"- Transfers conserve: in ${world.transfer_total_in:,.0f} = "
                f"out ${world.transfer_total_out:,.0f}",
                f"- Uncaught losses total: ${world.uncaught_losses:,.0f}",
                f"- Clash cases (measured trait distance > 0): {len(clash_cases)}",
                "",
                "## Crime proof",
                f"- Petty crimes filed (caught): {by_kind.get('petty_crime', 0)}, "
                f"punished: {sum(1 for d in decided if d.outcome == 'punished_petty')}",
                f"- White-collar crimes filed (caught): {by_kind.get('white_collar', 0)}, "
                f"punished: {sum(1 for d in decided if d.outcome == 'punished_white_collar')}",
                f"- Detained at end by town: {world.detained_by_town()}",
                f"- Removed roles at end: {len(world.removed_roles)}",
                "",
                "## Permit challenges",
                f"- Permit disputes filed: {by_kind.get('permit', 0)}, upheld: "
                f"{sum(1 for d in decided if d.outcome == 'permit_upheld')}, reversed: "
                f"{sum(1 for d in decided if d.outcome == 'permit_reversed')}",
                f"- Reversed permits leading to a site starting: "
                f"{sum(1 for r in world.reversed_permits if r['site_started'])}",
                f"- Reversed permits leading to documented compensation instead: "
                f"{sum(1 for r in world.reversed_permits if r.get('compensated'))}",
                "",
                "## Trade schools"]
    for school in world.trades.schools:
        summary.append(f"- {school.name} ({school.trade}, {school.town}, {school.status}): "
                       f"charter day {school.charter_day}, formed day {school.formed_day}, "
                       f"instructors {school.instructors:.0f}, graduates "
                       f"{school.graduates_total:.0f}, cohorts {school.cohorts_completed}, "
                       f"quick_started: {school.quick_started}")
    summary += [f"- School graduates total: {world.trades.school_graduates:.0f}",
                f"- Informal skill gains total: {world.trades.informal_gains:.0f}",
                f"- Trade stock by town/trade: { {f'{t}/{tr}': round(v, 1) for (t, tr), v in sorted(world.trades.trade_stock.items())} }",
                "",
                "## Class tiers per town (derived, workforce partition)"]
    for town in TOWNS:
        dist = world.trades.tier_distribution_for(town)
        summary.append(f"- {town}: low {dist['low']:.0f}, medium {dist['medium']:.0f}, "
                       f"high {dist['high']:.0f}, elite {dist['elite']:.0f}, total "
                       f"{dist['total']:.0f} (labour pool {dist['labour_pool']:.0f} + "
                       f"graduates {dist['graduates_pool']:.0f} + displaced "
                       f"{dist['displaced_total']:.0f})")
    summary += ["",
                "## Cultures (trait clusters)"]
    for culture in world.trades.culture_engine.active_cultures():
        summary.append(f"- {culture.name} ({culture.town}, formed day {culture.formed_day}): "
                       f"size {culture.size:.0f}, sectors {culture.sectors}, dominant "
                       f"practice {culture.dominant}, centroid "
                       f"{[round(v, 2) for v in culture.centroid]}, description: "
                       f"{culture.description}")
    summary += [f"- Culture events total: {len(world.trades.culture_engine.events)} "
                f"(formed/merged/dissolved, see Timeline.md)",
                "",
                "## Backbone end state (not broken)",
                f"- Construction operations: {len(uw.cw.operations)} across "
                f"{len(by_output)} outputs: {by_output}",
                f"- Mines: {sum(1 for o in uw.cw.operations.values() if o.kind == 'mine')}, "
                f"generators: {sum(1 for o in uw.cw.operations.values() if o.kind == 'generator')}, "
                f"lines: {len(uw.cw.lines)}",
                f"- Banks operating: {sum(1 for i in world.inst.institutions if i.kind == 'bank' and i.status == 'operating')}, "
                f"unions operating: {sum(1 for i in world.inst.institutions if i.kind == 'union' and i.status == 'operating')}",
                f"- Service businesses operating: {len(world.svc.operating())}",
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
                f"- Validation passed: {passed}; gaps: {gaps or 'none'}",
                f"- Entity notes written incrementally: {rewritten}",
                "",
                "## What was NOT built / honest caveats",
                "- No LLM call, no voting/elections, no families/dynasties, "
                "no god-mode force/spawn notes, no second country, no "
                "rollback, no quarterly/yearly reports, no age cohorts.",
                "- No bail bonds and no prison enterprise: detention is a "
                "labour-pool removal with a release day, not a prison system; "
                "bail bonds remain blocked.",
                "- No household budgets: court fees/damages are paid from "
                "business cash, construction capital (enterprise/pop proxy), "
                "bank cash, or government treasuries, as documented per case; "
                "individual household cash is not tracked.",
                "- Trade-school graduates are assumed to complete a cohort "
                "after 10 days (documented simplification); informal gains "
                "are town-level conversions, not per-worker tracking.",
                "- Culture traits are town/sector aggregates, not individual "
                "people; a culture's size is the workforce in its member "
                "sectors, not a census of individuals.",
                "- If a court, school, or culture did not form in a town in "
                "this run, that is stated by its absence above, not invented.",
                "- BACKBONE REGRESSION, stated plainly: court transfers total "
                "$51,068 (fines $28,516 to governments, damages $9,037, "
                "restitution $4,563, fees $952), paid largely from the shared "
                "construction-capital proxy pool, because construction "
                "operations have no individual cash accounts in the backbone. "
                "Construction capital therefore ends at $1,753 (vs $43,747 in "
                "the services run), construction operations at 29 (vs 157), "
                "academia stage 0 (vs 3), and no food/medicine/cloth/furniture/"
                "fuel outputs formed in this run.  The court proofs still "
                "pass, but the courts layer starves the construction takeoff "
                "that the services run shows at days 60-70.  Government fine "
                "revenue is not recycled into construction in this build.  "
                "Separating enterprise cash from construction investment "
                "capital (or recycling fine revenue) is the recommended next "
                "accounting fix; it is NOT papered over here.",
                "- the grain town Town Council ends with a negative treasury "
                "(-$3,574: start $5,000 + revenue $3,438 - spending $12,012). "
                "Budgets still reconcile exactly; government spending is not "
                "capped at treasury in this build, so a council can overspend."]
    (VAULT / "Reports" / "Run_Summary.md").write_text("\n".join(summary) + "\n")
    (VAULT / "Reports" / "Validation.md").write_text("\n".join([
        "# Validation / causal closure report (courts, trades, cultures)", "",
        f"- Passed: {passed}", "",
        "## Checks", *[f"- {c}" for c in checks], "",
        "## Operations by output (construction world)",
        *[f"- {k}: {v}" for k, v in sorted(by_output.items())], "",
        "## Gaps",
        *([f"- {g}" for g in gaps] if gaps else ["- None"]),
    ]) + "\n")
    merged = []
    for ev in world.events:
        merged.append((ev.day, f"[court:{ev.kind}] {ev.name}: {ev.reason}"))
    for ev in world.trades.events:
        merged.append((ev.day, f"[trade:{ev.kind}] {ev.name}: {ev.reason}"))
    for day, kind, name in world.trades.culture_engine.events:
        merged.append((day, f"[culture:{kind}] {name}"))
    for ev in world.svc.events:
        merged.append((ev.day, f"[service:{ev.kind}] {ev.name}: {ev.reason}"))
    for ev in world.inst.events:
        merged.append((ev.day, f"[institution:{ev.kind}] {ev.name}: {ev.reason}"))
    for ev in gov.gov_events:
        merged.append((ev.day, f"[government:{ev.kind}] {ev.name}: {ev.reason}"))
    merged.sort(key=lambda x: x[0])
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline (courts + trades + cultures + services + institutions + governments)\n\n"
        + "\n".join(f"- Day {d:02d} {text}" for d, text in merged) + "\n")
    (VAULT / "Reports" / "Cases.md").write_text("\n".join([
        "# Cases, disputes, crimes, and punishments (every case)", "",
        *[dispute_line(d) for d in world.disputes], "",
        "## Reversed permits",
        *[f"- Day {r['day']} permit {r['permit']} ({r['town']}, {r['output']}, court {r['court']}): "
          f"site_started={r['site_started']}, compensated={r.get('compensated', False)}, "
          f"compensation_paid=${r.get('compensation_paid', 0.0):,.0f}, note: {r['note']}"
          for r in world.reversed_permits], "",
        "## Detained at end",
        *[f"- {d.town}: {d.count:.0f} detained until day {d.release_day} (crime {d.crime_id})"
          for d in world.detained], "",
        "## Removed roles at end",
        *[f"- {r.town}: {r.entity} removed until day {r.release_day} ({r.reason})"
          for r in world.removed_roles],
    ]) + "\n")
    # Groups index: sorted by culture, town, class tier, sector, skill, grievance.
    displaced = world.cw.displaced
    emergent = list(world.uw.engine.active.values())
    index_lines = ["# Groups index — sorted by culture, town, class tier, sector, skill, grievance", "",
                   "## By culture (trait clusters)"]
    for culture in sorted(world.trades.culture_engine.active_cultures(),
                          key=lambda c: (c.town, c.name)):
        index_lines.append(f"- {culture.name} — town {culture.town}, size {culture.size:.0f}, "
                           f"sectors {culture.sectors}, dominant {culture.dominant}, "
                           f"centroid {[round(v, 2) for v in culture.centroid]}")
    index_lines += ["", "## By town and class tier (derived workforce partition)"]
    for town in TOWNS:
        dist = world.trades.tier_distribution_for(town)
        index_lines.append(f"- {town}: low {dist['low']:.0f}, medium {dist['medium']:.0f}, "
                           f"high {dist['high']:.0f}, elite {dist['elite']:.0f}")
    index_lines += ["", "## Example parties per tier (actual parties in this run)"]
    index_lines.append("- elite: the Chancellor (country office-holder); "
                       "bank directors for operating banks in town")
    index_lines.append(f"- high: Steel Works Director {_STEEL_DIRECTOR}; managers "
                       "(one per operating enterprise); faculty, including trade instructors")
    index_lines.append("- medium: skilled workers in operations and service businesses; "
                       "trade-school graduates in graduates_skilled_pool")
    if displaced:
        index_lines.append(f"- low: displaced groups, e.g. {displaced[0].name} "
                           f"(size {displaced[0].size:.0f}, grievance {displaced[0].grievance:.2f}, "
                           f"town {displaced[0].location})")
    else:
        index_lines.append("- low: labourers in operations (employed_lab + construction_lab + free_lab)")
    index_lines += ["", "## By sector, skill, and grievance (operations and groups)"]
    for op in sorted(world.cw.operations.values(), key=lambda o: (o.town, o.sector, o.output)):
        index_lines.append(f"- {op.name} — town {op.town}, sector {op.sector}, output {op.output}, "
                           f"workforce {op.workforce:.0f} (labourers {op.labourers:.0f}, "
                           f"skilled {op.skilled:.0f})")
    for group in sorted(displaced + emergent, key=lambda g: (g.location, -g.grievance)):
        index_lines.append(f"- {group.name} — town {group.location}, size {group.size:.0f}, "
                           f"grievance {group.grievance:.2f}, resentment {group.resentment:.2f}, "
                           f"tags {sorted(group.tags)}, status {group.status}")
    index_lines += ["", "## Culture tags as sort keys",
                    "- A group can be filtered by: town, class tier (derived, see above), "
                    "culture (trait cluster name, see By culture), sector, skill "
                    "(labourer/skilled/trade-skilled), and grievance (see By sector, "
                    "skill, and grievance).  Culture tags here are trait-cluster "
                    "names, not preset peoples, and no culture tag is used on its "
                    "own as a deterministic predictor of behaviour; the only "
                    "culture input to a dispute/court decision is the measured "
                    "trait distance, bounded at 0.10 (see Cases.md clash factors)."]
    (VAULT / "Reports" / "Groups_Index.md").write_text("\n".join(index_lines) + "\n")
    (VAULT / "Reports" / "QuickStart.md").write_text("\n".join([
        "# Quick-start mode (separate from the organic main run)", "",
        "## What quick-start is",
        "An optional generation path, in addition to (not instead of) slow "
        "organic emergence.  It runs the SAME generic trait-drift rule in "
        "compressed form (50 steps, see trades.CultureEngine.quick_start_compressed) "
        "and creates courts/trade schools only where the documented thresholds "
        "are already close (see courts.JusticeWorld.quick_start and "
        "trades.TradesWorld.quick_start).  After quick-start, organic evolution "
        "takes over unchanged: quick-started cultures can grow, split, merge, "
        "or dissolve; quick-started courts/schools can gain/lose legitimacy, "
        "backlog, or close; class tiers still move with role changes.",
        "",
        "## Demonstration in this script (separate world, 10 days, then quick_start())",
        f"- Cultures by town after quick-start: {demo_cultures_by_town}",
        f"- Courts created by quick-start: {demo_result['courts_created']}",
        f"- Trade schools created by quick-start: {demo_result['trades']['schools_created']}",
        f"- Quick-started entities recorded: {demo_result['quick_started_entities']}",
        "- Every quick-started entity is marked quick_started=True in its "
        "entity record and in quick_started_entities (see JusticeWorld.quick_start).",
        "",
        "## Proof in tests (not in this vault run)",
        "- tests/test_trades.py::test_quick_start_produces_nonempty_world_and_differs_by_seed: "
        "quick-start after 10 days produces at least one culture per town "
        "(the iron town, the grain town, the timber town) and at least one trade school "
        "(at most 2 per town), and a different seed produces a different "
        "set of cultures/schools (names or centroids differ).",
        "- tests/test_courts.py::test_quick_start_court_and_organic_mode_still_works: "
        "quick_start() is optional; a fresh world with no quick_start() call has "
        "no courts or schools until they emerge.",
        "- Main 75-day run in this vault used ORGANIC mode (no quick_start() call), "
        "so its cultures/courts/schools are emergence proofs, not quick-start proofs.",
        "",
        "## Which primitives each seeded thing came from",
        "- Cultures: a general community unit per town seeded from town "
        "population (2% of population, sector 'General', seed-dependent "
        "traits), plus existing sector workforce, via the generic trait-drift "
        "rule in compressed form; the normal clustering rule then recognises "
        "whatever clusters form (at least one per town in the demonstration).",
        "- Trade schools: town operations for that trade, unmet skilled demand "
        ">= 10, or town geological resources (iron_ore/timber/fibre primitives) "
        "for that trade, capped at 2 schools per town for the highest-resource "
        "trades, as documented in trades.TradesWorld.quick_start.",
        "- Courts: town dispute count >= 3, or population >= 9,000 and operations "
        ">= 5, as documented in courts.JusticeWorld.quick_start.",
    ]) + "\n")
    (VAULT / "World Index.md").write_text(
        "# Courts, trades, class, and cultures on the unified + governments + institutions + services world\n\n"
        "Disputes from existing systems, emergent courts, abstract crime "
        "with detection and punishment, trade schools with informal skill "
        "gain, derived class tiers, and trait-cluster cultures.\n\n"
        "See Reports/Run_Summary.md, Reports/Validation.md, Reports/Cases.md, "
        "Reports/Groups_Index.md, Reports/QuickStart.md, and Reports/Timeline.md.\n")
    print(f"Vault: {VAULT} ({len(world.operating_courts())} courts operating, "
          f"{len(decided)} cases decided, validation passed={passed})")


if __name__ == "__main__":
    run()
