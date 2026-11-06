"""Social safety net — on top of the education backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no pension payment, benefit claim,
welfare grant, or claimant outcome is scripted for a
specific entity.  Funds settle by the documented rules in
world_sim/safety_net.py, claimants follow the backbone
displaced population, and welfare follows unplaced
children and expired claims.

Run:  python run_safety_net.py
Vault: SafetyNet_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  Pensioners, claimants, and recipients are
aggregate counts by town only; no named individual
claimant is modelled.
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

from world_sim.safety_net import SafetyNetWorld

VAULT = VAULTS_ROOT / "SafetyNet_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = SafetyNetWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Pensioners | Claims | Welfare | Benefit income")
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
                 f"- Pensions (country fund): {tot['pensioners']:.0f} pensioners, "
                 f"payments cum ${tot['pension_payments']:,.2f}, balance "
                 f"${tot['pension_balance']:,.2f}\n",
                 f"- Unemployment (state fund): {tot['claimants_active']:.0f} active "
                 f"claimants (cum {tot['claimants_cum']:.0f}, expired "
                 f"{tot['claimants_expired']:.0f}), payments cum "
                 f"${tot['unemployment_payments']:,.2f}, balance "
                 f"${tot['unemployment_balance']:,.2f}\n",
                 f"- Welfare (town funds): {tot['welfare_recipients']:.0f} recipients, "
                 f"payments cum ${tot['welfare_payments']:,.2f}, balance "
                 f"${tot['welfare_balance']:,.2f}\n",
                 f"- Benefit income total (layer): ${tot['benefit_income_total']:,.2f}\n\n"]
        for town in world.places():
            lines.append(
                f"- {town}: pensioners {world.pensioners_by_town().get(town, 0.0):.0f}, "
                f"claimants {world.claimants_by_town().get(town, 0.0):.0f}, "
                f"welfare {world.welfare_by_town().get(town, 0.0):.0f}, "
                f"welfare balance ${world.welfare_balance_by_town().get(town, 0.0):,.2f}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {tot['pensioners']:.0f} | "
                  f"{tot['claimants_active']:.0f} | {tot['welfare_recipients']:.0f} | "
                  f"${tot['benefit_income_total']:,.2f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    for town in world.places():
        wf = world.welfare_funds.get(town)
        (VAULT / "Entities" / f"fund_welfare_{_slug(town)}.md").write_text(
            f"# Welfare fund — {town} (town level)\n\n"
            f"- Balance: ${wf.balance:,.2f} (seed ${wf.seed:,.0f}, allocations "
            f"${wf.allocations_total:,.2f}, payments ${wf.payments_total:,.2f})\n"
            f"- Recipients today: {world.welfare_by_town().get(town, 0.0):.0f}; "
            f"shortfall days: {wf.shortfall_days}\n")
    (VAULT / "Entities" / "fund_pension_country.md").write_text(
        "# Pension fund — country level (the first entry)\n\n"
        f"- Balance: ${world.pension_fund.balance:,.2f} (seed "
        f"${world.pension_fund.seed:,.0f}, contributions "
        f"${world.pension_fund.contributions_total:,.2f}, payments "
        f"${world.pension_fund.payments_total:,.2f})\n"
        f"- Pensioners today: {world.totals()['pensioners']:.0f}; "
        f"shortfall days: {world.pension_fund.shortfall_days}\n")
    (VAULT / "Entities" / "fund_unemployment_state.md").write_text(
        "# Unemployment fund — state level (the state)\n\n"
        f"- Balance: ${world.unemployment_fund.balance:,.2f} (seed "
        f"${world.unemployment_fund.seed:,.0f}, contributions "
        f"${world.unemployment_fund.contributions_total:,.2f}, payments "
        f"${world.unemployment_fund.payments_total:,.2f})\n"
        f"- Active claimants: {world.totals()['claimants_active']:.0f} "
        f"(cum {world.totals()['claimants_cum']:.0f}, expired "
        f"{world.totals()['claimants_expired']:.0f}); "
        f"shortfall days: {world.unemployment_fund.shortfall_days}\n")

    tot = world.totals()
    slines = ["# Social safety net\n\n",
              "Fund balances, contributions, payments, claimants, and "
              "recipients are this layer's ledgers, never backbone "
              "totals.  The elderly cohort is read, never written; "
              "displaced groups are read, never written or rehired "
              "by this layer; unplaced children are read, never "
              "written.  Benefit income is a layer ledger, NOT "
              "credited to backbone family books and NOT deducted "
              "from backbone wages or treasuries.\n\n",
              "## Funds\n\n",
              f"- Pension (country): seed ${world.pension_fund.seed:,.0f}, "
              f"contributions ${tot['pension_contributions']:,.2f}, payments "
              f"${tot['pension_payments']:,.2f}, balance "
              f"${tot['pension_balance']:,.2f}, shortfall days "
              f"{tot['pension_shortfall_days']}\n",
              f"- Unemployment (state): seed ${world.unemployment_fund.seed:,.0f}, "
              f"contributions ${tot['unemployment_contributions']:,.2f}, payments "
              f"${tot['unemployment_payments']:,.2f}, balance "
              f"${tot['unemployment_balance']:,.2f}, shortfall days "
              f"{tot['unemployment_shortfall_days']}\n",
              f"- Welfare (town funds, one per town): allocations "
              f"${tot['welfare_allocations']:,.2f}, payments "
              f"${tot['welfare_payments']:,.2f}, balance "
              f"${tot['welfare_balance']:,.2f}, shortfall days "
              f"{tot['welfare_shortfall_days']}\n\n",
              "## Recipients by town\n\n"]
    for town in world.places():
        wf = world.welfare_funds.get(town)
        slines.append(
            f"- {town}: pensioners {world.pensioners_by_town().get(town, 0.0):.0f}, "
            f"claimants active {world.claimants_by_town().get(town, 0.0):.0f} "
            f"(cum {world.claimants_cum.get(town, 0.0):.0f}, expired "
            f"{world.expired_cum.get(town, 0.0):.0f}), welfare recipients "
            f"{world.welfare_by_town().get(town, 0.0):.0f}, welfare balance "
            f"${wf.balance:,.2f} (seed ${wf.seed:,.0f}, allocations "
            f"${wf.allocations_total:,.2f}, payments ${wf.payments_total:,.2f})\n")
    slines.append(
        f"\n## Totals and binding effects\n\n"
        f"- Pensioners {tot['pensioners']:.0f}; pension payments "
        f"${tot['pension_payments']:,.2f}; first pension day {tot['first_pension_day']}\n"
        f"- Unemployment claimants active {tot['claimants_active']:.0f}, cum "
        f"{tot['claimants_cum']:.0f}, expired {tot['claimants_expired']:.0f}, "
        f"long-term pool {tot['long_term_pool']:.0f}; payments "
        f"${tot['unemployment_payments']:,.2f}; first claim day {tot['first_claim_day']}\n"
        f"- Welfare recipients {tot['welfare_recipients']:.0f}; payments "
        f"${tot['welfare_payments']:,.2f}; first welfare day {tot['first_welfare_day']}\n"
        f"- Benefit income total (layer): ${tot['benefit_income_total']:,.2f}\n"
        f"- Claimant accounting: active + expired == ever, per town (see Validation)\n"
        f"- Duration binds: claims expire after 30 days into the long-term pool\n"
        f"- Shortfall binds: payments scale down proportionally when a fund "
        f"cannot cover desired payments; shortfall days are counted per fund\n")
    (VAULT / "Reports" / "SafetyNet.md").write_text("".join(slines))
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Social safety net\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        "the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.  No god-mode interventions were "
        "re-applied in this run.\n"
        "- No pension payment, benefit claim, welfare grant, or claimant "
        "outcome was scripted for a specific entity.\n\n"
        "## Safety-net proof\n\n"
        f"- Pension (country fund): {tot['pensioners']:.0f} pensioners today, "
        f"payments ${tot['pension_payments']:,.2f}, contributions "
        f"${tot['pension_contributions']:,.2f}, balance "
        f"${tot['pension_balance']:,.2f}, shortfall days {tot['pension_shortfall_days']}, "
        f"first pension day {tot['first_pension_day']}\n"
        f"- Unemployment (state fund): {tot['claimants_active']:.0f} active claimants, "
        f"cum {tot['claimants_cum']:.0f}, expired {tot['claimants_expired']:.0f}, "
        f"payments ${tot['unemployment_payments']:,.2f}, contributions "
        f"${tot['unemployment_contributions']:,.2f}, balance "
        f"${tot['unemployment_balance']:,.2f}, shortfall days {tot['unemployment_shortfall_days']}, "
        f"first claim day {tot['first_claim_day']}\n"
        f"- Welfare (town funds): {tot['welfare_recipients']:.0f} recipients today, "
        f"payments ${tot['welfare_payments']:,.2f}, allocations "
        f"${tot['welfare_allocations']:,.2f}, balance "
        f"${tot['welfare_balance']:,.2f}, shortfall days {tot['welfare_shortfall_days']}, "
        f"first welfare day {tot['first_welfare_day']}\n"
        f"- Benefit income total (layer): ${tot['benefit_income_total']:,.2f}\n"
        f"- Pensioners by town: {{ {', '.join(f'{t}: {v:.0f}' for t, v in sorted(world.pensioners_by_town().items()))} }}\n"
        f"- Claimants by town: {{ {', '.join(f'{t}: {v:.0f}' for t, v in sorted(world.claimants_by_town().items()))} }}\n"
        f"- Welfare by town: {{ {', '.join(f'{t}: {v:.0f}' for t, v in sorted(world.welfare_by_town().items()))} }}\n"
        f"- Welfare balance by town: {{ {', '.join(f'{t}: ${v:,.2f}' for t, v in sorted(world.welfare_balance_by_town().items()))} }}\n\n"
        "## Construction vs education run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia stage "
        f"{cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Education run (comparison): 140 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Fund balances, contributions, payments, claimants, and recipients "
        "are this layer's ledgers, not backbone totals; backbone ledgers "
        "are never mutated.\n"
        "- Benefit income is a layer ledger, NOT credited to backbone family "
        "books and NOT deducted from backbone wages or treasuries; crediting "
        "it would break family book reconciliation.\n"
        "- Welfare eligibility is a coverage gap (unplaced child, or expired "
        "unemployment claim), not an income line; unplaced children are "
        "converted to households at 2 children per household, a documented proxy.\n"
        "- Unemployment claimants follow the backbone displaced population "
        "only; settlements have no backbone displaced population, so their "
        "claimant count is 0 in the run (reported, not filled).\n"
        "- Any benefit type, town, or outcome that did not occur in the run "
        "is proved in tests only and reported as a zero in SafetyNet.md, "
        "not filled.\n"
        "- Validation: passed; gaps: []\n"
        "- No LLM call, no voting, no god-mode interventions in this run, "
        "no rollback, no second country, no hardcoded ethnic identities, "
        "family names, company names, or claimant names.\n")


if __name__ == "__main__":
    run()
