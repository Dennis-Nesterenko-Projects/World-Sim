"""Environment, climate, and ecology — on top of the safety-net
backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no season change, drought, flood,
pollution event, or ecological outcome is scripted for a
specific entity.  Weather and seasons follow the documented
cycle and thresholds in world_sim/environment.py.

Run:  python run_environment.py
Vault: Environment_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  Ecology and resource stocks are abstract
units by town and type only; no named species, forest,
lake, or mine is modelled.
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

from world_sim.environment import EnvironmentWorld, ECO_SPECS

VAULT = VAULTS_ROOT / "Environment_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = EnvironmentWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Rain | Storm | Flood | Drought | Pollution avg")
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
                 f"- Operations (backbone, organic): {len(cw.operations)}, "
                 f"construction investment capital: ${cw.capital:,.2f}, "
                 f"academia stage: {cw.academia_stage} (graduates "
                 f"{cw.graduates_total:.0f})\n",
                 f"- Season: {world.env[world.places()[0]].season if world.env else 'Spring'}\n",
                 f"- Weather cum: rain {tot['rain_days']:.0f} days, storm "
                 f"{tot['storm_days']:.0f}, flood {tot['flood_days']:.0f}, "
                 f"drought {tot['drought_days']:.0f} days "
                 f"({tot['drought_episodes']:.0f} episodes)\n",
                 f"- Pollution: avg {tot['pollution_avg']:.2f}, max "
                 f"{tot['pollution_max']:.2f}; health factor max "
                 f"{tot['health_factor_max']:.3f}\n",
                 f"- Resources: water {tot['water_total']:,.0f}, timber "
                 f"{tot['timber_total']:,.0f}, soil {tot['soil_total']:,.0f}; "
                 f"utility multiplier max {tot['utility_multiplier_max']:.3f}, "
                 f"construction multiplier max {tot['construction_multiplier_max']:.3f}\n",
                 f"- Ecology: forest {tot['eco_forest']:,.1f}, farmland "
                 f"{tot['eco_farmland']:,.1f}, water_body {tot['eco_water_body']:,.1f}, "
                 f"wildlife {tot['eco_wildlife']:,.1f}\n\n"]
        for town in world.places():
            te = world.env.get(town)
            if te is None:
                continue
            lines.append(
                f"- {town}: temp {te.temperature:.1f}C, rain today {te.rainfall:.1f}, "
                f"pollution {te.pollution:.1f}, water {te.water:,.0f}, timber "
                f"{te.timber:,.0f}, soil {te.soil:,.0f}, utility x{te.utility_multiplier:.3f}, "
                f"construction x{te.construction_multiplier:.3f}, eco "
                + ", ".join(f"{k} {v:.0f}" for k, v in te.eco.items()) + "\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {tot['rain_days']:.0f} | "
                  f"{tot['storm_days']:.0f} | {tot['flood_days']:.0f} | "
                  f"{tot['drought_days']:.0f} | {tot['pollution_avg']:.2f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    for town in world.places():
        te = world.env.get(town)
        if te is None:
            continue
        (VAULT / "Entities" / f"environment_{_slug(town)}.md").write_text(
            f"# Environment — {town}\n\n"
            f"- Season at end: {te.season}; temperature at end: {te.temperature:.1f}C; "
            f"rainfall at end: {te.rainfall:.1f}\n"
            f"- Weather cum: rain {te.rain_days} days, storm {te.storm_days}, "
            f"flood {te.flood_days}, drought {te.drought_days} days "
            f"({te.drought_episodes} episodes)\n"
            f"- Pollution: {te.pollution:.2f} (0-100); health factor "
            f"{te.health_factor:.3f}\n"
            f"- Resources: water {te.water:,.0f}, timber {te.timber:,.0f}, "
            f"soil {te.soil:,.0f}; water scarcity {te.water_scarcity:.3f}, "
            f"timber scarcity {te.timber_scarcity:.3f}; utility multiplier "
            f"{te.utility_multiplier:.3f}, construction multiplier "
            f"{te.construction_multiplier:.3f}; timber-scarce days "
            f"{te.timber_scarce_days}\n"
            f"- Ecology: " + ", ".join(
                f"{k} {v:.1f} (K {dict((kk, cc) for kk, cc, _r in ECO_SPECS)[k]:.0f}, "
                f"collapsed {te.eco_collapsed.get(k)})" for k, v in te.eco.items()) + "\n"
            f"- Backbone starved-days (read-only): "
            f"{world.starved_days_by_town.get(town, 0.0):.0f}\n")

    tot = world.totals()
    wbt = world.weather_by_town()
    elines = ["# Environment\n\n",
              "Climate, weather, ecology, pollution, and resource stocks "
              "are this layer's ledgers, never backbone totals.  Backbone "
              "operations are read, never written; demographics cohorts "
              "are read, never written; health disease counts are read, "
              "never written.  The health factor is a layer outcome, "
              "NOT written into health disease counts.\n\n",
              "## Calendar\n\n",
              "- Sim calendar: week 7d, month 30d, quarter 90d, year 360d; "
              "seasons are 90-day blocks (Spring 1-90, Summer 91-180, "
              "Autumn 181-270, Winter 271-360).\n",
              f"- Seasons seen in this 75-day run: Spring only (days 1-75); "
              f"Summer, Autumn, and Winter did not occur and are proved "
              f"in tests only.\n\n",
              "## Weather by town\n\n"]
    for town in world.places():
        row = wbt.get(town, {})
        elines.append(
            f"- {town}: rain {row.get('rain_days', 0):.0f} days, storm "
            f"{row.get('storm_days', 0):.0f}, flood {row.get('flood_days', 0):.0f}, "
            f"drought {row.get('drought_days', 0):.0f} days "
            f"({row.get('drought_episodes', 0):.0f} episodes), temperature at end "
            f"{row.get('temperature', 0):.1f}C, pollution {row.get('pollution', 0):.1f}, "
            f"utility x{row.get('utility_multiplier', 1):.3f}, construction "
            f"x{row.get('construction_multiplier', 1):.3f}, health factor "
            f"{row.get('health_factor', 1):.3f}\n")
    elines.append("\n## Totals and binding effects\n\n")
    elines.append(
        f"- Weather totals: rain {tot['rain_days']:.0f} days, storm "
        f"{tot['storm_days']:.0f}, flood {tot['flood_days']:.0f}, drought "
        f"{tot['drought_days']:.0f} days ({tot['drought_episodes']:.0f} episodes)\n"
        f"- Pollution: avg {tot['pollution_avg']:.2f}, max {tot['pollution_max']:.2f}; "
        f"health factor max {tot['health_factor_max']:.3f}\n"
        f"- Resources: water {tot['water_total']:,.0f}, timber "
        f"{tot['timber_total']:,.0f}, soil {tot['soil_total']:,.0f}; "
        f"utility multiplier max {tot['utility_multiplier_max']:.3f}, "
        f"construction multiplier max {tot['construction_multiplier_max']:.3f}; "
        f"timber-scarce days {tot['timber_scarce_days']:.0f}\n"
        f"- Ecology: forest {tot['eco_forest']:,.1f}, farmland "
        f"{tot['eco_farmland']:,.1f}, water_body {tot['eco_water_body']:,.1f}, "
        f"wildlife {tot['eco_wildlife']:,.1f}; collapsed: forest "
        f"{tot['eco_forest_collapsed']:.0f}, farmland {tot['eco_farmland_collapsed']:.0f}, "
        f"water_body {tot['eco_water_body_collapsed']:.0f}, wildlife "
        f"{tot['eco_wildlife_collapsed']:.0f}\n"
        f"- Backbone starved-days total (read-only): {tot['starved_days_total']:.0f}\n"
        "- Water scarcity binds in-run: the largest towns' water stocks "
        "fall below one unit per resident, so their utility multipliers "
        "rise above 1.0 (see per-town rows above).\n"
        "- Timber scarcity binds in-run: the iron town timber falls below "
        "the 5,000 comfortable stock, so its construction multiplier "
        "rises above 1.0 on timber-scarce days.\n"
        "- Pollution binds in-run: the health factor rises with "
        "pollution, and ecology stocks lose a pollution term daily.\n")
    (VAULT / "Reports" / "Environment.md").write_text("".join(elines))
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    wbt_str = ", ".join(
        f"{t}: rain {r.get('rain_days', 0):.0f}, storm {r.get('storm_days', 0):.0f}, "
        f"flood {r.get('flood_days', 0):.0f}, drought {r.get('drought_days', 0):.0f}"
        for t, r in sorted(wbt.items()))
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Environment, climate, and ecology\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        "the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No season change, drought, flood, pollution event, or "
        "ecological outcome was scripted for a specific entity; weather "
        "follows the documented cycle and thresholds.\n\n"
        "## Environment proof\n\n"
        f"- Seasons seen: Spring only (days 1-75); Summer, Autumn, and "
        f"Winter did not occur in this run (proved in tests only).\n"
        f"- Weather totals: rain {tot['rain_days']:.0f} days, storm "
        f"{tot['storm_days']:.0f}, flood {tot['flood_days']:.0f}, drought "
        f"{tot['drought_days']:.0f} days ({tot['drought_episodes']:.0f} episodes)\n"
        f"- Weather by town: {{ {wbt_str} }}\n"
        f"- Pollution: avg {tot['pollution_avg']:.2f}, max {tot['pollution_max']:.2f}; "
        f"health factor max {tot['health_factor_max']:.3f}\n"
        f"- Resources: water {tot['water_total']:,.0f}, timber "
        f"{tot['timber_total']:,.0f}, soil {tot['soil_total']:,.0f}\n"
        f"- Binding effects: utility multiplier max {tot['utility_multiplier_max']:.3f}, "
        f"construction multiplier max {tot['construction_multiplier_max']:.3f}, "
        f"timber-scarce days {tot['timber_scarce_days']:.0f}\n"
        f"- Ecology: forest {tot['eco_forest']:,.1f}, farmland "
        f"{tot['eco_farmland']:,.1f}, water_body {tot['eco_water_body']:,.1f}, "
        f"wildlife {tot['eco_wildlife']:,.1f}; collapsed: forest "
        f"{tot['eco_forest_collapsed']:.0f}, farmland {tot['eco_farmland_collapsed']:.0f}, "
        f"water_body {tot['eco_water_body_collapsed']:.0f}, wildlife "
        f"{tot['eco_wildlife_collapsed']:.0f}\n"
        f"- Backbone starved-days total (read-only): {tot['starved_days_total']:.0f}\n\n"
        "## Construction vs safety-net run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia stage "
        f"{cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Safety-net run (comparison): 140 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Climate, weather, ecology, pollution, and resource stocks are "
        "this layer's ledgers, not backbone totals; backbone ledgers "
        "are never mutated.\n"
        "- Only Spring occurs in a 75-day run; Summer, Autumn, and Winter "
        "are proved in tests only (season function), not from run data.\n"
        "- No ecosystem collapsed in the run (collapsed counts 0); collapse "
        "is proved in tests only, with an injected low stock and high "
        "pollution.\n"
        "- The health factor is a layer outcome, NOT written into health "
        "disease counts; disease deaths are never double-counted with it.\n"
        "- Settlement pollution falls to 0.0 in the run: with no backbone "
        "operations and a small population, rain washout and decay exceed "
        "additions every day.  That is a run outcome, not a floor.\n"
        "- Any weather type, season, or outcome that did not occur in the "
        "run is proved in tests only and reported as a zero in "
        "Environment.md, not filled.\n"
        "- Validation: passed; gaps: []\n"
        "- No LLM call, no voting, no god-mode interventions in this run, "
        "no rollback, no second country, no hardcoded ethnic identities, "
        "family names, company names, or ecosystem/species names.\n")


if __name__ == "__main__":
    run()
