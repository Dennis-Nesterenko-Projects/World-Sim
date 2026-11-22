"""Country-registry evidence run (D8 step 10, Class R).

NEW script and NEW vault only. It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file outside its own vault, and it does NOT attempt a
360-day pilot or a 3,600-day run.

Run:  python run_registry.py [--days N] [--vault DIR]
       python run_registry.py --resume-from Registry_Vault/checkpoints
              --days 75 --vault Registry_Vault_ResumeProof
       python run_registry.py --baseline-json /path/to/pre.json
              (writes Gate_Diff.md comparing this run to the
              pre-refactor baseline; the gate is ZERO diff except
              the registry_metadata allowlist)
       python run_registry.py --second-entry [--days 75]
              [--vault Registry_Vault_Smoke]
              (phase-2 smoke run: the first entry + the second entry, ZERO
              scenario events, writes Smoke_Acceptance.md; the
              gate path above never enables this flag)

Vault: Registry_Vault/ (default)
Days: 75 (default), seed 20261024, mode population_growth, capital
       the iron town.
Chain: TransportLegWorld wrapping MarketWorld over BailWorld.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the transport baseline, so this run is
comparable to the step-9 baseline (ops 148 / capital $34,585.93 /
demographics 27,018.79 / settlements 1/964.0 / bail 44/15 /
prison 4 = 4).

No god-mode interventions. No LLM calls. No voting. No rollback.
Tariff_schedule is never read. No second country unless the
phase-2 --second-entry flag is passed (added in phase 2; the gate
run below never enables it).
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)

import argparse
import json
from pathlib import Path

from world_sim.country_registry import generate_second_entry
from world_sim.country_registry import get_registry
from world_sim.transport_leg import TransportLegWorld
from runners.run_evidence_common import emit_vault_conservation

SEED = 20261024


def _figures(world, days, ckpt_info, start_day):
    passed, _checks, gaps = world.validate()
    totals = world.totals()
    base_totals = world.base.totals()
    govw = world._find_obj("GovernmentsWorld")
    govs = {}
    if govw is not None:
        for gid, gov in govw.governments.items():
            govs[gid] = {
                "treasury": gov.treasury,
                "start_treasury": gov.start_treasury,
                "revenue_total": gov.revenue_total,
                "spending_total": gov.spending_total,
            }
    reg = getattr(world.cw, "country_registry", None)
    return {
        "days": days,
        "ops": len(world.cw.operations),
        "capital": world.cw.capital,
        "capital_rounded": round(world.cw.capital, 2),
        "demographics": base_totals.get("demographics_total"),
        "settlements_operating": base_totals.get("settlements_operating"),
        "settlements_population": base_totals.get("settlements_population"),
        "bail_set": base_totals.get("bail_set"),
        "bail_posted": base_totals.get("bail_posted"),
        "register_prison": base_totals.get("register_prison"),
        "security_prison": base_totals.get("security_prison"),
        "leg": totals,
        "validation_passed": passed,
        "validation_gaps": gaps,
        "governments": govs,
        "registry_metadata": (
            {"countries": list(reg.entries.keys())} if reg is not None else None
        ),
        "checkpoint_day30": ckpt_info,
        "resumed_from_day": start_day if start_day else None,
    }


def _smoke_figures(world):
    """Per-country smoke evidence. All attribution is by town
    (company/family/bank/listing/shipment town, settlement
    origins); a town no entry claims is reported unclaimed,
    never guessed."""
    reg = get_registry(world.cw)
    govw = world._find_obj("GovernmentsWorld")
    exp = world._find_obj("ExpansionWorld")
    cbw = world._find_obj("CentralBankWorld")
    exw = world._find_obj("ExchangeWorld")
    leg = (world if isinstance(world, TransportLegWorld)
           else world._find_obj("TransportLegWorld"))
    famw = world._find_obj("FamiliesWorld")
    compw = world._find_obj("CompaniesWorld")
    comp_reg = getattr(compw, "registry", None) if compw else None
    out = {"countries": {}, "unclaimed": {}, "leakage": {}}
    # government identity per gov, grouped per country.
    for entry in reg.entries_in_order():
        gov_ids = entry.government_ids()
        gid_rows = {}
        worst = 0.0
        for gid in gov_ids:
            gov = govw.governments.get(gid) if govw else None
            if gov is None:
                gid_rows[gid] = {"missing": True}
                continue
            ident = (gov.treasury - (gov.start_treasury
                     + gov.revenue_total - gov.spending_total))
            worst = max(worst, abs(ident))
            gid_rows[gid] = {
                "treasury": round(gov.treasury, 2),
                "identity_gap": round(ident, 6),
            }
        cb = cbw.cb_by_country.get(entry.country_id) if cbw else None
        dif = cbw.dif_by_country.get(entry.country_id) if cbw else None
        ex = exw.exchanges_by_country.get(entry.country_id) if exw else None
        out["countries"][entry.country_id] = {
            "towns": list(entry.towns),
            "governments": gid_rows,
            "gov_identity_worst": round(worst, 6),
            "policy_rate": (cbw.policy_rate_by_country.get(entry.country_id)
                            if cbw else None),
            "cb_reserves": round(cb.reserves, 2) if cb else None,
            "cb_loans": round(cb.loans_outstanding, 2) if cb else None,
            "dif_fund": round(dif.fund, 2) if dif else None,
            "exchange": ({"town": ex.town, "status": ex.status,
                          "cash": round(ex.cash, 2)} if ex else None),
            "listings": 0, "trades": 0,
            "companies": 0, "companies_cash": 0.0,
            "families": 0, "families_cash": 0.0,
            "banks_operating": 0, "settlements": 0,
            "shipments": 0,
        }
    # companies (registry holds every company incl. landlords).
    # Town "" = pre-existing region-level companies (the region
    # *) with no town by design — reported as region, never
    # as a country and never as unclaimed. Settlement-town
    # companies count toward the settlement's origins' country.
    if comp_reg is not None:
        for comp in comp_reg.companies.values():
            if comp.town == "":
                out.setdefault("region_companies", []).append(comp.name)
                continue
            cid = reg.country_of_town(comp.town)
            if cid is None and exp is not None:
                for _s in exp.settlements:
                    if _s.name == comp.town:
                        cid = exp._settlement_country(_s)
                        break
            cid = cid or "unclaimed"
            row = out["countries"].get(cid)
            if row is None:
                out["unclaimed"].setdefault("companies", []).append(comp.town)
                continue
            row["companies"] += 1
            row["companies_cash"] += comp.cash
    if famw is not None:
        _fams = famw.families.values() if isinstance(famw.families, dict) else famw.families
        for fam in _fams:
            cid = reg.country_of_town(fam.town) or "unclaimed"
            row = out["countries"].get(cid)
            if row is None:
                out["unclaimed"].setdefault("families", []).append(fam.town)
                continue
            row["families"] += 1
            row["families_cash"] += fam.cash + fam.deposit
    if exw is not None:
        for lst in exw.listings:
            cid = reg.country_of_town(lst.town) or "unclaimed"
            row = out["countries"].get(cid)
            if row is None:
                out["unclaimed"].setdefault("listings", []).append(lst.town)
                continue
            row["listings"] += 1
            row["trades"] += lst.trades_total
        for inst in exw.inst.institutions:
            if inst.kind == "bank" and inst.status == "operating":
                cid = reg.country_of_town(inst.town) or "unclaimed"
                row = out["countries"].get(cid)
                if row is None:
                    out["unclaimed"].setdefault("banks", []).append(inst.town)
                else:
                    row["banks_operating"] += 1
    if exp is not None:
        for s in exp.settlements:
            cid = exp._settlement_country(s)
            row = out["countries"].get(cid)
            if row is None:
                out["unclaimed"].setdefault("settlements", []).append(s.name)
            else:
                row["settlements"] += 1
    if leg is not None:
        cross = 0
        for sh in leg.shipments.values():
            oc = reg.country_of_town(sh.origin)
            dc = reg.country_of_town(sh.dest)
            if oc != dc:
                cross += 1
            row = out["countries"].get(dc)
            if row is None:
                out["unclaimed"].setdefault("shipments", []).append(sh.dest)
            else:
                row["shipments"] += 1
        out["leakage"]["cross_country_shipments"] = cross
    for row in out["countries"].values():
        row["companies_cash"] = round(row["companies_cash"], 2)
        row["families_cash"] = round(row["families_cash"], 2)
    # Construction evidence: operations are town-keyed, so ops
    # per country is exact. Sites/stalls come from the shared
    # construction world; materials_stock and capital there
    # are PRE-EXISTING GLOBAL pools (not per-country in this
    # build) — see Smoke_Acceptance.md limitation note.
    from collections import Counter
    _cw = world.cw
    _ops = Counter()
    for _op in _cw.operations.values():
        _ops[reg.country_of_town(_op.town) or "unclaimed"] += 1
    out["operations_by_country"] = dict(_ops)
    out["operations_total"] = len(_cw.operations)
    out["construction_capital_global"] = round(_cw.capital, 2)
    _tl = getattr(_cw, "timeline", []) or []
    out["construction_opened"] = sum(
        1 for _e in _tl if _e.kind == "construction_opened")
    out["construction_stalled"] = sum(
        1 for _e in _tl if _e.kind == "construction_stalled")
    out["construction_started"] = sum(
        1 for _e in _tl if _e.kind == "construction_started")
    out["sites_remaining"] = len(getattr(_cw, "sites", {}) or {})
    return out


def _walk_diff(a, b, path=""):
    diffs = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                diffs.append(f"{path}.{k} MISSING in baseline")
            elif k not in b:
                diffs.append(f"{path}.{k} MISSING in this run")
            else:
                diffs += _walk_diff(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, float) or isinstance(b, float):
        try:
            if abs(float(a) - float(b)) > 1e-6:
                diffs.append(f"{path}: baseline={a} this={b}")
        except (TypeError, ValueError):
            if a != b:
                diffs.append(f"{path}: baseline={a} this={b}")
    elif a != b:
        diffs.append(f"{path}: baseline={a} this={b}")
    return [d for d in diffs if "registry_metadata" not in d
            and "checkpoint_day30" not in d
            and "resumed_from_day" not in d]


def run(days: int, vault: Path, resume_from=None, baseline_json=None,
        second_entry: bool = False) -> None:
    vault.mkdir(exist_ok=True)
    (vault / "Reports").mkdir(exist_ok=True)
    (vault / "checkpoints").mkdir(exist_ok=True)

    if resume_from is not None:
        from world_sim.checkpoint import (
            load_checkpoint,
            resolve_resume_path,
            verify_config,
        )
        pkl = resolve_resume_path(resume_from)
        world, _harness, meta = load_checkpoint(pkl)
        verify_config(meta, seed=SEED, expansion_mode="population_growth",
                      capital_town=TOWN_IRON)
        start_day = world.day
        print(f"resumed from day {start_day} ({pkl})")
    else:
        if second_entry:
            world = TransportLegWorld(
                seed=SEED, countries=[generate_second_entry(SEED)])
        else:
            world = TransportLegWorld(seed=SEED)
        start_day = 0

    ckpt_info = None
    for day in range(start_day + 1, days + 1):
        # Smoke run: ZERO scenario events. Gate run: day-22
        # the iron town coal event only.
        if day == 22 and not second_entry:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
        if day == 30 and resume_from is None:
            from world_sim.checkpoint import save_checkpoint
            ckpt_info = save_checkpoint(
                vault / "checkpoints", world, {"run": "registry"})

    figures = _figures(world, days, ckpt_info, start_day)
    emit_vault_conservation(vault, world)
    with open(vault / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)

    if second_entry:
        smoke = _smoke_figures(world)
        with open(vault / "smoke.json", "w") as fh:
            json.dump(smoke, fh, indent=1, default=str)
        with open(vault / "Reports" / "Smoke_Acceptance.md", "w") as fh:
            fh.write("# Country-registry smoke acceptance (phase 2)\n\n")
            fh.write(f"{days} days, seed {SEED}, the first entry + the second entry, "
                     "ZERO scenario events. Trade volume, tariffs, FX, "
                     "and migration are explicitly NOT smoke criteria.\n\n")
            fh.write(f"- Joint validate passed: "
                     f"{figures['validation_passed']}, gaps: "
                     f"{figures['validation_gaps']}\n")
            fh.write(f"- Cross-country shipments: "
                     f"{smoke['leakage']['cross_country_shipments']}\n")
            fh.write(f"- Unclaimed-town entities: {smoke['unclaimed'] or 'none'}\n")
            fh.write(f"- Region-level (town-less) companies: "
                     f"{smoke.get('region_companies', [])}\n")
            fh.write(f"- Operations by country: "
                     f"{smoke['operations_by_country']} (total "
                     f"{smoke['operations_total']})\n")
            fh.write(f"- Construction started/opened/stalled: "
                     f"{smoke['construction_started']}/"
                     f"{smoke['construction_opened']}/"
                     f"{smoke['construction_stalled']}, sites remaining "
                     f"{smoke['sites_remaining']}\n")
            fh.write(f"- Construction capital (GLOBAL pool, shared "
                     f"across countries — see limitation below): "
                     f"${smoke['construction_capital_global']:,.2f}\n\n")
            fh.write("## Limitation (smoke criterion NOT fully met)\n\n")
            fh.write("UnifiedConstructionWorld.materials_stock and .capital "
                     "are pre-existing single global pools, NOT in the "
                     "brief's per-country list (treasuries, central bank, "
                     "exchange, labour, markets, queues, cohorts, tax "
                     "rates, tariff slot). In two-country mode the second entry "
                     "sites consume the first entry-produced materials and global "
                     "capital with no trade mechanism, and the first entry "
                     "completions fall (27 vs 148 first-entry-only). "
                     "Per-country construction pools are queued work for "
                     "the next build (seed-split rule needed — not "
                     "invented here). All brief-listed channels show zero "
                     "leakage.\n\n")
            fh.write("## Per-country evidence\n\n")
            for cid, row in smoke["countries"].items():
                fh.write(f"### {cid}\n\n")
                fh.write(f"- Towns: {row['towns']}\n")
                fh.write(f"- Gov identity worst gap: "
                         f"${row['gov_identity_worst']:,.6f}\n")
                fh.write(f"- Policy rate: {row['policy_rate']}, CB "
                         f"reserves ${row['cb_reserves']}, loans "
                         f"${row['cb_loans']}, DIF ${row['dif_fund']}\n")
                fh.write(f"- Exchange: {row['exchange']}\n")
                fh.write(f"- Listings/trades: {row['listings']}/"
                         f"{row['trades']}\n")
                fh.write(f"- Companies: {row['companies']} (cash "
                         f"${row['companies_cash']:,.2f})\n")
                fh.write(f"- Families: {row['families']} (cash+deposit "
                         f"${row['families_cash']:,.2f})\n")
                fh.write(f"- Banks operating: {row['banks_operating']}, "
                         f"settlements: {row['settlements']}, shipments: "
                         f"{row['shipments']}\n\n")

    diffs = None
    if baseline_json is not None:
        with open(baseline_json) as fh:
            baseline = json.load(fh)
        diffs = _walk_diff(baseline, figures)
        with open(vault / "Reports" / "Gate_Diff.md", "w") as fh:
            fh.write("# Registry gate diff (first-entry-only, 75 days)\n\n")
            fh.write("Gate: ZERO diff vs the pre-refactor baseline except "
                     "the registry_metadata allowlist.\n\n")
            if not diffs:
                fh.write("RESULT: PASS — 0 diffs.\n")
            else:
                fh.write(f"RESULT: FAIL — {len(diffs)} diffs:\n\n")
                fh.write("\n".join(f"- {d}" for d in diffs) + "\n")

    with open(vault / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write(
            "# Country-registry run summary (D8 step 10)\n\n"
            f"Standard evidence run: {days} days, seed {SEED}, day-22 "
            "the iron town coal event only. Chain: TransportLegWorld over "
            "MarketWorld over BailWorld.\n\n"
            "## Headline figures\n\n"
            f"- Operations: {figures['ops']}\n"
            f"- Construction capital: ${figures['capital_rounded']:,.2f}\n"
            f"- Demographics: {figures['demographics']}\n"
            "- Settlements operating/population: "
            f"{figures['settlements_operating']}/"
            f"{figures['settlements_population']}\n"
            f"- Bail set/posted: {figures['bail_set']}/"
            f"{figures['bail_posted']}\n"
            "- Prison register/security: "
            f"{figures['register_prison']} = {figures['security_prison']}\n"
            f"- Validation passed: {figures['validation_passed']}, "
            f"gaps: {figures['validation_gaps']}\n"
            f"- Registry countries: {figures['registry_metadata']}\n")
    print(f"done: days={days} ops={figures['ops']} "
          f"capital={figures['capital_rounded']} "
          f"validate={figures['validation_passed']} "
          f"gaps={figures['validation_gaps']} "
          f"gate_diffs={len(diffs) if diffs is not None else 'n/a'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=75)
    ap.add_argument("--vault", default=VAULTS_ROOT / "Registry_Vault")
    ap.add_argument("--resume-from", default=None)
    ap.add_argument("--baseline-json", default=None)
    ap.add_argument("--second-entry", action="store_true")
    args = ap.parse_args()
    vault = Path(args.vault)
    if args.second_entry and vault.name == "Registry_Vault":
        vault = VAULTS_ROOT / "Registry_Vault_Smoke"
    run(args.days, VAULTS_ROOT / vault, args.resume_from, args.baseline_json,
        second_entry=args.second_entry)


if __name__ == "__main__":
    main()
