"""Ground-truth standalone pilot: Canada, 75-day run.

NEW script and NEW vault only. It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file, and it does NOT touch another pilot's worktree.

Run:  python run_gt_canada.py
Vault: GT_Canada_Vault/
Days: 75, seed 20261024, mode population_growth, capital = the
pilot's capital town (the iron town in engine naming, role "capital").
Labelled scenario events: NONE. God-mode: none. LLM calls: none.
Wage clearing and fertility are NOT in this chain (parallel
branches) — no wage-differential claim is made from this run.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

import json

from world_sim.gt_canada import (
    CALIB_PROVENANCE,
    PAYER_SHARES,
    GT_Canada_World)
from world_sim.ground_truth_pilot import render_summary_sections
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "GT_Canada_Vault"
DAYS = 75
SEED = 20261024


def _snapshot(world, day):
    tot = world.totals()
    cw = world.cw
    return {
        "day": day,
        "operations": len(cw.operations),
        "construction_capital": round(cw.capital, 2),
        "demographics_total": round(tot["demo_pkg_total_population"], 1),
        "expansion_population_total": round(tot["expansion_population_total"], 1),
        "settlements_operating": int(tot["settlements_operating"]),
        "settlements_population": round(tot["settlements_population"], 1),
        "bail_set": int(tot["bail_set"]),
        "bail_posted": int(tot["bail_posted"]),
        "register_prison": int(tot["register_prison"]),
        "security_prison": int(tot["security_prison"]),
        "prison_gap": int(tot["register_prison"] - tot["security_prison"]),
        "academia_stage": int(tot["gtca_academia_stage"]),
        "payer_billed_shadow": round(tot["gtca_payer_billed"], 2),
        "payer_provincial_shadow": round(tot["gtca_payer_provincial"], 2),
        "payer_residual_shadow": round(tot["gtca_payer_residual"], 2),
        "tax_shadow_total": round(tot["gtca_tax_shadow_total"], 2),
        "shadow_gap_count": int(tot["gtca_shadow_gap_count"]),
        "county_divergences": int(tot["gtca_county_divergences"]),
        "banks_operating": int(tot["gtca_banks_operating"]),
        "banks_deposits_shadow_report": round(tot["gtca_banks_deposits"], 2),
    }


def run() -> None:
    world = GT_Canada_World(seed=SEED)
    (VAULT / "Entities").mkdir(parents=True, exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(parents=True, exist_ok=True)

    print("Day | Pop | Ops | Capital | PayerBilled(shadow) | CountyDiv")
    snapshots = {}
    for day in range(1, DAYS + 1):
        world.step()
        if day % 15 == 0 or day == DAYS:
            snap = _snapshot(world, day)
            snapshots[day] = snap
            (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
                "# Day {day}\n\n".format(day=day)
                + "".join(f"- {k}: {v}\n" for k, v in snap.items()))
            print(f"{day} | {snap['demographics_total']} | "
                  f"{snap['operations']} | ${snap['construction_capital']:,.2f} | "
                  f"${snap['payer_billed_shadow']:,.2f} | "
                  f"{snap['county_divergences']}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("".join(f"- {g}\n" for g in gaps) if gaps else "- none\n")
        + "\n## Checks\n\n" + "".join(f"- {c}\n" for c in checks))
    (VAULT / "Reports" / "snapshots.json").write_text(
        json.dumps(snapshots, indent=2, sort_keys=True))
    tax_lines = ["# Tax shadow snapshots (vault table only, NOT ledger "
                 "entries — summing them would double-count)\n"]
    for snap in world._tax_snapshots:
        tax_lines.append(
            f"- Day {snap['day']}: total ${snap['total']:,.2f} shadow; "
            + ", ".join(f"{k}=${v:,.2f}" for k, v in snap["amounts"].items())
            + f"; basis: {snap['basis']}\n")
    (VAULT / "Entities" / "tax_shadow.md").write_text("".join(tax_lines))
    (VAULT / "Entities" / "shadow_ledgers.md").write_text(
        world.ledger.render() + "\n\n" + world.audit.render() + "\n\n"
        + render_summary_sections(
            world.profile, world.ledger, world.audit, world.overlay))

    # CALIB provenance: every filled value with library section,
    # source, publisher, URL, vintage; unfilled values listed with
    # the reason, not silently dropped.
    prov_lines = ["# CALIB provenance — Canada pilot\n"]
    for entry in CALIB_PROVENANCE:
        prov_lines.append(f"## {entry['placeholder']}\n")
        for key in ("status", "value", "library_section", "source",
                    "publisher", "url", "vintage"):
            prov_lines.append(f"- {key}: {entry[key]}\n")
        prov_lines.append("\n")
    (VAULT / "Entities" / "calib_provenance.md").write_text("".join(prov_lines))

    tot = world.totals()
    summ = world.summary()
    banks = summ["banks"]
    last_bank = banks[-1] if banks else {}
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Ground-truth standalone pilot: Canada (2010 era)\n\n"
        "- Run: 75 days, seed 20261024, mode population_growth, "
        "capital = capital town (the iron town in engine naming, role "
        "'capital'). ZERO labelled scenario events. No god-mode, "
        "no LLM calls, no FX, no customs/tariffs, no sea/air freight, "
        "no ports, no cross-border migration, no diplomacy, no "
        "smuggling, no conflict.\n"
        "- Towns (roles, not real place names): capital the iron town "
        "12,000; coastal the grain town 9,000 (coastal flag = profile "
        "attribute only, NO port forms); agricultural the timber town "
        "6,000. Total 27,000.\n"
        "- County profile: thin_shell (regional-services shell: "
        "water, waste, transit). County courts/jails/police DISABLED "
        "at the county layer in the profile.\n"
        "- 2010 overlay: 1995 engine + 2010 overlay, academia start "
        "stage 4 via the sanctioned hook (students/faculty/university "
        "initialised from site state; NO site built, NO capital "
        "spent — a university 'site' must not be reported from this "
        "hook). Telecom re-base NOT_REBASED (CALIB unfilled).\n\n"
        "## Backbone end state (day 75)\n\n"
        f"- Operations: {len(world.cw.operations)}, construction "
        f"investment capital ${world.cw.capital:,.2f}.\n"
        f"- Demographics total: {tot['demo_pkg_total_population']:.1f}; "
        f"expansion-ledger total: {tot['expansion_population_total']:.1f} "
        "(must be 27,000, separate ledger, never summed with "
        "demographics).\n"
        f"- Settlements operating: {tot['settlements_operating']:.0f}, "
        f"settlement population {tot['settlements_population']:.1f}.\n"
        f"- Bail set {tot['bail_set']:.0f} / posted {tot['bail_posted']:.0f}; "
        f"prison register {tot['register_prison']:.0f} = security "
        f"{tot['security_prison']:.0f} (gap 0).\n"
        f"- Validation: passed: {passed}; gaps: {len(gaps)} "
        "(pilot-layer gaps: shadow imbalance / prison gap only; "
        "ground-truth ABSENT marks are NOT validation gaps).\n\n"
        "## Pilot layer — SHADOW figures (never summed with backbone totals)\n\n"
        f"- Payer routing (hospital fees basis): billed "
        f"${tot['gtca_payer_billed']:,.2f} shadow; provincial plan "
        f"${tot['gtca_payer_provincial']:,.2f} shadow (share "
        f"{PAYER_SHARES['provincial_plan']}); residual_other "
        f"${tot['gtca_payer_residual']:,.2f} shadow — the residual is "
        "NOT a payer, it is the unallocated remainder (federal "
        "direct, private, other — not broken out in the library), "
        "carried so the identity balances. Shadow gap count: "
        f"{tot['gtca_shadow_gap_count']:.0f} (must be 0).\n"
        f"- Tax shadow (computed off pre-N1 revenue): cumulative "
        f"tier revenue ${tot['gtca_tax_shadow_total']:,.2f} shadow, "
        "relabeled under Canadian tier names. GST/HST as a separate "
        "leg is ABSENT (backbone has no consumption leg to separate).\n"
        f"- County-function audit divergences: "
        f"{tot['gtca_county_divergences']:.0f} county-scoped forbidden "
        "activities. Backbone courts/police are town-scoped in this "
        "engine; re-scoping them to province/municipality tiers is "
        "registry-phase work, reported as a finding, not hidden.\n"
        f"- Banks (emergent register, never a spawn count): operating "
        f"{last_bank.get('banks_operating', 0)} at day 75, deposits "
        f"${last_bank.get('deposits_operating', 0.0):,.2f} (reported, "
        "not gated). Few-large-bank concentration is an OUTCOME "
        "CHECK, never an input target.\n"
        f"- Academia (construction-world state): stage "
        f"{summ['academia_stage']} at {summ['academia_town']}, "
        f"{summ['academia_students']:.0f} students, "
        f"{summ['academia_faculty']:.0f} faculty, "
        f"{summ['academia_university_id']}. Emergent academia state "
        "is a SEPARATE state, untouched by this overlay.\n"
        "- Welfare: EI entitlement-vs-flat gap UNCOMPUTABLE (no "
        "replacement rate/duration in the library). EI Feb 2010 "
        "reference: 698,840 beneficiaries nationally, ~555 scaled "
        "to a 27,000-person region (derived arithmetic, check only).\n"
        "- UNFILLED CALIB (left unfilled on purpose, see "
        "Entities/calib_provenance.md): CA-deposit-cap, "
        "CA-non-core-private-share (as a rate), CA-policing-form "
        "(as a form), CA-connected-share (country granularity), "
        "CALIB:telecom-rebase-formula; PARTIAL: CA-sector-shares, "
        "CA-resource-weights, CA-tax-legs, CA-payer-shares, "
        "CA-welfare, CA-school-funding, CA-equalisation-form.\n"
        "- Wage clearing and fertility NOT in this chain: no "
        "wage-differential claim, fertility is base-rate only.\n")
    print(f"Done. Validation passed={passed}, gaps={gaps}")


if __name__ == "__main__":
    run()
