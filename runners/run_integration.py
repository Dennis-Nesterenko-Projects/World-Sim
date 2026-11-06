"""Integration — one worker, one dollar, one death, one graduate, counted once.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no hiring, payment, death, graduation,
or damage outcome is scripted for a specific entity.
Labour, money, deaths, and graduates are reconciled from
the underlying layers' own records after each backbone
step; fire damage is written into backbone housing
condition only under the documented bound (0.00001 per
damage unit, 0.05 cumulative cap per town, 0.10 floor).

Run:  python run_integration.py
Vault: Integration_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  No real person, family, or company name
is used as if it were simulated; workers, deaths, and
graduates are aggregate counts by town / type / cause.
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

from world_sim.integration import FIRE_CONDITION_CAP, LABOUR_ORDER, IntegrationWorld

VAULT = VAULTS_ROOT / "Integration_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = IntegrationWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Labour alloc/supply | Deaths register | Grads injected")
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
                 f"- Unified labour: allocated "
                 f"{tot['labour_allocated_total']:.1f} of supply "
                 f"{tot['labour_supply_total']:.1f} (claims "
                 f"{tot['labour_claims_total']:.1f}, shortage "
                 f"{tot['labour_shortage_total']:.1f}, remaining "
                 f"{tot['labour_remaining_total']:.1f})\n",
                 f"- Unified deaths register: all-cause "
                 f"{tot['deaths_all_cause_total']:.1f} (disease "
                 f"{tot['deaths_disease_total']:.1f}, emergency "
                 f"{tot['deaths_emergency_total']:.1f}, other "
                 f"{tot['deaths_other_total']:.1f}, excess "
                 f"{tot['deaths_excess_total']:.1f}; naive total "
                 f"{tot['deaths_naive_total']:.1f})\n",
                 f"- Unified graduates injected: "
                 f"{tot['graduates_injected_total']:.1f} (skill-weighted "
                 f"{tot['graduates_skill_weighted_total']:.1f}, skill index "
                 f"{tot['graduates_skill_index']:.3f})\n",
                 f"- Fire: damage {tot['fire_damage_total']:.1f}, applied "
                 f"to housing condition {tot['fire_applied_total']:.4f}, "
                 f"unapplied {tot['fire_unapplied_total']:.1f}\n\n"]
        for town in sorted(world.labour_supply_by_town):
            lines.append(
                f"- {town}: labour supply "
                f"{world.labour_supply_by_town[town]:.1f}, claims "
                f"{sum(world.labour_claims_by_town[town].values()):.1f}, "
                f"allocated "
                f"{sum(world.labour_allocated_by_town[town].values()):.1f}, "
                f"shortage {world.labour_shortage_by_town.get(town, 0.0):.1f}; "
                f"deaths all-cause "
                f"{world.deaths_all_cause_by_town.get(town, 0.0):.1f} "
                f"(disease {world.deaths_disease_by_town.get(town, 0.0):.1f}, "
                f"emergency {world.deaths_emergency_by_town.get(town, 0.0):.1f}, "
                f"other {world.deaths_other_by_town.get(town, 0.0):.1f}); "
                f"graduates injected "
                f"{world.graduates_injected_by_town.get(town, 0.0):.1f}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | "
                  f"{tot['labour_allocated_total']:.1f}/"
                  f"{tot['labour_supply_total']:.1f} | "
                  f"{tot['deaths_all_cause_total']:.1f} | "
                  f"{tot['graduates_injected_total']:.1f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    # Entities: one file per town for labour, deaths, graduates, risk.
    for town in sorted(world.places()):
        claims = world.labour_claims_by_town.get(town, {})
        alloc = world.labour_allocated_by_town.get(town, {})
        (VAULT / "Entities" / f"town_{_slug(town)}.md").write_text(
            f"# Integrated town record — {town}\n\n"
            f"- Labour supply: {world.labour_supply_by_town.get(town, 0.0):.1f}\n"
            + "".join(f"- Labour {layer}: claim {claims.get(layer, 0.0):.1f}, "
                      f"allocated {alloc.get(layer, 0.0):.1f}\n" for layer in LABOUR_ORDER)
            + f"- Labour shortage: {world.labour_shortage_by_town.get(town, 0.0):.1f}; "
            f"shortage days: {world.labour_shortage_days_by_town.get(town, 0)}; "
            f"remaining: {world.labour_remaining_by_town.get(town, 0.0):.1f}\n"
            f"- Deaths register: all-cause "
            f"{world.deaths_all_cause_by_town.get(town, 0.0):.1f} = disease "
            f"{world.deaths_disease_by_town.get(town, 0.0):.1f} + emergency "
            f"{world.deaths_emergency_by_town.get(town, 0.0):.1f} + other "
            f"{world.deaths_other_by_town.get(town, 0.0):.1f}; attribution excess "
            f"{world.deaths_excess_by_town.get(town, 0.0):.1f}\n"
            f"- Graduates injected: {world.graduates_injected_by_town.get(town, 0.0):.1f} "
            f"(skill-weighted {world.skill_weighted_by_town.get(town, 0.0):.1f}); "
            f"backbone trade-skilled stock: {world.trade_stock_by_town.get(town, 0.0):.1f}\n"
            f"- Fire damage: {world.fire_damage_by_town.get(town, 0.0):.1f}; "
            f"applied to housing condition: {world.fire_applied_by_town.get(town, 0.0):.4f} "
            f"(cap {FIRE_CONDITION_CAP}); unapplied: "
            f"{world.fire_unapplied_by_town.get(town, 0.0):.1f}\n"
            f"- Disease risk: {world.disease_risk_by_town.get(town, 0.0):.3f} per 1,000 "
            f"(base {world.disease_risk_base_by_town.get(town, 0.0):.3f}, "
            f"pollution-attributable "
            f"{world.disease_risk_by_town.get(town, 0.0) - world.disease_risk_base_by_town.get(town, 0.0):.3f})\n"
            f"- Integrated grievance: {world.settlement_grievance_by_town.get(town, 0.0):.3f} "
            f"(backbone read for backbone towns, proxy index for settlements)\n")
    for gov_id, v in sorted(world.debt_treasury_by_gov.items()):
        (VAULT / "Entities" / f"government_{_slug(gov_id)}.md").write_text(
            f"# Integrated government treasury — {v['name']} ({v['level']})\n\n"
            f"- Backbone treasury: ${v['backbone_treasury']:,.2f}\n"
            f"- Debt principal: ${v['principal']:,.2f}; interest due: "
            f"${v['interest_due']:,.2f}; total owed: ${v['owed']:,.2f}\n"
            f"- Integrated cash (backbone + principal): "
            f"${v['integrated_cash']:,.2f}\n"
            f"- Integrated net (integrated cash - owed = backbone - interest due): "
            f"${v['integrated_net']:,.2f}\n")

    elines = ["# Integration\n\n",
              "One worker, one dollar, one death, one graduate, counted "
              "once.  Underlying layers are never rewritten: labour "
              "allocation, the money ledger, the death register, and "
              "the graduate pipeline are integrated records computed "
              "from the layers' own records after each backbone step. "
              "The one real backbone write is fire damage into housing "
              "condition, bounded (0.00001 per damage unit, 0.05 "
              "cumulative cap per town, 0.10 floor).  Money and debt "
              "transfers into family books and backbone treasuries "
              "stay ledger-only for a stated reason: both backbone "
              "identities are exact, and crediting a layer flow into "
              "either would break them unless the backbone were "
              "re-run with the new income.\n\n",
              "## Unified labour\n\n",
              f"- Supply total: {tot['labour_supply_total']:.1f}; claims total: "
              f"{tot['labour_claims_total']:.1f}; allocated total: "
              f"{tot['labour_allocated_total']:.1f}; shortage total: "
              f"{tot['labour_shortage_total']:.1f}; shortage days total: "
              f"{tot['labour_shortage_days_total']:.0f}; remaining total: "
              f"{tot['labour_remaining_total']:.1f}\n",
              f"- Military (national): claim {tot['military_claim']:.1f}, "
              f"allocated {tot['military_allocated']:.1f}, shortage "
              f"{tot['military_shortage']:.1f} (from the country remainder)\n",
              "".join(f"- Labour {layer}: claims {tot[f'labour_{layer}']:.1f}, "
                      f"allocated {tot[f'labour_alloc_{layer}']:.1f}\n" for layer in LABOUR_ORDER),
              "".join(f"- {town}: supply {world.labour_supply_by_town.get(town, 0.0):.1f}, "
                      f"claims {sum(world.labour_claims_by_town.get(town, {}).values()):.1f}, "
                      f"allocated {sum(world.labour_allocated_by_town.get(town, {}).values()):.1f}, "
                      f"shortage {world.labour_shortage_by_town.get(town, 0.0):.1f}, "
                      f"shortage days {world.labour_shortage_days_by_town.get(town, 0)}\n"
                      for town in sorted(world.labour_supply_by_town)),
              "- Allocation order (documented): backbone employed, security, "
              "emergency, health, education, infrastructure, religion, "
              "innovation, individual landlords.  Before integration each "
              "layer capped only by the town supply, so distinctness was "
              "unproven; after integration workers are assigned "
              "sequentially, so an allocated worker is in exactly one layer.\n",
              "- Double-counted workers before vs after: before, the "
              "uncoordinated headcount (sum of all layer claims plus "
              "backbone employed, plus military) could exceed supply and "
              "the excess would have to be double-counted to honour every "
              "claim; after, allocated headcount never exceeds supply.  "
              f"In this run claims total {tot['labour_claims_total']:.1f} "
              f"against supply {tot['labour_supply_total']:.1f}, so the "
              f"in-run double-count is 0 — shortage allocation is proved "
              f"in tests with injected claims above supply, not from a run "
              f"shortage.\n",
              "\n## Unified money\n\n",
              "".join(f"- Fund {name}: in ${tot[f'money_{name}_in']:,.2f}, out "
                      f"${tot[f'money_{name}_out']:,.2f}, balance "
                      f"${tot[f'money_{name}_balance']:,.2f}, max daily "
                      f"identity discrepancy ${tot[f'money_{name}_max_discrepancy']:,.2f}\n"
                      for name in ("pension", "unemployment", "welfare", "debt", "landlord")),
              f"- Licensing royalties total (income to labs, counted once): "
              f"${tot['money_royalties_total']:,.2f}\n",
              f"- Benefit payments total (pension + unemployment + welfare): "
              f"${tot['money_benefit_payments']:,.2f} — household income in "
              f"the integrated ledger, NOT credited to backbone family books "
              f"(that would break family book reconciliation; the transfer "
              f"rule is: family cash would rise by this amount per town, "
              f"government treasuries would fall by the same amount)\n",
              f"- Distinct transfers counted once (benefit payments + landlord "
              f"rent + royalties + debt issued): "
              f"${tot['money_distinct_transfers']:,.2f}\n",
              f"- Duplicate records eliminated: tenant rent "
              f"${tot['money_duplicate_records_eliminated']:,.2f} (the same flow "
              f"as landlord rent, recorded on both sides in "
              f"individualisation; counted once here, never added)\n",
              "\n## Unified deaths\n\n",
              f"- Register total (all-cause): {tot['deaths_all_cause_total']:.1f} = "
              f"disease {tot['deaths_disease_total']:.1f} + emergency "
              f"{tot['deaths_emergency_total']:.1f} + other "
              f"{tot['deaths_other_total']:.1f}; attribution excess "
              f"{tot['deaths_excess_total']:.1f} (layer deaths above the "
              f"all-cause envelope, reported not added)\n",
              f"- Naive total before integration (all-cause + disease + "
              f"emergency, summed): {tot['deaths_naive_total']:.1f}; "
              f"double-counted eliminated: {tot['deaths_double_counted_eliminated']:.1f}\n",
              "".join(f"- {town}: all-cause {world.deaths_all_cause_by_town.get(town, 0.0):.1f} = "
                      f"disease {world.deaths_disease_by_town.get(town, 0.0):.1f} + emergency "
                      f"{world.deaths_emergency_by_town.get(town, 0.0):.1f} + other "
                      f"{world.deaths_other_by_town.get(town, 0.0):.1f}; excess "
                      f"{world.deaths_excess_by_town.get(town, 0.0):.1f}\n"
                      for town in sorted(world.deaths_all_cause_by_town)),
              "- Cause classification (documented, not a medical claim): "
              "disease = health outbreak deaths attributed within all-cause; "
              "emergency = emergency medical incident deaths attributed "
              "within all-cause (each incident counted once, by id); "
              "other = all-cause remainder.  Population accounting still "
              "uses demographics deaths only.\n",
              "\n## Unified graduates\n\n",
              f"- Graduates injected into the integrated workforce register: "
              f"{tot['graduates_injected_total']:.1f} (skill-weighted "
              f"{tot['graduates_skill_weighted_total']:.1f}, skill index "
              f"{tot['graduates_skill_index']:.3f})\n",
              f"- Backbone trade-skilled stock: {tot['trade_stock_total']:.1f}; "
              f"skilled workforce without feed: {tot['skilled_workforce_without_feed']:.1f}; "
              f"with feed: {tot['skilled_workforce_with_feed']:.1f}\n",
              f"- Workforce skill without feed: {tot['workforce_skill_without_feed']:.3f} "
              f"(trade stock only, skill 1.0 by definition); with feed: "
              f"{tot['workforce_skill_with_feed']:.3f} (skill-weighted average "
              f"of trade stock at 1.0 and school graduates at their skill index)\n",
              "".join(f"- {town}: injected {world.graduates_injected_by_town.get(town, 0.0):.1f}, "
                      f"skill-weighted {world.skill_weighted_by_town.get(town, 0.0):.1f}, "
                      f"trade stock {world.trade_stock_by_town.get(town, 0.0):.1f}\n"
                      for town in sorted(world.graduates_injected_by_town)),
              "- The register does NOT write into the trades ledger "
              "students path: trade-school intake is still drawn from the "
              "non-labour population through the existing path, and writing "
              "school graduates into it as well would count the same "
              "graduate twice.\n",
              "\n## Additional connections\n\n",
              f"- Fire -> housing (REAL backbone write, bounded): damage total "
              f"{tot['fire_damage_total']:.1f}; applied to housing condition "
              f"{tot['fire_applied_total']:.4f} (cap {FIRE_CONDITION_CAP} per town, "
              f"floor 0.10); unapplied {tot['fire_unapplied_total']:.1f} "
              f"(settlement damage, no housing stock)\n",
              "".join(f"- {town}: fire damage {world.fire_damage_by_town.get(town, 0.0):.1f}, "
                      f"applied {world.fire_applied_by_town.get(town, 0.0):.4f}, "
                      f"unapplied {world.fire_unapplied_by_town.get(town, 0.0):.1f}\n"
                      for town in sorted(world.fire_damage_by_town)),
              f"- Pollution -> disease risk (LEDGER INDEX, not a case write): "
              f"risk total {tot['disease_risk_total']:.3f} per 1,000 (base "
              f"{tot['disease_risk_base_total']:.3f}, pollution-attributable "
              f"{tot['disease_risk_pollution_attributable']:.3f})\n",
              "".join(f"- {town}: disease risk {world.disease_risk_by_town.get(town, 0.0):.3f} "
                      f"per 1,000 (base {world.disease_risk_base_by_town.get(town, 0.0):.3f})\n"
                      for town in sorted(world.disease_risk_by_town)),
              f"- Debt -> treasuries (INTEGRATED TREASURY LEDGER, not a backbone "
              f"write): backbone treasuries total "
              f"${tot['debt_backbone_treasury_total']:,.2f}; integrated cash total "
              f"${tot['debt_integrated_cash_total']:,.2f} (backbone + principal); "
              f"integrated net total ${tot['debt_integrated_net_total']:,.2f} "
              f"(= backbone - interest due)\n",
              "".join(f"- {v['name']} ({v['level']}): backbone "
                      f"${v['backbone_treasury']:,.2f}, principal ${v['principal']:,.2f}, "
                      f"interest due ${v['interest_due']:,.2f}, integrated cash "
                      f"${v['integrated_cash']:,.2f}, integrated net "
                      f"${v['integrated_net']:,.2f}\n"
                      for _gid, v in sorted(world.debt_treasury_by_gov.items())),
              "- Settlement grievance (PROXY INDEX, not a read): backbone "
              "towns use the governments-layer grievance read; settlements "
              "use 0.50 + welfare-recipient share + unplaced-child share, "
              "clamped [0, 1], because no backbone settlement grievance "
              "exists to read.\n",
              "".join(f"- {town}: integrated grievance "
                      f"{world.settlement_grievance_by_town.get(town, 0.0):.3f}\n"
                      for town in sorted(world.settlement_grievance_by_town)),
              ]
    (VAULT / "Reports" / "Integration.md").write_text("".join(elines))

    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Integration\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No hiring, payment, death, graduation, or damage outcome was "
        "scripted for a specific entity.\n\n"
        "## Integration proof\n\n"
        f"- Unified labour: supply {tot['labour_supply_total']:.1f}, claims "
        f"{tot['labour_claims_total']:.1f}, allocated "
        f"{tot['labour_allocated_total']:.1f}, shortage "
        f"{tot['labour_shortage_total']:.1f}, shortage days "
        f"{tot['labour_shortage_days_total']:.0f}, remaining "
        f"{tot['labour_remaining_total']:.1f}; military claim "
        f"{tot['military_claim']:.1f}, allocated "
        f"{tot['military_allocated']:.1f}, shortage "
        f"{tot['military_shortage']:.1f}\n"
        + "".join(f"- Labour {layer}: claims {tot[f'labour_{layer}']:.1f}, "
                  f"allocated {tot[f'labour_alloc_{layer}']:.1f}\n" for layer in LABOUR_ORDER)
        + f"- Unified money: benefit payments "
        f"${tot['money_benefit_payments']:,.2f}; distinct transfers counted once "
        f"${tot['money_distinct_transfers']:,.2f}; duplicate records eliminated "
        f"(tenant rent) ${tot['money_duplicate_records_eliminated']:,.2f}; "
        f"royalties ${tot['money_royalties_total']:,.2f}\n"
        + "".join(f"- Fund {name}: in ${tot[f'money_{name}_in']:,.2f}, out "
                  f"${tot[f'money_{name}_out']:,.2f}, balance "
                  f"${tot[f'money_{name}_balance']:,.2f}, max discrepancy "
                  f"${tot[f'money_{name}_max_discrepancy']:,.2f}\n"
                  for name in ("pension", "unemployment", "welfare", "debt", "landlord"))
        + f"- Unified deaths register: all-cause "
        f"{tot['deaths_all_cause_total']:.1f} = disease "
        f"{tot['deaths_disease_total']:.1f} + emergency "
        f"{tot['deaths_emergency_total']:.1f} + other "
        f"{tot['deaths_other_total']:.1f}; excess "
        f"{tot['deaths_excess_total']:.1f}; naive total "
        f"{tot['deaths_naive_total']:.1f}; double-counted eliminated "
        f"{tot['deaths_double_counted_eliminated']:.1f}\n"
        + f"- Unified graduates: injected "
        f"{tot['graduates_injected_total']:.1f} (skill-weighted "
        f"{tot['graduates_skill_weighted_total']:.1f}, skill index "
        f"{tot['graduates_skill_index']:.3f}); trade stock "
        f"{tot['trade_stock_total']:.1f}; skilled workforce with feed "
        f"{tot['skilled_workforce_with_feed']:.1f} (without feed "
        f"{tot['skilled_workforce_without_feed']:.1f}); workforce skill with feed "
        f"{tot['workforce_skill_with_feed']:.3f} (without feed "
        f"{tot['workforce_skill_without_feed']:.3f})\n"
        + f"- Fire -> housing: damage {tot['fire_damage_total']:.1f}, applied "
        f"{tot['fire_applied_total']:.4f}, unapplied "
        f"{tot['fire_unapplied_total']:.1f}\n"
        + f"- Pollution -> disease risk: risk {tot['disease_risk_total']:.3f} per 1,000 "
        f"(base {tot['disease_risk_base_total']:.3f}, pollution-attributable "
        f"{tot['disease_risk_pollution_attributable']:.3f})\n"
        + f"- Debt -> treasuries: backbone treasuries "
        f"${tot['debt_backbone_treasury_total']:,.2f}, integrated cash "
        f"${tot['debt_integrated_cash_total']:,.2f}, integrated net "
        f"${tot['debt_integrated_net_total']:,.2f}\n"
        + "\n## Construction vs individualisation run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia "
        f"stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Individualisation run (comparison): 140 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Labour allocation is an integrated record computed after each "
        "backbone step; the underlying layers have already run that day "
        "with their own staff, so in-run allocated equals claimed "
        "everywhere and shortage is 0 — shortage allocation is proved in "
        "tests with injected claims above supply, not from a run shortage.\n"
        "- Money and debt transfers into family books and backbone "
        "treasuries stay ledger-only: both backbone identities are exact, "
        "and crediting a layer flow into either would break them unless "
        "the backbone were re-run with the new income.  The integrated "
        "ledger proves each fund's identity daily instead.\n"
        "- Deaths: the register total is the demographics all-cause total; "
        "disease and emergency deaths are attributed within it, never "
        "added.  Layer deaths above the envelope are reported as "
        "attribution excess, not added.  Population accounting still uses "
        "demographics deaths only.\n"
        "- Graduates: the register does NOT write into the trades ledger "
        "students path; writing school graduates into it as well would "
        "count the same graduate twice.\n"
        "- Fire -> housing is the one real backbone write, bounded at "
        "0.05 cumulative condition per town and floored at 0.10; "
        "settlement fire damage is unapplied (no housing stock).\n"
        "- Pollution -> disease risk is a ledger index, not a case write; "
        "writing pollution-adjusted cases into outbreaks would double-count "
        "cases and feed disease deaths twice.\n"
        "- Settlement grievance is a proxy index, not a backbone read: no "
        "backbone settlement grievance exists to read.\n"
        "- Any connection, town, or outcome that did not occur in the run "
        "is proved in tests only and reported as a zero in Integration.md, "
        "not filled.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this "
        "run, no rollback, no second country, no hardcoded ethnic "
        "identities, family names, company names, or individual names.\n")

    print(f"Validation: passed={passed}, gaps={len(gaps)}")


if __name__ == "__main__":
    run()
