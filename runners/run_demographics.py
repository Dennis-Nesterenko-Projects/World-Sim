"""Age cohorts and demographics — on top of the reporting
backbone (CorruptionWorld: expansion + media + transport +
property + insurance + housing + families + companies).

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
birth, ageing event, retirement, death, or succession is
scripted for a specific entity.  In particular, the run
does NOT queue ageing deaths: backbone deaths are
aggregate population deaths, and naming a specific family
head as the deceased from an aggregate count would invent
an identity.  Ageing-death succession is therefore proved
in tests, where a death is explicitly triggered, and the
run reports its ageing-death succession count (expected 0)
plainly.

Run:  python run_demographics.py
Vault: Demographics_Vault/
Days:  75, seed 20261024

A 75-day run is ~0.21 sim years (sim year = 360 days), so
it does NOT show a full lifetime.  Long-horizon ageing is
proved in tests with the pure cohort engine over thousands
of days.  The run proves: cohorts by town, births/deaths/
retirements, labour supply by cohort, dependency ratio,
school-age demand, the health demand factor (wired into
services for the next backbone day), and cohort
conservation (country total = 27,000 + births - deaths).

NO real LLM call, no voting, no god-mode force/spawn notes,
no rollback, no second country (the first entry only).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)


from world_sim.demographics import COHORTS, DemographicsWorld
from world_sim.services import TOWNS
from world_sim.unified_world import UnifiedEvent
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Demographics_Vault"
DAYS = 75
SEED = 20261024


def _cohort_lines(tc) -> str:
    parts = ", ".join(f"{c} {tc.counts[c]:,.0f}" for c in COHORTS)
    return (f"{parts}; total {tc.total:,.0f}; working-age "
            f"{tc.working_age:,.0f}; labour supply "
            f"{tc.labour_supply:,.0f}; dependency "
            f"{tc.dependency_ratio:.3f}; elderly share "
            f"{tc.elderly_share:.3f}; child share "
            f"{tc.child_share:.3f}; health factor "
            f"{tc.health_factor:.3f}; school demand "
            f"{tc.school_demand_index:,.0f}; births "
            f"{tc.births_total:,.1f}; deaths "
            f"{tc.deaths_total:,.1f}; retirements "
            f"{tc.retirements_total:,.1f}")


def run() -> None:
    world = DemographicsWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    initial_labour = dict(world._initial_labour)
    initial_dependency = dict(world._initial_dependency)
    daily = []
    print("Day | Ops | Births | Deaths | Retire | Labour | Pop")
    for day in range(1, DAYS + 1):
        if day == 22:
            world.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw = world.prop.ins.housing.fam.comp.base.uw
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage,
            "graduates": cw.graduates_total,
            "births": world.total_births, "deaths": world.total_deaths,
            "retirements": world.total_retirements,
            "labour": world.total_labour_supply,
            "pop": world.total_population,
            "ageing_succ": len(world.ageing_death_successions()),
        }
        daily.append(snap)
        lines = [f"# Day {day}\n\n",
                 f"- Operations: {snap['ops']}, construction investment "
                 f"capital: ${snap['capital']:,.2f}, academia stage: "
                 f"{snap['academia']} (graduates {snap['graduates']:.0f})\n",
                 f"- Births (cumulative): {snap['births']:,.1f}; deaths: "
                 f"{snap['deaths']:,.1f}; retirements: "
                 f"{snap['retirements']:,.1f}; labour supply: "
                 f"{snap['labour']:,.0f}; population: {snap['pop']:,.0f}\n",
                 f"- Ageing-death successions (cumulative): "
                 f"{snap['ageing_succ']}\n\n",
                 "## Cohorts by town\n\n"]
        for town in TOWNS:
            lines.append(f"- {town}: {_cohort_lines(world.cohorts[town])}\n")
        if world.settlement_cohorts:
            lines.append("\n## Cohorts by settlement\n\n")
            for name, tc in sorted(world.settlement_cohorts.items()):
                lines.append(f"- {name}: {_cohort_lines(tc)}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            "".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['births']:,.1f} | "
                  f"{snap['deaths']:,.1f} | {snap['retirements']:,.1f} | "
                  f"{snap['labour']:,.0f} | {snap['pop']:,.0f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    for town in TOWNS:
        tc = world.cohorts[town]
        (VAULT / "Entities" / f"cohorts_{town.lower()}.md").write_text(
            f"# Cohorts — {town} (day {DAYS})\n\n"
            f"- {_cohort_lines(tc)}\n"
            f"- Labour supply at day 0: {initial_labour[town]:,.0f}; "
            f"change: {tc.labour_supply - initial_labour[town]:+,.0f}\n"
            f"- Dependency ratio at day 0: "
            f"{initial_dependency[town]:.3f}; change: "
            f"{tc.dependency_ratio - initial_dependency[town]:+.3f}\n"
            f"- Deaths by cohort: "
            + ", ".join(f"{c} {tc.deaths_by_cohort[c]:,.1f}"
                        for c in COHORTS) + "\n")
    for name, tc in sorted(world.settlement_cohorts.items()):
        safe = name.lower().replace(" ", "_")
        (VAULT / "Entities" / f"cohorts_settlement_{safe}.md").write_text(
            f"# Cohorts — {name} (day {DAYS})\n\n"
            f"- {_cohort_lines(tc)}\n"
            f"- Deaths by cohort: "
            + ", ".join(f"{c} {tc.deaths_by_cohort[c]:,.1f}"
                        for c in COHORTS) + "\n")

    succ = world.succession_counts_by_trigger()
    lines = ["# Demographics\n\n",
             "Cohorts: children 0-17, young_working 18-34, "
             "prime_working 35-54, older_working 55-64, elderly 65+; "
             "sim year 360 days; births 12/1,000/year; mortality "
             "children 0.002, young 0.001, prime 0.002, older 0.008, "
             "elderly 0.045 per year; participation young 0.65, "
             "prime 0.80, older 0.60.\n\n",
             "## Effects: wired vs measured\n\n",
             "- WIRED — health demand: elderly share moves "
             "health_services demand via the services hook "
             "(factor 1 + 2.0 * (elderly share - 0.14), clamped "
             "[0.80, 1.50]), set after each step for the next "
             "backbone day.\n",
             "- WIRED (mechanism, tests only in run) — ageing-death "
             "succession: trigger_ageing_death(town) queues a "
             "succession consumed by the families layer; the run "
             "never queues one from aggregate deaths.\n",
             "- MEASURED — labour supply (working-age only, "
             "participation-weighted) and dependency ratio, per "
             "town, start vs end.  This does NOT overwrite the "
             "backbone labour-pool ledgers.\n",
             "- MEASURED — school-age demand index (one place per "
             "child).  Not wired into trade-school intake, which "
             "draws from the backbone non-labour ledger; wiring "
             "a second intake source would double-count students.\n\n",
             "## Cohorts at end of run\n\n"]
    for town in TOWNS:
        tc = world.cohorts[town]
        lines.append(
            f"- {town}: {_cohort_lines(tc)}; labour change vs day 0: "
            f"{tc.labour_supply - initial_labour[town]:+,.0f}; "
            f"dependency change vs day 0: "
            f"{tc.dependency_ratio - initial_dependency[town]:+.3f}\n")
    for name, tc in sorted(world.settlement_cohorts.items()):
        lines.append(f"- Settlement {name}: {_cohort_lines(tc)}\n")
    lines.append("\n## Successions by trigger\n\n")
    for key, value in succ.items():
        lines.append(f"- {key}: {value}\n")
    lines.append("\n## Caveats\n\n"
                 "- A 75-day run is ~0.21 sim years, not a lifetime; "
                 "long-horizon ageing is proved in tests with the "
                 "pure cohort engine.\n"
                 "- Ageing-death successions in this run are expected "
                 "to be 0 (the run never queues one); the mechanism "
                 "is proved in tests.\n"
                 "- Migration is rescaled proportionally across "
                 "cohorts (backbone migrants are aggregate, not "
                 "by age).\n"
                 "- Cohort counts are floats; fractional daily flows "
                 "are real, not rounded to whole persons.\n"
                 "- Settlement cohorts are aggregate, not named "
                 "individuals; no family move to a settlement is "
                 "claimed.\n")
    (VAULT / "Reports" / "Demographics.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, capital "
                     f"${snap['capital']:,.0f}, academia stage "
                     f"{snap['academia']}, births {snap['births']:,.1f}, "
                     f"deaths {snap['deaths']:,.1f}, retirements "
                     f"{snap['retirements']:,.1f}, labour "
                     f"{snap['labour']:,.0f}, population "
                     f"{snap['pop']:,.0f}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Age cohorts and demographics\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.\n"
        "- No birth, ageing event, retirement, death, or succession "
        "was scripted for a specific entity.\n\n"
        "## Demographic proof\n\n"
        f"- Population at end: {world.total_population:,.0f} "
        f"(27,000 + births {world.total_births:,.1f} "
        f"- deaths {world.total_deaths:,.1f}).\n"
        f"- Births: {world.total_births:,.1f}; deaths: "
        f"{world.total_deaths:,.1f}; retirements (older_working -> "
        f"elderly): {world.total_retirements:,.1f}.\n"
        f"- Labour supply (working-age, participation-weighted): "
        f"{world.total_labour_supply:,.0f}.\n"
        f"- Ageing-death successions in run: "
        f"{len(world.ageing_death_successions())} (mechanism proved "
        f"in tests; the run never queues one).\n"
        f"- Successions by trigger: "
        + ", ".join(f"{k} {v}" for k, v in succ.items()) + ".\n"
        "## Cohorts by town at end\n\n"
        + "".join(f"- {town}: {_cohort_lines(world.cohorts[town])}\n"
                  for town in TOWNS) +
        "".join(f"- Settlement {name}: {_cohort_lines(tc)}\n"
                for name, tc in sorted(world.settlement_cohorts.items())) +
        "\n## Construction vs reporting run\n\n"
        f"- Construction end state: {ops} operations, construction "
        f"investment capital ${cw.capital:,.2f}, academia stage "
        f"{cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Reporting run (comparison): 137 operations, stage 4, "
        "capital $39,520.14, graduates 160.\n\n"
        "## Honest caveats\n\n"
        "- A 75-day run is ~0.21 sim years, not a lifetime; "
        "long-horizon ageing is proved in tests, not claimed "
        "from this run.\n"
        "- Ageing-death succession is proved in tests only; "
        "the run count is reported above, not filled.\n"
        "- Labour supply is reported, not wired into backbone "
        "labour-pool ledgers; school-age demand is reported, "
        "not wired into trade-school intake.\n"
        "- Health demand factor movement in this run is small, "
        "because the elderly share moves little in 75 days; "
        "it is reported exactly, not inflated.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no "
        "second country, no hardcoded ethnic identities, family "
        "names, company names, or town names.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia "
          f"{cw.academia_stage}, births {world.total_births:,.1f}, "
          f"deaths {world.total_deaths:,.1f}, retirements "
          f"{world.total_retirements:,.1f}, pop "
          f"{world.total_population:,.0f}, validate {passed}")


if __name__ == "__main__":
    run()
