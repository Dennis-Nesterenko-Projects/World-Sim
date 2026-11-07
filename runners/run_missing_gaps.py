"""Missing-gaps bundle — care, food security, case register,
income welfare, fire insurance pricing.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py, and it does NOT build the
new-town pop-up option or the capital city designation
(those come next, sequentially, on the same codebase).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no care admission, hunger event, court
case, welfare payment, or insurance rate is scripted for a
specific entity.

Run:  python run_missing_gaps.py
Vault: MissingGaps_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  No real person, family, or company name
is used as if it were simulated; no real disease,
disability, or condition name is used as if it were
simulated.  Care residents, hungry persons, defendants,
and welfare recipients are aggregate counts by town.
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

from world_sim.missing_gaps import MissingGapsWorld

VAULT = VAULTS_ROOT / "MissingGaps_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def _health_multiplier(world, town: str) -> float:
    # Live formula (world_sim/health.py:562-572): 1 + 0.20 x yesterday's
    # hunger share, published by the food layer as
    # cw.food_hunger_share_prev.  No food layer -> share 0.0 ->
    # multiplier exactly 1.0.  Replaces the deleted
    # MissingGapsWorld.food_health_multiplier method.
    share = (getattr(world.cw, "food_hunger_share_prev", {}) or {}).get(town, 0.0)
    return 1.0 + 0.20 * share


def run() -> None:
    world = MissingGapsWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Care homes/residents | Hunger days | Register | Income recip | Fire policies")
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
                 f"- Care: homes {tot['care_homes']:.0f}, residents "
                 f"{tot['care_residents']:.1f}, carers {tot['care_carers']:.1f}, "
                 f"cash ${tot['care_cash']:,.2f}\n",
                 f"- Food: stock {tot['food_stock']:.1f}, hunger days "
                 f"{tot['food_hunger_days']:.0f}, hungry cum {tot['food_hungry_cum']:.1f}, "
                 f"labour lost {tot['food_labour_lost']:.1f}\n",
                 f"- Case register: {tot['register_cases']:.0f} cases "
                 f"(security {tot['security_cases']:.0f} + courts "
                 f"{tot['courts_disputes']:.0f} - duplicate "
                 f"{tot['register_duplicate_eliminated']:.0f}), prison "
                 f"{tot['register_prison']:.0f} = security "
                 f"{tot['security_prison']:.0f}, end-to-end "
                 f"{tot['register_end_to_end']:.0f}\n",
                 f"- Income welfare: recipients {tot['income_recipients']:.1f} "
                 f"(proxy {tot['income_proxy']:.1f}, overlap "
                 f"{tot['income_overlap']:.1f}, distinct "
                 f"{tot['income_distinct']:.1f}), payments "
                 f"${tot['income_payments']:,.2f}, balance "
                 f"${tot['income_balance']:,.2f}\n",
                 f"- Fire pricing: policies {tot['fire_policies']:.0f}, premiums "
                 f"${tot['fire_premiums']:,.2f}, claims ${tot['fire_claims']:,.2f} "
                 f"(paid ${tot['fire_claims_paid']:,.2f}), funds "
                 f"${tot['fire_funds']:,.2f}\n\n"]
        for town in sorted(world.places()):
            home = world.care_homes.get(town)
            ft = world.food.get(town)
            rec = world.income_funds.get(town, {})
            spec = world.fire_pricing.get(town)
            lines.append(
                f"- {town}: care {'operating, residents %.1f, carers %.1f' % (home.residents, home.trained_carers) if home and not home.closed else 'no home'}; "
                f"food stock {ft.stock:.1f} hunger days {ft.hunger_days} " if ft else f"- {town}: care no home; food no record; ")
            if ft:
                lines[-1] = lines[-1] + (
                    f"; register cases {sum(1 for c in world.register.values() if c.town == town)}; "
                    f"income recipients {rec.get('recipients', 0.0):.1f} "
                    f"(distinct {rec.get('distinct', 0.0):.1f}); "
                    f"fire {'priced $%.2f/day, %d policies' % (spec['premium_day'], world.fire_policies.get(town, 0)) if spec else 'unpriced'}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {tot['care_homes']:.0f}/{tot['care_residents']:.1f} | "
                  f"{tot['food_hunger_days']:.0f} | {tot['register_cases']:.0f} | "
                  f"{tot['income_recipients']:.1f} | {tot['fire_policies']:.0f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    for town in sorted(world.places()):
        home = world.care_homes.get(town)
        ft = world.food.get(town)
        rec = world.income_funds.get(town, {})
        spec = world.fire_pricing.get(town)
        reg_town = [c for c in world.register.values() if c.town == town]
        (VAULT / "Entities" / f"town_{_slug(town)}.md").write_text(
            f"# Missing-gaps town record — {town}\n\n"
            f"- Care: {'operating' if home and not home.closed else 'no home'}; "
            f"capacity {home.capacity:.1f}, residents {home.residents:.1f}, "
            f"carers {home.trained_carers:.1f}, cash ${home.cash:,.2f}, "
            f"allocations ${home.allocations_total:,.2f}, wages ${home.wages_total:,.2f}, "
            f"supplies ${home.supplies_total:,.2f}, distress days {home.distress_days}\n" if home else
            f"- Care: no home formed in this town in the run\n")
        with open(VAULT / "Entities" / f"town_{_slug(town)}.md", "a") as fh:
            fh.write(
                f"- Food: stock {ft.stock:.1f}, "
                f"consumption cum {ft.consumption_cum:.1f}, "
                f"unmet cum {ft.unmet_cum:.1f}, hunger days {ft.hunger_days}, "
                f"hungry cum {ft.hungry_cum:.1f}, labour lost {ft.labour_lost_cum:.1f}, "
                f"health multiplier {_health_multiplier(world, town):.3f}\n" if ft else
                "- Food: no record\n")
            if spec:
                fire_line = ("- Fire pricing: priced, premium $%.2f/day, coverage $%.2f, deductible $%.2f, "
                             "window count %.0f, mean severity $%.2f, policies %d, premiums $%.2f, claims $%.2f "
                             "(paid $%.2f), fund $%.2f, shortfall days %d\n" % (spec['premium_day'], spec['coverage'], spec['deductible'], spec['count'], spec['mean_severity'], world.fire_policies.get(town, 0), world.fire_premiums_cum.get(town, 0.0), world.fire_claims_cum.get(town, 0.0), world.fire_claims_paid_cum.get(town, 0.0), world.fire_funds.get(town, 0.0), world.fire_shortfall_days.get(town, 0)))
            else:
                fire_line = "- Fire pricing: unpriced (fewer than 3 fire losses in the last 30 days)\n"
            fh.write(
                f"- Case register: {len(reg_town)} cases "
                f"(investigation {sum(1 for c in reg_town if c.stage == 'investigation')}, "
                f"court {sum(1 for c in reg_town if c.stage == 'court')}, "
                f"prison {sum(1 for c in reg_town if c.stage == 'prison')}, "
                f"closed {sum(1 for c in reg_town if c.stage == 'closed')}, "
                f"end-to-end {sum(1 for c in reg_town if c.end_to_end)})\n"
                f"- Income welfare: recipients {rec.get('recipients', 0.0):.1f}, "
                f"income recipients {rec.get('income_recipients', 0.0):.1f}, "
                f"proxy {rec.get('proxy', 0.0):.1f}, overlap {rec.get('overlap', 0.0):.1f}, "
                f"distinct {rec.get('distinct', 0.0):.1f}, payments "
                f"${rec.get('payments', 0.0):,.2f}, balance ${rec.get('balance', 0.0):,.2f}, "
                f"shortfall days {rec.get('shortfall_days', 0)}\n"
                + fire_line +
                f"- Care health factor (layer index, not a health write): "
                f"{world.care_health_factor(town):.3f}\n")
    # case register entity file
    with open(VAULT / "Entities" / "case_register.md", "w") as fh:
        fh.write("# Case register\n\n"
                 f"- Security cases: {tot['security_cases']:.0f}\n"
                 f"- Courts disputes: {tot['courts_disputes']:.0f}\n"
                 f"- Duplicate eliminated (courts disputes already linked to a security case): "
                 f"{tot['register_duplicate_eliminated']:.0f}\n"
                 f"- Register cases: {tot['register_cases']:.0f}\n"
                 f"- By stage: investigation {tot['register_investigation']:.0f}, "
                 f"court {tot['register_court']:.0f}, prison {tot['register_prison']:.0f}, "
                 f"closed {tot['register_closed']:.0f}\n"
                 f"- Prison count, one count: register {tot['register_prison']:.0f} = "
                 f"security prisons {tot['security_prison']:.0f} "
                 f"(courts detained records are pre-trial detention, never added)\n"
                 f"- End-to-end (investigation -> court -> prison -> released): "
                 f"{tot['register_end_to_end']:.0f}\n")
        for case in sorted(world.register.values(), key=lambda c: (c.town, c.filed_day, c.case_id)):
            fh.write(f"- {case.case_id} | {case.town} | {case.origin} | {case.stage} | "
                     f"{case.outcome} | filed day {case.filed_day} | "
                     f"end-to-end {case.end_to_end}\n")

    (VAULT / "Reports" / "MissingGaps.md").write_text(
        "# Missing gaps\n\n"
        "Five systems, all previously identified, none yet built before this run. "
        "All five are layer ledgers, seeded as documented primitives, never added "
        "to backbone totals, and backbone ledgers are never mutated (except the "
        "integration layer's bounded fire -> housing write, which runs underneath "
        "and is not new here).\n\n"
        "## Care\n\n"
        f"- Homes operating: {tot['care_homes']:.0f}; capacity {tot['care_capacity']:.1f}; "
        f"residents {tot['care_residents']:.1f}; carers {tot['care_carers']:.1f}; "
        f"cash ${tot['care_cash']:,.2f} (allocations ${tot['care_allocations']:,.2f}, "
        f"wages ${tot['care_wages']:,.2f}, supplies ${tot['care_supplies']:,.2f})\n"
        + "".join(f"- {town}: {'operating' if (h := world.care_homes.get(town)) and not h.closed else 'no home'}"
                  f"{f', capacity {h.capacity:.1f}, residents {h.residents:.1f}, carers {h.trained_carers:.1f}, cash ${h.cash:,.2f}, care health factor {world.care_health_factor(town):.3f}' if h else ''}\n"
                  for town in sorted(world.places()))
        + "- Care demand = elderly x 0.20 + population x 0.02 (generic need index, "
        "no real condition names).  Carers train in 5 days, target residents / 8.  "
        "Care health factor = 1 - 0.05 x coverage, a layer index, never a write "
        "into health outbreaks.  Carers are capped in the sense that their target "
        "is small against the labour supply, but are NOT subtracted from backbone "
        "construction labour ledgers (the integration labour allocation is computed "
        "from the wrapped backbone's own layers, and this layer's carers are not in it).\n\n"
        "## Food security\n\n"
        f"- Stock total: {tot['food_stock']:.1f}; "
        f"consumption cum {tot['food_consumption']:.1f}; unmet cum {tot['food_unmet']:.1f}; "
        f"hunger days {tot['food_hunger_days']:.0f}; hungry cum {tot['food_hungry_cum']:.1f}; "
        f"labour lost {tot['food_labour_lost']:.1f}\n"
        + "".join(f"- {town}: stock {world.food[town].stock:.1f}, "
                  f"hunger days {world.food[town].hunger_days}, "
                  f"hungry cum {world.food[town].hungry_cum:.1f}, labour lost "
                  f"{world.food[town].labour_lost_cum:.1f}, health multiplier "
                  f"{_health_multiplier(world, town):.3f}\n"
                  for town in sorted(world.food))
        + "- Hunger day = desired consumption cannot be met from stock "
        "(unmet > 0).  Hungry persons = unmet / 0.50 units per person per day.  "
        "Health multiplier = 1 + 0.20 x hunger share (layer index, not a health write).  "
        "Labour lost = hungry persons x 0.10 (layer ledger).\n\n"
        "## Case register\n\n"
        f"- Security cases: {tot['security_cases']:.0f}; courts disputes: "
        f"{tot['courts_disputes']:.0f}; duplicate eliminated: "
        f"{tot['register_duplicate_eliminated']:.0f}; register cases: "
        f"{tot['register_cases']:.0f}\n"
        f"- By stage: investigation {tot['register_investigation']:.0f}, court "
        f"{tot['register_court']:.0f}, prison {tot['register_prison']:.0f}, closed "
        f"{tot['register_closed']:.0f}; end-to-end {tot['register_end_to_end']:.0f}\n"
        f"- Prison count, one count: register {tot['register_prison']:.0f} = security "
        f"prisons {tot['security_prison']:.0f}.  Courts detained records are pre-trial "
        f"detention, never added to prison.\n"
        "- Before integration, summing the two pipelines double-counted every "
        "backbone dispute that the security pipeline imported (54 in the 75-day "
        "security run, and this run's duplicate count above).  After, each case "
        "has one id, one origin, one stage, one outcome.\n\n"
        "## Income welfare\n\n"
        f"- Income recipients (paid): {tot['income_recipients']:.1f}; income recipients "
        f"(before overlap): {tot['income_recipients'] + tot['income_overlap']:.1f}; "
        f"proxy recipients: {tot['income_proxy']:.1f}; overlap: {tot['income_overlap']:.1f}; "
        f"distinct recipients: {tot['income_distinct']:.1f}; payments "
        f"${tot['income_payments']:,.2f}; balance ${tot['income_balance']:,.2f}\n"
        + "".join(f"- {town}: recipients {world.income_funds[town]['recipients']:.1f}, "
                  f"proxy {world.income_funds[town]['proxy']:.1f}, overlap "
                  f"{world.income_funds[town]['overlap']:.1f}, distinct "
                  f"{world.income_funds[town]['distinct']:.1f}, payments "
                  f"${world.income_funds[town]['payments']:,.2f}, balance "
                  f"${world.income_funds[town]['balance']:,.2f}\n"
                  for town in sorted(world.income_funds))
        + "- Rule: threshold $2.00/day (old flat wage); eligible pool = unskilled "
        "workers ($1.50/day); take-up 10% of that pool.  The income rule RUNS "
        "ALONGSIDE the proxy rule as a separate fund; overlap = income recipients "
        "x proxy share of town population (expected share, assuming independence, "
        "documented); "
        "only income-paid recipients (income - overlap) are paid from the income "
        "fund, so no household is paid twice and no household is counted twice "
        "in the distinct total.\n\n"
        "## Fire insurance pricing\n\n"
        f"- Fire history records (this run): {tot['fire_history_records']:.0f}; "
        f"fire damage total: {tot['fire_damage']:.1f}\n"
        f"- Policies: {tot['fire_policies']:.0f}; premiums ${tot['fire_premiums']:,.2f}; "
        f"claims ${tot['fire_claims']:,.2f} (paid ${tot['fire_claims_paid']:,.2f}); "
        f"funds ${tot['fire_funds']:,.2f}; shortfall days {tot['fire_shortfall_days']:.0f}\n"
        + "".join(f"- {town}: {'priced, premium $%.2f/day, coverage $%.2f, deductible $%.2f, window count %.0f, mean severity $%.2f, policies %d' % (world.fire_pricing[town]['premium_day'], world.fire_pricing[town]['coverage'], world.fire_pricing[town]['deductible'], world.fire_pricing[town]['count'], world.fire_pricing[town]['mean_severity'], world.fire_policies.get(town, 0)) if town in world.fire_pricing else 'unpriced'}\n"
                  for town in sorted(world.places()))
        + "- Pricing rule, exactly as documented in the insurance milestone: >=3 "
        "losses in the last 30 days, premium = (window total / 30 / holders) x 1.25 "
        "clamped $0.10-$50/day, coverage = 2 x mean severity clamped $100-$500, "
        "deductible = 10% of coverage clamped $10-$50.  Holders = families in town + "
        "operating service businesses in town (the insurance layer's holder "
        "definition, with service businesses as the in-chain operating-enterprise "
        "count, because the insurance registry is not in this wrap chain).  "
        "Policyholders = holders // 2 (50% take-up, documented).  Claims = "
        "max(0, min(coverage, damage) - deductible), capped at the fund balance.\n")

    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Missing gaps\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No care admission, hunger event, court case, welfare payment, "
        "or insurance rate was scripted for a specific entity.\n\n"
        "## Missing-gaps proof\n\n"
        f"- Care: homes {tot['care_homes']:.0f}, residents {tot['care_residents']:.1f}, "
        f"carers {tot['care_carers']:.1f}, cash ${tot['care_cash']:,.2f}\n"
        f"- Food: stock {tot['food_stock']:.1f}, hunger days {tot['food_hunger_days']:.0f}, "
        f"hungry cum {tot['food_hungry_cum']:.1f}, labour lost {tot['food_labour_lost']:.1f}\n"
        f"- Case register: {tot['register_cases']:.0f} cases (security "
        f"{tot['security_cases']:.0f} + courts {tot['courts_disputes']:.0f} - duplicate "
        f"{tot['register_duplicate_eliminated']:.0f}), prison {tot['register_prison']:.0f} = "
        f"security {tot['security_prison']:.0f}, end-to-end {tot['register_end_to_end']:.0f}\n"
        f"- Income welfare: recipients {tot['income_recipients']:.1f} (proxy "
        f"{tot['income_proxy']:.1f}, overlap {tot['income_overlap']:.1f}, distinct "
        f"{tot['income_distinct']:.1f}), payments ${tot['income_payments']:,.2f}, "
        f"balance ${tot['income_balance']:,.2f}\n"
        f"- Fire pricing: policies {tot['fire_policies']:.0f}, premiums "
        f"${tot['fire_premiums']:,.2f}, claims ${tot['fire_claims']:,.2f} "
        f"(paid ${tot['fire_claims_paid']:,.2f}), funds ${tot['fire_funds']:,.2f}\n"
        "\n## Construction vs integration run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia "
        f"stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Integration run (comparison): 140 operations, capital $44,059.00, stage 4, graduates 160.\n\n"
        "## Honest caveats\n\n"
        "- All five systems are layer ledgers, seeded as documented primitives, "
        "never added to backbone totals; backbone ledgers are never mutated "
        "(except the integration layer's bounded fire -> housing write, which "
        "runs underneath and is not new here).\n"
        "- Care carers are NOT subtracted from backbone construction labour "
        "ledgers (see MissingGaps.md, Care).\n"
        "- Money transfers into family books and backbone treasuries stay "
        "ledger-only (both backbone identities are exact).\n"
        "- Care health factor and food health multiplier are layer indices, "
        "never writes into health outbreaks.\n"
        "- Settlement grievance, where used, is a proxy index, not a backbone read.\n"
        "- Any system, town, or outcome that did not occur in the run is proved "
        "in tests only and reported as a zero in MissingGaps.md, not filled.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this "
        "run, no rollback, no second country, no hardcoded ethnic "
        "identities, family names, company names, or individual names, "
        "and no real disease, disability, or condition name used as if "
        "it were simulated.\n")

    print(f"Validation: passed={passed}, gaps={len(gaps)}")


if __name__ == "__main__":
    run()
