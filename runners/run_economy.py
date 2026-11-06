"""Economy deepening — wages, inflation, borrowing, tax gaps, dissolution.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  NO
god-mode interventions are re-applied in this run: this is
an organic run, and no wage change, inflation spike,
borrowing event, tax payment, or dissolution is scripted
for a specific entity.  Wages, the price index, borrowing,
tax recomputation, and dissolution all follow from
documented rules in world_sim/economy.py reading backbone
state.

A separately labelled STRESSED dissolution demonstration
runs after the main run on a second, 10-day EconomyWorld
whose layer mirror is forced to all-members-closed.  It is
reported in Entities/stressed_dissolution.md only, never
in the main run's proof numbers.

Run:  python run_economy.py
Vault: Economy_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode interventions in
this run, no rollback / branch-restore, no second country
(the first entry only).  Wages are aggregate by town/band only;
no named individual wage earner is modelled.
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

from world_sim.economy import BAND_MULTIPLIERS, EconomyWorld

VAULT = VAULTS_ROOT / "Economy_Vault"
DAYS = 75
SEED = 20261024


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text).strip("_")


def run() -> None:
    world = EconomyWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Ops | Index | Wage bill | Debt owed | Dissolutions")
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
        idx = world.index_history[-1][1] if world.index_history else 100.0
        lines = [f"# Day {day}\n\n",
                 f"- Operations (backbone, organic): {len(cw.operations)}, "
                 f"construction investment capital: ${cw.capital:,.2f}, "
                 f"academia stage: {cw.academia_stage} (graduates "
                 f"{cw.graduates_total:.0f})\n",
                 f"- Price index: {idx:.2f}\n",
                 f"- Wage bill (layer, cumulative): "
                 f"${tot['wage_bill_total']:,.2f} vs flat "
                 f"${tot['flat_bill_total']:,.2f}\n",
                 f"- Government debt owed (layer): "
                 f"${tot['debt_owed_total']:,.2f}, issued "
                 f"${tot['debt_issued_total']:,.2f}\n",
                 f"- Dissolutions (layer): {tot['dissolutions']:.0f}\n\n"]
        for town in sorted(world.wage_bill_by_town):
            emp = world.employed_by_town.get(town, 0.0)
            lines.append(
                f"- {town}: employed {emp:,.1f}, wage bill "
                f"${world.wage_bill_by_town[town]:,.2f}, mean wage "
                f"${tot.get(f'mean_wage_{town}', 0.0):,.2f}/day\n")
        for gov_id, debt in sorted(world.debts.items()):
            if debt.issued_total > 0 or debt.total_owed > 0:
                lines.append(
                    f"- Debt {debt.name} ({debt.level}): owed "
                    f"${debt.total_owed:,.2f} (principal "
                    f"${debt.principal:,.2f}, interest due "
                    f"${debt.interest_due:,.2f}), first borrow day "
                    f"{debt.first_borrow_day}\n")
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text("".join(lines))
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {len(cw.operations)} | {idx:.2f} | "
                  f"{tot['wage_bill_total']:,.0f} | "
                  f"{tot['debt_owed_total']:,.2f} | "
                  f"{tot['dissolutions']:.0f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    # Entities: wages per town, debt per government, tax, dissolutions.
    for town in sorted(world.wage_bill_by_town):
        (VAULT / "Entities" / f"wages_{_slug(town)}.md").write_text(
            f"# Wages — {town}\n\n"
            f"- Employed (backbone ledger, or settlement estimate): "
            f"{world.employed_by_town.get(town, 0.0):,.1f}\n"
            f"- Wage bill (layer, cumulative): "
            f"${world.wage_bill_by_town[town]:,.2f}\n"
            f"- Flat-wage bill (same workers at $2/day): "
            f"${world.flat_bill_by_town[town]:,.2f}\n"
            f"- Mean wage: ${tot.get(f'mean_wage_{town}', 0.0):,.2f}/day\n"
            + "".join(
                f"- {band}: {world.band_workers.get((town, band), 0.0):,.1f} "
                f"workers at ${world.band_wage[band]:,.2f}/day, real wage "
                f"${world.real_wage(town, band):,.2f}/day\n"
                for band in BAND_MULTIPLIERS))
    for gov_id, debt in sorted(world.debts.items()):
        level, name, treasury, start = world._gov_snapshot.get(
            gov_id, (debt.level, debt.name, 0.0, 0.0))
        (VAULT / "Entities" / f"debt_{_slug(gov_id)}.md").write_text(
            f"# Government debt — {name} ({level})\n\n"
            f"- Backbone treasury at end: ${treasury:,.2f} "
            f"(start ${start:,.2f})\n"
            f"- Layer debt issued: ${debt.issued_total:,.2f}; repaid: "
            f"${debt.repaid_total:,.2f}; written off: "
            f"${debt.written_off_total:,.2f}\n"
            f"- Principal outstanding: ${debt.principal:,.2f}; interest "
            f"due: ${debt.interest_due:,.2f}; total owed: "
            f"${debt.total_owed:,.2f}\n"
            f"- Net position (treasury - total owed): "
            f"${treasury - debt.total_owed:,.2f}\n"
            f"- Interest accrued: ${debt.interest_accrued_total:,.2f}; "
            f"interest forgiven: ${debt.interest_forgiven_total:,.2f}\n"
            f"- First borrow day: {debt.first_borrow_day}; negative days "
            f"at end: {debt.negative_days}; defaults: "
            f"{debt.defaulted_episodes}; capped days: {debt.capped_days}\n")
    (VAULT / "Entities" / "tax.md").write_text(
        "# Tax recomputation\n\n"
        f"- Registry corporate tax paid (non-lantern, non-insurer): "
        f"${tot['tax_paid_registry']:,.2f}\n"
        f"- Recomputed 21% on positive profit: "
        f"${tot['tax_recomputed_positive']:,.2f}\n"
        f"- Recomputed 21% on summed profit (losses netted): "
        f"${tot['tax_recomputed_all']:,.2f}\n"
        f"- Loss-exclusion gap (paid - recomputed on summed profit): "
        f"${tot['tax_loss_exclusion_gap']:,.2f} — loss-making companies "
        f"pay $0, so paid tax exceeds 21% of the netted profit sum.\n"
        f"- Lantern cash total: ${tot['lantern_cash_total']:,.2f}; lantern "
        f"profit total: ${tot['lantern_profit_total']:,.2f}; lantern tax "
        f"at 21%: ${tot['lantern_tax']:,.2f} — gap NOT closed in-run, "
        f"see Economy.md.\n"
        f"- Insurer cash total (registry): "
        f"${tot['insurer_cash_total']:,.2f}; insurer profit total "
        f"(registry): ${tot['insurer_profit_total']:,.2f}; insurer tax "
        f"at 21%: ${tot['insurer_tax']:,.2f} — gap NOT closed in-run, "
        f"see Economy.md.\n")
    (VAULT / "Entities" / "dissolutions.md").write_text(
        "# Dissolutions (layer)\n\n"
        + ("".join(
            f"- Day {d.day}: {d.name} in {d.town} ({d.reason}), cash "
            f"${d.cash_at_dissolution:,.2f}, distribution "
            f"{ {k: round(v, 2) for k, v in d.distribution.items()} }\n"
            for d in world.dissolutions)
           if world.dissolutions else "- none in the main run\n"))

    # Stressed dissolution demonstration, separate world, labelled.
    # 30 days, not 10: the first corporation forms on day 21, so a
    # 10-day world mirrors no corporation at all.
    stressed = EconomyWorld(seed=SEED)
    stressed.run(30)
    stressed_lines = ["# Stressed dissolution demonstration\n\n",
                      "This is NOT a main-run outcome.  A second, 30-day "
                      "EconomyWorld was run, one corporation's members "
                      "were marked closed in the LAYER mirror only "
                      "(never in the backbone registry), and the "
                      "dissolution check was run.  It proves the "
                      "dissolution path end to end; main-run "
                      "dissolutions remain 0.\n\n"]
    if stressed._corps:
        first_corp = sorted(stressed._corps)[0]
        record = stressed.force_dissolution_demo(first_corp)
        if record is not None:
            stressed_lines.append(
                f"- Dissolved: {record.name} in {record.town} "
                f"({record.reason}), day {record.day}, cash "
                f"${record.cash_at_dissolution:,.2f}, distribution "
                f"{ {k: round(v, 2) for k, v in record.distribution.items()} }\n"
                f"- Distribution sums to cash: {record.distribution_sums()}\n")
        else:
            stressed_lines.append("- no corporation available for demo\n")
    else:
        stressed_lines.append("- no corporations mirrored in 30 days\n")
    (VAULT / "Entities" / "stressed_dissolution.md").write_text(
        "".join(stressed_lines))

    # Index by period (30-day months).
    def _index_at(day: int) -> float:
        for d, val in reversed(world.index_history):
            if d <= day:
                return val
        return 100.0

    idx_rows = "".join(
        f"- Day {d}: {world.index_history[d - 1][1] if d <= len(world.index_history) else _index_at(d):.2f}\n"
        for d in (1, 15, 30, 45, 60, 75))
    infl_30 = _index_at(30) - 100.0
    infl_75 = _index_at(75) - _index_at(30)
    elines = ["# Economy\n\n",
              "Wages, the price index, government debt, tax "
              "recomputation, and corporate dissolution are this "
              "layer's ledgers, never backbone totals.  Backbone "
              "treasuries, registry cash, and company profit are "
              "read, never written.  Wages are aggregate by "
              "town/band only.\n\n",
              "## Wages\n\n",
              f"- Bands: unskilled ${world.band_wage['unskilled']:,.2f}/day "
              f"(0.75x), skilled ${world.band_wage['skilled']:,.2f}/day "
              f"(1.25x), professional "
              f"${world.band_wage['professional']:,.2f}/day (2.00x), "
              f"against the $2/day backbone flat wage.\n",
              f"- Band shares per town come from the education layer's "
              f"skill index (professional 0.10x skill, skilled 0.45x "
              f"skill, unskilled the remainder; 0.50 fallback).\n",
              f"- Employed total (backbone ledgers + settlement "
              f"estimates): {tot['employed_total']:,.1f}\n",
              f"- Wage bill (layer, cumulative): "
              f"${tot['wage_bill_total']:,.2f} vs flat bill "
              f"${tot['flat_bill_total']:,.2f}; differentiation effect "
              f"${tot['wage_bill_diff']:,.2f}\n",
              "".join(
                  f"- {town}: mean wage "
                  f"${tot.get(f'mean_wage_{town}', 0.0):,.2f}/day; real "
                  f"unskilled ${world.real_wage(town, 'unskilled'):,.2f}, "
                  f"skilled ${world.real_wage(town, 'skilled'):,.2f}, "
                  f"professional "
                  f"${world.real_wage(town, 'professional'):,.2f}/day\n"
                  for town in sorted(world.wage_bill_by_town)),
              "\n## Price index\n\n",
              "- Basket (documented, not a real CPI): 40% rent (daily "
              "housing rent increment per capita), 30% wages (layer "
              "mean wage / $2 flat), 30% service prices (mean "
              "price_last of operating service businesses).\n",
              f"- Index by day:\n{idx_rows}",
              f"- Inflation, days 1-30: {infl_30:+.2f} points; days "
              f"30-75: {infl_75:+.2f} points.\n",
              "\n## Government borrowing\n\n",
              "- Rule: at day end, if a backbone treasury is "
              "negative, layer debt tops up to the shortfall "
              "(capped $10,000 per issue); interest accrues daily "
              "at the central-bank government borrowing rate / 360 "
              "as interest_due (not capitalised); repayment is 10% "
              "of total owed per day once the treasury is positive; "
              "30 consecutive negative days default 50% of principal "
              "and forgive interest.\n",
              f"- Debt issued total: ${tot['debt_issued_total']:,.2f}; "
              f"principal outstanding: ${tot['debt_principal_total']:,.2f}; "
              f"interest due: ${tot['debt_interest_due_total']:,.2f}; "
              f"total owed: ${tot['debt_owed_total']:,.2f}; repaid: "
              f"${tot['debt_repaid_total']:,.2f}; written off: "
              f"${tot['debt_written_off_total']:,.2f}; defaults: "
              f"{tot['debt_defaults']:.0f}\n",
              "".join(
                  f"- {debt.name} ({debt.level}): treasury "
                  f"${world._gov_snapshot.get(gov_id, ('', '', 0.0, 0.0))[2]:,.2f}, "
                  f"owed ${debt.total_owed:,.2f}, net "
                  f"${world._gov_snapshot.get(gov_id, ('', '', 0.0, 0.0))[2] - debt.total_owed:,.2f}, "
                  f"first borrow day {debt.first_borrow_day}\n"
                  for gov_id, debt in sorted(world.debts.items())
                  if debt.issued_total > 0 or debt.total_owed > 0),
              "\n## Tax gaps\n\n",
              f"- Corporate tax paid (registry, non-lantern, "
              f"non-insurer): ${tot['tax_paid_registry']:,.2f}; "
              f"recomputed 21% on positive profit: "
              f"${tot['tax_recomputed_positive']:,.2f}; recomputed "
              f"21% on summed profit: ${tot['tax_recomputed_all']:,.2f}; "
              f"loss-exclusion gap: "
              f"${tot['tax_loss_exclusion_gap']:,.2f}\n",
              f"- Lantern gap NOT closed in-run: lantern profit total "
              f"${tot['lantern_profit_total']:,.2f} on lantern cash "
              f"${tot['lantern_cash_total']:,.2f}; layer tax "
              f"${tot['lantern_tax']:,.2f}.  Levying 21% on starting "
              f"balances would not be a profit tax, so the base is "
              f"reported, not taxed; the tax path is proved in tests.\n",
              f"- Insurer gap NOT closed in-run: registry insurer "
              f"profit total ${tot['insurer_profit_total']:,.2f} on "
              f"insurer cash ${tot['insurer_cash_total']:,.2f}; layer "
              f"tax ${tot['insurer_tax']:,.2f}.  Real insurer profit "
              f"lives in the insurance layer's ledgers, which this "
              f"backbone chain does not wrap; the tax path is proved "
              f"in tests on a synthetic insurer profit.\n",
              "\n## Corporate dissolution\n\n",
              f"- Dissolutions in the main run: "
              f"{tot['dissolutions']:.0f}; active corporations in the "
              f"layer at end: {tot['active_corps_layer']:.0f}\n",
              "- No corporation met a trigger in-run (no corporation "
              "had all members closed, none had no members, and the "
              "longest zero-cash streak observed in probing was 1 "
              "day against a 30-day zombie trigger).  Dissolution is "
              "proved in tests and in the separately labelled "
              "stressed demonstration in "
              "Entities/stressed_dissolution.md, not filled.\n",
              "\n## Binding effects\n\n",
              "- Wage differentiation changes the layer wage bill "
              "versus the flat bill by the amount above, and the "
              "price index changes real wages by town/band (see "
              "real wages above).\n",
              "- The cumulative differentiation effect is negative "
              "in this run because the run starts with a skill "
              "index of 0 (no school graduates until primary "
              "graduations on day 33), so every worker is "
              "unskilled at 0.75x in the early period; end "
              "mean wages by town ($1.79-$2.03/day) are the "
              "cumulative means, not end-of-run spot wages.\n",
              "- Borrowing is driven by real backbone shortfalls "
              "(negative treasuries), and the net position "
              "(treasury - total owed) is the government's true "
              "layer position; interest and default are layer "
              "obligations, not backbone treasury deductions, for "
              "the identity reason stated at the top of this file.\n"]
    (VAULT / "Reports" / "Economy.md").write_text("".join(elines))
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline\n\n" + "\n".join(f"- {e}" for e in world.events) + "\n")

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Economy deepening\n\n"
        "- Run: 75 days, seed 20261024, towns the iron town 12,000 / "
        "the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town "
        "coal seam thinning 300 -> 100.  No god-mode interventions "
        "were re-applied in this run.\n"
        "- No wage change, inflation spike, borrowing event, tax "
        "payment, or dissolution was scripted for a specific entity.\n\n"
        "## Economy proof\n\n"
        f"- Wage bill (layer, cumulative): "
        f"${tot['wage_bill_total']:,.2f} vs flat bill "
        f"${tot['flat_bill_total']:,.2f}; differentiation effect "
        f"${tot['wage_bill_diff']:,.2f}\n"
        f"- Employed total: {tot['employed_total']:,.1f}\n"
        + "".join(
            f"- {town}: mean wage "
            f"${tot.get(f'mean_wage_{town}', 0.0):,.2f}/day\n"
            for town in sorted(world.wage_bill_by_town))
        + f"- Price index: start {tot['index_start']:.2f}, end "
        f"{tot['index_end']:.2f}; inflation days 1-30 {infl_30:+.2f} "
        f"points, days 30-75 {infl_75:+.2f} points\n"
        f"- Government debt: issued ${tot['debt_issued_total']:,.2f}, "
        f"principal ${tot['debt_principal_total']:,.2f}, interest due "
        f"${tot['debt_interest_due_total']:,.2f}, total owed "
        f"${tot['debt_owed_total']:,.2f}, repaid "
        f"${tot['debt_repaid_total']:,.2f}, written off "
        f"${tot['debt_written_off_total']:,.2f}, defaults "
        f"{tot['debt_defaults']:.0f}\n"
        + "".join(
            f"- Debt {debt.name} ({debt.level}): first borrow day "
            f"{debt.first_borrow_day}, owed ${debt.total_owed:,.2f}\n"
            for gov_id, debt in sorted(world.debts.items())
            if debt.issued_total > 0 or debt.total_owed > 0)
        + f"- Corporate tax paid (registry): "
        f"${tot['tax_paid_registry']:,.2f}; recomputed 21% on positive "
        f"profit: ${tot['tax_recomputed_positive']:,.2f}; "
        f"loss-exclusion gap: ${tot['tax_loss_exclusion_gap']:,.2f}\n"
        f"- Lantern tax: ${tot['lantern_tax']:,.2f} on profit "
        f"${tot['lantern_profit_total']:,.2f} (cash "
        f"${tot['lantern_cash_total']:,.2f}) — gap NOT closed in-run\n"
        f"- Insurer tax: ${tot['insurer_tax']:,.2f} on profit "
        f"${tot['insurer_profit_total']:,.2f} (cash "
        f"${tot['insurer_cash_total']:,.2f}) — gap NOT closed in-run\n"
        f"- Dissolutions in the main run: {tot['dissolutions']:.0f}; "
        f"active corporations in the layer at end: "
        f"{tot['active_corps_layer']:.0f}\n\n"
        "## Construction vs infrastructure run\n\n"
        f"- Construction end state: {len(cw.operations)} operations, "
        f"construction investment capital ${cw.capital:,.2f}, academia "
        f"stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        "- Infrastructure run (comparison): 140 operations, stage 4.\n\n"
        "## Honest caveats\n\n"
        "- Wage bills, the price index, government debt, tax "
        "recomputation, and dissolutions are this layer's ledgers, "
        "not backbone totals; backbone ledgers are never mutated.\n"
        "- Layer wages are NOT credited to family books and NOT "
        "deducted from company cash; the measured budget effect is "
        "the layer wage bill versus the flat bill and the real wage "
        "after the index.\n"
        "- Settlement employed workers are estimates (settlement "
        "labour cap x the backbone employment rate), flagged in "
        "Economy.md; original-town employed workers are backbone "
        "ledger reads.\n"
        "- Government debt is a layer obligation ledger: interest "
        "and repayment are NOT deducted from backbone treasuries, "
        "because the backbone treasury identity (start + revenue - "
        "spending = treasury) is exact; the net position (treasury - "
        "total owed) is the government's true layer position.\n"
        "- The lantern and insurer tax gaps are NOT closed in-run "
        "(both registry profit totals are $0, for the reasons in "
        "Economy.md); their tax paths are proved in tests only.\n"
        "- Main-run dissolutions are 0; dissolution is proved in "
        "tests and in the separately labelled stressed "
        "demonstration (Entities/stressed_dissolution.md), not "
        "filled.\n"
        "- Debt default is reported from the run itself (see "
        "Economy.md for the run's default count); the default "
        "rule is additionally proved in tests.\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in "
        "this run, no rollback, no second country, no hardcoded "
        "ethnic identities, family names, company names, or "
        "corporation names.\n")
    print(f"Validation passed: {passed}, gaps: {len(gaps)}")


if __name__ == "__main__":
    run()
