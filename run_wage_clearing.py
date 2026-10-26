"""Labour-market wage clearing -- 75-day run (think-tank item 1).

NEW script and NEW vault only.  It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file, and it does NOT attempt a 360-day pilot or a
3,600-day run (those are the main agent's sequencing, after
verification).

Run:  python run_wage_clearing.py
Vault: WageClearing_Vault/
Days:  75, seed 20261024, mode population_growth, capital Ironbridge.

ONE labelled run-scenario event only: day-22 Ironbridge coal seam
thinning 300 -> 100, as in previous runs.  No god-mode interventions
are re-applied.  No wage outcome is scripted for a specific day:
wages move only from the measured construction-ledger free shares,
by at most 1% per day toward a target computed from those shares.
"""

from __future__ import annotations

from pathlib import Path

from vespera.wage_clearing import WageClearingWorld

ROOT = Path(__file__).resolve().parent
VAULT = ROOT / "WageClearing_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = WageClearingWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Pop | Ops | Capital | FreeSk | SkilledWage | WageBillDiff")
    for day in range(1, DAYS + 1):
        if day == 22:
            try:
                world.cw.towns["Ironbridge"].resources["coal"] = 100
            except Exception as exc:
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): Ironbridge coal potential 300 -> 100/day. "
                "No closure is scripted; closures follow from the "
                "treasury-distress / merger rules.")
        world.step()
        tot = world.totals()
        h = world.history[-1]
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations (backbone): {len(cw.operations)}, construction "
            f"investment capital: ${cw.capital:,.2f}\n"
            f"- Demographics total: {tot['demo_pkg_total_population']:.1f}, "
            f"settlements operating: {tot['settlements_operating']:.0f}, "
            f"settlement population {tot['settlements_population']:.1f}\n"
            f"- Wage clearing: free skilled {h.free_skilled_share:.4f}, "
            f"free lab {h.free_lab_share:.4f}; bands unskilled "
            f"${h.wage_unskilled:.4f}, skilled ${h.wage_skilled:.4f}, "
            f"professional ${h.wage_professional:.4f}; wage-bill "
            f"cumulative ${h.wage_bill_cumulative:,.2f} vs flat "
            f"${h.flat_bill_cumulative:,.2f} (diff "
            f"${h.wage_bill_diff:,.2f})\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {tot['demo_pkg_total_population']:.1f} | "
                  f"{len(cw.operations)} | ${cw.capital:,.2f} | "
                  f"{h.free_skilled_share:.4f} | ${h.wage_skilled:.4f} | "
                  f"${h.wage_bill_diff:,.2f}")

    passed, checks, gaps = world.validate()
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    tot = world.totals()
    s = world.wage_summary()
    hist_lines = []
    for h in world.history:
        hist_lines.append(
            f"- Day {h.day}: free skilled {h.free_skilled_share:.4f}, "
            f"free lab {h.free_lab_share:.4f}; unskilled "
            f"${h.wage_unskilled:.4f}, skilled ${h.wage_skilled:.4f}, "
            f"professional ${h.wage_professional:.4f}; wage-bill diff "
            f"${h.wage_bill_diff:,.2f}\n")
    (VAULT / "Entities" / "wages.md").write_text(
        "# Wage clearing history (every day)\n\n" + "".join(hist_lines))

    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Labour-market wage clearing\n\n"
        "- Run: 75 days, seed 20261024, mode population_growth, capital Ironbridge, single country Valdris only.\n"
        "- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.\n"
        "- No wage outcome was scripted for a specific day.\n\n"
        "## Backbone end state\n\n"
        f"- Operations: {len(cw.operations)}, construction investment capital ${cw.capital:,.2f}.\n"
        f"- Demographics total: {tot['demo_pkg_total_population']:.1f}; expansion-ledger total: {tot['expansion_population_total']:.1f} (must be 27,000, separate ledger, never summed with demographics).\n"
        f"- Settlements operating: {tot['settlements_operating']:.0f}, settlement population {tot['settlements_population']:.1f}.\n\n"
        "## Wage clearing\n\n"
        f"- Free skilled share: {s['free_skilled_start']:.4f} -> {s['free_skilled_end']:.4f}; free lab share: {s['free_lab_start']:.4f} -> {s['free_lab_end']:.4f}.\n"
        f"- Unskilled wage: ${s['wage_unskilled_start']:.4f} -> ${s['wage_unskilled_end']:.4f} (min ${s['wage_unskilled_min']:.4f}, max ${s['wage_unskilled_max']:.4f}).\n"
        f"- Skilled wage: ${s['wage_skilled_start']:.4f} -> ${s['wage_skilled_end']:.4f} (min ${s['wage_skilled_min']:.4f}, max ${s['wage_skilled_max']:.4f}).\n"
        f"- Professional wage: ${s['wage_professional_start']:.4f} -> ${s['wage_professional_end']:.4f} (min ${s['wage_professional_min']:.4f}, max ${s['wage_professional_max']:.4f}).\n"
        f"- Wage-bill cumulative ${s['wage_bill_cumulative']:,.2f} vs flat-bill ${s['flat_bill_cumulative']:,.2f} (diff ${s['wage_bill_diff']:,.2f}).\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.\n")

    (VAULT / "Reports" / "WageClearing.md").write_text(
        "# Labour-market wage clearing -- design, results, and what was NOT built\n\n"
        "Full design is in the header of vespera/wage_clearing.py; every day's signal and wage is in Entities/wages.md.\n\n"
        "## How a wage moves\n\n"
        "- Signal (measured daily, after the base step): pool-weighted free skilled and free lab shares from the construction ledgers of the three backbone towns. Settlements have no construction ledgers and are excluded, stated in the module header.\n"
        "- Target = base band wage x (1 + 0.60 x (0.75 - free_share)), clipped to [0.60, 1.60] x base. Skilled and professional use the skilled signal; unskilled uses the lab signal. Base bands are the economy's own: unskilled $1.50, skilled $2.50, professional $4.00.\n"
        "- The clearing wage moves toward its target by at most 1% of the current wage per day, rounded to 4dp.\n"
        "- Effect channel: EconomyWorld.band_wage, which the base step reads daily for its wage bill, price-index wage component, real wage, and (via the bail self-post limit) bail posting capacity. The write happens after today's base step, so it takes effect in tomorrow's bill -- a one-day lag, stated.\n\n"
        "## Limits and gaps, stated plainly\n\n"
        "- Company and service wage bills in layers that read WAGE_PER_DAY = 2.00 as a module constant still use $2.00. A wrapper cannot move a constant without editing those modules. Making clearing reach company wage bills is a future BACKBONE change (replace WAGE_PER_DAY reads with the economy band wage or a wage service); it is not faked here.\n"
        "- The 0.75 neutral free share is a documented clearing reference constant, not a measured quantity. The wage itself is never preset: it is computed daily from the measured free share.\n"
        "- No named workers, no scripted wage outcome, no preset wage list.\n")


if __name__ == "__main__":
    run()
