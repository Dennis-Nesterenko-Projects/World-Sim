"""Central bank, deposit insurance, and bank failure
resolution — on top of the demographics backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
bank failure, central bank rate change, deposit insurance
payout, or resolution is scripted for a specific entity:
the policy rate moves by its documented rule, premiums
are charged to operating banks, lender-of-last-resort
loans go only to distressed banks, and a failure is
resolved only if the backbone actually fails a bank.
In the demographics run the only operating bank ends
with equity $1,102.54 and no defaults, so a failure in
this run is not expected; distress lending, by contrast,
is a live possibility (that bank ends with cash $41.35,
below the $100 distress bar).

Run:  python run_central_bank.py
Vault: CentralBank_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode force/spawn notes,
no rollback, no second country (the first entry only, one central
bank).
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

from world_sim.central_bank import CentralBankWorld
from world_sim.services import TOWNS
from world_sim.unified_world import UnifiedEvent

VAULT = VAULTS_ROOT / "CentralBank_Vault"
DAYS = 75
SEED = 20261024


def _bank_lines(world) -> str:
    lines = []
    for bank in world.inst.institutions:
        if bank.kind != "bank":
            continue
        lines.append(
            f"- {bank.name} ({bank.town}, {bank.status}): cash "
            f"${bank.cash:,.2f}, deposits ${bank.deposits:,.2f}, "
            f"loans ${bank.loans_outstanding:,.2f}, equity "
            f"${bank.equity:,.2f}, central bank loans "
            f"${getattr(bank, 'central_bank_loans', 0.0):,.2f}, "
            f"defaults {bank.defaults}, staff {bank.staff:.0f}\n")
    return "".join(lines) if lines else "- (no banks)\n"


def run() -> None:
    world = CentralBankWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    print("Day | Ops | Policy | Fund | CB loans | Banks")
    for day in range(1, DAYS + 1):
        if day == 22:
            world.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw = world.prop.ins.housing.fam.comp.base.uw
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        banks = world._operating_banks()
        mort_rates = sorted(
            round(m.rate, 4) for m in world.housing.mortgages.values()
            if m.status == "active")
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage,
            "graduates": cw.graduates_total,
            "policy": world.policy_rate_value,
            "gov_rate": world.gov_borrowing_rate,
            "fund": world.dif.fund,
            "premiums": world.dif.premiums_total,
            "cb_loans": world.cb.loans_outstanding,
            "reserves": world.cb.reserves,
            "banks": len(banks),
            "failed": len(world.failed_banks),
            "resolutions": len(world.resolutions),
            "payouts": world.total_payouts,
            "mort_rates": mort_rates,
            "distress": {bid: d for bid, d in world.distress_days.items()
                         if d > 0},
        }
        daily.append(snap)
        lines = [f"# Day {day}\n\n",
                 f"- Operations: {snap['ops']}, construction investment "
                 f"capital: ${snap['capital']:,.2f}, academia stage: "
                 f"{snap['academia']} (graduates {snap['graduates']:.0f})\n",
                 f"- Policy rate: {snap['policy']:.2%}; government "
                 f"borrowing rate (reported, not applied): "
                 f"{snap['gov_rate']:.2%}\n",
                 f"- Deposit insurance fund: ${snap['fund']:,.2f} "
                 f"(premiums ${snap['premiums']:,.2f}); central bank "
                 f"reserves ${snap['reserves']:,.2f}, CB loans "
                 f"outstanding ${snap['cb_loans']:,.2f}\n",
                 f"- Operating banks: {snap['banks']}; failed banks: "
                 f"{snap['failed']}; resolutions: {snap['resolutions']}; "
                 f"payouts paid: ${snap['payouts']:,.2f}\n",
                 f"- Active mortgage rates: "
                 + (", ".join(f"{r:.2%}" for r in mort_rates)
                    if mort_rates else "none") + "\n\n",
                 "## Banks\n\n", _bank_lines(world)]
        if world.resolutions:
            lines.append("\n## Resolutions\n\n")
            for res in world.resolutions:
                lines.append(
                    f"- Day {res.day}: {res.bank_name} in {res.town}: "
                    f"deposits ${res.deposits_at_failure:,.2f}, insured "
                    f"${res.insured_total:,.2f}, uninsured "
                    f"${res.uninsured_total:,.2f}, payout "
                    f"${res.payout_paid:,.2f}, shortfall "
                    f"${res.payout_shortfall:,.2f}, mortgages "
                    f"transferred {res.mortgages_transferred}, held "
                    f"{res.mortgages_held}\n")
        if world.events:
            lines.append("\n## Central bank events\n\n")
            for ev in world.events:
                lines.append(f"- {ev}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            "".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['policy']:.2%} | "
                  f"${snap['fund']:,.2f} | ${snap['cb_loans']:,.2f} | "
                  f"{snap['banks']} operating, {snap['failed']} failed")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    (VAULT / "Entities" / "central_bank.md").write_text(
        "# Central Bank of the first entry (one national bank)\n\n"
        f"- Policy rate at end: {world.policy_rate_value:.2%}\n"
        f"- Government borrowing rate at end (reported, not applied): "
        f"{world.gov_borrowing_rate:.2%}\n"
        f"- Reserves: ${world.cb.reserves:,.2f}; loans outstanding: "
        f"${world.cb.loans_outstanding:,.2f}; interest accrued: "
        f"${world.cb.interest_accrued:,.2f}; writeoffs: "
        f"${world.cb.writeoffs:,.2f}\n"
        "- Policy rule: 0.03 + 0.04 * credit_ratio + 0.02 * "
        "max(0, rent_inflation) - 0.01 * distressed_banks + 0.01 * "
        "gov_deficit_proxy, clamped [0.01, 0.12].\n"
        "- Lending linkage: new loan rate = base supply/demand "
        "rate + (policy - 0.03), clamped [0.03, 0.30], one-day lag.\n\n"
        "## Policy history\n\n"
        + "".join(f"- Day {d}: policy {p:.2%}, gov borrowing {g:.2%}, "
                  f"credit ratio {c:.3f}, rent inflation {r:+.3f}\n"
                  for d, p, g, c, r in world.policy_history))

    (VAULT / "Entities" / "deposit_insurance_fund.md").write_text(
        "# Deposit Insurance Fund\n\n"
        f"- Fund at end: ${world.dif.fund:,.2f}\n"
        f"- Premiums total: ${world.dif.premiums_total:,.2f} "
        f"(0.10% of deposits per day, from bank cash and equity)\n"
        f"- Payouts total: ${world.dif.payouts_total:,.2f}\n"
        f"- Recoveries total: ${world.dif.recoveries_total:,.2f}\n"
        f"- Premium shortfall total: "
        f"${world.dif.premium_shortfall_total:,.2f}\n"
        f"- Cap per depositor: $500; aggregate depositors treated "
        f"as $100 depositors (institutions members proxy).\n")

    for bank in world.inst.institutions:
        if bank.kind != "bank":
            continue
        safe = bank.entity_id
        (VAULT / "Entities" / f"bank_{safe}.md").write_text(
            f"# Bank — {bank.name} ({bank.town}, {bank.status})\n\n"
            f"- Cash ${bank.cash:,.2f}, deposits ${bank.deposits:,.2f}, "
            f"loans ${bank.loans_outstanding:,.2f}, equity "
            f"${bank.equity:,.2f}, central bank loans "
            f"${getattr(bank, 'central_bank_loans', 0.0):,.2f}\n"
            f"- Defaults {bank.defaults}, staff {bank.staff:.0f}, "
            f"distress days {world.distress_days.get(bank.entity_id, 0)}\n")

    for res in world.resolutions:
        safe = res.bank_id
        (VAULT / "Entities" / f"resolution_{safe}.md").write_text(
            f"# Resolution — {res.bank_name} ({res.town}, day {res.day})\n\n"
            f"- Deposits at failure: ${res.deposits_at_failure:,.2f}\n"
            f"- Insured: ${res.insured_total:,.2f}; uninsured: "
            f"${res.uninsured_total:,.2f}\n"
            f"- Payout paid: ${res.payout_paid:,.2f}; shortfall: "
            f"${res.payout_shortfall:,.2f}\n"
            f"- Fund before: ${res.fund_before:,.2f}; after: "
            f"${res.fund_after:,.2f}\n"
            f"- Institution loans written off: "
            f"${res.loans_written_off:,.2f}; CB loan written off: "
            f"${res.cb_loan_written_off:,.2f}\n"
            f"- Mortgages transferred: {res.mortgages_transferred} "
            f"(${res.mortgages_transferred_balance:,.2f}); held: "
            f"{res.mortgages_held} "
            f"(${res.mortgages_held_balance:,.2f})\n"
            f"- Staff displaced: {res.staff_displaced:.0f}; recovery: "
            f"${res.recovery_total:,.2f}\n")

    policy_first = world.policy_history[0] if world.policy_history else (0, 0, 0, 0, 0)
    policy_last = world.policy_history[-1] if world.policy_history else (0, 0, 0, 0, 0)
    mort_rates_end = sorted(
        round(m.rate, 4) for m in world.housing.mortgages.values()
        if m.status == "active")
    lines = ["# Central Bank\n\n",
             "One central bank for the first entry only.  Policy rule, "
             "deposit insurance cap ($500), premium (0.10% of "
             "deposits/day), lender-of-last-resort terms, and "
             "resolution order are documented in "
             "world_sim/central_bank.py.\n\n",
             "## Policy rate\n\n",
             f"- Day 1: {policy_first[1]:.2%}; day {DAYS}: "
             f"{policy_last[1]:.2%}; government borrowing rate at end "
             f"(reported, not applied to any treasury): "
             f"{world.gov_borrowing_rate:.2%}\n",
             f"- Credit ratio at end: {policy_last[3]:.3f}; rent "
             f"inflation at end: {policy_last[4]:+.3f}\n",
             "- Binding effect: new commercial loan rates = base "
             "supply/demand rate + (policy - 0.03), clamped "
             "[0.03, 0.30], one-day lag (institutions hook).\n\n",
             "## Deposit insurance\n\n",
             f"- Fund at end: ${world.dif.fund:,.2f}; premiums: "
             f"${world.dif.premiums_total:,.2f}; payouts: "
             f"${world.dif.payouts_total:,.2f}; recoveries: "
             f"${world.dif.recoveries_total:,.2f}\n",
             f"- Resolutions: {len(world.resolutions)}; payouts paid: "
             f"${world.total_payouts:,.2f}; uninsured losses: "
             f"${world.total_uninsured:,.2f}\n\n",
             "## Banks at end\n\n", _bank_lines(world),
             "\n## Town credit\n\n"]
    for town in TOWNS:
        lines.append(
            f"- {town}: days without an operating bank in run: "
            f"{world.days_without_bank[town]}; mortgages issued "
            f"in run: {world.mortgages_issued_by_town[town]}\n")
    lines.append("\n## Active mortgage rates at end\n\n")
    lines.append("- " + (", ".join(f"{r:.2%}" for r in mort_rates_end)
                          if mort_rates_end else "none") + "\n")
    lines.append("\n## Central bank events\n\n")
    lines.append("".join(f"- {ev}\n" for ev in world.events) or "- none\n")
    lines.append("\n## Caveats\n\n"
                 "- Government borrowing rate is reported, not "
                 "applied: backbone governments do not borrow, so "
                 "applying it would invent a treasury transfer.\n"
                 "- Deposit insurance payouts are fund disbursements "
                 "recorded in this layer's ledger, not credits into "
                 "backbone family books (which would break family "
                 "book reconciliation); see world_sim/central_bank.py.\n"
                 "- Aggregate depositors are treated as $100 "
                 "depositors (the institutions members proxy), so "
                 "the uninsured amount is exactly family deposits "
                 "above the $500 cap.\n"
                 "- A bank failure in the run is resolved only if "
                 "the backbone actually fails a bank; failure, "
                 "payout up to the cap, uninsured loss, loan "
                 "transfer, and write-off are proved in tests with "
                 "a stressed bank if the run count is 0.\n")
    (VAULT / "Reports" / "CentralBank.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, capital "
                     f"${snap['capital']:,.0f}, policy "
                     f"{snap['policy']:.2%}, fund ${snap['fund']:,.2f}, "
                     f"CB loans ${snap['cb_loans']:,.2f}, banks "
                     f"{snap['banks']} operating, {snap['failed']} "
                     f"failed, resolutions {snap['resolutions']}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Central bank, deposit insurance, bank failure resolution\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / "
        f"the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal "
        "seam thinning 300 -> 100.\n"
        "- No bank failure, central bank rate change, deposit insurance "
        "payout, or resolution was scripted for a specific entity.\n\n"
        "## Central bank proof\n\n"
        f"- Policy rate: day 1 {policy_first[1]:.2%}, day {DAYS} "
        f"{policy_last[1]:.2%}; government borrowing rate at end "
        f"(reported, not applied): {world.gov_borrowing_rate:.2%}\n"
        f"- Deposit insurance fund at end: ${world.dif.fund:,.2f}; "
        f"premiums total: ${world.dif.premiums_total:,.2f}; payouts "
        f"total: ${world.dif.payouts_total:,.2f}; recoveries: "
        f"${world.dif.recoveries_total:,.2f}\n"
        f"- Central bank reserves at end: ${world.cb.reserves:,.2f}; "
        f"CB loans outstanding: ${world.cb.loans_outstanding:,.2f}; "
        f"interest accrued: ${world.cb.interest_accrued:,.2f}; "
        f"writeoffs: ${world.cb.writeoffs:,.2f}\n"
        f"- CB loans made in run (total lent): ${world.cb_loans_total:,.2f}\n"
        f"- Banks failed in run: {len(world.failed_banks)}; "
        f"resolutions: {len(world.resolutions)}; payouts paid: "
        f"${world.total_payouts:,.2f}; uninsured losses: "
        f"${world.total_uninsured:,.2f}\n"
        f"- Active mortgage rates at end: "
        + (", ".join(f"{r:.2%}" for r in mort_rates_end)
           if mort_rates_end else "none") + "\n"
        f"- Town credit — days without an operating bank in run: "
        + ", ".join(f"{t} {world.days_without_bank[t]}" for t in TOWNS)
        + "; mortgages issued in run: "
        + ", ".join(f"{t} {world.mortgages_issued_by_town[t]}" for t in TOWNS)
        + "\n"
        f"- Central bank events in run: {len(world.events)}\n\n"
        "## Banks at end\n\n" + _bank_lines(world) +
        "\n## Construction vs demographics run\n\n"
        f"- Construction end state: {ops} operations, construction "
        f"investment capital ${cw.capital:,.2f}, academia stage "
        f"{cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Demographics run (comparison): 137 operations, stage 4, "
        "capital $39,532.45, graduates 160.\n\n"
        "## Honest caveats\n\n"
        "- Government borrowing rate is reported, not applied to "
        "any government treasury (backbone governments do not "
        "borrow).\n"
        "- Deposit insurance payouts are fund disbursements in "
        "this layer's ledger, not credits into backbone family "
        "books (which would break family book reconciliation).\n"
        "- Aggregate depositors are treated as $100 depositors "
        "(institutions members proxy); uninsured loss is family "
        "deposits above the $500 cap.\n"
        "- A bank failure in the run is reported as its count "
        "above, not filled; failure/payout/transfer/write-off "
        "are proved in tests with a stressed bank if the run "
        "count is 0.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no "
        "second country, no hardcoded ethnic identities, family "
        "names, company names, or bank names.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia "
          f"{cw.academia_stage}, policy {policy_last[1]:.2%}, fund "
          f"${world.dif.fund:,.2f}, CB loans "
          f"${world.cb.loans_outstanding:,.2f}, failed "
          f"{len(world.failed_banks)}, resolutions "
          f"{len(world.resolutions)}, validate {passed}")


if __name__ == "__main__":
    run()
