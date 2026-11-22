"""Grievance-truth audit (D8 step 4, Class R) -- 75-day run.

NEW script and NEW vault only. Does NOT overwrite any existing vault or
run_*.py, does NOT touch LongRun10Year_Vault/ or any checkpoint file.

Run:  python run_grievance.py
Vault: Grievance_Vault/
Days:  75, seed 20261024, mode population_growth, capital the iron town.
Chain: BailWorld -- the backbone chain itself, no wrapper: the
audit lives in the reader/fallback code of the existing layers, not
in a wrapper layer.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the trust run, so this run is comparable
to the trust baseline (ops 145, capital $45,336.72, demographics
27,018.8, settlements 1/964.0, bail 40/15, prison 5 = 5, validation
passed, gaps 0).

This is a CLASS R build: figures INTENTIONALLY diverge from the
trust baseline where the audit mechanism moves them (settlement
grievance 0.51 -> measured, traits radicalisation/fear for the
settlement town). The gate is the attributed diff, not exact-match
-- exact-match is FORBIDDEN as a criterion here, except for
backbone-town grievance and backbone figures the audit must not
move (see Reports/Attribution.md).

No god-mode interventions. No LLM calls. No voting. No rollback.
Media audience choice (D8 step 5) is NOT built here; the media
reader already points at GovernmentsWorld.town_grievance, the
audited single truth, and this script only records that.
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
from world_sim.governments import trust_state
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Grievance_Vault"
DAYS = 75
SEED = 20261024
TOWNS = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)


def grievance_snapshot(world, govw, integ, mig, traits, sec):
    """All readers, on the operative vintage, plus day-end current."""
    cw = world.cw
    snap = {"backbone_towns": {}, "settlements": {}}
    for town in TOWNS:
        snap["backbone_towns"][town] = {
            "gov": round(govw.town_grievance(town), 4),
            "cw": round(cw.town_grievance(town), 4),
        }
    mig_cur = dict(getattr(mig, "settlement_grievance_by_town", {}) or {})
    mig_prev = dict(getattr(mig, "settlement_grievance_prev_by_town", {}) or {})
    int_d = dict(getattr(integ, "settlement_grievance_by_town", {}) or {})
    int_fb = dict(getattr(integ, "settlement_grievance_fallback_used", {}) or {})
    tr_d = {getattr(tr, "town", None): round(float(getattr(tr, "grievance", 0.0)), 4)
            for tr in (getattr(traits, "traits", {}) or {}).values()}
    hook = dict(getattr(sec, "settlement_grievance_by_town", {}) or {})
    # Settlements only: int_d also carries backbone towns (via gov),
    # which belong in backbone_towns above, not here.
    for name in sorted((set(mig_cur) | set(mig_prev) | set(int_d)) - set(TOWNS)):
        snap["settlements"][name] = {
            # Operative vintage: what inward readers used on this step.
            "migration_prev": round(mig_prev.get(name, 0.0), 4),
            "integration_passthrough": round(int_d.get(name, 0.0), 4),
            "traits_stored": tr_d.get(name),
            "integration_fallback": bool(int_fb.get(name, False)),
            # Day-end current: next day's operative vintage.
            "migration_current": round(mig_cur.get(name, 0.0), 4),
            "security_hook": round(hook.get(name, 0.0), 4),
        }
    return snap


def decomposition(world, govw):
    """G0: backbone grievance broken into its formula components."""
    cw = world.cw
    out = {}
    for town in TOWNS:
        food_demand = cw.final_demand(town, "food")
        food_unmet = max(0.0, food_demand - cw.local_supply(town, "food"))
        food_share = (food_unmet / food_demand) if food_demand else 0.0
        displaced = sum(g.size for g in cw.displaced if g.location == town)
        disp_share = displaced / max(1.0, cw.towns[town].population)
        app_griev = max([v[0] for k, v in cw.applicant_grievance.items()
                         if k[0] == town] or [0.0])
        grid = cw.grid_state.get(town, {})
        short_share = 0.0
        if grid.get("demand", 0.0) > 0:
            short_share = grid["shortfall"] / grid["demand"]
        out[town] = {
            "food_share_x0.5": round(food_share * 0.5, 4),
            "displaced_share_x0.3": round(disp_share * 0.3, 4),
            "constant": 0.10,
            "applicant_x0.2": round(app_griev * 0.2, 4),
            "grid_short_x0.3": round(short_share * 0.3, 4),
            "cw_total": round(cw.town_grievance(town), 4),
            "tax_effect": 0.055,
            "subsidy_effect": -0.10 if govw.subsidy_active else 0.0,
            "gov_total": round(govw.town_grievance(town), 4),
        }
    return out


def fallback_flags(world):
    out = {}
    for name in ("HealthWorld", "EmergencyWorld", "ReligionCultureWorld",
                 "PopulationTraitsWorld", "ExpansionWorld",
                 "SecurityForcesWorld", "CorruptionWorld", "MediaWorld"):
        obj = world._find_obj(name)
        if obj is None:
            out[name] = None
            continue
        out[name] = {
            "fallback_used": bool(getattr(obj, "grievance_fallback_used", False)),
            "fallback_towns": list(getattr(obj, "grievance_fallback_towns", []) or []),
        }
    corr = world._find_obj("CorruptionWorld")
    if corr is not None:
        out["CorruptionWorld"]["trust_fallback_used"] = bool(
            getattr(corr, "trust_fallback_used", False))
    fert = None  # FertilityWorld is a parallel branch, not in this chain.
    out["FertilityWorld_in_chain"] = fert is not None
    return out


def main():
    world = BailWorld(seed=20261024)
    cw = world.cw
    govw = world._find_obj("GovernmentsWorld")
    integ = world._find_obj("IntegrationWorld")
    mig = world._find_obj("SettlementBackboneWorld")
    traits = world._find_obj("PopulationTraitsWorld")
    sec = world._find_obj("SecurityForcesWorld")
    corr = world._find_obj("CorruptionWorld")
    media = world._find_obj("MediaWorld")
    snapshots = {}
    for day in range(1, DAYS + 1):
        if day == 22:
            try:
                cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:
                print(f"Day {day}: labelled coal event skipped: {exc}")
        world.step()
        if day % 15 == 0 or day == DAYS:
            snapshots[day] = grievance_snapshot(
                world, govw, integ, mig, traits, sec)
    valid, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    tot = world.totals()
    trust_snap = {}
    for gid, gov in govw.governments.items():
        trust_snap[gid] = {
            "trust": round(gov.trust, 4),
            "state": trust_state(gov, govw.day),
            "sanction_day": getattr(gov, "trust_sanction_day", None),
            "scar_cap": getattr(gov, "trust_scar_cap", None),
            "clean_days": getattr(gov, "trust_clean_days", 0),
        }
    figures = {
        "totals": tot,
        "ops": len(cw.operations),
        "capital": round(cw.capital, 2),
        "demographics": round(tot.get("demo_pkg_total_population", 0.0), 1),
        "settlements_operating": round(tot.get("settlements_operating", 0.0), 0),
        "settlements_population": round(tot.get("settlements_population", 0.0), 1),
        "bail_set": round(tot.get("bail_set", 0.0), 0),
        "bail_posted": round(tot.get("bail_posted", 0.0), 0),
        "prison_register": round(tot.get("register_prison", 0.0), 0),
        "prison_security": round(tot.get("security_prison", 0.0), 0),
        "validate": valid,
        "gaps": gaps,
        "grievance_snapshots": snapshots,
        "grievance_day75": snapshots[DAYS],
        "decomposition_day75": decomposition(world, govw),
        "fallback_flags_day75": fallback_flags(world),
        "trust_day75": trust_snap,
        "convictions": [
            {"kind": "standalone", "day": d.convicted_day, "town": d.town,
             "authority_id": d.authority_id, "holder": d.holder_name,
             "fine_paid": d.fine_paid, "fine_unpaid": d.fine_unpaid}
            for d in corr.decisions if d.status == "convicted"],
        "settlement_convictions": [
            {"kind": "settlement", "day": d.convicted_day, "town": d.town,
             "authority_id": d.authority_id, "holder": d.holder_name,
             "fine_paid": d.fine_paid, "fine_unpaid": d.fine_unpaid}
            for d in mig.settlement_corruption if d.status == "convicted"],
        "media_spread_events": getattr(media, "spread_events", None),
        "media_spread_total": round(getattr(media, "spread_grievance_total", 0.0), 4),
        "traits_settlement": {
            name: {"fear": round(float(getattr(tr, "fear", 0.0)), 4),
                   "radicalisation": round(float(
                       getattr(tr, "radicalisation_pressure", 0.0)), 4),
                   "grievance": round(float(getattr(tr, "grievance", 0.0)), 4)}
            for name, tr in (getattr(traits, "traits", {}) or {}).items()
            if name not in TOWNS},
    }
    (VAULT / "Reports").mkdir(parents=True, exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(parents=True, exist_ok=True)
    (VAULT / "figures.json").write_text(
        json.dumps(figures, indent=1, sort_keys=True, default=str))
    for day, snap in snapshots.items():
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n- Operations (backbone): {figures['ops']}, "
            f"capital: ${figures['capital']:,.2f}\n"
            f"- Grievance day {day}: {json.dumps(snap, sort_keys=True)}\n")
    print(f"ops={figures['ops']} capital={figures['capital']} "
          f"validate={valid} gaps={gaps}")
    print(f"grievance day75: {json.dumps(snapshots[DAYS], sort_keys=True)}")
    return figures


if __name__ == "__main__":
    main()
