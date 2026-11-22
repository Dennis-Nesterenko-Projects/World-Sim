"""Demographic package layer -- 75-day run.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py, it does NOT touch LongRun_Vault/
or any checkpoint file, and it does NOT attempt a 360-day
pilot or a 3,600-day run (those are the main agent's
sequencing, after verification).

Run:  python run_demographics_package.py
Vault: DemographicsPackage_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.

ONE labelled run-scenario event only: day-22 the iron town
coal seam thinning 300 -> 100, as in previous runs.  No
god-mode interventions are re-applied.  No specific
person, pupil, or family is scripted for a specific day.

RULE CHANGES in this run (reported as rule changes, not
regressions): births from the fertile band, settlement
migration carrying the origin mix, unique once-through
school enrolment with capacity expansion, and family
succession without the 45-day metronome (see
world_sim/demographics_package.py for the full design).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)


from world_sim.demographics_package import DemographicsPackageWorld
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "DemographicsPackage_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = DemographicsPackageWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Pop | Births | Deaths | Labour | Grads | Successions")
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
        lines = [
            f"# Day {day}\n\n",
            f"- Operations (backbone): {len(cw.operations)}, construction "
            f"investment capital: ${cw.capital:,.2f}, academia stage: "
            f"{cw.academia_stage} (graduates {cw.graduates_total:.0f})\n",
            f"- Demographics total: {tot['demo_pkg_total_population']:.1f}, "
            f"births {tot['demo_pkg_births']:.1f}, deaths "
            f"{tot['demo_pkg_deaths']:.1f}, retirements "
            f"{tot['demo_pkg_retirements']:.1f}, labour supply "
            f"{tot['demo_pkg_labour_supply']:.1f}, fertile share "
            f"{tot['demo_pkg_fertile_share']:.3f}, elderly share "
            f"{tot['demo_pkg_elderly_share']:.3f}, dependency "
            f"{tot['demo_pkg_dependency']:.3f}\n",
            f"- Schools: capacity {tot['demo_pkg_school_capacity']:.1f}, "
            f"enrolled {tot['demo_pkg_school_enrolled']:.1f}, enrolled cum "
            f"{tot['demo_pkg_school_enrolled_cum']:.1f}, graduates "
            f"{tot['demo_pkg_school_graduates']:.1f} (primary completions "
            f"{tot['demo_pkg_primary_completions']:.1f}, secondary graduates "
            f"{tot['demo_pkg_secondary_graduates']:.1f}), skill index "
            f"{tot['demo_pkg_school_skill_index']:.3f}, unplaced today "
            f"{tot['demo_pkg_unplaced_today']:.1f}, unplaced days "
            f"{tot['demo_pkg_unplaced_days']:.1f}, expansions "
            f"{tot['demo_pkg_school_expansions']:.0f}\n",
            f"- Families: {tot['demo_pkg_families']:.0f}, members "
            f"{tot['demo_pkg_family_members']:.0f}, successions "
            f"{tot['demo_pkg_successions']:.0f} (ageing retirement "
            f"{tot['demo_pkg_succ_ageing_retirement']:.0f}, retirement "
            f"backstop {tot['demo_pkg_succ_retirement_backstop']:.0f}, "
            f"kin alienation {tot['demo_pkg_succ_kin_alienation']:.0f}, "
            f"home {tot['demo_pkg_succ_home_company_closed']:.0f}, court "
            f"{tot['demo_pkg_succ_court_role_removal']:.0f}, ageing death "
            f"{tot['demo_pkg_succ_ageing_death']:.0f}), dissolved "
            f"{tot['demo_pkg_families_dissolved']:.0f}, merged "
            f"{tot['demo_pkg_families_merged']:.0f}, member leaves "
            f"{tot['demo_pkg_member_leaves']:.0f}, joins "
            f"{tot['demo_pkg_member_joins']:.0f}\n",
            f"- Labour audit: claims {tot['demo_pkg_labour_claims']:.1f}, "
            f"shortage {tot['demo_pkg_labour_shortage']:.1f}, utilisation "
            f"{tot['demo_pkg_labour_utilisation']:.3f}, max shortage streak "
            f"{tot['demo_pkg_labour_shortage_streak_max']:.0f} days\n",
            f"- Settlements operating: {tot['settlements_operating']:.0f}, "
            f"settlement population {tot['settlements_population']:.1f}, "
            f"capital fund ${tot['capital_fund_balance']:,.2f}\n",
        ]
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {tot['demo_pkg_total_population']:.1f} | "
                  f"{tot['demo_pkg_births']:.1f} | {tot['demo_pkg_deaths']:.1f} | "
                  f"{tot['demo_pkg_labour_supply']:.1f} | "
                  f"{tot['demo_pkg_school_graduates']:.1f} | "
                  f"{tot['demo_pkg_successions']:.0f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    demo = world._find_obj("DemographicsWorld")
    edu = world._find_obj("EducationWorld")
    fam = world._find_obj("FamiliesWorld")
    cohort_lines = []
    if demo is not None:
        for name, tc in list(demo.cohorts.items()) + list(
                demo.settlement_cohorts.items()):
            cohort_lines.append(
                f"- {name}: total {tc.total:.1f}, children "
                f"{tc.counts['children']:.1f}, young "
                f"{tc.counts['young_working']:.1f}, prime "
                f"{tc.counts['prime_working']:.1f}, older "
                f"{tc.counts['older_working']:.1f}, elderly "
                f"{tc.counts['elderly']:.1f}, births {tc.births_total:.1f}, "
                f"deaths {tc.deaths_total:.1f}, retirements "
                f"{tc.retirements_total:.1f}, labour {tc.labour_supply:.1f}, "
                f"dependency {tc.dependency_ratio:.3f}, elderly share "
                f"{tc.elderly_share:.3f}\n")
    (VAULT / "Entities" / "cohorts.md").write_text(
        "# Cohort counts at end of run\n\n" + "".join(cohort_lines))
    school_lines = []
    if edu is not None:
        for s in sorted(edu.schools.values(), key=lambda x: (x.town, x.band)):
            school_lines.append(
                f"- {s.town} {s.band}: capacity {s.capacity:.1f} "
                f"(history {s.capacity_history}), enrolled {s.enrolled():.1f}, "
                f"enrolled cum {s.enrolled_cum:.1f}, graduates "
                f"{s.graduates_cum:.1f}, skill points {s.skill_points_cum:.1f}, "
                f"unplaced today {s.unplaced_today:.1f}, unplaced days "
                f"{s.unplaced_days_cum:.1f}, expansions {s.expansions_cum}, "
                f"expansion spend ${s.expansion_total:,.2f}, teachers "
                f"{s.trained.get('teacher', 0.0):.0f}\n")
    (VAULT / "Entities" / "schools.md").write_text(
        "# Schools at end of run\n\n" + "".join(school_lines))
    family_lines = []
    if fam is not None:
        for f in sorted(fam.families.values(), key=lambda x: x.entity_id):
            family_lines.append(
                f"- {f.name} ({f.town}, {f.origin}): head {f.head_name} "
                f"since day {f.head_since_day}, members {len(f.members)}, "
                f"successions {f.succession_count}, cash ${f.cash:,.2f}, "
                f"deposit ${f.deposit:,.2f}, office {f.office or 'none'}\n")
    (VAULT / "Entities" / "families.md").write_text(
        "# Families at end of run\n\n" + "".join(family_lines))

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Demographic package (ranks 3, 4, 5)\n\n"
        "- Run: 75 days, seed 20261024, mode population_growth, capital the iron town, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.\n"
        "- No specific person, pupil, or family was scripted for a specific day.\n\n"
        "## Backbone end state (for the old-vs-new comparison)\n\n"
        f"- Operations: {len(cw.operations)}, construction investment capital ${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        f"- Settlements operating: {tot['settlements_operating']:.0f}, settlement population {tot['settlements_population']:.1f}, migrants total {tot['total_migrants']:.1f}, counties promoted {tot['counties_promoted']:.0f}.\n"
        f"- Demographics total: {tot['demo_pkg_total_population']:.1f}; expansion-ledger total: {tot['expansion_population_total']:.1f} (must be 27,000, separate ledger, never summed with demographics).\n"
        f"- Capital fund: ${tot['capital_fund_balance']:,.2f} (staff {tot['capital_staff']:.0f}).\n"
        f"- Traits (town mean): fear {tot['trait_fear_mean']:.4f}, radicalisation {tot['trait_radicalisation_pressure_mean']:.4f}.\n\n"
        "## Rank 3 -- ageing visible to the economy\n\n"
        f"- Births (fertile band): {tot['demo_pkg_births']:.1f}, deaths {tot['demo_pkg_deaths']:.1f}, retirements {tot['demo_pkg_retirements']:.1f}.\n"
        f"- Fertile population {tot['demo_pkg_fertile_population']:.1f} (share {tot['demo_pkg_fertile_share']:.3f}), elderly share {tot['demo_pkg_elderly_share']:.3f}, dependency {tot['demo_pkg_dependency']:.3f}, labour supply {tot['demo_pkg_labour_supply']:.1f}.\n"
        f"- Births per fertile person over the run: {tot['demo_pkg_births_per_fertile']:.4f}.\n"
        f"- Labour audit: claims {tot['demo_pkg_labour_claims']:.1f}, shortage {tot['demo_pkg_labour_shortage']:.1f}, utilisation {tot['demo_pkg_labour_utilisation']:.3f}, max persistent-shortage streak {tot['demo_pkg_labour_shortage_streak_max']:.0f} days.\n"
        f"- Settlement origin-mix deviations: {world.settlement_origin_deviation()} (reported only; ageing/births drift the mix after formation).\n"
        f"- Ageing retirements: {tot['demo_pkg_ageing_retirements']:.0f}; ageing-death successions: {tot['demo_pkg_succ_ageing_death']:.0f} (0 by design — no named head is killed from an aggregate count).\n\n"
        "## Rank 4 -- real pupil pipeline + capacity\n\n"
        f"- Schools: capacity {tot['demo_pkg_school_capacity']:.1f}, enrolled {tot['demo_pkg_school_enrolled']:.1f}, enrolled cum (unique) {tot['demo_pkg_school_enrolled_cum']:.1f}, graduates {tot['demo_pkg_school_graduates']:.1f} (primary completions {tot['demo_pkg_primary_completions']:.1f}, secondary graduates {tot['demo_pkg_secondary_graduates']:.1f}).\n"
        f"- Skill points {tot['demo_pkg_school_skill_points']:.1f}, skill index {tot['demo_pkg_school_skill_index']:.3f} (measured feed, NOT written into the trades ledger — see DemographicsPackage.md).\n"
        f"- Unplaced today {tot['demo_pkg_unplaced_today']:.1f}, unplaced days {tot['demo_pkg_unplaced_days']:.1f}, expansions {tot['demo_pkg_school_expansions']:.0f}, expansion spend ${tot['demo_pkg_school_expansion_spend']:,.2f}.\n\n"
        "## Rank 5 -- family succession redesign\n\n"
        f"- Families: {tot['demo_pkg_families']:.0f}, members {tot['demo_pkg_family_members']:.0f}, successions {tot['demo_pkg_successions']:.0f} ({tot['demo_pkg_successions_per_family']:.2f} per family).\n"
        f"- By trigger: ageing retirement {tot['demo_pkg_succ_ageing_retirement']:.0f}, retirement backstop {tot['demo_pkg_succ_retirement_backstop']:.0f}, kin alienation {tot['demo_pkg_succ_kin_alienation']:.0f}, home company closed {tot['demo_pkg_succ_home_company_closed']:.0f}, court role removal {tot['demo_pkg_succ_court_role_removal']:.0f}, ageing death {tot['demo_pkg_succ_ageing_death']:.0f}, other {tot['demo_pkg_succ_other']:.0f}.\n"
        f"- Dissolved {tot['demo_pkg_families_dissolved']:.0f}, merged {tot['demo_pkg_families_merged']:.0f}, member leaves {tot['demo_pkg_member_leaves']:.0f}, joins {tot['demo_pkg_member_joins']:.0f}, dormant (<=1 member) {tot['demo_pkg_dormant_families']:.0f}.\n\n"
        "## Honest caveats\n\n"
        "- This is a RULE CHANGE, not a regression: births, enrolments, graduates, and successions are expected to differ from the machinery baselines, and the differences are named in DemographicsPackage.md.\n"
        "- Skill feed remains a measured count, not a trades-ledger write (see above).\n"
        "- Labour allocation in integration remains a post-step record; the pre-step constraint is the construction labour pool via wiring, and school expansion is gated by labour (see DemographicsPackage.md).\n"
        "- Machinery is preserved: manufacturers, machines, and delivery legs run as before; see Machinery_Vault for the machinery baselines.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.\n")

    (VAULT / "Reports" / "DemographicsPackage.md").write_text(
        "# Demographic package -- design, rules, and what is real vs ledger-only\n\n"
        "Full design is in the header of world_sim/demographics_package.py.\n\n"
        "## Rank 3 decisions\n\n"
        "- Fertile band: young_working (18-34) + prime_working (35-54). Rate: 24 births per 1,000 fertile-age persons per sim year, derived as crude 0.012 / initial fertile share 0.50, so day-1 births match the old model exactly and then move with the fertile share. Patching BIRTH_RATE_ANNUAL to 0 still suppresses births (the rate is derived from it).\n"
        "- Labour: demographic supply is already a pre-step constraint via wiring (ledger population = supply / 0.45, construction formation labour-pool gate, education staff caps). This package does NOT add a second pre-step employment block (that would double-constrain the same pool and break backbone validation). It adds a labour gate on school expansion and a daily labour audit (claims/supply/shortage/utilisation/persistent streak). Integration allocation remains a post-step record, stated as such.\n"
        "- Migration: settlement arrivals carry the origin towns' cohort mix (weighted by origin towns' initial populations, the same weights expansion uses for initial migrants). Backbone-town losses are unchanged (proportional scaling already means leavers carry that town's own mix). New settlements are seeded at the origin mix, including late-run settlements, not INITIAL_SHARES.\n"
        "- Ageing deaths in-run: NOT run as deaths of named heads. Elderly deaths accumulate per town; every 5.0 cumulative elderly deaths since the last ageing retirement in that town triggers one ageing RETIREMENT (longest-serving head, outgoing head stays a member). The demographic death is counted once in cohort counts and never again as a family event. The old trigger_ageing_death mechanism is kept for its test only.\n\n"
        "## Rank 4 decisions\n\n"
        "- Pupil pipeline: unique enrolment per band from the never-enrolled pool (effective demand minus enrolled_cum). A pupil enrols in primary once and in secondary once, and never re-enrols. Primary completions and secondary graduations are reported separately; secondary graduates are the final graduates. Progression primary -> secondary happens by age in demographics (12 sim years), NOT by adding all primary graduates to secondary demand at once (that would teleport 0-11 children into secondary school on a compressed 30-day term). Primary graduates are reported as primary alumni awaiting secondary by age.\n"
        "- Capacity expansion: 7 consecutive unplaced days, 5-day lag, +10% (min 20 places) at $50/place from school cash, teacher targets rescaled, capacity history recorded per school. Labour gate: no expansion if town school staff already meet the labour cap.\n"
        "- Skill feed: measured only. It is reported in integration's graduate register (skilled workforce with feed) and in this package's totals. It is NOT written into the trades ledger's graduates_skilled_pool or trade stock, because that pool's identity is trade-school graduates + informal gains, and adding primary/secondary graduates there would double-count and break the trade-stock identity.\n\n"
        "## Rank 5 decisions\n\n"
        "- Succession triggers, in order: home company closed, court role removal, retirement backstop (180 days headship), kin alienation (all non-head kin < 0.50). No 45-day term trigger. Ageing retirement (package, see Rank 3) usually fires before the backstop in package runs.\n"
        "- Founder drift: all non-head members drift, by person_id, not members[1:]. The founder drifts once they stop being head.\n"
        "- Approval: inherited as 0.5 * outgoing holder approval + 0.5 * heir relationship, not reset to 0.60.\n"
        "- Member churn: non-head kin < 0.30 leave, join another family in the same town (< 6 members, fewest first) at 0.60, or leave with no recipient.\n"
        "- Dissolution/merger: only with <= 1 member (dissolve) or <= 2 members (merge), no office, no share holdings, no controls, and (for merger) same town and same non-empty faction as a larger family. Cash+deposit transfer with both books adjusted so identities reconcile. Families with holdings or an office are never dissolved or merged; a <= 1-member family in that state is dormant.\n"
        "- Long-horizon succession rate: old ~80 per family over 3,600 days (3,600/45). New: at most 20 per family from the 180-day backstop alone, and far fewer in practice because ageing retirement resets head_since_day. Measured per family in the run and in tests.\n\n"
        "## What was NOT built, stated plainly\n\n"
        "- No pre-step employment block beyond wiring/construction/education caps (see Labour above).\n"
        "- No write of school graduates into the trades ledger (see Skill feed above).\n"
        "- No deletion of a family with share holdings or an office (see Dissolution/merger above).\n"
        "- No named individual child, no named ageing death in runs, no population created by migration (expansion ledger still 27,000).\n")


if __name__ == "__main__":
    run()
