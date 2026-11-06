"""Population trait tracking layer -- 75-day run.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py, and it does NOT attempt a
360-day pilot gate re-measurement or a 3,600-day run
(those are the main agent's sequencing, after verification).

Run:  python run_population_traits.py
Vault: PopulationTraits_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.

ONE labelled run-scenario event only: day-22 the iron town
coal seam thinning 300 -> 100, as in previous runs.  No
god-mode interventions are re-applied.  No specific
entity's trait value, group formation, or outcome is
scripted for a specific day.

Traits are tracking-first, NOT operator dials: they move
only from stimuli the wrapped sim produces (see
world_sim/population_traits.py header for every rule, bound,
and decay), plus decay / learning toward the local
environment.  Three modifiers are REAL WRITES into the
next day's wrapped decisions (group-formation threshold,
media faction delta, emergency rescue risk); the risk and
corruption indices are ledger-only and are labelled as
such in the Traits report.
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

from world_sim.population_traits import PopulationTraitsWorld

VAULT = VAULTS_ROOT / "PopulationTraits_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = PopulationTraitsWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Settlements | Demographics | Fear mean | Rad mean")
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
                 f"- Demographics total population: {tot['demographics_total']:.1f}; "
                 f"expansion-ledger total: {tot['expansion_population_total']:.1f}\n",
                 f"- Towns operating (settlements): {tot['settlements_operating']:.0f}, "
                 f"settlement population {tot['settlements_population']:.1f}, "
                 f"capital fund ${tot['capital_fund_balance']:,.2f}\n",
                 f"- Traits (town mean): competence {tot['trait_competence_mean']:.3f}, "
                 f"learning {tot['trait_learning_capacity_mean']:.3f}, "
                 f"reactivity {tot['trait_reactivity_mean']:.3f}, "
                 f"fear {tot['trait_fear_mean']:.3f}, "
                 f"radicalisation pressure {tot['trait_radicalisation_pressure_mean']:.3f}\n",
                 f"- Trait groups: {tot['trait_groups']:.0f}, "
                 f"group radicalisation mean {tot['trait_group_rad_mean']:.3f}, "
                 f"max {tot['trait_group_rad_max']:.3f}\n"]
        for town in sorted(world.traits):
            tr = world.traits[town]
            lines.append(
                f"- {town}: competence {tr.competence:.3f}, learning "
                f"{tr.learning_capacity:.3f}, reactivity {tr.reactivity:.3f}, "
                f"fear {tr.fear:.3f}, radicalisation {tr.radicalisation_pressure:.3f}, "
                f"grievance {tr.grievance:.3f}, threshold shift {tr.threshold_shift:.3f}, "
                f"media x{tr.media_multiplier:.3f}, rescue bonus {tr.rescue_bonus:.3f}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {tot['settlements_operating']:.0f} | "
                  f"{tot['demographics_total']:.1f} | {tot['trait_fear_mean']:.3f} | "
                  f"{tot['trait_radicalisation_pressure_mean']:.3f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()  # after validate: modifiers refreshed to end-of-run traits
    for town, tr in sorted(world.traits.items()):
        (VAULT / "Entities" / f"town_{_slug(town)}.md").write_text(
            f"# Trait state -- {town}\n\n"
            f"- Competence (derived): {tr.competence:.4f}\n"
            f"- Learning capacity (intelligence analogue, derived): {tr.learning_capacity:.4f}\n"
            f"- Reactivity (impulsivity analogue, derived from shock volatility): {tr.reactivity:.4f}\n"
            f"- Fear (population index, NOT Authority precedent_fear): {tr.fear:.4f}\n"
            f"- Radicalisation pressure (continuous, NOT a RadicalGroup): {tr.radicalisation_pressure:.4f}\n"
            f"- Grievance (existing state, read as input, not duplicated): {tr.grievance:.4f}\n"
            f"- Risk index (ledger-only): {tr.risk_index:.4f}\n"
            f"- Corruption index (ledger-only): {tr.corruption_index:.4f}\n"
            f"- Modifiers for the next day: threshold shift {tr.threshold_shift:.4f}, "
            f"media multiplier x{tr.media_multiplier:.4f}, rescue bonus {tr.rescue_bonus:.4f}\n"
            f"- Cumulative stimuli: {', '.join(f'{k} {v}' for k, v in sorted(tr.stimulus_cum.items())) or 'none'}\n")
    for gid, gt in sorted(world.group_traits.items()):
        (VAULT / "Entities" / f"group_{_slug(gid)}.md").write_text(
            f"# Group trait state -- {gt.name}\n\n"
            f"- Town: {gt.town}; grievance {gt.grievance:.4f}, effective grievance "
            f"{gt.effective_grievance:.4f}, cohesion {gt.cohesion:.4f}, resentment {gt.resentment:.4f}\n"
            f"- Competence {gt.competence:.4f}, learning {gt.learning_capacity:.4f}, "
            f"reactivity {gt.reactivity:.4f}, fear {gt.fear:.4f}\n"
            f"- Radicalisation pressure (town pressure + 0.50 x (effective grievance - 0.50), "
            f"clamped [0, 1]): {gt.radicalisation_pressure:.4f}\n"
            "- Group traits are DERIVED from the town trait state plus the group's own "
            "grievance/cohesion/resentment (read, never overwritten).  There is exactly "
            "one grievance in the system.\n")

    trait_lines = []
    for town, tr in sorted(world.traits.items()):
        trait_lines.append(
            f"- {town}: competence {tr.competence:.4f}, learning {tr.learning_capacity:.4f}, "
            f"reactivity {tr.reactivity:.4f}, fear {tr.fear:.4f}, "
            f"radicalisation {tr.radicalisation_pressure:.4f}, grievance {tr.grievance:.4f}, "
            f"risk index {tr.risk_index:.4f}, corruption index {tr.corruption_index:.4f}, "
            f"threshold shift {tr.threshold_shift:.4f}, media x{tr.media_multiplier:.4f}, "
            f"rescue bonus {tr.rescue_bonus:.4f}\n")
    group_lines = []
    for gid, gt in sorted(world.group_traits.items()):
        group_lines.append(
            f"- {gt.name} ({gt.town}): effective grievance {gt.effective_grievance:.4f}, "
            f"cohesion {gt.cohesion:.4f}, fear {gt.fear:.4f}, reactivity {gt.reactivity:.4f}, "
            f"radicalisation {gt.radicalisation_pressure:.4f}\n")
    (VAULT / "Reports" / "Traits.md").write_text(
        "# Population trait tracking -- design, rules, and what is real vs ledger-only\n\n"
        "Tracking-first, NOT operator control.  No trait can be set by an operator; "
        "traits move only from stimuli the wrapped sim produces, plus decay / learning "
        "toward the local environment.  Full design is in the header of "
        "world_sim/population_traits.py; this report states the same rules in run form.\n\n"
        "## Traits (all [0, 1], per town and per group)\n\n"
        "- Competence (derived, NOT innate): EMA, rate 0.10/day, toward "
        "0.60 x education skill index + 0.25 x innovation productivity excess "
        "(productivity 1.00-1.20 rescaled to 0-1) + 0.15 x cumulative graduates "
        "injected per resident (integration layer, capped at 1).  Learns when the "
        "environment improves, decays toward the target when it worsens.\n"
        "- Learning capacity (intelligence analogue, derived, NOT a fixed innate score): "
        "EMA, rate 0.05/day, toward 0.40 x skill index + 0.40 x productivity excess "
        "+ 0.20 x competence.\n"
        "- Reactivity (impulsivity analogue, derived from shock VOLUME, NOT a preset "
        "personality label): reactivity = reactivity x 0.92 + 0.08 x shock, where shock "
        "= clamp((new incidents + new disputes + new security cases + 2 x hunger day "
        "+ permit denials + 2 x corruption decisions) / 10, 0, 1).  Presence-only "
        "counting would saturate, since those events fire almost daily in a backbone town.\n"
        "- Fear (population index, DISTINCT from Authority precedent_fear = 0.40, a "
        "permit-saturation weight): fear = clamp(fear x 0.90 + gain - relief, 0, 1); "
        "gain capped at 0.10/day: +0.01 per new emergency incident, +0.03 per new health "
        "death, +0.015 per new security case, +0.01 per new court dispute, +0.04 per hunger "
        "day, +0.01 per permit denial, +0.01 per corruption decision, +0.02 if any "
        "deployment that day; relief: -0.10 on the day a subsidy TURNS ON (not every day it stays on, or a standing subsidy would drive fear to zero regardless of shocks), -0.005 per permit approval, "
        "-0.05 demand concession day.\n"
        "- Radicalisation pressure (continuous, DISTINCT from the old threshold "
        "RadicalGroup outcome in standalone security.py, which is NOT resurrected): "
        "rad = clamp(rad x 0.97 + 0.02 x max(0, grievance - 0.50) + 0.01 x fear "
        "+ 0.005 x reactivity + 0.01 x corruption decisions + 0.005 x new disputes "
        "+ 0.05 displacement + 0.03 refusal - relief, 0, 1); relief: -0.05 concession, "
        "-0.05 on subsidy turn-on, -0.005 per permit approval.\n"
        "- Grievance / resentment / cohesion / trust / approval / loyalty / credibility / "
        "legitimacy / faction influence are EXISTING state, read as inputs, never "
        "duplicated or overwritten by this layer.\n\n"
        "## Stimuli wired (all deltas of running counters, O(towns) per day)\n\n"
        "- Permit approval/denial: construction running counter (final decisions only).\n"
        "- Demand concede/negotiate/refuse/replacement: UnifiedWorld.conflict action/stage change.\n"
        "- Tax/subsidy/policy: GovernmentsWorld subsidy_active and _policy_changed flags.\n"
        "- Police/military: new live security cases per town (live-id delta, bounded by "
        "archival) plus global deployments/oversight deltas.\n"
        "- Court: new live disputes per town (live-id delta, bounded by archival).\n"
        "- Emergency: incidents_by_town delta (live + archived counts).\n"
        "- Disease: health outbreak cases/deaths per town delta.\n"
        "- Shortage/hunger: food layer hunger_days delta per town.\n"
        "- Media/faction: operating outlet in town AND global faction influence rose that day.\n"
        "- Corruption: corruption running counter per town delta.\n"
        "- NOT wired (stated, not filled): environment scarcity/pollution multipliers "
        "(no reader outside environment.py), religion event attendance, individual "
        "traveller/landlord events (aggregate pools, no per-town counter).\n\n"
        "## Modifiers -- what is a REAL WRITE and what is ledger-only\n\n"
        "- M1 group formation (REAL WRITE, next day): EmergentGroupEngine "
        "threshold_shift_by_town = clamp(-0.10 x fear - 0.05 x reactivity, -0.10, 0). "
        "In the current backbone only the iron town parent forms emergent groups, so "
        "only the iron town's shift bites in-run; other towns' shifts are stored and "
        "proved in unit tests but latent in this run.\n"
        "- M2 media faction influence (REAL WRITE, next day): MediaWorld "
        "faction_delta_multiplier_by_town = clamp(1 + 0.50 x fear + 0.25 x reactivity, "
        "1.0, 1.75).  Media companies exist only in the three backbone towns in-run, "
        "so settlement multipliers are latent.\n"
        "- M3 emergency rescue risk (REAL WRITE, next day): EmergencyWorld "
        "rescue_risk_bonus_by_town = clamp(0.10 x fear + 0.05 x reactivity, 0, 0.15), "
        "added to the rescue probability (base 0.10 + grievance x 0.10, clamped [0, 1]).\n"
        "- L1 risk index (LEDGER-ONLY): clamp(1 + 0.20 x fear + 0.10 x reactivity, 1, 1.30). "
        "NOT written into emergency/health, which already read grievance.\n"
        "- L2 corruption index (LEDGER-ONLY): clamp((0.03 + 0.04 x grievance) "
        "+ 0.10 x radicalisation + 0.05 x fear, 0.03, 0.60).  NOT fed back into corruption "
        "generation in this milestone (that generation already reads grievance; feeding "
        "radicalisation back as well needs a separate calibration decision).\n"
        "- All three real modifiers are guarded in their home modules: with no trait "
        "layer attached (the default), behaviour is exactly the old rule.  Modifiers are "
        "computed from traits at the end of day N-1 and applied to day N (one-day lag, "
        "explicit).\n\n"
        "## Per-group traits\n\n"
        "Group fear / reactivity / competence / learning = its town's values; group "
        "radicalisation = clamp(town pressure + 0.50 x (effective grievance - 0.50), 0, 1). "
        "A derivation, not a second stimulus stock.\n\n"
        "## Performance\n\n"
        "Per day: O(towns) trait updates + O(live cases + live disputes) live-id deltas "
        "+ O(schools + outbreaks + media companies) small dict scans that the wrapped "
        "layers' own totals() already perform.  Trait totals are running sums over the "
        "towns dict.  No per-day full-history scan, no new ever-growing list scanned "
        "per group per day.\n\n"
        "## End-of-run trait state (per town)\n\n"
        + ("".join(trait_lines) if trait_lines else "- none\n")
        + "\n## End-of-run trait state (per group)\n\n"
        + ("".join(group_lines) if group_lines else "- none\n")
        + f"\n## Cumulative stimuli (all towns)\n\n"
        + ("".join(f"- {k}: {v}\n" for k, v in sorted(world._stimulus_totals.items()))
           if world._stimulus_totals else "- none\n")
        + "\n## First crossings\n\n"
        + ("\n".join(f"- {e}" for e in world.events) + "\n" if world.events else "- none\n"))

    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Population trait tracking\n\n"
        f"- Run: {DAYS} days, seed {SEED}, mode population_growth, capital the iron town, "
        f"single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning "
        "300 -> 100.  No god-mode interventions were re-applied in this run.\n"
        "- No specific entity's trait value, group formation, or outcome was scripted "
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
        f"- Capital fund: ${tot['capital_fund_balance']:,.2f} (staff {tot['capital_staff']:.0f}).\n\n"
        "## Trait end state (town means)\n\n"
        f"- Competence mean {tot['trait_competence_mean']:.4f} (max {tot['trait_competence_max']:.4f}), "
        f"learning mean {tot['trait_learning_capacity_mean']:.4f}, reactivity mean "
        f"{tot['trait_reactivity_mean']:.4f}, fear mean {tot['trait_fear_mean']:.4f}, "
        f"radicalisation mean {tot['trait_radicalisation_pressure_mean']:.4f} "
        f"(max {tot['trait_radicalisation_pressure_max']:.4f}).\n"
        f"- Trait groups: {tot['trait_groups']:.0f}, group radicalisation mean "
        f"{tot['trait_group_rad_mean']:.4f}, max {tot['trait_group_rad_max']:.4f}.\n"
        f"- Modifiers (next-day values): threshold shift mean {tot['trait_threshold_shift_mean']:.4f}, "
        f"media multiplier mean {tot['trait_media_multiplier_mean']:.4f}, rescue bonus mean "
        f"{tot['trait_rescue_bonus_mean']:.4f}.\n\n"
        "## Honest caveats\n\n"
        "- Trait modifiers CHANGE responses, so backbone totals WILL differ from the "
        "pre-trait TownsCapitalWorld baselines (settlements 1, settlement population "
        "964.0, demographics 27,018.84, capital fund $6,500.00, expansion population "
        "27,000.0).  Those differences are a RULE CHANGE (new baselines), not a "
        "regression and not a determinism failure; the exact old-vs-new numbers are in "
        "the main agent's verification, not smoothed over here.\n"
        "- M1 bites only in the iron town in-run (only the iron town parent forms emergent "
        "groups); M2 only in the three backbone towns (media companies only there); "
        "settlement trait shifts/multipliers are stored but latent in this run.\n"
        "- L1/L2 are ledger-only indices, labelled as such, not writes into wrapped layers.\n"
        "- New settlement traits start at 0 and learn from the local environment; "
        "migrants' trait state is not carried per migrant (aggregate migration).\n"
        "- Environment scarcity, religion attendance, and traveller/landlord stimuli "
        "are NOT wired (see Traits.md).\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, no rollback, "
        "no second country, no hardcoded ethnic identities, no operator-set trait dial.\n")

    print(f"Validation: passed={passed}, gaps={len(gaps)}")


if __name__ == "__main__":
    run()
