"""Fertility responding to measured conditions -- 75-day run.

NEW script and NEW vault only.  It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file, and it does NOT attempt a 360-day pilot or a
3,600-day run (those are the main agent's sequencing, after
verification).

Run:  python run_fertility.py
Vault: Fertility_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in previous runs.  No god-mode interventions
are re-applied.  No birth outcome is scripted for a specific day:
births move only from the measured factor multiplier, bounded to
[0.70, 1.30] combined.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)


from world_sim.fertility import FACTOR_SPECS, FertilityWorld
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Fertility_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = FertilityWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Pop | Ops | Capital | BirthsToday | Combined | CounterfactualToday")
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
                "treasury-distress / merger rules.")
        world.step()
        tot = world.totals()
        h = world.history[-1]
        if day % 15 == 0 or day == DAYS:
            (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
                f"# Day {day}\n\n"
                f"- Operations (backbone): {len(cw.operations)}, construction "
                f"investment capital: ${cw.capital:,.2f}\n"
                f"- Demographics total: {tot['demo_pkg_total_population']:.1f}, "
                f"settlements operating: {tot['settlements_operating']:.0f}, "
                f"settlement population {tot['settlements_population']:.1f}\n"
                f"- Fertility: combined multiplier {h.combined:.4f}, "
                f"births today {h.births_today:.2f}, counterfactual "
                f"(base rate) {h.counterfactual_births_today:.2f}\n"
                + "".join(f"  - {k}: signal {h.signals.get(k, 0.0):.4f}, "
                          f"factor {v:.4f}\n"
                          for k, v in h.factors.items()))
            print(f"{day} | {tot['demo_pkg_total_population']:.1f} | "
                  f"{len(cw.operations)} | ${cw.capital:,.2f} | "
                  f"{h.births_today:.2f} | {h.combined:.4f} | "
                  f"{h.counterfactual_births_today:.2f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("".join(f"- {g}\n" for g in gaps) if gaps else "- none\n") +
        "\n## Checks\n\n" + "".join(f"- {c}\n" for c in checks))

    tot = world.totals()
    first, last = world.history[0], world.history[-1]
    hist_lines = []
    for h in world.history:
        hist_lines.append(
            f"- Day {h.day}: combined {h.combined:.4f}, births "
            f"{h.births_today:.2f}, counterfactual "
            f"{h.counterfactual_births_today:.2f}; "
            + ", ".join(f"{k}={v:.4f}" for k, v in h.factors.items())
            + "\n")
    (VAULT / "Entities" / "fertility.md").write_text(
        "# Fertility history (every day: factor values)\n\n" + "".join(hist_lines))

    births = tot["fertility_births"]
    counter = tot["fertility_counterfactual_births"]
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Fertility responding to measured conditions\n\n"
        "- Run: 75 days, seed 20261024, mode population_growth, capital the iron town, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.\n"
        "- No birth outcome was scripted for a specific day.\n\n"
        "## Backbone end state\n\n"
        f"- Operations: {len(cw.operations)}, construction investment capital ${cw.capital:,.2f}.\n"
        f"- Demographics total: {tot['demo_pkg_total_population']:.1f}; expansion-ledger total: {tot['expansion_population_total']:.1f} (must be 27,000, separate ledger, never summed with demographics).\n"
        f"- Settlements operating: {tot['settlements_operating']:.0f}, settlement population {tot['settlements_population']:.1f}.\n\n"
        "## Fertility\n\n"
        f"- Births (actual, factor-adjusted): {births:.2f}; counterfactual births at the base rate: {counter:.2f}; difference {births - counter:+.2f} ({100.0 * (births / counter - 1.0) if counter else 0.0:+.1f}%).\n"
        f"- Combined multiplier: day 1 {first.combined:.4f} -> day 75 {last.combined:.4f} (min {min(h.combined for h in world.history):.4f}, max {max(h.combined for h in world.history):.4f}, bounds [0.70, 1.30]).\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.\n")

    factor_rows = []
    for name, (slope, neutral, lo, hi, direction) in FACTOR_SPECS.items():
        factor_rows.append(
            f"| {name} | {first.signals.get(name, 0.0):.4f} -> "
            f"{last.signals.get(name, 0.0):.4f} | "
            f"{first.factors.get(name, 1.0):.4f} -> "
            f"{last.factors.get(name, 1.0):.4f} | [{lo}, {hi}] | {direction} |\n")
    (VAULT / "Reports" / "Fertility.md").write_text(
        "# Fertility -- design, factor table, and what was NOT built\n\n"
        "Full design is in the header of world_sim/fertility.py; every day's "
        "factor value is in Entities/fertility.md.\n\n"
        "## How births move\n\n"
        "- Base rate unchanged: fertile band (young + prime working-age) x "
        "0.012 / 0.50 = 0.024 per fertile person per year, /360 per day.\n"
        "- Each day, before the base step, the wrapper measures 14 signals "
        "the sim already computes, turns each into a bounded multiplier, "
        "and sets every cohort's fertility_multiplier to their product, "
        "clamped to [0.70, 1.30].  A settlement created during a step "
        "keeps 1.0 for its first day.\n"
        "- The inner-module change is only TownCohorts.fertility_multiplier "
        "(default 1.0) in demographics.py; without it a wrapper cannot "
        "reach births, which are computed inside DemographicsWorld.step().\n\n"
        "## Factor table (signal day 1 -> day 75, factor day 1 -> day 75)\n\n"
        "| factor | signal | factor | bounds | direction |\n"
        "|---|---|---|---|---|\n" + "".join(factor_rows) +
        "\n## Limits and gaps, stated plainly\n\n"
        "- Female education/contraception, childcare, partnership rates, "
        "and cohort child mortality are real-life fertility factors the "
        "sim does not measure in a usable form; they are NOT included, "
        "and inventing them would be worse than omitting them.\n"
        "- Town grievance is saturated at ~0.90-0.95 from day 1 in this "
        "chain, so it carries no variation to read; cohesion is the "
        "social signal used instead.\n"
        "- Income and wealth are indexed to their first measured values "
        "(wealth's reference is the first non-zero day, since no "
        "families exist at day 0) because the sim has no absolute "
        "poverty line.\n")


if __name__ == "__main__":
    run()
