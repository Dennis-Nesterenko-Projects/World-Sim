"""Wage-backbone completion (D8 step 2, Class R) -- 75-day run.

NEW script and NEW vault only.  It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file, and it does NOT attempt a 360-day pilot or a
3,600-day run (those are the main agent's sequencing, after
verification).

Run:  python run_wage_backbone.py
Vault: evidence/vaults/WageBackbone_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.
Chain: BailWorld -- the backbone chain itself, no wrapper:
EconomyWorld now owns the wage, publishes it on the shared
construction world, and every layer reads the operative blended
wage (one-day lag, uniform across layers).

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the wrapper-era wage run and the
fertility run, so the wage path here is comparable to both.
No god-mode interventions are re-applied.  No wage outcome is
scripted for a specific day: wages move only from the measured
construction-ledger free shares, by at most 1% per day toward a
target computed from those shares.

This is a CLASS R build: the figures INTENTIONALLY diverge from
the flat-wage bail baseline (136 ops, $44,469.96, 27,018.8,
1/964.0, bail 39/14, prison 3 = 3).  The gate is the attributed
diff (design §7), not exact-match -- exact-match is FORBIDDEN
as a criterion here.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import json

from world_sim.bail_prison import BailWorld
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "WageBackbone_Vault"
DAYS = 75
SEED = 20261024
TOWNS = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)


def run() -> None:
    world = BailWorld(seed=SEED)
    econ = world._find_obj("EconomyWorld")
    cw = econ.cw
    mig = world._find_obj("SettlementBackboneWorld")
    comp_layer = world._find_obj("CompaniesWorld")
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    print("Day | Pop | Ops | Capital | FreeSk | SkilledWage | WageBillDiff")
    for day in range(1, DAYS + 1):
        if day == 22:
            try:
                cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day. "
                "No closure is scripted; closures follow from the "
                "treasury-distress / merger rules.")
        world.step()
        tot = world.totals()
        etot_day = econ.totals()
        if day % 15 == 0 or day == DAYS:
            hist = econ.wage_history[-1]
            (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
                f"# Day {day}\n\n"
                f"- Operations (backbone): {len(cw.operations)}, construction "
                f"investment capital: ${cw.capital:,.2f}\n"
                f"- Demographics total: {tot['demo_pkg_total_population']:.1f}, "
                f"settlements operating: {tot['settlements_operating']:.0f}, "
                f"settlement population {tot['settlements_population']:.1f}\n"
                f"- Wage backbone: free skilled {hist['free_skilled_share']:.4f}, "
                f"free lab {hist['free_lab_share']:.4f}; operative bands unskilled "
                f"${hist['operative']['unskilled']:.4f}, skilled "
                f"${hist['operative']['skilled']:.4f}, professional "
                f"${hist['operative']['professional']:.4f}; operative blended "
                + ", ".join(f"{t} ${hist['operative_blended'].get(t, 0.0):.4f}"
                            for t in TOWNS)
                + f"; economy wage-bill total ${etot_day.get('wage_bill_total', 0.0):,.2f} "
                f"vs flat ${etot_day.get('flat_bill_total', 0.0):,.2f}\n")
            print(f"{day} | {tot['demo_pkg_total_population']:.1f} | "
                  f"{len(cw.operations)} | ${cw.capital:,.2f} | "
                  f"{hist['free_skilled_share']:.4f} | "
                  f"${hist['operative']['skilled']:.4f} | "
                  f"${etot_day.get('wage_bill_diff', 0.0):,.2f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("".join(f"- {g}\n" for g in gaps) if gaps else "- none\n") +
        "\n## Checks\n\n" + "".join(f"- {c}\n" for c in sorted(checks)))

    tot = world.totals()
    etot = econ.totals()
    hist = econ.wage_history
    first, last = hist[0], hist[-1]

    # Wage path series (every day, operative + next + blended).
    hist_lines = []
    for h in hist:
        hist_lines.append(
            f"- Day {h['day']}: free skilled {h['free_skilled_share']:.4f}, "
            f"free lab {h['free_lab_share']:.4f}; operative unskilled "
            f"${h['operative']['unskilled']:.4f}, skilled "
            f"${h['operative']['skilled']:.4f}, professional "
            f"${h['operative']['professional']:.4f}; operative blended "
            + ", ".join(f"{t} ${h['operative_blended'].get(t, 0.0):.4f}"
                        for t in TOWNS)
            + f"; next skilled ${h['next']['skilled']:.4f}\n")
    (VAULT / "Entities" / "wages.md").write_text(
        "# Wage backbone history (every day)\n\n"
        "Operative bands are national (one clearing rule, one band\n"
        "wage per band); operative blended is per town (skill-weighted\n"
        "mean of the bands, the economy's own band mix).  Day 1\n"
        "operative = base bands; each later day's operative = the\n"
        "previous day's next (uniform one-day lag, proved by the\n"
        "lag identity in the audit section).\n\n" + "".join(hist_lines))

    # Figures snapshot for the report / audit scripts.
    companies = comp_layer.registry.companies if comp_layer else {}
    comps = {}
    for cid, comp in companies.items():
        comps[cid] = {
            "name": comp.name, "town": comp.town, "kind": comp.kind,
            "cash": comp.cash, "revenue_total": comp.revenue_total,
            "wages_total": comp.wages_total, "taxes_total": comp.taxes_total,
            "profit_total": comp.profit_total,
            "tax_paid_total": comp.tax_paid_total,
            "workforce": getattr(comp, "workforce", 0.0),
            "staff": getattr(comp, "staff", 0.0),
            "status": comp.status,
        }
    settlement_media = []
    if mig is not None:
        for outlet in getattr(mig, "settlement_media", []):
            settlement_media.append({
                "town": outlet.town, "status": outlet.status,
                "formed_day": getattr(outlet, "formed_day", None),
                "wages_total": getattr(outlet, "wages_total", 0.0),
            })
    figures = {
        "days": DAYS, "seed": SEED,
        "operations": len(cw.operations), "capital": cw.capital,
        "capital_earned_total": cw.capital_earned_total,
        "capital_spent_total": cw.capital_spent_total,
        "demographics_total": tot["demo_pkg_total_population"],
        "settlements_operating": tot["settlements_operating"],
        "settlements_population": tot["settlements_population"],
        "bail_set": tot.get("bail_set"), "bail_posted": tot.get("bail_posted"),
        "bail_refunded": tot.get("bail_refunded"),
        "bail_forfeited": tot.get("bail_forfeited"),
        "bail_expired": tot.get("bail_expired"),
        "bail_escrow_held": tot.get("bail_escrow_held"),
        "prison_register": tot.get("register_prison"),
        "prison_security": tot.get("security_prison"),
        "validation_passed": passed, "validation_gaps": gaps,
        "economy_totals": {k: v for k, v in etot.items()
                           if "wage" in k or "band" in k or "flat" in k
                           or "employed" in k or "index" in k},
        "company_wages_total": sum(c["wages_total"] for c in comps.values()),
        "company_cash_total": sum(c["cash"] for c in comps.values()),
        "company_taxes_total": sum(c["taxes_total"] for c in comps.values()),
        "company_revenue_total": sum(c["revenue_total"] for c in comps.values()),
        "companies": comps,
        "settlement_media": settlement_media,
        "wage_history": hist,
    }
    (VAULT / "figures.json").write_text(json.dumps(figures, indent=2,
                                                   sort_keys=True))

    # Dispersion across towns (social panel requirement).
    def _disp(values):
        vals = list(values)
        mean = sum(vals) / len(vals) if vals else 0.0
        spread = (max(vals) - min(vals)) if vals else 0.0
        return mean, spread

    blend_end = [last["operative_blended"].get(t, 0.0) for t in TOWNS]
    blend_mean, blend_spread = _disp(blend_end)
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary -- Wage-backbone completion (D8 step 2)\n\n"
        "- Run: 75 days, seed 20261024, mode population_growth, capital the iron town, single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.\n"
        "- No wage outcome was scripted for a specific day.\n"
        "- CLASS R BUILD: figures intentionally diverge from the flat-wage bail baseline; the gate is the attributed diff, not exact-match.\n\n"
        "## Backbone end state\n\n"
        f"- Operations: {len(cw.operations)}, construction investment capital ${cw.capital:,.2f} (earned ${cw.capital_earned_total:,.2f}, spent ${cw.capital_spent_total:,.2f}).\n"
        f"- Demographics total: {tot['demo_pkg_total_population']:.1f}; expansion-ledger total: {tot['expansion_population_total']:.1f} (must be 27,000, separate ledger, never summed with demographics).\n"
        f"- Settlements operating: {tot['settlements_operating']:.0f}, settlement population {tot['settlements_population']:.1f}.\n"
        f"- Bail: set {tot.get('bail_set')}, posted {tot.get('bail_posted')}, refunded {tot.get('bail_refunded')}, forfeited {tot.get('bail_forfeited')}, expired {tot.get('bail_expired')}, escrow held ${tot.get('bail_escrow_held', 0.0):,.2f}.\n"
        f"- Prison register {tot.get('register_prison')} = security {tot.get('security_prison')} (gap 0 required).\n\n"
        "## Wage backbone\n\n"
        f"- Free skilled share: {first['free_skilled_share']:.4f} -> {last['free_skilled_share']:.4f}; free lab share: {first['free_lab_share']:.4f} -> {last['free_lab_share']:.4f}.\n"
        f"- Unskilled wage: ${first['operative']['unskilled']:.4f} -> ${last['operative']['unskilled']:.4f} (min ${min(h['operative']['unskilled'] for h in hist):.4f}, max ${max(h['operative']['unskilled'] for h in hist):.4f}).\n"
        f"- Skilled wage: ${first['operative']['skilled']:.4f} -> ${last['operative']['skilled']:.4f} (min ${min(h['operative']['skilled'] for h in hist):.4f}, max ${max(h['operative']['skilled'] for h in hist):.4f}).\n"
        f"- Professional wage: ${first['operative']['professional']:.4f} -> ${last['operative']['professional']:.4f} (min ${min(h['operative']['professional'] for h in hist):.4f}, max ${max(h['operative']['professional'] for h in hist):.4f}).\n"
        f"- Operative blended day 75: " + ", ".join(f"{t} ${last['operative_blended'].get(t, 0.0):.4f}" for t in TOWNS) +
        f" (mean ${blend_mean:.4f}, spread ${blend_spread:.4f}).\n"
        f"- Economy wage-bill total ${etot.get('wage_bill_total', 0.0):,.2f} vs flat-bill ${etot.get('flat_bill_total', 0.0):,.2f} (diff ${etot.get('wage_bill_diff', 0.0):,.2f}).\n"
        f"- Company wages total (all merged companies, clearing wage): ${figures['company_wages_total']:,.2f}; company cash total ${figures['company_cash_total']:,.2f}; company taxes total ${figures['company_taxes_total']:,.2f}.\n"
        f"- Settlement media outlets: {len(settlement_media)}; " +
        (", ".join(f"{o['town']} {o['status']} (formed day {o['formed_day']})" for o in settlement_media) if settlement_media else "none formed") + ".\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)}\n"
        "- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.\n")


if __name__ == "__main__":
    run()
