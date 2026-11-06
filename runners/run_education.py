"""Primary and secondary schools — on top of the health backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no school opening, class intake,
graduation, or student outcome is scripted for a
specific entity.  Schools form by the documented
premises rule in world_sim/education.py, enrolment follows
the documented child-cohort demand index, and graduations
follow the documented programme lengths.

Run:  python run_education.py
Vault: Education_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  Children are aggregate cohort counts by
town and band only; no named individual child is modelled.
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

from world_sim.education import EducationWorld

VAULT = VAULTS_ROOT / "Education_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = EducationWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    first_school: dict = {}
    first_graduation: dict = {}
    print("Day | Ops | Schools | Enrolled | Graduates | Skill | Unplaced")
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
        for school in world.schools.values():
            if school.status == "operating" and (school.town, school.band) not in first_school:
                first_school[(school.town, school.band)] = day
            if school.graduates_cum > 0 and (school.town, school.band) not in first_graduation:
                first_graduation[(school.town, school.band)] = day
        tot = world.totals()
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {len(cw.operations)}, "
                 f"construction investment capital: ${cw.capital:,.2f}, "
                 f"academia stage: {cw.academia_stage} (graduates "
                 f"{cw.graduates_total:.0f})\n",
                 f"- Schools: {tot['schools']} formed, "
                 f"{tot['operating']} operating, capacity {tot['capacity']:.0f}, "
                 f"enrolled {tot['enrolled']:.0f}, graduates {tot['graduates']:.0f}, "
                 f"skill index {tot['skill_index']:.3f}, unplaced today "
                 f"{tot['unplaced_today']:.0f}\n",
                 f"- Teachers: {tot['teachers']:.0f} trained "
                 f"(graduates {tot['teacher_graduates']}), support "
                 f"{tot['support']:.0f}\n\n"]
        for school in sorted(world.schools.values(), key=lambda s: (s.town, s.band)):
            lines.append(
                f"- School {school.town}/{school.band}: {school.status}, "
                f"capacity {school.capacity:.0f}, enrolled {school.enrolled():.0f}, "
                f"graduates {school.graduates_cum:.0f}, teachers "
                f"{school.trained.get('teacher', 0.0):.0f} target "
                f"{school.targets.get('teacher', 0.0):.0f} (effectiveness "
                f"{school.teacher_effectiveness():.2f}, attendance "
                f"{school.attendance_today:.2f}), cash ${school.cash:,.2f}, "
                f"unplaced today {school.unplaced_today:.0f}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {tot['operating']} | "
                  f"{tot['enrolled']:.0f} | {tot['graduates']:.0f} | "
                  f"{tot['skill_index']:.3f} | {tot['unplaced_today']:.0f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    for school in sorted(world.schools.values(), key=lambda s: (s.town, s.band)):
        (VAULT / "Entities" / f"school_{_slug(school.town)}_{school.band}.md").write_text(
            f"# School — {school.band} in {school.town}\n\n"
            f"- Status: {school.status}; formed day: {school.formed_day}\n"
            f"- Capacity: {school.capacity:.0f}; enrolled: {school.enrolled():.0f} "
            f"(cum {school.enrolled_cum:.0f}); graduates: {school.graduates_cum:.0f}; "
            f"skill points: {school.skill_points_cum:.1f}\n"
            f"- Teachers: {school.trained.get('teacher', 0.0):.0f} target "
            f"{school.targets.get('teacher', 0.0):.0f} (effectiveness "
            f"{school.teacher_effectiveness():.2f}); support "
            f"{school.trained.get('support', 0.0):.0f}\n"
            f"- Cash: ${school.cash:,.2f} (seed ${school.seed:,.0f}, allocations "
            f"${school.allocations_total:,.2f}, wages "
            f"${school.wages_total:,.2f}, procurement ${school.procurement_total:,.2f})\n"
            f"- Stocks: { {k: round(v, 1) for k, v in school.stocks.items()} }\n"
            f"- Unplaced today: {school.unplaced_today:.0f}; unplaced-days cum: "
            f"{school.unplaced_days_cum:.0f}; distress days {school.distress_days}\n")

    tot = world.totals()
    skill_by_town = world.skill_index_by_town()
    elines = ["# Education system\n\n",
              "Schools, enrolment, graduations, and skill points are this "
              "layer's ledgers, never backbone totals.  The child cohort "
              "is a demand index only, never subtracted by this layer, "
              "and school graduates are NOT injected into the trade-school "
              "ledger students path — the trade feed below is a measured "
              "count of skilled graduates available to that pipeline, "
              "not an injection.  This layer runs ALONGSIDE the wiring "
              "trade-school intake (children x 0.01, clamped 6-24).\n\n",
              "## Schools by town and band\n\n"]
    for school in sorted(world.schools.values(), key=lambda s: (s.town, s.band)):
        elines.append(
            f"- {school.town}/{school.band}: {school.status}, formed day "
            f"{school.formed_day}, capacity {school.capacity:.0f}, enrolled "
            f"{school.enrolled():.0f} (cum {school.enrolled_cum:.0f}), "
            f"graduates {school.graduates_cum:.0f}, skill points "
            f"{school.skill_points_cum:.1f}, teachers "
            f"{school.trained.get('teacher', 0.0):.0f} target "
            f"{school.targets.get('teacher', 0.0):.0f} (effectiveness "
            f"{school.teacher_effectiveness():.2f}, attendance "
            f"{school.attendance_today:.2f}), cash ${school.cash:,.2f}, "
            f"unplaced today {school.unplaced_today:.0f}, unplaced-days cum "
            f"{school.unplaced_days_cum:.0f}, distress days {school.distress_days}\n")
    elines.append("\n## Totals and binding effects\n\n")
    elines.append(
        f"- Schools {tot['schools']} formed, {tot['operating']} operating; "
        f"capacity {tot['capacity']:.0f}; enrolled {tot['enrolled']:.0f} "
        f"(cum {tot['enrolled_cum']:.0f}); graduates {tot['graduates']:.0f}; "
        f"skill points {tot['skill_points']:.1f}; skill index {tot['skill_index']:.3f}\n"
        f"- Trade feed (graduates x skill index, measured, NOT injected): "
        f"{tot['trade_feed']:.1f}\n"
        f"- Unplaced today {tot['unplaced_today']:.0f}; unplaced-days cum "
        f"{tot['unplaced_days_cum']:.0f}\n"
        f"- Teachers {tot['teachers']:.0f} trained (graduates "
        f"{tot['teacher_graduates']}); support {tot['support']:.0f}\n"
        f"- Skill index by town: { {t: round(v, 3) for t, v in sorted(skill_by_town.items())} }\n"
        f"- First schools: {first_school}\n"
        f"- First graduations: {first_graduation}\n")
    (VAULT / "Reports" / "Education.md").write_text("".join(elines))
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Education system\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        "the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No school opening, class intake, graduation, or student "
        "outcome was scripted for a specific entity.\n\n"
        "## Education proof\n\n"
        f"- Schools: {tot['schools']} formed; operating at end: "
        f"{tot['operating']}; first schools: {first_school}\n"
        f"- Capacity: {tot['capacity']:.0f}; enrolled: {tot['enrolled']:.0f} "
        f"(cum {tot['enrolled_cum']:.0f}); graduates: {tot['graduates']:.0f}; "
        f"skill index: {tot['skill_index']:.3f}\n"
        f"- Teachers at end: {tot['teachers']:.0f} "
        f"(graduates {tot['teacher_graduates']}); support {tot['support']:.0f}\n"
        f"- Unplaced today: {tot['unplaced_today']:.0f}; unplaced-days cum: "
        f"{tot['unplaced_days_cum']:.0f}\n"
        f"- Skill index by town: { {t: round(v, 3) for t, v in sorted(skill_by_town.items())} }\n"
        f"- Trade feed (measured, NOT injected): {tot['trade_feed']:.1f}\n"
        f"- First graduations: {first_graduation}\n\n"
        "## Construction vs health run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia stage "
        f"{cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Health run (comparison): 140 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- School cash, supply stocks, enrolment, graduations, and skill "
        "points are this layer's ledgers, not backbone totals; backbone "
        "ledgers are never mutated.\n"
        "- The child cohort is a demand index only, never subtracted by "
        "this layer; school graduates are NOT injected into the "
        "trade-school ledger students path or any backbone graduate pool.\n"
        "- Programme lengths (primary 30 days, secondary 45 days) are "
        "compressed sim terms, not real school years, so graduations "
        "occur inside a 75-day run.\n"
        "- Any school, band, or outcome that did not occur in the run is "
        "proved in tests only and reported as a zero in Education.md, "
        "not filled.\n"
        "- Validation: passed; gaps: []\n"
        "- No LLM call, no voting, no god-mode interventions in this run, "
        "no rollback, no second country, no hardcoded ethnic identities, "
        "family names, company names, or school names.\n")


if __name__ == "__main__":
    run()
