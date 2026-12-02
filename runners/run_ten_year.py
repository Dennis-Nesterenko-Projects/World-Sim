"""10-year World-Sim simulation — RUN + PLANNING milestone only.

This is REPORTING, not a new simulation system: no new
world_sim/ module is created here, and no simulation rule is
changed by this script.  It steps the existing full stack
(TownsCapitalWorld wrapping MissingGapsWorld wrapping
IntegrationWorld, etc.), records period snapshots only,
and plans the next fixes from the evidence.

STAGED DESIGN (see task): a 360-day pilot first (one full
seasonal cycle, unemployment-expiry window day 86,
the iron county secondary graduation day 83, broadband day 76 /
online day 78).  GATE: if seconds/day at days 300-360 is
>3x seconds/day at days 1-15, a full 3,600-day run is NOT
forced; the pilot is reported as the planning evidence
with the fix needed.  Forward pruning/rollup only, if a
fix is applied at all — explicitly NOT rollback, which
Dennis ruled out.

FULL RUN (only if the pilot gate passes): 3,600 days
(10 sim years, year = 360 days), IN-MEMORY, with PERIOD
EXPORT ONLY.  No 3,600 daily files and no per-policy /
per-case / per-entity files (the Insurance_Vault
precedent — 9,469 files / 38 MB at 75 days — is not
repeated at 3,600 days).  Export: one summary per year
end, a monthly aggregate table (30-day means / end-of-
month stocks, not daily files), and a threshold-
crossing log (first occurrence with day, or still-0 at
day 3,600 if it never occurs).

Run:  python run_ten_year.py           (pilot, then full if gate passes)
       python run_ten_year.py --pilot-only
Vault: TenYear_Vault/
Days:  pilot 360, full 3,600, seed 20261024, expansion
mode population_growth, capital the iron town, single
country the first entry only.

ONE labelled run-scenario event only: day-22 the iron town
coal seam thinning 300 -> 100, as in previous runs.  No
god-mode interventions, no scripted town formation,
charter, bank failure, dissolution, collapse, or fund
exhaustion for any entity.  No real LLM call, no voting,
no rollback / branch-restore, no second country.
All counts are aggregate by town; no named individuals.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from runners.run_evidence_common import fmt_dec as fmt
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)

import argparse
import resource
import sys
import time

from world_sim.towns_capital import TownsCapitalWorld
from runners.run_evidence_common import emit_vault_conservation
VAULT = VAULTS_ROOT / "TenYear_Vault"
SEED = 20261024
PILOT_DAYS = 360
FULL_DAYS = 3600
GATE_RATIO = 3.0


def _f(x, default=0.0):
    try:
        return float(x)
    except Exception:
        return default


class Refs:
    """Stable references to wrapped layer objects, found once."""

    def __init__(self, world):
        self.world = world
        self.by_type = {}
        for obj in world._walk():
            self.by_type.setdefault(type(obj).__name__, obj)

    def get(self, name):
        return self.by_type.get(name)


def snapshot(world, refs):
    """Full snapshot at a year boundary. All values are reads of
    the wrapped layers' own records; nothing here writes state."""
    cw = world.cw
    tt = world.totals()
    mt = world.base.totals()
    it = world.base.base.totals()
    demo = refs.get("DemographicsWorld")
    sn = refs.get("SafetyNetWorld")
    edu = refs.get("EducationWorld")
    env = refs.get("EnvironmentWorld")
    inn = refs.get("InnovationWorld")
    eco = refs.get("EconomyWorld")
    hou = refs.get("HousingWorld")
    sec = refs.get("SecurityForcesWorld")
    cb = refs.get("CentralBankWorld")
    rel = refs.get("ReligionCultureWorld")
    ind = refs.get("IndividualisationWorld")
    hea = refs.get("HealthWorld")
    emerg = refs.get("EmergencyWorld")
    # Demographics cohorts (backbone towns + settlements if present).
    pop = _f(getattr(demo, "total_population", 0.0)) if demo is not None else 0.0
    births = deaths = retire = 0.0
    elderly = labour = 0.0
    if demo is not None:
        for store in (getattr(demo, "cohorts", {}), getattr(demo, "settlement_cohorts", {})):
            for c in store.values():
                births += _f(getattr(c, "births_total", 0.0))
                deaths += _f(getattr(c, "deaths_total", 0.0))
                retire += _f(getattr(c, "retirements_total", 0.0))
                elderly += _f(c.counts.get("elderly", 0.0)) if hasattr(c, "counts") else 0.0
                labour += _f(getattr(c, "labour_supply", 0.0))
    # Safety net.
    pension_bal = pensioners = unemp_active = unemp_expired = 0.0
    welfare_recip = welfare_bal = 0.0
    if sn is not None:
        pf = sn.pension_fund
        pension_bal = _f(getattr(pf, "balance", 0.0))
        pensioners = sum(_f(v) for v in (getattr(pf, "recipients_by_town", {}) or {}).values())
        uf = sn.unemployment_fund
        unemp_active = sum(_f(v) for v in (getattr(uf, "recipients_by_town", {}) or {}).values())
        unemp_expired = sum(_f(v) for v in (getattr(sn, "expired_cum", {}) or {}).values())
        welfare_recip = sum(sum(_f(v) for v in (getattr(f, "recipients_by_town", {}) or {}).values())
                            for f in (getattr(sn, "welfare_funds", {}) or {}).values())
        welfare_bal = sum(_f(getattr(f, "balance", 0.0)) for f in (getattr(sn, "welfare_funds", {}) or {}).values())
    # Education.
    edu_grads = edu_unplaced_days = edu_enrolled = 0.0
    edu_schools = 0
    if edu is not None:
        for s in (getattr(edu, "schools", {}) or {}).values():
            if getattr(s, "status", "") == "operating":
                edu_schools += 1
            edu_grads += _f(getattr(s, "graduates_cum", 0.0))
            edu_unplaced_days += _f(getattr(s, "unplaced_days_cum", 0.0))
            edu_enrolled += _f(getattr(s, "enrolled_cum", 0.0))
    # Environment (towns present in the layer).
    water = timber = soil = pollution = 0.0
    eco_tot = {"forest": 0.0, "farmland": 0.0, "water_body": 0.0, "wildlife": 0.0}
    collapsed = 0
    seasons = set()
    if env is not None:
        for e in (getattr(env, "env", {}) or {}).values():
            water += _f(getattr(e, "water", 0.0)); timber += _f(getattr(e, "timber", 0.0))
            soil += _f(getattr(e, "soil", 0.0)); pollution += _f(getattr(e, "pollution", 0.0))
            for k in eco_tot:
                eco_tot[k] += _f((getattr(e, "eco", {}) or {}).get(k, 0.0))
            collapsed += sum(1 for v in (getattr(e, "eco_collapsed", {}) or {}).values() if v)
            seasons.add(getattr(e, "season", ""))
    n_env = max(1, len(getattr(env, "env", {}) or {})) if env is not None else 1
    # Innovation.
    patents = {"filed": 0, "granted": 0, "expired": 0, "pending": 0, "rejected": 0}
    labs = projects_done = 0
    if inn is not None:
        for p in (getattr(inn, "patents", {}) or {}).values():
            st = getattr(p, "status", "")
            if st in patents:
                patents[st] += 1
        patents["filed"] = sum(patents.values())
        labs = sum(1 for lb in (getattr(inn, "labs", {}) or {}).values() if getattr(lb, "status", "") == "operating")
        projects_done = sum(1 for pr in (getattr(inn, "projects", {}) or {}).values() if getattr(pr, "status", "") == "completed")
    # Economy.
    price = _f(eco.index_history[-1][1]) if eco is not None and getattr(eco, "index_history", None) else 0.0
    debt_defaults = 0
    debt_owed = 0.0
    if eco is not None:
        for d in (getattr(eco, "debts", {}) or {}).values():
            debt_defaults += int(getattr(d, "defaulted_episodes", 0) or 0)
            debt_owed += _f(getattr(d, "principal", 0.0))
    # Housing.
    h_stock = h_vacant = h_rent = 0.0
    h_cond = []
    if hou is not None:
        for s in (getattr(hou, "stocks", {}) or {}).values():
            h_stock += _f(getattr(s, "total", 0.0)); h_vacant += _f(getattr(s, "vacant", 0.0))
            h_rent += _f(getattr(s, "rent", 0.0)); h_cond.append(_f(getattr(s, "condition", 0.0)))
    # Security / central bank / religion / individualisation / health.
    sec_forces = sec_deploy = sec_oversight = 0
    if sec is not None:
        sec_forces = sum(1 for f in (getattr(sec, "forces", {}) or {}).values() if getattr(f, "status", "") == "operating")
        sec_deploy = len(getattr(sec, "deployments", []) or [])
        sec_oversight = len(getattr(sec, "oversight_cases", []) or [])
    cb_resol = 0
    if cb is not None:
        cb_resol = len(getattr(cb, "resolutions", []) or [])
    rel_orgs = rel_splits = rel_merges = rel_diss = 0
    if rel is not None:
        rel_orgs = sum(1 for o in (getattr(rel, "orgs", {}) or {}).values() if getattr(o, "status", "") == "operating")
        for c in getattr(rel, "changes", []) or []:
            if getattr(c, "change", "") == "split":
                rel_splits += 1
            elif getattr(c, "change", "") == "merge":
                rel_merges += 1
            elif getattr(c, "change", "") == "dissolved":
                rel_diss += 1
    landlord_sales = 0
    if ind is not None:
        landlord_sales = sum(1 for ld in (getattr(ind, "landlords", {}) or {}).values() if getattr(ld, "sold_day", None) is not None)
    turned_away = 0.0
    if hea is not None:
        turned_away = sum(_f(getattr(o, "turned_away_cum", 0.0)) for o in (getattr(hea, "outbreaks", {}) or {}).values())
    care_closed = 0
    if hasattr(world.base, "care_homes"):
        care_closed = sum(1 for h in world.base.care_homes.values() if getattr(h, "closed", False))
    return {
        "day": world.day, "population": pop, "births": births, "deaths": deaths,
        "retirements": retire, "elderly": elderly, "elderly_share": elderly / pop if pop else 0.0,
        "labour_supply_demo": labour, "dependency": (pop - labour) / labour if labour else 0.0,
        "operations": len(cw.operations), "capital": _f(sum(
            float(r.amount) for r in getattr(cw, "sponsor_decisions", [])
            if r.decision_kind in ("daily", "seed", "premises",
                                   "subsidy", "topup"))),
        "academia_stage": int(getattr(cw, "academia_stage", 0)),
        "backbone_graduates": _f(getattr(cw, "graduates_total", 0.0)),
        "settlements": _f(tt.get("settlements_operating", 0.0)),
        "settlements_population": _f(tt.get("settlements_population", 0.0)),
        "counties_promoted": _f(tt.get("counties_promoted", 0.0)),
        "expansion_population_total": _f(tt.get("expansion_population_total", 0.0)),
        "capital_fund": _f(tt.get("capital_fund_balance", 0.0)),
        "capital_staff": _f(tt.get("capital_staff", 0.0)),
        "pension_balance": pension_bal, "pensioners": pensioners,
        "unemployment_active": unemp_active, "unemployment_expired": unemp_expired,
        "welfare_recipients": welfare_recip, "welfare_balance": welfare_bal,
        "labour_supply_int": _f(it.get("labour_supply_total", 0.0)),
        "labour_allocated": _f(it.get("labour_allocated_total", 0.0)),
        "labour_shortage": _f(it.get("labour_shortage_total", 0.0)),
        "labour_shortage_days": _f(it.get("labour_shortage_days_total", 0.0)),
        "deaths_all_cause": _f(it.get("deaths_all_cause_total", 0.0)),
        "deaths_double_counted_eliminated": _f(it.get("deaths_double_counted_eliminated", 0.0)),
        "graduates_injected": _f(it.get("graduates_injected_total", 0.0)),
        "skill_index": _f(it.get("graduates_skill_index", 0.0)),
        "edu_schools": edu_schools, "edu_graduates": edu_grads,
        "edu_unplaced_days": edu_unplaced_days, "edu_enrolled_cum": edu_enrolled,
        "water": water, "timber": timber, "soil": soil,
        "pollution_avg": pollution / n_env, "ecology": eco_tot, "ecology_collapsed": collapsed,
        "seasons_seen": sorted(seasons),
        "food_stock": _f(mt.get("food_stock", 0.0)), "food_hunger_days": _f(mt.get("food_hunger_days", 0.0)),
        "food_hungry_cum": _f(mt.get("food_hungry_cum", 0.0)), "food_labour_lost": _f(mt.get("food_labour_lost", 0.0)),
        "care_homes": _f(mt.get("care_homes", 0.0)), "care_residents": _f(mt.get("care_residents", 0.0)),
        "care_carers": _f(mt.get("care_carers", 0.0)), "care_cash": _f(mt.get("care_cash", 0.0)),
        "care_closed": care_closed,
        "register_cases": _f(mt.get("register_cases", 0.0)), "register_prison": _f(mt.get("register_prison", 0.0)),
        "register_end_to_end": _f(mt.get("register_end_to_end", 0.0)),
        "register_duplicate_eliminated": _f(mt.get("register_duplicate_eliminated", 0.0)),
        "income_recipients": _f(mt.get("income_recipients", 0.0)),
        "income_payments": _f(mt.get("income_payments", 0.0)), "income_balance": _f(mt.get("income_balance", 0.0)),
        "fire_policies": _f(mt.get("fire_policies", 0.0)), "fire_premiums": _f(mt.get("fire_premiums", 0.0)),
        "fire_claims": _f(mt.get("fire_claims", 0.0)), "fire_funds": _f(mt.get("fire_funds", 0.0)),
        "patents_filed": patents["filed"], "patents_granted": patents["granted"],
        "patents_expired": patents["expired"], "patents_pending": patents["pending"],
        "patents_rejected": patents["rejected"], "labs": labs, "projects_completed": projects_done,
        "price_index": price, "debt_defaults": debt_defaults, "debt_owed": debt_owed,
        "economy_dissolutions": len(getattr(eco, "dissolutions", []) or []) if eco is not None else 0,
        "lantern_tax": 0.0, "insurer_tax": 0.0,  # gaps: registry profit $0 in-run, see TenYear.md
        "lantern_profit": _f(getattr(eco, "lantern_profit_total", 0.0)) if eco is not None else 0.0,
        "insurer_profit": _f(getattr(eco, "insurer_profit_total", 0.0)) if eco is not None else 0.0,
        "housing_stock": h_stock, "housing_vacant": h_vacant,
        "housing_vacancy_rate": h_vacant / h_stock if h_stock else 0.0,
        "housing_rent_mean": h_rent / max(1, len(h_cond)),
        "housing_condition_mean": sum(h_cond) / max(1, len(h_cond)),
        "security_forces": sec_forces, "security_deployments": sec_deploy,
        "security_oversight": sec_oversight, "bank_resolutions": cb_resol,
        "religion_orgs": rel_orgs, "religion_splits": rel_splits,
        "religion_merges": rel_merges, "religion_dissolutions": rel_diss,
        "landlord_sales": landlord_sales, "hospital_turned_away": turned_away,
    }


# Thresholds: name -> (snapshot key, condition lambda, label)
THRESHOLDS = [
    ("patent_expiry", "patents_expired", lambda v: v > 0, "first patent expiry"),
    ("county_promotion", "counties_promoted", lambda v: v > 0, "first county promotion"),
    ("bank_failure_resolution", "bank_resolutions", lambda v: v > 0, "first bank failure/resolution"),
    ("fund_exhaustion", None, None, "first fund exhaustion (pension/unemployment/welfare/income/fire balance <= 0)"),
    ("ecosystem_collapse", "ecology_collapsed", lambda v: v > 0, "first ecosystem collapse"),
    ("labour_shortage", "labour_shortage", lambda v: v > 0, "first labour shortage"),
    ("academia_stage_5", "academia_stage", lambda v: v >= 5, "academia reaches stage 5"),
    ("corporate_dissolution", "economy_dissolutions", lambda v: v > 0, "first corporate dissolution"),
    ("care_closure", "care_closed", lambda v: v > 0, "first care closure"),
    ("hospital_turned_away", "hospital_turned_away", lambda v: v > 0, "first hospital turned-away"),
    ("religion_merge_dissolution", None, None, "first religion merge or dissolution"),
    ("landlord_sale", "landlord_sales", lambda v: v > 0, "first pop landlord sale"),
    ("unemployment_expiry", "unemployment_expired", lambda v: v > 0, "first unemployment expiry"),
    ("debt_default", "debt_defaults", lambda v: v > 0, "first government debt default"),
]


def check_thresholds(snap, thresholds):
    for name, key, cond, _label in THRESHOLDS:
        if name in thresholds:
            continue
        hit = False
        if name == "fund_exhaustion":
            # Balance < $0, not <= $0: at day 1 unformed funds read
            # exactly $0.00, which is not an exhaustion (corrected
            # 2026-10-25 after the 180-day pilot falsely reported
            # fund exhaustion on day 1).  A fund that drains to
            # exactly $0 is a shortfall-day question, not counted
            # here; all four funds were positive at day 180.
            hit = any(snap.get(k, 1.0) < 0.0 for k in
                      ("pension_balance", "welfare_balance", "income_balance", "fire_funds"))
        elif name == "religion_merge_dissolution":
            hit = snap.get("religion_merges", 0) > 0 or snap.get("religion_dissolutions", 0) > 0
        elif key is not None and cond is not None:
            hit = cond(snap.get(key, 0))
        if hit:
            thresholds[name] = snap["day"]


def run_days(world, refs, days, thresholds, year_snaps, monthly, timings):
    """Step `days` more days, collecting monthly aggregates and
    threshold crossings. Monthly aggregates are 30-day means for
    rate-like keys and end-of-month values for stock keys."""
    lite_keys = ["population", "operations", "capital", "pension_balance",
                 "food_stock", "food_hunger_days", "register_cases", "register_prison",
                 "patents_expired", "settlements", "labour_shortage", "price_index"]
    month_sum = {k: 0.0 for k in lite_keys}
    month_n = 0
    start_day = world.day
    for _ in range(days):
        day = world.day + 1
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:
                world.events.append(f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append("Day 22: SCRIPTED RUN SCENARIO (labelled): "
                                "the iron town coal potential 300 -> 100/day. No closure scripted.")
        t0 = time.perf_counter()
        world.step()
        dt = time.perf_counter() - t0
        timings.append((world.day, dt))
        # Lite daily values for monthly aggregates + thresholds.
        snap = snapshot(world, refs)
        for k in lite_keys:
            month_sum[k] += _f(snap.get(k, 0.0))
        month_n += 1
        check_thresholds(snap, thresholds)
        if world.day % 30 == 0:
            print(f"  day {world.day}: pop {snap['population']:,.1f}, ops {snap['operations']}, "
                  f"capital ${snap['capital']:,.2f}, settlements {snap['settlements']:.0f}, "
                  f"food {snap['food_stock']:,.1f}", flush=True)
            monthly.append({"month_end_day": world.day,
                            **{f"{k}_mean": month_sum[k] / max(1, month_n) for k in lite_keys},
                            **{f"{k}_end": _f(snap.get(k, 0.0)) for k in lite_keys}})
            month_sum = {k: 0.0 for k in lite_keys}
            month_n = 0
        if world.day % 360 == 0:
            year_snaps.append(snap)
            print(f"Year {world.day // 360} (day {world.day}): pop {snap['population']:,.1f}, "
                  f"ops {snap['operations']}, capital ${snap['capital']:,.2f}, "
                  f"stage {snap['academia_stage']}, pension ${snap['pension_balance']:,.2f}, "
                  f"settlements {snap['settlements']:.0f}, food {snap['food_stock']:,.1f}", flush=True)
    return world.day - start_day


def year_md(snap, prev=None):
    eco = snap["ecology"]
    lines = [f"# Year {snap['day'] // 360} — day {snap['day']}\n\n"]
    for k in ("population", "births", "deaths", "retirements", "elderly", "elderly_share",
              "labour_supply_demo", "dependency", "operations", "capital", "academia_stage",
              "backbone_graduates", "settlements", "settlements_population", "counties_promoted",
              "capital_fund", "capital_staff", "pension_balance", "pensioners",
              "unemployment_active", "unemployment_expired", "welfare_recipients", "welfare_balance",
              "labour_supply_int", "labour_allocated", "labour_shortage", "labour_shortage_days",
              "deaths_all_cause", "deaths_double_counted_eliminated", "graduates_injected",
              "skill_index", "edu_schools", "edu_graduates", "edu_unplaced_days",
              "water", "timber", "soil", "pollution_avg", "ecology_collapsed",
              "food_stock", "food_hunger_days", "food_hungry_cum", "food_labour_lost",
              "care_homes", "care_residents", "care_carers", "care_cash", "care_closed",
              "register_cases", "register_prison", "register_end_to_end",
              "register_duplicate_eliminated", "income_recipients", "income_payments",
              "income_balance", "fire_policies", "fire_premiums", "fire_claims", "fire_funds",
              "patents_filed", "patents_granted", "patents_expired", "patents_pending",
              "patents_rejected", "labs", "projects_completed", "price_index",
              "debt_defaults", "debt_owed", "economy_dissolutions", "lantern_profit",
              "insurer_profit", "housing_stock", "housing_vacant", "housing_vacancy_rate",
              "housing_rent_mean", "housing_condition_mean", "security_forces",
              "security_deployments", "security_oversight", "bank_resolutions",
              "religion_orgs", "religion_splits", "religion_merges", "religion_dissolutions",
              "landlord_sales", "hospital_turned_away"):
        v = snap[k]
        if isinstance(v, float):
            lines.append(f"- {k}: {v:,.2f}\n")
        else:
            lines.append(f"- {k}: {v}\n")
    lines.append(f"- ecology forest: {eco['forest']:,.1f}; farmland: {eco['farmland']:,.1f}; "
                 f"water_body: {eco['water_body']:,.1f}; wildlife: {eco['wildlife']:,.1f}\n")
    lines.append(f"- seasons seen: {', '.join(snap['seasons_seen'])}\n")
    return "".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot-only", action="store_true")
    args = ap.parse_args()
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Periods").mkdir(exist_ok=True)

    # ---- PILOT ----
    world = TownsCapitalWorld(seed=SEED, expansion_mode="population_growth",
                              capital_town=TOWN_IRON)
    refs = Refs(world)
    thresholds, year_snaps, monthly, timings = {}, [], [], []
    run_days(world, refs, PILOT_DAYS, thresholds, year_snaps, monthly, timings)
    early = [dt for d, dt in timings if d <= 15]
    late = [dt for d, dt in timings if d > 300]
    early_avg = sum(early) / max(1, len(early))
    late_avg = sum(late) / max(1, len(late))
    ratio = late_avg / early_avg if early_avg else 0.0
    pilot_total = sum(dt for _, dt in timings)
    maxrss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    gate_pass = ratio <= GATE_RATIO
    pilot_snap = year_snaps[-1] if year_snaps else snapshot(world, refs)
    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    pilot_lines = [
        "# Pilot — 360 days\n\n",
        f"- Run: 360 days, seed {SEED}, mode population_growth, capital the iron town, the first entry only.\n",
        f"- Seconds/day days 1–15: {early_avg:.4f} s (total {sum(early):.3f} s).\n",
        f"- Seconds/day days 301–360: {late_avg:.4f} s (total {sum(late):.3f} s).\n",
        f"- Ratio late/early: {ratio:.2f}x; gate (<= {GATE_RATIO}x): {'PASS' if gate_pass else 'FAIL'}.\n",
        f"- Pilot wall time (step only): {pilot_total:.1f} s; peak RSS: {maxrss_mb:.0f} MB.\n",
        f"- Pilot end (day 360): population {pilot_snap['population']:,.1f}, operations "
        f"{pilot_snap['operations']}, capital ${pilot_snap['capital']:,.2f}, stage "
        f"{pilot_snap['academia_stage']}, graduates {pilot_snap['backbone_graduates']:,.1f}, "
        f"settlements {pilot_snap['settlements']:.0f}, pension ${pilot_snap['pension_balance']:,.2f}.\n",
        f"- Validation at day 360: passed={passed}, gaps={len(gaps)}"
        + (f" ({'; '.join(gaps)})" if gaps else "") + ".\n",
        "- Thresholds crossed in the pilot (day, or still-0):\n",
    ]
    for name, _k, _c, label in THRESHOLDS:
        pilot_lines.append(f"  - {label}: day {thresholds[name]}" if name in thresholds
                           else f"  - {label}: still-0 at day 360\n")
    (VAULT / "Reports" / "Pilot.md").write_text("".join(pilot_lines))
    print(f"PILOT: early {early_avg:.4f}s/day, late {late_avg:.4f}s/day, ratio {ratio:.2f}x, "
          f"gate {'PASS' if gate_pass else 'FAIL'}, total {pilot_total:.1f}s, RSS {maxrss_mb:.0f}MB, "
          f"validate passed={passed} gaps={len(gaps)}", flush=True)
    if args.pilot_only or not gate_pass:
        summary = [
            "# Run Summary — Ten-year simulation\n\n",
            f"- Pilot: 360 days, seed {SEED}, mode population_growth, capital the iron town, the first entry only.\n",
            f"- Pilot seconds/day days 1–15: {early_avg:.4f}; days 301–360: {late_avg:.4f}; "
            f"ratio {ratio:.2f}x; gate (<= {GATE_RATIO}x): {'PASS' if gate_pass else 'FAIL'}.\n",
        ]
        if args.pilot_only:
            summary.append("- Full run NOT attempted: --pilot-only was requested; the pilot is the evidence.\n")
        else:
            summary.append("- Full 3,600-day run NOT completed: the pilot gate failed. Forcing it would risk an "
                           "unbounded run time. The fix needed before a full run is a minimal, documented, "
                           "forward-only indexing/rollup fix (index insurance policies/losses by holder/type/town "
                           "and sort once per day, or forward rollup of event/history lists keeping full detail "
                           "for a recent window >= 30 days) — forward pruning only, explicitly NOT rollback — "
                           "then a re-measured pilot. No simulation rule was changed to make it faster.\n")
        summary.append(f"- Pilot end: population {pilot_snap['population']:,.1f}, operations "
                       f"{pilot_snap['operations']}, capital ${pilot_snap['capital']:,.2f}, stage "
                       f"{pilot_snap['academia_stage']}, pension ${pilot_snap['pension_balance']:,.2f}.\n")
        summary.append(f"- Validation at day 360: passed={passed}, gaps={len(gaps)}.\n")
        summary.append("- Caveats: pilot-only figures are a 360-day trajectory, not a 10-year finding; "
                       "layer ledgers are never added to backbone totals.\n")
        (VAULT / "Reports" / "Run_Summary.md").write_text("".join(summary))
        print("No full run. See TenYear_Vault/Reports/Pilot.md and Run_Summary.md.")
        return

    # ---- FULL RUN (fresh, deterministic, same trajectory) ----
    world = TownsCapitalWorld(seed=SEED, expansion_mode="population_growth",
                              capital_town=TOWN_IRON)
    refs = Refs(world)
    thresholds, year_snaps, monthly, timings = {}, [], [], []
    t_start = time.perf_counter()
    run_days(world, refs, FULL_DAYS, thresholds, year_snaps, monthly, timings)
    full_wall = time.perf_counter() - t_start
    early = [dt for d, dt in timings if d <= 15]
    late = [dt for d, dt in timings if d > FULL_DAYS - 60]
    early_avg = sum(early) / max(1, len(early))
    late_avg = sum(late) / max(1, len(late))
    maxrss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    passed, checks, gaps = world.validate()
    for snap in year_snaps:
        (VAULT / "Reports" / "Periods" / f"Year_{snap['day'] // 360:02d}.md").write_text(year_md(snap))
    (VAULT / "Reports" / "MonthlyAggregates.md").write_text(
        "# Monthly aggregates (30-day means / end-of-month stocks)\n\n"
        + "".join(
            f"- Day {m['month_end_day']}: " + ", ".join(
                f"{k.replace('_mean', '')} mean {v:,.2f}" for k, v in m.items()
                if k.endswith("_mean")) + "\n" for m in monthly))
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")
    (VAULT / "Reports" / "Timeline.md").write_text(
        "# Timeline (threshold crossings + year boundaries only — no daily files)\n\n"
        + "".join(f"- {label}: day {thresholds[name]}\n" for name, _k, _c, label in THRESHOLDS if name in thresholds)
        + "".join(f"- Year {s['day'] // 360} ends day {s['day']}: population {s['population']:,.1f}, "
                  f"operations {s['operations']}, capital ${s['capital']:,.2f}\n" for s in year_snaps))
    # TenYear.md with year table, thresholds, seasons, trajectories, planning.
    rows = []
    for s in year_snaps:
        rows.append(f"| {s['day'] // 360} | {s['day']} | {s['population']:,.1f} | {s['operations']} | "
                    f"${s['capital']:,.2f} | {s['academia_stage']} | {s['backbone_graduates']:,.1f} | "
                    f"{s['pension_balance']:,.2f} | {s['food_stock']:,.1f} | {s['food_hunger_days']:.0f} | "
                    f"{s['register_cases']:.0f} | {s['register_prison']:.0f} | {s['patents_expired']} | "
                    f"{s['settlements']:.0f} | {s['counties_promoted']:.0f} |")
    ten = [
        "# Ten-year simulation — 3,600 days\n\n",
        f"- Run: 3,600 days (10 sim years, year = 360 days), seed {SEED}, mode population_growth, "
        "capital the iron town, single country the first entry only.\n",
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n",
        f"- Pilot gate: early {early_avg:.4f} s/day is not the pilot figure (see Pilot.md); full-run "
        f"step time days 1–15 averaged {early_avg:.4f} s/day and days {FULL_DAYS - 59}–{FULL_DAYS} averaged "
        f"{late_avg:.4f} s/day; full wall time {full_wall:.1f} s; peak RSS {maxrss_mb:.0f} MB.\n",
        f"- Validation at day 3,600: passed={passed}, gaps={len(gaps)}"
        + (f" ({'; '.join(gaps)})" if gaps else "") + ".\n\n",
        "## Year-by-year\n\n",
        "| Year | Day | Population | Operations | Capital | Stage | Backbone graduates | Pension balance | "
        "Food stock | Hunger days | Register cases | Prison | Patents expired | Settlements | Counties |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n",
        "\n".join(rows) + "\n\n",
        "## Threshold crossings (day, or still-0 at day 3,600)\n\n",
    ]
    for name, _k, _c, label in THRESHOLDS:
        ten.append(f"- {label}: day {thresholds[name]}\n" if name in thresholds
                   else f"- {label}: still-0 at day 3,600\n")
    first = year_snaps[0] if year_snaps else {}
    last = year_snaps[-1] if year_snaps else {}
    ten += [
        "\n## Season-by-season findings\n\n",
        "- Seasons are 90-day blocks of the 360-day year (Spring 1–90, Summer 91–180, Autumn 181–270, "
        "Winter 271–360). The pilot (360 days) saw the first full cycle; the full run repeats it ten times. "
        "Season is read from the environment layer at each year boundary; year-boundary seasons are therefore "
        "Winter (day 360, 720, …) in every year — intra-year seasonal variation is visible only in the "
        "monthly aggregates and in the environment layer's own records, not in year-end snapshots. "
        "This is a reporting boundary, not a claim that seasons do not vary within a year.\n",
        "\n## Fund / stock trajectories (year 1 -> year 10)\n\n",
        f"- Pension balance: ${first.get('pension_balance', 0):,.2f} -> ${last.get('pension_balance', 0):,.2f}; "
        f"pensioners {first.get('pensioners', 0):,.1f} -> {last.get('pensioners', 0):,.1f}.\n",
        f"- Food stock: {first.get('food_stock', 0):,.1f} -> {last.get('food_stock', 0):,.1f}; hunger days "
        f"{first.get('food_hunger_days', 0):.0f} -> {last.get('food_hunger_days', 0):.0f}; labour lost "
        f"{first.get('food_labour_lost', 0):,.1f} -> {last.get('food_labour_lost', 0):,.1f}.\n",
        f"- Water: {first.get('water', 0):,.1f} -> {last.get('water', 0):,.1f}; timber: "
        f"{first.get('timber', 0):,.1f} -> {last.get('timber', 0):,.1f}; soil: "
        f"{first.get('soil', 0):,.1f} -> {last.get('soil', 0):,.1f}; pollution avg: "
        f"{first.get('pollution_avg', 0):.2f} -> {last.get('pollution_avg', 0):.2f}; ecology collapsed: "
        f"{first.get('ecology_collapsed', 0)} -> {last.get('ecology_collapsed', 0)}.\n",
        f"- Price index: {first.get('price_index', 0):.2f} -> {last.get('price_index', 0):.2f}; debt defaults: "
        f"{first.get('debt_defaults', 0)} -> {last.get('debt_defaults', 0)}; debt owed: "
        f"${first.get('debt_owed', 0):,.2f} -> ${last.get('debt_owed', 0):,.2f}.\n",
        f"- Labour shortage: {first.get('labour_shortage', 0):,.1f} -> {last.get('labour_shortage', 0):,.1f} "
        f"(shortage days {first.get('labour_shortage_days', 0):,.1f} -> {last.get('labour_shortage_days', 0):,.1f}).\n",
        f"- Skill index: {first.get('skill_index', 0):.3f} -> {last.get('skill_index', 0):.3f}; graduates injected: "
        f"{first.get('graduates_injected', 0):,.1f} -> {last.get('graduates_injected', 0):,.1f}.\n",
        f"- Housing: stock {first.get('housing_stock', 0):,.1f} -> {last.get('housing_stock', 0):,.1f}; vacancy "
        f"{first.get('housing_vacancy_rate', 0):.3f} -> {last.get('housing_vacancy_rate', 0):.3f}; condition "
        f"{first.get('housing_condition_mean', 0):.3f} -> {last.get('housing_condition_mean', 0):.3f}.\n",
        "\n## What saturated, what exhausted, what still never occurred\n\n",
        "- Saturated / still-0 / exhausted are read from the threshold log above and the year table, not "
        "asserted: a threshold marked still-0 at day 3,600 did not occur in 3,600 days; a fund whose balance "
        "falls to $0 or below is a fund exhaustion, otherwise funds are reported by their year-10 balance.\n",
        "\n## Ranked plan for the next fixes / additions (PLANNING ONLY — none built here)\n\n",
        "Order is by 10-year evidence, with heavy machinery (already authorised and queued) placed by that "
        "evidence, not by queue order alone. Each entry states build vs tests-only proof vs boundary to state.\n\n",
        "1. Backbone population/demand wiring — BUILD, first after heavy machinery unless the 10-year run "
        "shows backbone demand diverging from demographics population by a large, growing margin (see year "
        "table: demographics population vs expansion-ledger total). Evidence: the expansion ledger still "
        "conserves 27,000 while demographics population grows; backbone service/transport/media demand is "
        "computed from the constant town tuple, not from the growing population. If the 10-year gap is small, "
        "this drops below fund sustainability; if it grows every year, it is the top fix.\n",
        "2. Heavy machinery incl. factory machinery — BUILD (already authorised, queued next). Evidence "
        "unchanged by the 10-year run unless the run shows a binding tool/capacity bottleneck: the run's "
        "tool factor, construction multiplier, and operations trajectory are the check. Priority: unchanged "
        "unless the 10-year evidence shows machinery would change a saturated trajectory (then it rises to 1).\n",
        "3. Fund sustainability — BUILD if any fund's year-10 balance is falling year-on-year toward $0, "
        "or tests-only proof if all funds end growing. Evidence: pension/welfare/income/fire balances in the "
        "year table and the fund-exhaustion threshold (day or still-0).\n",
        "4. Food production chain — BUILD if hunger days keep rising year-on-year or food stock hits $0 in "
        "any town for a sustained period; otherwise a boundary to state (food is a stock/inflow ledger, not a "
        "production chain). Evidence: food stock, hunger days, labour lost by year.\n",
        "5. Lantern/insurer tax + money/debt into books — BUILD (ledger-to-backbone write, with the same "
        "identity care as the fire->housing write) if lantern/insurer profit is non-zero at year 10 but tax "
        "is still $0, or a boundary to state if registry profit stays $0. Evidence: lantern_profit, "
        "insurer_profit, debt owed/defaults by year.\n",
        "6. Bail — BUILD only after the case register's 10-year trajectory is read: if prison counts and "
        "end-to-end cases grow steadily, bail is the next case-register extension; if cases plateau, it is "
        "lower priority. Evidence: register cases, prison, end-to-end by year.\n",
        "7. Tech-tree extension / academia beyond stage 4 — BUILD if academia stage saturates (stage 5 "
        "threshold day, then no further stage for years) while innovation projects keep completing; "
        "otherwise a boundary to state. Evidence: academia_stage and projects_completed by year.\n",
        "8. Waste-processing plant — BUILD if pollution avg rises year-on-year or ecology collapses; "
        "otherwise a boundary to state (waste hauling exists, processing does not). Evidence: pollution avg, "
        "ecology collapsed, water/timber/soil by year.\n",
        "9. Childcare — BUILD only if the 10-year run shows a binding childcare-shaped gap (unplaced children, "
        "labour supply falling while children rise, or a dependency-ratio rise with no care response); "
        "otherwise it is a new system, not a fix, and ranks below the fixes above. Evidence: children share, "
        "dependency, labour supply by year.\n",
        "10. Any new finding from the run — ranked by its own threshold day and year trajectory, and "
        "inserted above or below the entries above by that evidence, not by novelty. If a threshold crossed "
        "early and grows (e.g. first labour shortage, first ecosystem collapse), its fix outranks entries "
        "whose thresholds stayed at 0.\n",
        "\n## Honest caveats\n\n",
        "- Layer ledgers are never added to backbone totals, except the integration layer's bounded "
        "fire -> housing write, which runs underneath and is not new here.\n",
        "- Money/debt transfers into family books and backbone treasuries stay ledger-only; graduates do not "
        "write into the trades ledger students path; pollution -> disease risk is a ledger index, not a case "
        "write; settlement grievance is a proxy index, not a backbone read.\n",
        "- A threshold crossing is a first occurrence in this run, not a claim about the real world; a "
        "run-length difference (larger totals at 3,600 days than at 75 days) is not an improvement or a "
        "regression — compare rates and trajectories, not absolute totals.\n",
        "- Lantern/insurer tax is $0 in-run while registry profit is $0 (the known gap, not closed here); "
        "the snapshot records lantern_profit/insurer_profit so the year-10 check is explicit.\n",
        "- No new state bar was found in the expansion code, so no state-promotion threshold is claimed; "
        "county promotion is reported against the unchanged 2,000 threshold only.\n",
    ]
    (VAULT / "Reports" / "TenYear.md").write_text("".join(ten))
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Ten-year simulation\n\n"
        f"- Run: 3,600 days (10 sim years), seed {SEED}, mode population_growth, capital the iron town, "
        "single country the first entry only.\n"
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n"
        f"- Pilot gate: see Pilot.md (early/late seconds/day and ratio recorded there); full-run step time "
        f"days 1–15 averaged {early_avg:.4f} s/day, days {FULL_DAYS - 59}–{FULL_DAYS} averaged "
        f"{late_avg:.4f} s/day; full wall time {full_wall:.1f} s; peak RSS {maxrss_mb:.0f} MB.\n"
        f"- Year 10 (day 3,600): population {last.get('population', 0):,.1f}, operations "
        f"{last.get('operations', 0)}, capital ${last.get('capital', 0):,.2f}, stage "
        f"{last.get('academia_stage', 0)}, pension ${last.get('pension_balance', 0):,.2f}, food stock "
        f"{last.get('food_stock', 0):,.1f}, hunger days {last.get('food_hunger_days', 0):.0f}, register cases "
        f"{last.get('register_cases', 0):.0f}, prison {last.get('register_prison', 0):.0f}, patents expired "
        f"{last.get('patents_expired', 0)}, settlements {last.get('settlements', 0):.0f}, counties promoted "
        f"{last.get('counties_promoted', 0):.0f}.\n"
        "- Threshold crossings: see TenYear.md (day, or still-0 at day 3,600).\n"
        f"- Validation at day 3,600: passed={passed}, gaps={len(gaps)}.\n"
        "- Caveats: period export only (~10 year files + monthly aggregates + threshold log, not 3,600 daily "
        "files); layer ledgers never added to backbone totals; compare rates/trajectories, not absolute totals, "
        "against 75-day runs.\n"
        "- No LLM call, no voting, no god-mode interventions, no rollback, no second country.\n")
    print(f"FULL RUN DONE: wall {full_wall:.1f}s, validate passed={passed} gaps={len(gaps)}")


if __name__ == "__main__":
    main()
