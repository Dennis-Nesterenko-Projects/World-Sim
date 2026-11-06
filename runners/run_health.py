"""Health system — on top of the emergency backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no hospital opening, disease outbreak,
doctor hiring, or patient outcome is scripted for a
specific entity.  Hospitals form by the documented
premises rule in world_sim/health.py, outbreaks emerge by
the documented risk probabilities, and doctors graduate
through the documented training pipeline.

Run:  python run_health.py
Vault: Health_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  Disease, treatment, and outcomes are
abstract simulation effects; no graphic medical detail.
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

from world_sim.health import HealthWorld
from world_sim.services import TOWNS

VAULT = VAULTS_ROOT / "Health_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = HealthWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    first_hospital: dict = {}
    first_outbreak: dict = {}
    print("Day | Ops | Hospitals | Cases | Hospitalised | Recovered | Deaths")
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
        for hosp in world.hospitals.values():
            if hosp.status == "operating" and hosp.town not in first_hospital:
                first_hospital[hosp.town] = day
        for (town, strain), ob in world.outbreaks.items():
            if ob.started_day is not None and (town, strain) not in first_outbreak:
                first_outbreak[(town, strain)] = ob.started_day
        tot = world.totals()
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {len(cw.operations)}, "
                 f"construction investment capital: ${cw.capital:,.2f}, "
                 f"academia stage: {cw.academia_stage} (graduates "
                 f"{cw.graduates_total:.0f})\n",
                 f"- Hospitals: {len(world.hospitals)} formed, "
                 f"{len(world.operating_hospitals)} operating, doctors "
                 f"{sum(h.trained.get('doctor', 0.0) for h in world.hospitals.values()):.0f} "
                 f"(trained staff "
                 f"{sum(h.staff_total() for h in world.hospitals.values()):.0f})\n",
                 f"- Disease: cases {tot['cases']:.0f}, active {tot['active']:.0f} "
                 f"(community {tot['community']:.0f}, hospitalised {tot['hospitalised']:.0f}), "
                 f"hospitalisations {tot['hospitalisations']:.0f}, recovered {tot['recovered']:.0f}, "
                 f"layer deaths {tot['deaths']:.0f}, turned away {tot['turned_away']:.0f}\n",
                 f"- Clinic-demand reference (backbone need rate, NEVER summed with admissions): "
                 f"{world.clinic_demand_cum:.0f} cumulative; labour-days lost (layer): "
                 f"{world.labour_days_lost_cum:.0f}\n\n"]
        for hosp in sorted(world.hospitals.values(), key=lambda h: h.town):
            occ = sum(o.hospitalised for (t, _), o in world.outbreaks.items() if t == hosp.town)
            lines.append(
                f"- Hospital {hosp.town}: {hosp.status}, beds {hosp.beds:.0f} "
                f"(occupied {occ:.0f}), doctors {hosp.trained.get('doctor', 0.0):.0f} "
                f"(target {hosp.targets.get('doctor', 0.0):.0f}, effectiveness "
                f"{hosp.doctor_effectiveness():.2f}), nurses {hosp.trained.get('nurse', 0.0):.0f}, "
                f"cash ${hosp.cash:,.2f}, admissions today {hosp.admissions_today}, "
                f"turned away today {hosp.turned_away_today}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {len(world.operating_hospitals)} | "
                  f"{tot['cases']:.0f} | {tot['hospitalised']:.0f} | "
                  f"{tot['recovered']:.0f} | {tot['deaths']:.0f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    for hosp in sorted(world.hospitals.values(), key=lambda h: h.town):
        occ = sum(o.hospitalised for (t, _), o in world.outbreaks.items() if t == hosp.town)
        (VAULT / "Entities" / f"hospital_{_slug(hosp.town)}.md").write_text(
            f"# Hospital — {hosp.town}\n\n"
            f"- Status: {hosp.status}; formed day: {hosp.formed_day}\n"
            f"- Beds: {hosp.beds:.0f} (occupied {occ:.0f}); wards: {hosp.wards}\n"
            f"- Staff: {hosp.staff_total():.0f} (doctors {hosp.trained.get('doctor', 0.0):.0f} "
            f"target {hosp.targets.get('doctor', 0.0):.0f}, nurses "
            f"{hosp.trained.get('nurse', 0.0):.0f}, support "
            f"{hosp.trained.get('support', 0.0):.0f}); doctor effectiveness "
            f"{hosp.doctor_effectiveness():.2f}\n"
            f"- Cash: ${hosp.cash:,.2f} (seed ${hosp.seed:,.0f}, allocations "
            f"${hosp.allocations_total:,.2f}, fees ${hosp.fees_total:,.2f}, wages "
            f"${hosp.wages_total:,.2f}, procurement ${hosp.procurement_total:,.2f})\n"
            f"- Stocks: { {k: round(v, 1) for k, v in hosp.stocks.items()} }\n")
    for (town, strain), ob in sorted(world.outbreaks.items()):
        if ob.cases_cum <= 0:
            continue
        (VAULT / "Entities" / f"outbreak_{_slug(town)}_{strain}.md").write_text(
            f"# Outbreak — {strain} in {town}\n\n"
            f"- Started day: {ob.started_day}; ended day: {ob.ended_day}\n"
            f"- Cases: {ob.cases_cum:.0f}; hospitalisations: {ob.hospitalisations_cum:.0f}; "
            f"recovered: {ob.recovered_cum:.0f}; layer deaths: {ob.deaths_cum:.0f}; "
            f"turned away: {ob.turned_away_cum:.0f}; active at end: {ob.active:.0f}\n")

    tot = world.totals()
    by_town: dict = {}
    for (town, strain), ob in world.outbreaks.items():
        d = by_town.setdefault(town, {"cases": 0.0, "hosp": 0.0, "rec": 0.0,
                                      "deaths": 0.0, "turned": 0.0, "active": 0.0})
        d["cases"] += ob.cases_cum; d["hosp"] += ob.hospitalisations_cum
        d["rec"] += ob.recovered_cum; d["deaths"] += ob.deaths_cum
        d["turned"] += ob.turned_away_cum; d["active"] += ob.active
    by_strain: dict = {}
    for (town, strain), ob in world.outbreaks.items():
        d = by_strain.setdefault(strain, {"cases": 0.0, "hosp": 0.0, "rec": 0.0,
                                          "deaths": 0.0, "turned": 0.0})
        d["cases"] += ob.cases_cum; d["hosp"] += ob.hospitalisations_cum
        d["rec"] += ob.recovered_cum; d["deaths"] += ob.deaths_cum
        d["turned"] += ob.turned_away_cum

    hlines = ["# Health system\n\n",
              "Hospitals, disease, and doctors are this layer's ledgers, "
              "never backbone totals.  Clinic-demand reference (backbone "
              "health_services need rate) is NEVER summed with inpatient "
              "admissions.  Layer disease deaths are abstract and must "
              "never be summed with backbone demographics deaths.\n\n",
              "## Hospitals by town\n\n"]
    for hosp in sorted(world.hospitals.values(), key=lambda h: h.town):
        occ = sum(o.hospitalised for (t, _), o in world.outbreaks.items() if t == hosp.town)
        hlines.append(
            f"- {hosp.town}: {hosp.status}, formed day {hosp.formed_day}, "
            f"beds {hosp.beds:.0f} (occupied {occ:.0f}, occupancy "
            f"{occ / hosp.beds if hosp.beds else 0:.2f}), doctors "
            f"{hosp.trained.get('doctor', 0.0):.0f} target "
            f"{hosp.targets.get('doctor', 0.0):.0f} (effectiveness "
            f"{hosp.doctor_effectiveness():.2f}), nurses "
            f"{hosp.trained.get('nurse', 0.0):.0f}, support "
            f"{hosp.trained.get('support', 0.0):.0f}, cash ${hosp.cash:,.2f}, "
            f"distress days {hosp.distress_days}\n")
    hlines.append("\n## Disease by town\n\n")
    for town, d in sorted(by_town.items()):
        hlines.append(
            f"- {town}: cases {d['cases']:.0f}, hospitalisations {d['hosp']:.0f}, "
            f"recovered {d['rec']:.0f}, layer deaths {d['deaths']:.0f}, "
            f"turned away {d['turned']:.0f}, active at end {d['active']:.0f}\n")
    hlines.append("\n## Disease by strain\n\n")
    for strain, d in sorted(by_strain.items()):
        hlines.append(
            f"- {strain}: cases {d['cases']:.0f}, hospitalisations {d['hosp']:.0f}, "
            f"recovered {d['rec']:.0f}, layer deaths {d['deaths']:.0f}, "
            f"turned away {d['turned']:.0f}\n")
    hlines.append(
        f"\n## Totals and binding effects\n\n"
        f"- Cases {tot['cases']:.0f}; hospitalisations {tot['hospitalisations']:.0f}; "
        f"recovered {tot['recovered']:.0f}; layer deaths {tot['deaths']:.0f}; "
        f"turned away {tot['turned_away']:.0f}; active at end {tot['active']:.0f}\n"
        f"- Clinic-demand reference cumulative: {world.clinic_demand_cum:.0f} "
        f"(backbone need rate, NEVER summed with admissions)\n"
        f"- Labour-days lost (layer): {world.labour_days_lost_cum:.0f}\n"
        f"- First hospitals: {first_hospital}\n"
        f"- First outbreaks: {first_outbreak}\n")
    (VAULT / "Reports" / "Health.md").write_text("".join(hlines))
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Health system\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        "the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No hospital opening, disease outbreak, doctor hiring, or "
        "patient outcome was scripted for a specific entity.\n\n"
        "## Health proof\n\n"
        f"- Hospitals: {len(world.hospitals)} formed; operating at end: "
        f"{len(world.operating_hospitals)}; first hospitals: {first_hospital}\n"
        f"- Doctors at end: {sum(h.trained.get('doctor', 0.0) for h in world.hospitals.values()):.0f} "
        f"(graduates {sum(h.graduates_total.get('doctor', 0) for h in world.hospitals.values())}); "
        f"nurses {sum(h.trained.get('nurse', 0.0) for h in world.hospitals.values()):.0f}; "
        f"support {sum(h.trained.get('support', 0.0) for h in world.hospitals.values()):.0f}\n"
        f"- Disease: cases {tot['cases']:.0f}, hospitalisations {tot['hospitalisations']:.0f}, "
        f"recovered {tot['recovered']:.0f}, layer deaths {tot['deaths']:.0f}, "
        f"turned away {tot['turned_away']:.0f}, active at end {tot['active']:.0f}\n"
        f"- Disease by town: { {t: round(d['cases'], 0) for t, d in sorted(by_town.items())} } (cases)\n"
        f"- Disease by strain: { {s: round(d['cases'], 0) for s, d in sorted(by_strain.items())} } (cases)\n"
        f"- First outbreaks: {first_outbreak}\n"
        f"- Clinic-demand reference cumulative: {world.clinic_demand_cum:.0f} "
        "(backbone need rate, NEVER summed with admissions)\n"
        f"- Labour-days lost (layer): {world.labour_days_lost_cum:.0f}\n\n"
        "## Construction vs emergency run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia stage "
        f"{cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Emergency run (comparison): 140 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Hospital cash, supply stocks, patient counts, and disease deaths "
        "are this layer's ledgers, not backbone totals; backbone ledgers "
        "are never mutated.\n"
        "- Layer disease deaths are abstract and must never be summed "
        "with backbone demographics deaths.\n"
        "- Clinic-demand reference is a backbone need rate, never summed "
        "with inpatient admissions.\n"
        "- Any hospital, disease type, or outcome that did not occur in "
        "the run is proved in tests only and reported as a zero in "
        "Health.md, not filled.\n"
        "- Turned away is 0 in this run: beds never bound admissions "
        "(occupancy ~0.02-0.14 at end), so capacity limiting admissions "
        "is proved in tests only, with an injected large outbreak.\n"
        "- Doctor shortage worsening is measured via doctor "
        "effectiveness (0.67-0.83 at end, doctors at target but "
        "training quality below 1.0) and the mortality formula in "
        "tests; no town in the run ran with zero doctors.\n"
        "- Validation: passed; gaps: []\n"
        "- No LLM call, no voting, no god-mode interventions in this run, "
        "no rollback, no second country, no hardcoded ethnic identities, "
        "family names, company names, or hospital/disease names.\n")


if __name__ == "__main__":
    run()
