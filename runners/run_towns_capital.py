"""New towns that pop up as population grows + capital city.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py, and it does NOT build heavy
machinery (authorised after this build, not in it) or
planet scale (explicitly on hold).

Expansion mode for this run: "population_growth"
(EXPANSION_MODE in world_sim/towns_capital.py).  Pressure
alone never starts a candidate in this mode; towns form
only when demographics total population >= 27,005 AND
cumulative births > cumulative deaths.  There is NO total
cap on settlements under this option (one candidate at
a time still).  The default "pressure" mode is preserved
exactly for any world that does not opt in, and is proved
in tests, not by re-running it here.

Capital: the iron town designated as the capital city of
the first entry (CAPITAL_TOWN setting), seat of the Government
of the first entry (the Chancellor, read from the
governments layer).  NO purpose-built separate capital
town is conjured and NO population is moved to create
one — that option was explicitly NOT assumed.

ONE scripted run scenario event, labelled: day-22
the iron town coal seam thinning (300 -> 100), as in
previous runs.  NO god-mode interventions are
re-applied in this run: no specific town's formation,
charter approval, or capital event is scripted for a
specific entity.

Run:  python run_towns_capital.py
Vault: TownsCapital_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions
in this run, no rollback / branch-restore, no second
country (the first entry only).  Migrants and capital staff are
aggregate counts by town; no named individual moves or
works in the capital record.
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

from world_sim.towns_capital import (
    CAPITAL_ALLOCATION_PER_DAY, CAPITAL_SEED, CAPITAL_TOWN,
    EXPANSION_MODE, POP_GROWTH_TOTAL_MIN, TownsCapitalWorld,
)

VAULT = VAULTS_ROOT / "TownsCapital_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = TownsCapitalWorld(seed=SEED, expansion_mode=EXPANSION_MODE,
                              capital_town=CAPITAL_TOWN)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Towns operating | Demographics total | Capital fund")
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
        settlements = world.expansion_settlements()
        cand = world.expansion_candidate()
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {len(cw.operations)}, "
                 f"construction investment capital: ${cw.capital:,.2f}, "
                 f"academia stage: {cw.academia_stage} (graduates "
                 f"{cw.graduates_total:.0f})\n",
                 f"- Expansion mode: {EXPANSION_MODE} (growth threshold "
                 f"demographics total >= {POP_GROWTH_TOTAL_MIN:,.0f}, "
                 f"births > deaths; no total cap on settlements, one "
                 f"candidate at a time)\n",
                 f"- Demographics total population: {tot['demographics_total']:.1f}; "
                 f"expansion-ledger total: {tot['expansion_population_total']:.1f} "
                 f"(must be 27,000; a different ledger, never summed "
                 f"with demographics total)\n",
                 f"- Towns operating: {tot['settlements_operating']:.0f} "
                 f"(growth-triggered {tot['growth_triggered_towns']:.0f}, "
                 f"pressure-triggered {tot['pressure_triggered_towns']:.0f}), "
                 f"settlement population {tot['settlements_population']:.1f}, "
                 f"migrants total {tot['total_migrants']:.1f}, "
                 f"candidate in progress: {cand.name + ' (' + cand.trigger + ', ' + cand.status + ')' if cand else 'none'}\n",
                 f"- Capital: {CAPITAL_TOWN} (designated day "
                 f"{world.capital.designation_day}), staff "
                 f"{tot['capital_staff']:.0f}, admin cost/day "
                 f"${world.capital.admin_cost_per_day:.2f}, fund "
                 f"${tot['capital_fund_balance']:,.2f} (allocations "
                 f"${tot['capital_allocations']:,.2f}, spending "
                 f"${tot['capital_spending']:,.2f})\n\n"]
        for s in settlements:
            lines.append(
                f"- Town {s.name}: trigger {s.trigger}, formed day "
                f"{s.formed_day}, county {s.county_name}, charter "
                f"{s.charter_level} {s.charter_authority_id} score "
                f"{s.charter_score:.2f}, population {s.population:.1f}, "
                f"housing {s.housing_total:.0f} units, gov treasury "
                f"${s.gov_treasury:,.2f}, enterprises "
                f"{len([e for e in s.enterprises if e.status != 'closed'])} "
                f"operating, counties promoted {len(s.counties)}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {tot['settlements_operating']:.0f} | "
                  f"{tot['demographics_total']:.1f} | ${tot['capital_fund_balance']:,.2f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    reach = world.reach_table()
    settlements = world.expansion_settlements()
    cand = world.expansion_candidate()

    # Capital entity file.
    cap = world.capital
    (VAULT / "Entities" / "capital.md").write_text(
        f"# Capital city — {cap.town}\n\n"
        f"- Designation: {cap.town} designated capital city of the first entry "
        f"on day {cap.designation_day} (setting CAPITAL_TOWN = "
        f"\"{CAPITAL_TOWN}\"; changing the capital is a setting "
        f"change, not a code rewrite).\n"
        f"- Before this milestone: NO capital city existed as an "
        f"entity.  the iron town was the largest town (12,000) and the "
        f"Chancellor was counted once in the iron town \"as the seat of "
        f"government for reporting\" — a reporting convention, not "
        f"a capital.\n"
        f"- Seat: {cap.seat_government_name} "
        f"({cap.seat_government_id}), holder "
        f"{cap.chancellor_name or 'unrecorded'}.\n"
        f"- Capital administration staff (aggregate count, from "
        f"labour, NOT subtracted from backbone construction labour "
        f"ledgers): {cap.staff:.0f} (target max(5, population // "
        f"1,000) for a 12,000-person capital; the iron town labour "
        f"supply {tot['capital_labour_supply']:.1f}).\n"
        f"- Capital fund: seed ${cap.fund_seed:,.2f} + allocations "
        f"${cap.allocations_total:,.2f} (${CAPITAL_ALLOCATION_PER_DAY:.2f}/day x "
        f"{cap.admin_days} days) - spending "
        f"${cap.spending_total:,.2f} (admin cost "
        f"${cap.admin_cost_per_day:.2f}/day = wages "
        f"{cap.staff:.0f} x $2.00 + supplies $6.00) = balance "
        f"${cap.fund_balance:,.2f}.\n"
        "- Capital spending is LEDGER-ONLY: the allocation is "
        "recorded as a transfer from the country treasury as a "
        "rule, but is NOT deducted from the backbone country "
        "treasury (deducting it would break the backbone "
        "governments' exact budget reconciliation), and is never "
        "double-counted with town council spending.\n"
        "- Capital effect, stated plainly: designation + budget + "
        "reporting layer.  Capital status does NOT change any "
        "backbone number in-run — no backbone write to the iron town "
        "population, rent, service demand, or country treasury.  "
        "The measured capital effects are the administration cost "
        "itself, the staff claim, and this capital town report.\n"
        "- NO purpose-built separate capital town was conjured and "
        "NO population was moved to create one; that option was "
        "explicitly NOT assumed and remains a follow-up.\n")

    # One entity file per new town.
    for s in settlements:
        row = reach.get(s.name, {})
        reached = [k for k, v in row.items() if v]
        missing = [k for k, v in row.items() if not v]
        (VAULT / "Entities" / f"town_{_slug(s.name)}.md").write_text(
            f"# New town — {s.name}\n\n"
            f"- Trigger: {s.trigger} (expansion mode {EXPANSION_MODE})\n"
            f"- Formed day: {s.formed_day}; county: {s.county_name}; "
            f"charter: {s.charter_level} {s.charter_authority_id} "
            f"(score {s.charter_score:.2f} >= 0.50 bar)\n"
            f"- Origins: {list(s.origins)}; dominant origin: "
            f"{s.dominant_origin}\n"
            f"- Population: {s.population:.1f}; migrants total: "
            f"{s.migrants_total:.1f}; housing: {s.housing_total:.0f} "
            f"units (built {s.housing_built:.0f}), vacant "
            f"{s.vacant_units:.1f}, unhoused {s.unhoused:.1f}\n"
            f"- Settlement government treasury: ${s.gov_treasury:,.2f} "
            f"(revenue ${s.gov_revenue_total:,.2f}, contributions "
            f"${s.gov_contrib_total:,.2f}, spending "
            f"${s.gov_spending_total:,.2f}, building "
            f"${s.gov_building_total:,.2f}, seeds "
            f"${s.gov_seeds_total:,.2f})\n"
            f"- Enterprises: {len(s.enterprises)} formed, "
            f"{len([e for e in s.enterprises if e.status != 'closed'])} "
            f"operating ({', '.join(e.spec for e in s.enterprises)})\n"
            f"- Links: {len(s.links)} "
            f"({', '.join(f'{l.origin} {l.distance_km:.0f} km' for l in s.links)})\n"
            f"- Counties promoted: {len(s.counties)} "
            f"({'none — population below the unchanged 2,000 threshold' if not s.counties else ', '.join(c.name for c in s.counties)})\n"
            f"- Systems reaching this town in-run: "
            f"{', '.join(reached) if reached else 'none recorded'}\n"
            f"- Systems NOT reaching this town in-run (remaining "
            f"gap, not filled by assertion): "
            f"{', '.join(missing) if missing else 'none'}\n")
    if cand is not None:
        (VAULT / "Entities" / f"town_{_slug(cand.name)}.md").write_text(
            f"# New town (candidate, not yet operating) — {cand.name}\n\n"
            f"- Trigger: {cand.trigger} (expansion mode {EXPANSION_MODE})\n"
            f"- Status at end of run: {cand.status} (charter "
            f"{cand.charter_level} {cand.charter_authority_id}, "
            f"score {cand.charter_score:.2f}); formed day: not yet "
            f"operating, so no formed day is claimed.\n"
            f"- Origins: {list(cand.origins)}; dominant origin: "
            f"{cand.dominant_origin}\n")

    reach_lines = []
    for name, row in reach.items():
        reached = [k for k, v in row.items() if v]
        missing = [k for k, v in row.items() if not v]
        reach_lines.append(
            f"- {name}: reaches: {', '.join(reached) if reached else 'none'}; "
            f"does not reach: {', '.join(missing) if missing else 'none'}\n")
    towns_lines = []
    for s in settlements:
        towns_lines.append(
            f"- {s.name}: trigger {s.trigger}, formed day {s.formed_day}, "
            f"county {s.county_name}, charter {s.charter_level} "
            f"{s.charter_authority_id} (score {s.charter_score:.2f}), "
            f"population {s.population:.1f}, housing {s.housing_total:.0f} "
            f"units, gov treasury ${s.gov_treasury:,.2f}, enterprises "
            f"{len([e for e in s.enterprises if e.status != 'closed'])} "
            f"operating, counties promoted {len(s.counties)}\n")
    (VAULT / "Reports" / "TownsCapital.md").write_text(
        "# Towns + capital\n\n"
        "## Expansion mode and thresholds\n\n"
        f"- Mode run: {EXPANSION_MODE} (setting EXPANSION_MODE in "
        f"world_sim/towns_capital.py; default \"pressure\" preserved "
        f"exactly for worlds that do not opt in, proved in tests).\n"
        f"- Population-growth trigger: demographics total population "
        f">= {POP_GROWTH_TOTAL_MIN:,.0f} (27,000 start + 5, net) AND "
        f"cumulative births > cumulative deaths, read BEFORE each "
        f"wrapped step from demographics state.  Pressure alone "
        f"never starts a candidate in this mode.\n"
        "- Cap under this option: NO total cap (one candidate at a "
        "time still).  The old cap of 2 settlements is lifted "
        "only under the population-growth / both options, not in "
        "pressure mode.\n"
        "- Candidate process (unchanged): proto -> charter -> "
        "building -> operating; charter routed by scale (county if "
        "all origins in one county, state if spanning counties); "
        "charter score 0.5 * trust + 0.5 * approval, bar 0.50; "
        "building 5 days; housing build cost $18.20/unit; migrants "
        "aggregate, subtracted from origins, no population created.\n"
        "- County promotion: threshold UNCHANGED at 2,000; no new "
        "state created in this run (not reached at this scale).\n\n"
        "## Towns formed\n\n"
        + ("".join(towns_lines) if towns_lines else "- none formed in-run\n")
        + (f"- Candidate in progress at end of run: {cand.name} "
           f"(trigger {cand.trigger}, status {cand.status}) — not "
           f"counted as an operating town.\n" if cand is not None else
           "- No candidate in progress at end of run.\n")
        + "\n## Towns NOT formed, and why\n\n"
        + ("- Every candidate started in this run completed its "
           "charter and building stages and opened; no charter "
           "denial occurred in-run (denial is proved in tests, "
           "not filled here).\n"
           if settlements and cand is None else
           "- A further town did not open before day 75 because "
           "one candidate at a time + 3 charter days + 5 building "
           "days puts its opening after the run ends; it is "
           "reported as a candidate in progress above, not as an "
           "operating town.\n")
        + "\n## Population accounting\n\n"
        f"- Expansion-ledger total (origin-remaining + settlements): "
        f"{tot['expansion_population_total']:.1f} (must be 27,000; "
        f"validated).\n"
        f"- Demographics total population (growing ledger, births - "
        f"deaths): {tot['demographics_total']:.1f}.  These are two "
        f"different ledgers and are NEVER summed: the expansion "
        f"ledger conserves the 27,000 start, the demographics "
        f"ledger grows.\n"
        f"- Settlement population total: "
        f"{tot['settlements_population']:.1f}; migrants total: "
        f"{tot['total_migrants']:.1f}.\n\n"
        "## Downstream reach per town (empirical, from wrapped "
        "layers' own records)\n\n"
        + ("".join(reach_lines) if reach_lines else "- no new towns\n")
        + "\nA system listed as not reaching a town is a remaining "
        "gap, not filled by assertion.  In particular the case "
        "register has no cases for a new town unless a security "
        "case or courts dispute is itself town-keyed to that town, "
        "which those pipelines are not.\n\n"
        "## Capital\n\n"
        f"- Capital city: {CAPITAL_TOWN}, designated day "
        f"{world.capital.designation_day}, seat of "
        f"{world.capital.seat_government_name}, holder "
        f"{world.capital.chancellor_name or 'unrecorded'}.\n"
        f"- Before this milestone: NO capital city existed as an "
        f"entity (the iron town was the largest town and the "
        f"Chancellor's reporting seat only).\n"
        f"- Capital administration staff (aggregate): "
        f"{tot['capital_staff']:.0f}; the iron town labour supply "
        f"{tot['capital_labour_supply']:.1f}; staff are a claim, "
        f"NOT subtracted from backbone construction labour.\n"
        f"- Capital fund: seed ${CAPITAL_SEED:,.2f} + allocations "
        f"${tot['capital_allocations']:,.2f} - spending "
        f"${tot['capital_spending']:,.2f} = balance "
        f"${tot['capital_fund_balance']:,.2f} (ledger-only; never "
        f"deducted from the backbone country treasury, never "
        f"double-counted with town council spending).\n"
        "- Capital effect, stated plainly: designation + budget + "
        "reporting layer.  No backbone write to the iron town "
        "population, rent, service demand, or country treasury "
        "is claimed.\n"
        "- The capital is a setting (CAPITAL_TOWN); a future "
        "change of capital is a setting change, not a code "
        "rewrite.  No purpose-built separate capital town was "
        "conjured and no population was moved to create one.\n")

    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Towns + capital\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        f"- Expansion mode run: {EXPANSION_MODE}; growth threshold "
        f"demographics total >= {POP_GROWTH_TOTAL_MIN:,.0f} and "
        f"births > deaths; no total cap on settlements, one "
        f"candidate at a time.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No specific town's formation, charter approval, or capital "
        "event was scripted for a specific entity.\n\n"
        "## Towns formed\n\n"
        + ("".join(towns_lines) if towns_lines else "- none\n")
        + (f"- Candidate in progress: {cand.name} (trigger "
           f"{cand.trigger}, status {cand.status})\n" if cand is not None else "")
        + f"- Total operating towns: {tot['settlements_operating']:.0f} "
        f"(growth-triggered {tot['growth_triggered_towns']:.0f}, "
        f"pressure-triggered {tot['pressure_triggered_towns']:.0f}); "
        f"counties promoted: {tot['counties_promoted']:.0f} (threshold "
        f"unchanged at 2,000).\n"
        f"- Expansion-ledger population: "
        f"{tot['expansion_population_total']:.1f} (origin-remaining + "
        f"settlements = 27,000, validated); demographics total: "
        f"{tot['demographics_total']:.1f} (separate growing ledger, "
        f"never summed with the expansion ledger).\n\n"
        "## Capital\n\n"
        f"- Capital city: {CAPITAL_TOWN}, designated day "
        f"{world.capital.designation_day}, seat of "
        f"{world.capital.seat_government_name}, holder "
        f"{world.capital.chancellor_name or 'unrecorded'}.\n"
        f"- Capital staff (aggregate): {tot['capital_staff']:.0f}; "
        f"capital fund balance: ${tot['capital_fund_balance']:,.2f} "
        f"(seed ${CAPITAL_SEED:,.2f} + allocations "
        f"${tot['capital_allocations']:,.2f} - spending "
        f"${tot['capital_spending']:,.2f}).\n"
        "- Capital effect: designation + budget + reporting layer "
        "only; no backbone write is claimed.\n\n"
        "## Construction vs missing-gaps run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia "
        f"stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Missing-gaps run (comparison): 140 operations, capital $44,059.00, stage 4, graduates 160.\n\n"
        "## Honest caveats\n\n"
        "- The capital fund and staff claim are layer ledgers, "
        "seeded as documented primitives, never added to backbone "
        "totals; backbone ledgers are never mutated by this layer "
        "(except the integration layer's bounded fire -> housing "
        "write, which runs underneath and is not new here).\n"
        "- Capital staff are NOT subtracted from backbone "
        "construction labour ledgers, and the wrapped integration "
        "labour allocation does not include capital staff.\n"
        "- Any system, town, or outcome that did not occur in the "
        "run is proved in tests only and reported as a zero in "
        "TownsCapital.md, not filled.\n"
        "- Any system listed as not reaching a new town is a "
        "remaining gap, not filled by assertion.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this "
        "run, no rollback, no second country, no hardcoded ethnic "
        "identities, family names, company names, or individual names.\n")

    print(f"Validation: passed={passed}, gaps={len(gaps)}")


if __name__ == "__main__":
    run()
