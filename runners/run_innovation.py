"""Innovation / patents / R&D — R&D labs, research projects, patents.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no patent filing, research breakthrough,
lab opening, or innovation outcome is scripted for a
specific entity.  Labs form from documented conditions
(population and the education skill index), projects
progress from researcher effectiveness, and patents are
granted or rejected by a documented novelty rule in
world_sim/innovation.py.

Run:  python run_innovation.py
Vault: Innovation_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  No real lab, company, or patent name or
number is used as if it were simulated; labs, projects,
and patents are identified by town and generated id only.
Researchers/inventors are aggregate counts by town, never
named individuals.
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

from world_sim.innovation import BRANCHES, InnovationWorld

VAULT = VAULTS_ROOT / "Innovation_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = InnovationWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Labs | Researchers | Projects done | Patents granted")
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
                 f"- Labs operating: {tot['labs_operating']:.0f}, "
                 f"researchers: {tot['researchers_total']:,.0f}\n",
                 f"- Projects completed: {tot['projects_completed']:.0f}, "
                 f"breakthroughs: {tot['projects_breakthrough']:.0f}, "
                 f"patents granted: "
                 f"{tot['patents_granted'] + tot['patents_expired']:.0f}\n\n"]
        for town in sorted(world.productivity_by_town):
            lines.append(
                f"- {town}: productivity (layer) "
                f"{world.productivity_by_town[town]:.3f} (baseline 1.0)\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | "
                  f"{tot['labs_operating']:.0f} | "
                  f"{tot['researchers_total']:,.0f} | "
                  f"{tot['projects_completed']:.0f} | "
                  f"{tot['patents_granted'] + tot['patents_expired']:.0f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    for lab in sorted(world.labs.values(), key=lambda l: (l.town, l.lab_id)):
        (VAULT / "Entities" / f"lab_{_slug(lab.lab_id)}.md").write_text(
            f"# Lab — {lab.town} ({lab.lab_id})\n\n"
            f"- Status: {lab.status}; formed day {lab.formed_day}; "
            f"operating day {lab.operating_day}\n"
            f"- Researchers trained: {lab.researchers_trained:.0f} (target "
            f"{lab.researchers_target:.0f}, graduates "
            f"{lab.researchers_graduates}, effectiveness "
            f"{lab.researcher_effectiveness():.3f})\n"
            f"- Equipment: {lab.equipment} units\n"
            f"- Cash: ${lab.cash:,.2f} (seed ${lab.seed:,.2f}, grants "
            f"${lab.grants_total:,.2f}, licensing "
            f"${lab.licensing_total:,.2f}, wages "
            f"${lab.wages_total:,.2f}, maintenance "
            f"${lab.maint_total:,.2f})\n"
            f"- Distress days: {lab.distress_days}\n")
    for proj in sorted(world.projects.values(), key=lambda p: p.project_id):
        (VAULT / "Entities" / f"project_{_slug(proj.project_id)}.md").write_text(
            f"# Project — {proj.town} ({proj.project_id})\n\n"
            f"- Lab: {proj.lab_id}; branch: {proj.branch}\n"
            f"- Status: {proj.status}; outcome: {proj.outcome}\n"
            f"- Progress: {proj.progress:.1f} / {proj.threshold:.0f}; "
            f"started day {proj.started_day}; completed day "
            f"{proj.completed_day}\n")
    for patent in sorted(world.patents.values(), key=lambda p: p.patent_id):
        (VAULT / "Entities" / f"patent_{_slug(patent.patent_id)}.md").write_text(
            f"# Patent — {patent.town} ({patent.patent_id})\n\n"
            f"- Lab: {patent.lab_id}; branch: {patent.branch}; "
            f"holder kind: {patent.holder_kind}\n"
            f"- Status: {patent.status}; novelty: {patent.novelty:.3f}; "
            f"filed day {patent.filed_day}; granted day "
            f"{patent.granted_day}; term remaining "
            f"{patent.term_remaining} days\n"
            f"- Royalties total: ${patent.royalties_total:,.2f}\n")

    first_operating = {}
    for lab in sorted(world.labs.values(),
                      key=lambda l: (l.operating_day or 999, l.lab_id)):
        if lab.town not in first_operating and lab.operating_day is not None:
            first_operating[lab.town] = lab.operating_day
    first_breakthrough = {}
    for proj in sorted(world.projects.values(),
                       key=lambda p: (p.completed_day or 999, p.project_id)):
        if proj.outcome == "breakthrough" and proj.town not in first_breakthrough:
            first_breakthrough[proj.town] = proj.completed_day
    labs_by_town = {}
    researchers_by_town = {}
    for town in world.places():
        labs_by_town[town] = sum(
            1 for l in world.operating() if l.town == town)
        researchers_by_town[town] = sum(
            l.researchers_trained for l in world.operating() if l.town == town)
    elines = ["# Innovation / patents / R&D\n\n",
              "Labs, researchers, projects, patents, and the "
              "productivity index are this layer's ledgers, never "
              "backbone totals.  Backbone population, skill index, "
              "and labour supply are read, never written.  "
              "Researchers/inventors are aggregate counts by town, "
              "never named individuals.  No real lab, company, or "
              "patent name or number is used as if it were "
              "simulated.\n\n",
              "## Labs\n\n",
              f"- Formed: {tot['labs_formed']:.0f}; operating at end: "
              f"{tot['labs_operating']:.0f}; closed: "
              f"{tot['labs_closed']:.0f}\n",
              "".join(f"- First operating lab in {town}: day {day}\n"
                      for town, day in sorted(first_operating.items())),
              f"- Labs by town: "
              + ", ".join(f"{t} {v:.0f}" for t, v in sorted(labs_by_town.items())) + "\n",
              f"- Researchers trained (operating): "
              f"{tot['researchers_total']:,.0f}; researcher graduates "
              f"(all): {tot['researchers_graduates']:.0f}\n",
              f"- Researchers by town: "
              + ", ".join(f"{t} {v:,.0f}" for t, v in sorted(researchers_by_town.items())) + "\n",
              f"- Cash (operating): ${tot['cash_total']:,.2f}; grants "
              f"${tot['grants_total']:,.2f}; licensing "
              f"${tot['licensing_total']:,.2f}\n",
              "\n## Research projects\n\n",
              f"- Started: {tot['projects_started']:.0f}; completed: "
              f"{tot['projects_completed']:.0f}; active: "
              f"{tot['projects_active']:.0f}\n",
              f"- Outcomes: breakthrough {tot['projects_breakthrough']:.0f}, "
              f"incremental {tot['projects_incremental']:.0f}, failure "
              f"{tot['projects_failure']:.0f}\n",
              "".join(f"- Breakthroughs ({branch}): "
                      f"{tot[f'breakthroughs_{branch}']:.0f}\n"
                      for branch in BRANCHES),
              "".join(f"- First breakthrough in {town}: day {day}\n"
                      for town, day in sorted(first_breakthrough.items())),
              "- Outcome rule: researcher effectiveness >= 0.60 -> "
              "breakthrough; >= 0.35 -> incremental; otherwise failure. "
              "Progress rate is 1.0 + 3.0*effectiveness per day against "
              "a 30.0 threshold; one active project per lab, cycling "
              "branches in order communication, materials_energy, "
              "health, transport.\n",
              "- Project progress is this layer's own counter and is "
              "NEVER added to academia tech-tree research output, so "
              "a breakthrough is never double-counted as a tech-tree "
              "unlock.\n",
              "\n## Patents\n\n",
              f"- Filed: {tot['patents_filed']:.0f}; granted: "
              f"{tot['patents_granted']:.0f}; expired: "
              f"{tot['patents_expired']:.0f}; pending: "
              f"{tot['patents_pending']:.0f}; rejected: "
              f"{tot['patents_rejected']:.0f}\n",
              f"- Licensing royalties total: "
              f"${tot['licensing_total']:,.2f} ($1.50/day per granted "
              f"patent while its 360-day term runs)\n",
              "- Grant rule: novelty is a deterministic md5 offset for "
              "the patent id, granted iff novelty >= 0.20, after a "
              "5-day examination.  Holders are labs (holder kind "
              "'lab'); patent ownership is not transferred into the "
              "companies registry or the families books.\n",
              "\n## Binding effect (layer productivity index)\n\n",
              "- Productivity = 1.0 + min(0.20, 0.02 * granted patents "
              "in town), where granted includes expired patents; the "
              "1.0 baseline is the no-patent case.  This is a layer "
              "index, NOT a backbone company productivity write.\n",
              "".join(f"- {town}: productivity "
                      f"{world.productivity_by_town.get(town, 1.0):.3f}\n"
                      for town in sorted(world.productivity_by_town)),
              "\n## Formation conditions\n\n",
              "- Demand = population*0.02 + skill index*10; formation "
              "at demand >= 15.  Premises take 3 days; researchers "
              "train in 10 days; funding is a government grant only "
              "($30/day + $8/day per trained researcher), so no dollar "
              "is counted both as government and as company funding. "
              "Lab closure rule: 10 consecutive days of negative cash.\n"]
    (VAULT / "Reports" / "Innovation.md").write_text("".join(elines))
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    # Towns with no lab / no breakthrough, reported as zeros, not filled.
    no_lab = [t for t in world.places() if labs_by_town.get(t, 0) == 0]
    no_break = [t for t in world.places()
                if t not in first_breakthrough]
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Innovation / patents / R&D\n\n"
        "- Run: 75 days, seed 20261024, towns the iron town 12,000 / "
        "the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town "
        "coal seam thinning 300 -> 100.  No god-mode interventions "
        "were re-applied in this run.\n"
        "- No patent filing, research breakthrough, lab opening, or "
        "innovation outcome was scripted for a specific entity.\n\n"
        "## Innovation proof\n\n"
        f"- Labs: {tot['labs_formed']:.0f} formed; operating at end: "
        f"{tot['labs_operating']:.0f}; closed: {tot['labs_closed']:.0f}\n"
        + "".join(f"- First operating lab in {town}: day {day}\n"
                  for town, day in sorted(first_operating.items()))
        + (f"- Towns with no lab in the run: {', '.join(no_lab)}\n"
           if no_lab else "- Every town in places() has a lab.\n")
        + f"- Researchers at end: {tot['researchers_total']:,.0f} "
        f"(graduates {tot['researchers_graduates']:.0f})\n"
        f"- Projects: {tot['projects_started']:.0f} started, "
        f"{tot['projects_completed']:.0f} completed, "
        f"{tot['projects_active']:.0f} active; breakthrough "
        f"{tot['projects_breakthrough']:.0f}, incremental "
        f"{tot['projects_incremental']:.0f}, failure "
        f"{tot['projects_failure']:.0f}\n"
        + "".join(f"- First breakthrough in {town}: day {day}\n"
                  for town, day in sorted(first_breakthrough.items()))
        + (f"- Towns with no breakthrough in the run: {', '.join(no_break)}\n"
           if no_break else "- Every town has a breakthrough.\n")
        + f"- Patents: {tot['patents_filed']:.0f} filed, "
        f"{tot['patents_granted']:.0f} granted, "
        f"{tot['patents_expired']:.0f} expired, "
        f"{tot['patents_pending']:.0f} pending, "
        f"{tot['patents_rejected']:.0f} rejected\n"
        f"- Licensing royalties total: ${tot['licensing_total']:,.2f}\n"
        + "".join(f"- {town}: productivity "
                  f"{world.productivity_by_town.get(town, 1.0):.3f}\n"
                  for town in sorted(world.productivity_by_town))
        + "\n## Construction vs religion run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia "
        f"stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Religion run (comparison): 140 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Lab cash, grants, licensing, researchers, equipment, "
        "projects, patents, and the productivity index are this "
        "layer's ledgers, not backbone totals; backbone ledgers are "
        "never mutated.\n"
        "- Project progress is this layer's own counter and is NEVER "
        "added to academia tech-tree research output; a breakthrough "
        "is never double-counted as a tech-tree unlock.\n"
        "- Patent holders are labs only; patent ownership is not "
        "transferred into the companies registry or the families "
        "books, and licensing royalties are not backbone company "
        "revenue.\n"
        "- Any lab, branch, project outcome, or patent status that "
        "did not occur in the run is proved in tests only and "
        "reported as a zero in Innovation.md, not filled.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in "
        "this run, no rollback, no second country, no hardcoded "
        "ethnic identities, family names, company names, or "
        "lab/patent names, and no real patent name or number used "
        "as if it were simulated.\n")
    print(f"Validation passed: {passed}, gaps: {len(gaps)}")


if __name__ == "__main__":
    run()
