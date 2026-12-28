"""Long-run harness for World-Sim's 10-year run -- HARNESS ONLY.

This script changes NO simulation rule.  It steps the current
top world (BailWorld, which wraps
SettlementBackboneWorld, which wraps DemographicsPackageWorld,
which wraps MachineryWorld, which wraps PopulationTraitsWorld,
which wraps TownsCapitalWorld, which wraps MissingGapsWorld,
which wraps IntegrationWorld) in memory and exports PERIODS ONLY:

  * NO daily snapshot, NO daily vault files, NO per-entity files.
  * Monthly aggregates are accumulated incrementally: each day
    a light sample (running totals and small town-keyed dicts
    from the layers themselves, never a history list re-scan)
    is added to a running sum; at month end the row is the
    mean and the end-of-month value.  History is never
    re-summed to make a period row.
  * Year-end summaries at days 360/720/.../3600, a
    threshold-crossing log, and a year-boundary identity /
    drift series (see identity_at_year).  Full identity
    computation happens ONLY at year boundaries (at most
    10 times in a full run), never daily.
  * A progress log is flushed after every month and every
    year, and on every threshold crossing, to a workspace
    path (default ~/workspace/world_sim_long_run_progress.log,
    NOT /tmp).  That log is REPORTING for a running sim.

Checkpoint / resume (forward-only, added 2026-10-25):
  Dennis's earlier NO-save/load decision is SUPERSEDED
  for this purpose only, by his instruction to continue
  a simulation after system loss.  The harness now
  checkpoints the FULL world + harness state at month
  boundaries (default every 30 days, --checkpoint-every)
  into a workspace checkpoint directory (CLI default
  <output-dir>/checkpoints, never /tmp for a real run),
  and resumes forward from the latest checkpoint with
  --resume-from <dir-or-file>.  See world_sim/checkpoint.py
  for the full design: pickle of one world+harness graph,
  sidecar metadata verified BEFORE loading, config
  mismatch refuses, --days is an absolute target day,
  period export is rewritten from checkpoint state on
  resume (so months are never duplicated), and no
  rollback / branch-restore feature is provided.  The
  progress log alone still does NOT resume a run; only
  a checkpoint does.  If /tmp is wiped, recreate the
  venv first (python3 -m venv /tmp/world_sim-venv +
  pip install pytest pydantic, or a venv under
  ~/workspace, which persists) -- checkpoint files
  themselves must not live in /tmp.

Full-run file target: monthly aggregates (1 CSV, 120 rows
for 3,600 days) + year files (10) + threshold log (1) +
identity series (1) + run summary (1) + progress log (1)
= on the order of 15 files, not 3,600 daily files.

Run configuration (exactly, for every length):
  seed 20261024, expansion mode population_growth,
  capital the iron town, single country the first entry only.
  ONE labelled run-scenario event only: day-22 the iron town
  coal seam thinning 300 -> 100, as in previous runs.
  No god-mode interventions, no scripted outcome for a
  specific entity or day, no real LLM call, no voting,
  no second country, no rollback, no planet scale.

Usage:
  python run_long_run.py --days 75
  python run_long_run.py --days 360 --output-dir /tmp/long_run_diag
  python run_long_run.py --days 3600   # ONLY when the main
                                       # agent sequences the full run

The --days parameter exists so the SAME harness verifies
at 75 and 360 days and runs at 3,600 days without code
changes.  The default is 360 (one pilot year), NOT 3,600:
a full run must be requested explicitly.

Ecosystem collapse town/type (the day-180 pilot gap):
  the environment layer already stores, per town, a
  boolean eco_collapsed[type] -- the old ten-year
  snapshot only summed those booleans into a count and
  discarded town and type.  This harness polls that
  per-town/per-type state EVERY DAY (towns x 4 types,
  a small dict, not a history scan) and records the
  FIRST day each (town, type) pair flips to collapsed,
  with town AND type in the threshold log.  NO sim file
  was changed for this: it is a recording fix in the
  harness, not a collapse-threshold or collapse-rule
  change.  Collapse thresholds, rates, and rules are
  untouched.

Thresholds: first crossing only, with day, town (where
applicable), type/identity, and a still-0 report at the
end for families that never crossed.  Still-0 is reported
as unobserved, never filled from another run.

Identity series (year boundaries only, recorded as a
series, not pass/fail):
  * demographics_gap = total - (27,000 + births - deaths)
  * per-fund max discrepancy (integration funds)
  * deaths: attributed (disease + emergency + other)
    minus all-cause, and naive excess
  * graduates_injected minus trades-stock change, where
    the trades-stock change is against the day-0 stock
    captured before stepping (graduates are injected
    by the integration layer but do not write into the
    trades ledger, so this difference is expected to be
    non-zero and is recorded, not hidden)
  * labour claims minus labour supply
  * capital per operation and per capita
  * float-sensitive totals summed forward and in reverse
    order (labour supply by town + fund balances + food
    stock by town), and their difference
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import  RUNS_ROOT

from world_sim.neutral_gen import (
    CAPITAL_TOWN,
    TOWN_IRON,
)

import argparse
import csv
import sys
import time
from pathlib import Path


from world_sim.checkpoint import (
    CheckpointConfigError,
    DEFAULT_CHECKPOINT_EVERY,
    load_checkpoint,
    metadata_for,
    resolve_resume_path,
    save_checkpoint,
)
from world_sim.bail_prison import BailWorld

SEED = 20261024
MONTH_DAYS = 30
YEAR_DAYS = 360
DEFAULT_DAYS = 360
DEFAULT_OUTPUT = RUNS_ROOT / "LongRun_Vault"
DEFAULT_PROGRESS = Path.home() / "workspace" / "world_sim_long_run_progress.log"

# Monthly keys: every key here is computed by light_sample()
# from a layer running total or a small town-keyed dict, and
# is also computable by year_snapshot() (the independent
# full-snapshot path used as the control in tests).  The
# harness-vs-control test compares exactly these keys.
MONTHLY_KEYS = [
    "population", "births", "deaths", "retirements", "elderly",
    "labour_supply_demo", "dependency",
    "operations", "capital", "academia_stage", "backbone_graduates",
    "settlements", "settlements_population", "counties_promoted",
    "expansion_population_total", "capital_fund", "capital_staff",
    "pension_balance", "pensioners", "unemployment_balance",
    "unemployment_active", "unemployment_expired",
    "welfare_recipients", "welfare_balance",
    "labour_supply_int", "labour_allocated", "labour_shortage",
    "labour_shortage_days", "deaths_all_cause",
    "deaths_double_counted_eliminated", "graduates_injected", "skill_index",
    "edu_schools", "edu_graduates", "edu_unplaced_days", "edu_enrolled_cum",
    "water", "timber", "soil", "pollution_avg", "ecology_collapsed",
    "food_stock", "food_hunger_days", "food_hungry_cum", "food_labour_lost",
    "care_homes", "care_residents", "care_carers", "care_cash", "care_closed",
    "register_cases", "register_prison", "register_end_to_end",
    "register_duplicate_eliminated",
    "income_recipients", "income_payments", "income_balance",
    "fire_policies", "fire_premiums", "fire_claims", "fire_funds",
    "patents_filed", "patents_granted", "patents_expired",
    "patents_pending", "patents_rejected", "labs", "projects_completed",
    "price_index", "debt_defaults", "debt_owed", "economy_dissolutions",
    "lantern_profit", "insurer_profit",
    "housing_stock", "housing_vacant", "housing_rent_mean",
    "housing_condition_mean",
    "security_forces", "security_deployments", "security_oversight",
    "bank_resolutions",
    "religion_orgs", "religion_splits", "religion_merges",
    "religion_dissolutions",
    "landlord_sales", "hospital_turned_away",
    "trait_fear_mean", "trait_radicalisation_mean",
    # Ranks 1-2 / 6-8 / bail (package chain, added with the
    # BailWorld harness update; settlements and
    # settlements_population above already cover the
    # settlement count/population minimum):
    "settlement_courts_operating", "settlement_utilities_operating",
    "settlement_telecom_operating", "settlement_media_operating",
    "migset_fuel_available",
    "media_influence_stock_total", "media_companies_operating",
    "policy_changes",
    "exchange_listings", "exchange_max_price", "exchange_at_200",
    "debt_principal_total", "debt_net_position_total",
    "bail_set", "bail_posted", "bail_refunded", "bail_forfeited",
    "bail_expired", "prison_register", "prison_security", "prison_gap",
]

# Threshold families: (name, label).  The check itself is in
# check_thresholds(); every family is reported at the end
# with a day or as still-0.
THRESHOLD_FAMILIES = [
    ("debt_default", "first government debt default"),
    ("labour_shortage", "first labour shortage"),
    ("unemployment_expiry", "first unemployment expiry"),
    ("patent_expiry", "first patent expiry"),
    ("county_promotion", "first county promotion"),
    ("bank_failure_resolution", "first bank failure/resolution"),
    ("corporate_dissolution", "first corporate dissolution"),
    ("fund_exhaustion", "first fund exhaustion (fund at $0 while beneficiaries still draw)"),
    ("care_closure", "first care closure"),
    ("hospital_turned_away", "first hospital turned-away"),
    ("religion_merge_dissolution", "first religion merge or dissolution"),
    ("landlord_sale", "first pop landlord sale"),
    ("academia_stage_change", "first academia stage change"),
    ("academia_top_stage", "academia reaches top stage (stage 4)"),
    ("settlement_formation", "first settlement formation"),
    ("ecosystem_collapse", "first ecosystem collapse"),
]


def _f(x, default=0.0):
    try:
        return float(x)
    except Exception:
        return default


def _prop(obj, name, default=0.0):
    """Property-or-method value: security totals are
    @property in this codebase (calling them raises
    TypeError); other layers use methods.  Accept both."""
    try:
        v = getattr(obj, name)
        if callable(v):
            v = v()
        return _f(v, default)
    except Exception:
        return default


def _chain_objects(world, limit=60):
    """Yield world, then its .base chain, capped and
    cycle-guarded.  The cap also makes this safe on a
    mock world (whose .base chain never terminates in a
    real layer type): the caller then simply finds
    nothing, instead of looping forever."""
    seen = set()
    obj = world
    for _ in range(limit):
        if obj is None or id(obj) in seen:
            return
        seen.add(id(obj))
        yield obj
        try:
            obj = getattr(obj, "base", None)
        except Exception:
            return


def _find_in_chain(world, type_name):
    for obj in _chain_objects(world):
        if type(obj).__name__ == type_name:
            return obj
    return None


def _layer_obj(world, refs, type_name):
    """Layer object by type, via Refs if present, else via
    the .base chain.  Refs is preferred (it is built once
    and reaches sub-worlds held under non-'base' names);
    the chain is the fallback for objects Refs does not
    register (the top world and its immediate base)."""
    obj = None
    try:
        obj = refs.get(type_name) if refs is not None else None
    except Exception:
        obj = None
    if obj is not None:
        return obj
    return _find_in_chain(world, type_name)


def _layer_totals(world, refs, type_name):
    obj = _layer_obj(world, refs, type_name)
    if obj is None:
        return {}
    try:
        t = obj.totals()
    except Exception:
        return {}
    return t if isinstance(t, dict) else {}


class Refs:
    """Stable references to wrapped layer objects, found once.

    Lookups are through world.base._walk(), which reaches
    every wrapped layer, PLUS the top world and its
    immediate base registered by type first (the walk
    starts at the base, so it never yields those two).
    That is what makes BailWorld and
    SettlementBackboneWorld findable, and what makes
    the harness independent of how many wrappers sit
    between the top world and any inner layer: no
    .base.base.base indexing anywhere in this file.
    """

    def __init__(self, world):
        self.world = world
        self.by_type = {}
        for obj in (world, getattr(world, "base", None)):
            if obj is not None:
                self.by_type.setdefault(type(obj).__name__, obj)
        base = getattr(world, "base", world)
        walk = getattr(base, "_walk", None)
        if walk is not None:
            for obj in walk():
                self.by_type.setdefault(type(obj).__name__, obj)

    def get(self, name):
        return self.by_type.get(name)


def _current_collapsed(refs):
    """{(town, type): True} for collapsed ecology, from the
    environment layer's own per-town dict.  Small: towns x 4."""
    env = refs.get("EnvironmentWorld")
    out = set()
    if env is None:
        return out
    for town, te in (getattr(env, "env", {}) or {}).items():
        for key, collapsed in (getattr(te, "eco_collapsed", {}) or {}).items():
            if collapsed:
                out.add((town, key))
    return out


def _current_settlements(world):
    """{name: settlement} for operating settlements, from
    TownsCapitalWorld's expansion list (found by chain
    walk, not by a fixed .base offset, so it survives
    any number of wrappers above TownsCapitalWorld)."""
    try:
        towns = _find_in_chain(world, "TownsCapitalWorld")
        if towns is None:
            return {}
        return {s.name: s for s in towns.expansion_settlements()}
    except Exception:
        return {}


def _new_package_sample(world, refs, top_totals, eco_totals=None):
    """Ranks 1-2 / 6-8 / bail light values, from the same
    sources in light_sample() and year_snapshot(), so
    the harness-vs-control test compares identical
    definitions.  Returns a dict keyed by the new
    MONTHLY_KEYS (settlement backbone, media, policy,
    exchange, debt, bail, prison)."""
    out = {}
    # Ranks 1-2 settlement backbone + fuel: merged into
    # the top world's totals() by SettlementBackboneWorld.
    out["settlement_courts_operating"] = _f(top_totals.get("migset_courts_operating", 0.0))
    out["settlement_utilities_operating"] = _f(top_totals.get("migset_utilities_operating", 0.0))
    out["settlement_telecom_operating"] = _f(top_totals.get("migset_telecom_operating", 0.0))
    out["settlement_media_operating"] = _f(top_totals.get("migset_media_operating", 0.0))
    out["migset_fuel_available"] = _f(top_totals.get("migset_fuel_available", 0.0))
    # Rank 6 media stock + policy changes.
    med = _layer_obj(world, refs, "MediaWorld")
    stock = 0.0
    companies = 0
    if med is not None:
        try:
            stock = sum(_f(v) for v in (getattr(med, "media_influence_stock_by_faction", {}) or {}).values())
        except Exception:
            stock = 0.0
        try:
            companies = sum(1 for c in (getattr(med, "companies", []) or [])
                            if getattr(c, "status", "") == "operating")
        except Exception:
            companies = 0
    out["media_influence_stock_total"] = stock
    out["media_companies_operating"] = float(companies)
    gov = _layer_obj(world, refs, "GovernmentsWorld")
    try:
        out["policy_changes"] = float(len(getattr(gov, "policy_changes", []) or [])) if gov is not None else 0.0
    except Exception:
        out["policy_changes"] = 0.0
    # Rank 7 exchange: listed listings only, price field.
    ex = _layer_obj(world, refs, "ExchangeWorld")
    listings = []
    if ex is not None:
        try:
            listings = ex.operating_listings()
        except Exception:
            listings = []
    prices = [_f(getattr(l, "price", 0.0)) for l in listings]
    out["exchange_listings"] = float(len(listings))
    out["exchange_max_price"] = max(prices) if prices else 0.0
    out["exchange_at_200"] = float(sum(1 for p in prices if p >= 200.0 - 1e-9))
    # Rank 8 debt: EconomyWorld totals (same keys as the
    # economy layer's own totals, including the corrected
    # net position treasury - interest_due).
    # Phase reuse (Tier A item 9): light_sample() already
    # computed EconomyWorld.totals() in its own body, at the
    # same moment with no step interleaved, so it may pass
    # that dict in; year_snapshot() passes None and keeps
    # the independent _layer_totals() call, so the control
    # path is untouched. NOTE — audited 2026-10-26: do NOT
    # extend this reuse to other layers. BailWorld.
    # totals() does not carry Integration, MissingGaps,
    # Education, Environment, Innovation, or Economy keys
    # (only register_prison among the audited keys), so
    # reading those layers' values from top_totals would
    # zero them; their _layer_totals() calls are the only
    # source and must stay.
    eco_t = eco_totals if eco_totals is not None else _layer_totals(
        world, refs, "EconomyWorld")
    out["debt_principal_total"] = _f(eco_t.get("debt_principal_total", 0.0))
    out["debt_net_position_total"] = _f(eco_t.get("debt_net_position_total", 0.0))
    # Bail + prison: top world's totals() (BailWorld
    # merges MigrationSettlement totals and overwrites
    # register/security with MissingGaps counts).
    out["bail_set"] = _f(top_totals.get("bail_set", 0.0))
    out["bail_posted"] = _f(top_totals.get("bail_posted", 0.0))
    out["bail_refunded"] = _f(top_totals.get("bail_refunded", 0.0))
    out["bail_forfeited"] = _f(top_totals.get("bail_forfeited", 0.0))
    out["bail_expired"] = _f(top_totals.get("bail_expired", 0.0))
    out["prison_register"] = _f(top_totals.get("register_prison", 0.0))
    out["prison_security"] = _f(top_totals.get("security_prison", 0.0))
    out["prison_gap"] = out["prison_security"] - out["prison_register"]
    return out


def light_sample(world, refs):
    """One day's light sample: running totals and small
    town-keyed dicts only.  This is NOT snapshot(): it does
    not build markdown, does not write files, does not scan
    the religion changes list, and does not scan any
    history list.  The one growing dict it reads is the
    innovation patents dict (via InnovationWorld.totals());
    the sim itself iterates that dict per lab per day, so
    this adds no new asymptotic class.  MissingGaps totals
    scans the case register, which the sim itself rebuilds
    from the register every day in _step_register.
    """
    s = {}
    demo = refs.get("DemographicsWorld")
    pop = births = deaths = retire = elderly = labour = 0.0
    if demo is not None:
        pop = _f(demo.total_population)
        births = _f(demo.total_births)
        deaths = _f(demo.total_deaths)
        retire = _f(demo.total_retirements)
        for store in (getattr(demo, "cohorts", {}),
                      getattr(demo, "settlement_cohorts", {})):
            for c in store.values():
                elderly += _f(c.counts.get("elderly", 0.0)) if hasattr(c, "counts") else 0.0
                labour += _f(getattr(c, "labour_supply", 0.0))
    s.update({
        "population": pop, "births": births, "deaths": deaths,
        "retirements": retire, "elderly": elderly,
        "labour_supply_demo": labour,
        "dependency": (pop - labour) / labour if labour else 0.0,
    })
    cw = world.cw
    s.update({
        "operations": float(len(cw.operations)),
        "capital": _f(getattr(cw, "capital", 0.0)),
        "academia_stage": float(getattr(cw, "academia_stage", 0)),
        "backbone_graduates": _f(getattr(cw, "graduates_total", 0.0)),
    })
    try:
        tt = world.totals()
    except Exception:
        tt = {}
    s.update({
        "settlements": _f(tt.get("settlements_operating", 0.0)),
        "settlements_population": _f(tt.get("settlements_population", 0.0)),
        "counties_promoted": _f(tt.get("counties_promoted", 0.0)),
        "expansion_population_total": _f(tt.get("expansion_population_total", 0.0)),
        "capital_fund": _f(tt.get("capital_fund_balance", 0.0)),
        "capital_staff": _f(tt.get("capital_staff", 0.0)),
    })
    sn = refs.get("SafetyNetWorld")
    if sn is not None:
        pf = sn.pension_fund
        uf = sn.unemployment_fund
        s.update({
            "pension_balance": _f(pf.balance),
            "pensioners": float(sum(_f(v) for v in (pf.recipients_by_town or {}).values())),
            "unemployment_balance": _f(uf.balance),
            "unemployment_active": float(sum(_f(v) for v in (uf.recipients_by_town or {}).values())),
            "unemployment_expired": float(sum(_f(v) for v in (getattr(sn, "expired_cum", {}) or {}).values())),
            "welfare_recipients": float(sum(
                sum(_f(v) for v in (f.recipients_by_town or {}).values())
                for f in (getattr(sn, "welfare_funds", {}) or {}).values())),
            "welfare_balance": float(sum(_f(f.balance) for f in (getattr(sn, "welfare_funds", {}) or {}).values())),
        })
    else:
        s.update({k: 0.0 for k in ("pension_balance", "pensioners",
                                   "unemployment_balance", "unemployment_active",
                                   "unemployment_expired", "welfare_recipients",
                                   "welfare_balance")})
    it = _layer_totals(world, refs, "IntegrationWorld")
    s.update({
        "labour_supply_int": _f(it.get("labour_supply_total", 0.0)),
        "labour_allocated": _f(it.get("labour_allocated_total", 0.0)),
        "labour_shortage": _f(it.get("labour_shortage_total", 0.0)),
        "labour_shortage_days": _f(it.get("labour_shortage_days_total", 0.0)),
        "deaths_all_cause": _f(it.get("deaths_all_cause_total", 0.0)),
        "deaths_double_counted_eliminated": _f(it.get("deaths_double_counted_eliminated", 0.0)),
        "graduates_injected": _f(it.get("graduates_injected_total", 0.0)),
        "skill_index": _f(it.get("graduates_skill_index", 0.0)),
    })
    edu = refs.get("EducationWorld")
    if edu is not None:
        try:
            et = edu.totals()
        except Exception:
            et = {}
        s.update({
            "edu_schools": _f(et.get("operating", 0.0)),
            "edu_graduates": _f(et.get("graduates", 0.0)),
            "edu_unplaced_days": _f(et.get("unplaced_days_cum", 0.0)),
            "edu_enrolled_cum": _f(et.get("enrolled_cum", 0.0)),
        })
    else:
        s.update({k: 0.0 for k in ("edu_schools", "edu_graduates",
                                   "edu_unplaced_days", "edu_enrolled_cum")})
    env = refs.get("EnvironmentWorld")
    if env is not None:
        try:
            envt = env.totals()
        except Exception:
            envt = {}
        collapsed = sum(_f(envt.get(f"eco_{k}_collapsed", 0.0))
                        for k in ("forest", "farmland", "water_body", "wildlife"))
        s.update({
            "water": _f(envt.get("water_total", 0.0)),
            "timber": _f(envt.get("timber_total", 0.0)),
            "soil": _f(envt.get("soil_total", 0.0)),
            "pollution_avg": _f(envt.get("pollution_avg", 0.0)),
            "ecology_collapsed": collapsed,
        })
    else:
        s.update({k: 0.0 for k in ("water", "timber", "soil",
                                   "pollution_avg", "ecology_collapsed")})
    mt = _layer_totals(world, refs, "MissingGapsWorld")
    s.update({
        "food_stock": _f(mt.get("food_stock", 0.0)),
        "food_hunger_days": _f(mt.get("food_hunger_days", 0.0)),
        "food_hungry_cum": _f(mt.get("food_hungry_cum", 0.0)),
        "food_labour_lost": _f(mt.get("food_labour_lost", 0.0)),
        "care_homes": _f(mt.get("care_homes", 0.0)),
        "care_residents": _f(mt.get("care_residents", 0.0)),
        "care_carers": _f(mt.get("care_carers", 0.0)),
        "care_cash": _f(mt.get("care_cash", 0.0)),
        "register_cases": _f(mt.get("register_cases", 0.0)),
        "register_prison": _f(mt.get("register_prison", 0.0)),
        "register_end_to_end": _f(mt.get("register_end_to_end", 0.0)),
        "register_duplicate_eliminated": _f(mt.get("register_duplicate_eliminated", 0.0)),
        "income_recipients": _f(mt.get("income_recipients", 0.0)),
        "income_payments": _f(mt.get("income_payments", 0.0)),
        "income_balance": _f(mt.get("income_balance", 0.0)),
        "fire_policies": _f(mt.get("fire_policies", 0.0)),
        "fire_premiums": _f(mt.get("fire_premiums", 0.0)),
        "fire_claims": _f(mt.get("fire_claims", 0.0)),
        "fire_funds": _f(mt.get("fire_funds", 0.0)),
    })
    mg = _layer_obj(world, refs, "MissingGapsWorld")
    care_closed = 0
    try:
        care_closed = sum(1 for h in mg.care_homes.values() if getattr(h, "closed", False)) if mg is not None else 0
    except Exception:
        care_closed = 0
    s["care_closed"] = float(care_closed)
    inn = refs.get("InnovationWorld")
    if inn is not None:
        try:
            innt = inn.totals()
        except Exception:
            innt = {}
        labs = 0
        try:
            labs = sum(1 for lb in inn.labs.values() if getattr(lb, "status", "") == "operating")
        except Exception:
            labs = 0
        s.update({
            "patents_filed": _f(innt.get("patents_filed", 0.0)),
            "patents_granted": _f(innt.get("patents_granted", 0.0)),
            "patents_expired": _f(innt.get("patents_expired", 0.0)),
            "patents_pending": _f(innt.get("patents_pending", 0.0)),
            "patents_rejected": _f(innt.get("patents_rejected", 0.0)),
            "labs": float(labs),
            "projects_completed": _f(innt.get("projects_completed", 0.0)),
        })
    else:
        s.update({k: 0.0 for k in ("patents_filed", "patents_granted",
                                   "patents_expired", "patents_pending",
                                   "patents_rejected", "labs", "projects_completed")})
    eco = refs.get("EconomyWorld")
    ect_for_pkg = None
    if eco is not None:
        try:
            ect = eco.totals()
        except Exception:
            ect = {}
        # Phase reuse (Tier A item 9): this is the dict
        # _new_package_sample() needs for its debt keys, so
        # pass it in rather than recomputing EconomyWorld.
        # totals() a second time in the same sample. If
        # totals() raised, ect is {} and the debt keys read
        # 0.0 — exactly what _layer_totals()' own except
        # handler would have produced.
        ect_for_pkg = ect
        s.update({
            "price_index": _f(ect.get("index_end", 0.0)),
            "debt_defaults": _f(ect.get("debt_defaults", 0.0)),
            "debt_owed": _f(ect.get("debt_owed_total", 0.0)),
            "economy_dissolutions": float(len(getattr(eco, "dissolutions", []) or [])),
            "lantern_profit": _f(ect.get("lantern_profit_total", 0.0)),
            "insurer_profit": _f(ect.get("insurer_profit_total", 0.0)),
        })
    else:
        s.update({k: 0.0 for k in ("price_index", "debt_defaults", "debt_owed",
                                   "economy_dissolutions", "lantern_profit",
                                   "insurer_profit")})
    hou = refs.get("HousingWorld")
    if hou is not None:
        stocks = list((getattr(hou, "stocks", {}) or {}).values())
        h_stock = sum(_f(getattr(x, "total", 0.0)) for x in stocks)
        h_vac = sum(_f(getattr(x, "vacant", 0.0)) for x in stocks)
        h_rent = sum(_f(getattr(x, "rent", 0.0)) for x in stocks)
        h_cond = [_f(getattr(x, "condition", 0.0)) for x in stocks]
        s.update({
            "housing_stock": h_stock, "housing_vacant": h_vac,
            "housing_rent_mean": h_rent / max(1, len(h_cond)),
            "housing_condition_mean": sum(h_cond) / max(1, len(h_cond)),
        })
    else:
        s.update({k: 0.0 for k in ("housing_stock", "housing_vacant",
                                   "housing_rent_mean", "housing_condition_mean")})
    sec = refs.get("SecurityForcesWorld")
    if sec is not None:
        s.update({
            "security_forces": float(sum(1 for f in (getattr(sec, "forces", {}) or {}).values()
                                         if getattr(f, "status", "") == "operating")),
            "security_deployments": _prop(sec, "deployments_total"),
            "security_oversight": _prop(sec, "oversight_total"),
        })
    else:
        s.update({k: 0.0 for k in ("security_forces", "security_deployments",
                                   "security_oversight")})
    cb = refs.get("CentralBankWorld")
    s["bank_resolutions"] = float(len(getattr(cb, "resolutions", []) or [])) if cb is not None else 0.0
    rel = refs.get("ReligionCultureWorld")
    if rel is not None:
        try:
            rt = rel.totals()
        except Exception:
            rt = {}
        s.update({
            "religion_orgs": _f(rt.get("orgs_operating", 0.0)),
            "religion_splits": _f(rt.get("splits", 0.0)),
            "religion_merges": _f(rt.get("merges", 0.0)),
            "religion_dissolutions": _f(rt.get("dissolutions", 0.0)),
        })
    else:
        s.update({k: 0.0 for k in ("religion_orgs", "religion_splits",
                                   "religion_merges", "religion_dissolutions")})
    ind = refs.get("IndividualisationWorld")
    if ind is not None:
        s["landlord_sales"] = float(sum(1 for ld in (getattr(ind, "landlords", {}) or {}).values()
                                          if getattr(ld, "status", "") == "sold"))
    else:
        s["landlord_sales"] = 0.0
    hea = refs.get("HealthWorld")
    if hea is not None:
        try:
            ht = hea.totals()
        except Exception:
            ht = {}
        s["hospital_turned_away"] = _f(ht.get("turned_away", 0.0))
    else:
        s["hospital_turned_away"] = 0.0
    traits_obj = _layer_obj(world, refs, "PopulationTraitsWorld")
    traits = list(getattr(traits_obj, "traits", {}).values()) if traits_obj is not None else []
    if traits:
        s["trait_fear_mean"] = sum(_f(t.fear) for t in traits) / len(traits)
        s["trait_radicalisation_mean"] = sum(_f(t.radicalisation_pressure) for t in traits) / len(traits)
    else:
        s["trait_fear_mean"] = 0.0
        s["trait_radicalisation_mean"] = 0.0
    s.update(_new_package_sample(world, refs, tt, eco_totals=ect_for_pkg))
    # Guarantee every monthly key is present, in order.
    return {k: _f(s.get(k, 0.0)) for k in MONTHLY_KEYS}


def year_snapshot(world, refs):
    """Full snapshot at a year boundary ONLY (adapted from
    run_ten_year.snapshot for the BailWorld chain:
    top-world totals, then MissingGaps, then Integration,
    each found by type, never by a fixed .base offset).
    This is the independent control path used in tests:
    it does NOT call light_sample().  It is never called
    daily by the harness.
    """
    # Build independently from the same layers, but by
    # direct reads (mirroring run_ten_year.snapshot), not
    # by reusing light_sample, so a light-sample bug is
    # visible in the harness-vs-control test.
    cw = world.cw
    tt = world.totals()
    mt = _layer_totals(world, refs, "MissingGapsWorld")
    it = _layer_totals(world, refs, "IntegrationWorld")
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
    pop = births = deaths = retire = elderly = labour = 0.0
    if demo is not None:
        pop = _f(demo.total_population)
        births = _f(demo.total_births)
        deaths = _f(demo.total_deaths)
        retire = _f(demo.total_retirements)
        for store in (getattr(demo, "cohorts", {}), getattr(demo, "settlement_cohorts", {})):
            for c in store.values():
                elderly += _f(c.counts.get("elderly", 0.0)) if hasattr(c, "counts") else 0.0
                labour += _f(getattr(c, "labour_supply", 0.0))
    pension_bal = pensioners = unemp_bal = unemp_active = unemp_expired = 0.0
    welfare_recip = welfare_bal = 0.0
    if sn is not None:
        pf = sn.pension_fund
        pension_bal = _f(pf.balance)
        pensioners = sum(_f(v) for v in (pf.recipients_by_town or {}).values())
        uf = sn.unemployment_fund
        unemp_bal = _f(uf.balance)
        unemp_active = sum(_f(v) for v in (uf.recipients_by_town or {}).values())
        unemp_expired = sum(_f(v) for v in (getattr(sn, "expired_cum", {}) or {}).values())
        welfare_recip = sum(sum(_f(v) for v in (f.recipients_by_town or {}).values())
                            for f in (getattr(sn, "welfare_funds", {}) or {}).values())
        welfare_bal = sum(_f(f.balance) for f in (getattr(sn, "welfare_funds", {}) or {}).values())
    edu_schools = edu_grads = edu_unplaced = edu_enrolled = 0.0
    if edu is not None:
        for sch in (getattr(edu, "schools", {}) or {}).values():
            if getattr(sch, "status", "") == "operating":
                edu_schools += 1
            edu_grads += _f(getattr(sch, "graduates_cum", 0.0))
            edu_unplaced += _f(getattr(sch, "unplaced_days_cum", 0.0))
            edu_enrolled += _f(getattr(sch, "enrolled_cum", 0.0))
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
    price = debt_defaults = debt_owed = 0.0
    if eco is not None:
        try:
            ect = eco.totals()
            price = _f(ect.get("index_end", 0.0))
            debt_defaults = _f(ect.get("debt_defaults", 0.0))
            debt_owed = _f(ect.get("debt_owed_total", 0.0))
        except Exception:
            pass
    h_stock = h_vacant = h_rent = 0.0
    h_cond = []
    if hou is not None:
        for st in (getattr(hou, "stocks", {}) or {}).values():
            h_stock += _f(getattr(st, "total", 0.0)); h_vacant += _f(getattr(st, "vacant", 0.0))
            h_rent += _f(getattr(st, "rent", 0.0)); h_cond.append(_f(getattr(st, "condition", 0.0)))
    sec_forces = sec_deploy = sec_oversight = 0
    if sec is not None:
        sec_forces = sum(1 for f in (getattr(sec, "forces", {}) or {}).values() if getattr(f, "status", "") == "operating")
        sec_deploy = _prop(sec, "deployments_total")
        sec_oversight = _prop(sec, "oversight_total")
    cb_resol = len(getattr(cb, "resolutions", []) or []) if cb is not None else 0
    rel_orgs = rel_splits = rel_merges = rel_diss = 0
    if rel is not None:
        try:
            rt = rel.totals()
            rel_orgs = _f(rt.get("orgs_operating", 0.0))
            rel_splits = _f(rt.get("splits", 0.0))
            rel_merges = _f(rt.get("merges", 0.0))
            rel_diss = _f(rt.get("dissolutions", 0.0))
        except Exception:
            pass
    landlord_sales = 0
    if ind is not None:
        landlord_sales = sum(1 for ld in (getattr(ind, "landlords", {}) or {}).values()
                             if getattr(ld, "status", "") == "sold")
    turned_away = 0.0
    if hea is not None:
        turned_away = sum(_f(getattr(o, "turned_away_cum", 0.0)) for o in (getattr(hea, "outbreaks", {}) or {}).values())
    care_closed = 0
    mg = _layer_obj(world, refs, "MissingGapsWorld")
    if mg is not None and hasattr(mg, "care_homes"):
        care_closed = sum(1 for h in mg.care_homes.values() if getattr(h, "closed", False))
    out = {
        "day": world.day, "population": pop, "births": births, "deaths": deaths,
        "retirements": retire, "elderly": elderly,
        "elderly_share": elderly / pop if pop else 0.0,
        "labour_supply_demo": labour, "dependency": (pop - labour) / labour if labour else 0.0,
        "operations": len(cw.operations), "capital": _f(getattr(cw, "capital", 0.0)),
        "academia_stage": int(getattr(cw, "academia_stage", 0)),
        "backbone_graduates": _f(getattr(cw, "graduates_total", 0.0)),
        "settlements": _f(tt.get("settlements_operating", 0.0)),
        "settlements_population": _f(tt.get("settlements_population", 0.0)),
        "counties_promoted": _f(tt.get("counties_promoted", 0.0)),
        "expansion_population_total": _f(tt.get("expansion_population_total", 0.0)),
        "capital_fund": _f(tt.get("capital_fund_balance", 0.0)),
        "capital_staff": _f(tt.get("capital_staff", 0.0)),
        "pension_balance": pension_bal, "pensioners": pensioners,
        "unemployment_balance": unemp_bal,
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
        "edu_unplaced_days": edu_unplaced, "edu_enrolled_cum": edu_enrolled,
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
        "lantern_profit": _f(eco.totals().get("lantern_profit_total", 0.0)) if eco is not None else 0.0,
        "insurer_profit": _f(eco.totals().get("insurer_profit_total", 0.0)) if eco is not None else 0.0,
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
    out.update(_new_package_sample(world, refs, tt))
    traits_obj = _layer_obj(world, refs, "PopulationTraitsWorld")
    traits = list(getattr(traits_obj, "traits", {}).values()) if traits_obj is not None else []
    if traits:
        out["trait_fear_mean"] = sum(_f(t.fear) for t in traits) / len(traits)
        out["trait_radicalisation_mean"] = sum(_f(t.radicalisation_pressure) for t in traits) / len(traits)
    else:
        out["trait_fear_mean"] = 0.0
        out["trait_radicalisation_mean"] = 0.0
    return out


def identity_at_year(world, refs, initial_trade_stock):
    """One year-boundary identity row.  Call ONLY at a year
    boundary (or in a test, for the current day).  All
    values are reads; nothing here writes sim state."""
    demo = refs.get("DemographicsWorld")
    integ = refs.get("IntegrationWorld")
    pop = births = deaths = 0.0
    if demo is not None:
        pop = _f(demo.total_population)
        births = _f(demo.total_births)
        deaths = _f(demo.total_deaths)
    demo_gap = pop - (27000.0 + births - deaths)
    fund_rows = {}
    fund_max = 0.0
    fund_max_name = ""
    if integ is not None:
        for name, fund in (getattr(integ, "funds", {}) or {}).items():
            md = _f(getattr(fund, "max_discrepancy", 0.0))
            fund_rows[name] = md
            if md > fund_max:
                fund_max = md
                fund_max_name = name
        try:
            it = integ.totals()
        except Exception:
            it = {}
    else:
        it = {}
    disease = _f(it.get("deaths_disease_total", 0.0))
    emergency = _f(it.get("deaths_emergency_total", 0.0))
    other = _f(it.get("deaths_other_total", 0.0))
    all_cause = _f(it.get("deaths_all_cause_total", 0.0))
    attributed = disease + emergency + other
    excess = _f(it.get("deaths_excess_total", 0.0))
    grad_injected = _f(it.get("graduates_injected_total", 0.0))
    trade_stock = _f(it.get("trade_stock_total", 0.0))
    trade_change = trade_stock - _f(initial_trade_stock)
    labour_claims = _f(it.get("labour_claims_total", 0.0))
    labour_supply = _f(it.get("labour_supply_total", 0.0))
    capital = _f(getattr(world.cw, "capital", 0.0))
    ops = float(len(world.cw.operations))
    # Float forward vs reverse: a concrete, documented list.
    values = []
    if integ is not None:
        values.extend(float(v) for v in (getattr(integ, "labour_supply_by_town", {}) or {}).values())
        values.extend(float(f.balance) for f in (getattr(integ, "funds", {}) or {}).values())
    mg = _layer_obj(world, refs, "MissingGapsWorld")
    try:
        values.extend(float(f.stock) for f in (getattr(mg, "food", {}) or {}).values()) if mg is not None else []
    except Exception:
        pass
    forward = sum(values)
    reverse = sum(reversed(values))
    return {
        "day": world.day,
        "year": world.day // YEAR_DAYS if world.day else 0,
        "demographics_total": pop,
        "births": births,
        "deaths": deaths,
        "demographics_gap": demo_gap,
        "fund_max_discrepancy": fund_max,
        "fund_max_discrepancy_fund": fund_max_name,
        "fund_max_discrepancy_by_fund": fund_rows,
        "deaths_attributed": attributed,
        "deaths_all_cause": all_cause,
        "deaths_attributed_minus_all_cause": attributed - all_cause,
        "deaths_excess": excess,
        "graduates_injected": grad_injected,
        "trade_stock": trade_stock,
        "trade_stock_initial": _f(initial_trade_stock),
        "trade_stock_change": trade_change,
        "graduates_minus_trade_change": grad_injected - trade_change,
        "labour_claims": labour_claims,
        "labour_supply": labour_supply,
        "labour_claims_minus_supply": labour_claims - labour_supply,
        "capital": capital,
        "operations": ops,
        "capital_per_operation": capital / ops if ops else 0.0,
        "capital_per_capita": capital / pop if pop else 0.0,
        "float_forward": forward,
        "float_reverse": reverse,
        "float_diff": forward - reverse,
    }


def _fund_exhaustion(sample):
    """(fund_name or None) for the first exhausted fund in
    a fixed order.  P2 wiring: funds floor at $0, so a
    negative balance can never occur in a run; the live
    exhaustion signal is a fund at $0 while beneficiaries
    still draw on it (e.g. the pension fund at $0 with
    pensioners drawing).  An unformed fund reads $0 with
    zero beneficiaries and is NOT an exhaustion, so the
    recipients guard keeps the day-1 artefact guard intact.
    """
    for name, bal_key, rec_key in (
            ("pension", "pension_balance", "pensioners"),
            ("unemployment", "unemployment_balance", "unemployment_active"),
            ("welfare", "welfare_balance", "welfare_recipients"),
            ("income", "income_balance", "income_recipients"),
            ("fire", "fire_funds", "fire_policies")):
        if sample.get(bal_key, 1.0) <= 0.0 and sample.get(rec_key, 0.0) > 0:
            return name
    return None


def check_thresholds(sample, day, thresholds, log, refs, world,
                     collapsed_new, settlements_new, initial_stage):
    """Record first crossings only.  `thresholds` maps name
    -> log entry dict; `log` is the ordered list.  Returns
    the list of entries newly recorded today (for the
    progress log).  Collapsed / settlement events are
    recorded per (town, type) / per settlement in the log
    as well, but the family first-crossing is recorded
    once."""
    new = []

    def record(name, label, town="", type_= "", identity=""):
        if name in thresholds:
            return
        entry = {"day": day, "name": name, "label": label,
                 "town": town, "type": type_, "identity": identity,
                 "status": "crossed"}
        thresholds[name] = entry
        log.append(entry)
        new.append(entry)

    # Ecosystem collapse: per-pair events first, then family.
    for (town, type_) in sorted(collapsed_new):
        log.append({"day": day, "name": "ecosystem_collapse_event",
                    "label": f"ecosystem collapse: {type_} in {town}",
                    "town": town, "type": type_, "identity": "",
                    "status": "crossed"})
        new.append(log[-1])
    if collapsed_new:
        first_town, first_type = sorted(collapsed_new)[0]
        record("ecosystem_collapse", "first ecosystem collapse",
               town=first_town, type_=first_type)
    for sname, s in sorted(settlements_new.items()):
        log.append({"day": day, "name": "settlement_formation_event",
                    "label": f"settlement formed: {sname}",
                    "town": sname, "type": getattr(s, "trigger", ""),
                    "identity": f"formed_day={getattr(s, 'formed_day', day)}",
                    "status": "crossed"})
        new.append(log[-1])
    if settlements_new:
        first_name = sorted(settlements_new)[0]
        record("settlement_formation", "first settlement formation",
               town=first_name)
    if sample.get("debt_defaults", 0.0) > 0:
        record("debt_default", "first government debt default")
    if sample.get("labour_shortage", 0.0) > 0:
        record("labour_shortage", "first labour shortage")
    if sample.get("unemployment_expired", 0.0) > 0:
        record("unemployment_expiry", "first unemployment expiry")
    if sample.get("patents_expired", 0) > 0:
        record("patent_expiry", "first patent expiry")
    if sample.get("counties_promoted", 0.0) > 0:
        # Identity: first settlement with a county, if any.
        ident = ""
        for sname, s in sorted(_current_settlements(world).items()):
            counties = getattr(s, "counties", []) or []
            if counties:
                ident = f"{sname}: {counties[0]}"
                break
        record("county_promotion", "first county promotion", identity=ident)
    if sample.get("bank_resolutions", 0) > 0:
        ident = ""
        cb = refs.get("CentralBankWorld")
        if cb is not None and getattr(cb, "resolutions", None):
            r = cb.resolutions[-1]
            ident = f"{getattr(r, 'bank_name', '')} in {getattr(r, 'town', '')}"
        record("bank_failure_resolution", "first bank failure/resolution", identity=ident)
    if sample.get("economy_dissolutions", 0) > 0:
        ident = ""
        eco = refs.get("EconomyWorld")
        if eco is not None and getattr(eco, "dissolutions", None):
            d = eco.dissolutions[-1]
            ident = f"{getattr(d, 'name', '')} in {getattr(d, 'town', '')}"
        record("corporate_dissolution", "first corporate dissolution", identity=ident)
    fund = _fund_exhaustion(sample)
    if fund is not None:
        record("fund_exhaustion",
               "first fund exhaustion (fund at $0 while beneficiaries still draw)",
               identity=f"fund={fund}")
    if sample.get("care_closed", 0) > 0:
        ident = ""
        mg = None
        try:
            mg = refs.get("MissingGapsWorld") if hasattr(refs, "get") else None
        except Exception:
            mg = None
        if mg is None:
            mg = _find_in_chain(world, "MissingGapsWorld")
        try:
            closed_towns = [t for t, h in mg.care_homes.items() if getattr(h, "closed", False)] if mg is not None else []
            ident = ",".join(sorted(closed_towns))
        except Exception:
            pass
        record("care_closure", "first care closure", identity=ident)
    if sample.get("hospital_turned_away", 0.0) > 0:
        record("hospital_turned_away", "first hospital turned-away")
    if sample.get("religion_merges", 0.0) > 0 or sample.get("religion_dissolutions", 0.0) > 0:
        record("religion_merge_dissolution", "first religion merge or dissolution",
               identity=f"merges={sample.get('religion_merges', 0.0):.0f} "
                        f"dissolutions={sample.get('religion_dissolutions', 0.0):.0f}")
    if sample.get("landlord_sales", 0) > 0:
        record("landlord_sale", "first pop landlord sale")
    stage = sample.get("academia_stage", 0.0)
    if stage != _f(initial_stage):
        record("academia_stage_change", "first academia stage change",
               identity=f"stage {initial_stage} -> {stage:.0f}")
    # P2 wiring: stage 5 is unreachable (construction and
    # generation advance only to stage 4), so the old
    # academia_stage_5 threshold is repointed at the real
    # ceiling. A run that starts at stage 4 never "reaches"
    # it, so the initial-stage guard keeps that case silent.
    if stage >= 4 and _f(initial_stage) < 4:
        record("academia_top_stage", "academia reaches top stage (stage 4)",
               identity=f"stage {stage:.0f}")
    return new


class MonthlyAccumulator:
    """Incremental monthly aggregates: running sums only."""

    def __init__(self):
        self.sums = {k: 0.0 for k in MONTHLY_KEYS}
        self.count = 0
        self.last = None

    def add(self, sample):
        for k in MONTHLY_KEYS:
            self.sums[k] += _f(sample.get(k, 0.0))
        self.count += 1
        self.last = dict(sample)

    def row(self, month_end_day, partial=False):
        n = max(1, self.count)
        out = {"month": (month_end_day - 1) // MONTH_DAYS + 1,
               "month_end_day": month_end_day,
               "days_in_month": self.count,
               "partial": "yes" if partial else "no"}
        for k in MONTHLY_KEYS:
            out[f"{k}_mean"] = self.sums[k] / n
            out[f"{k}_end"] = _f((self.last or {}).get(k, 0.0))
        return out

    def reset(self):
        self.sums = {k: 0.0 for k in MONTHLY_KEYS}
        self.count = 0
        self.last = None


def _write_csv(path, fieldnames, rows):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def _append_csv_row(path, fieldnames, row):
    exists = Path(path).exists()
    with open(path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        if not exists:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in fieldnames})


def _append_progress(progress_path, line):
    if progress_path is None:
        return
    Path(progress_path).parent.mkdir(parents=True, exist_ok=True)
    with open(progress_path, "a") as fh:
        fh.write(line + "\n")


def _year_md(snap, identity_row):
    lines = [f"# Year {snap['day'] // YEAR_DAYS} -- day {snap['day']}\n\n"]
    for k in sorted(snap):
        if k in ("ecology", "seasons_seen"):
            continue
        v = snap[k]
        if isinstance(v, float):
            lines.append(f"- {k}: {v:,.2f}\n")
        else:
            lines.append(f"- {k}: {v}\n")
    eco = snap.get("ecology", {}) or {}
    lines.append("- ecology forest: {:,.1f}; farmland: {:,.1f}; water_body: {:,.1f}; wildlife: {:,.1f}\n".format(
        eco.get("forest", 0.0), eco.get("farmland", 0.0),
        eco.get("water_body", 0.0), eco.get("wildlife", 0.0)))
    lines.append(f"- seasons seen: {', '.join(snap.get('seasons_seen', []))}\n")
    if identity_row is not None:
        lines.append("\n## Year-boundary identity series (this year)\n\n")
        for k in ("demographics_gap", "fund_max_discrepancy", "fund_max_discrepancy_fund",
                  "deaths_attributed_minus_all_cause", "deaths_excess",
                  "graduates_minus_trade_change", "labour_claims_minus_supply",
                  "capital_per_operation", "capital_per_capita", "float_diff"):
            lines.append(f"- {k}: {identity_row.get(k)}\n")
    return "".join(lines)


def _harness_state(initial_trade_stock, initial_stage, monthly_rows,
                   year_snaps, identity_rows, thresholds, threshold_log,
                   timings, prev_collapsed, prev_settlements, acc,
                   elapsed_prior=0.0):
    """The harness state that must travel with a checkpoint.
    It is pickled in ONE graph with the world (see
    world_sim/checkpoint.py), so prev_settlements objects are
    the same objects as in the world, not copies."""
    return {
        "initial_trade_stock": initial_trade_stock,
        "initial_stage": initial_stage,
        "monthly_rows": monthly_rows,
        "year_snaps": year_snaps,
        "identity_rows": identity_rows,
        "thresholds": thresholds,
        "threshold_log": threshold_log,
        "timings": timings,
        "prev_collapsed": prev_collapsed,
        "prev_settlements": prev_settlements,
        "acc_sums": dict(acc.sums),
        "acc_count": acc.count,
        "acc_last": acc.last,
        "elapsed_prior": elapsed_prior,
    }


def run_long_run(days, output_dir, progress_path=None, seed=SEED,
                 verbose=True, _force_collapse=None,
                 checkpoint_dir=None, checkpoint_every=DEFAULT_CHECKPOINT_EVERY,
                 resume_from=None):
    """Run to day `days` (ABSOLUTE target day, not additional
    days) of BailWorld with period export only.
    Returns a result dict containing the world (for
    independent validation by the caller), monthly rows,
    year snapshots, identity rows, threshold log, timings,
    and the list of files written.

    `_force_collapse` is a TEST-ONLY hook: (town, type) to
    mark collapsed in the environment layer before stepping,
    so a test can prove the harness records town/type
    end-to-end without waiting for a natural collapse.
    It is not exposed by the CLI and is not a sim rule.
    It is ignored on resume (a forced collapse before a
    checkpoint is already in the checkpoint state).

    Checkpoint / resume (forward-only, see
    world_sim/checkpoint.py): if `checkpoint_dir` is given,
    the full world + harness state is checkpointed at
    every `checkpoint_every` days, but only at month
    boundaries in practice (the harness checkpoints after
    the month/year blocks for a day, and the default
    checkpoint_every is 30).  If `resume_from` is given
    (a checkpoint directory or file), the latest / named
    checkpoint is loaded, its config is verified against
    `seed` / population_growth / the iron town, period CSVs
    are rewritten from checkpoint state (so months are
    never duplicated), and stepping continues from
    checkpoint day + 1 to `days`.  Config mismatch, a
    missing checkpoint, or a checkpoint day already at
    or beyond `days` raises instead of silently
    continuing a different world.  Library default is
    NO checkpointing (checkpoint_dir=None); the CLI
    defaults checkpoint_dir to <output-dir>/checkpoints.
    """
    if checkpoint_every is not None and int(checkpoint_every) <= 0:
        raise ValueError("checkpoint_every must be positive or None")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    monthly_path = output_dir / "MonthlyAggregates.csv"
    threshold_path = output_dir / "ThresholdLog.csv"
    identity_path = output_dir / "IdentitySeries.csv"
    if resume_from is None:
        for p in (monthly_path, threshold_path, identity_path):
            if p.exists():
                p.unlink()
    monthly_fields = ["month", "month_end_day", "days_in_month", "partial"] + \
        [f"{k}_mean" for k in MONTHLY_KEYS] + [f"{k}_end" for k in MONTHLY_KEYS]
    threshold_fields = ["day", "name", "label", "town", "type", "identity", "status"]
    identity_fields = ["day", "year", "demographics_total", "births", "deaths",
                       "demographics_gap", "fund_max_discrepancy",
                       "fund_max_discrepancy_fund", "deaths_attributed",
                       "deaths_all_cause", "deaths_attributed_minus_all_cause",
                       "deaths_excess", "graduates_injected", "trade_stock",
                       "trade_stock_initial", "trade_stock_change",
                       "graduates_minus_trade_change", "labour_claims",
                       "labour_supply", "labour_claims_minus_supply",
                       "capital", "operations", "capital_per_operation",
                       "capital_per_capita", "float_forward", "float_reverse",
                       "float_diff"]
    if resume_from is not None:
        # -- Resume branch: load, verify BEFORE unpickling
        # is impossible for the world itself (pickle), so
        # verify the sidecar metadata first, then load.
        # Only checkpoints from the user's own directory
        # may be loaded; see world_sim/checkpoint.py header.
        pkl_path = resolve_resume_path(resume_from)
        meta = metadata_for(pkl_path)
        if meta is None or meta.get("seed") is None:
            raise CheckpointConfigError(
                f"checkpoint {pkl_path} has no verifiable sidecar metadata; "
                "refusing to resume without a seed/mode/capital check")
        from world_sim.checkpoint import expected_fingerprint as _expected_fp
        from world_sim.checkpoint import verify_config as _verify_config
        _verify_config(meta, seed=seed, expansion_mode="population_growth",
                       capital_town=TOWN_IRON,
                       fingerprint=_expected_fp(seed=seed, capital_town=TOWN_IRON))
        ckpt_day = int(meta.get("day", -1))
        if ckpt_day >= int(days):
            raise ValueError(
                f"checkpoint day {ckpt_day} is already at or beyond target days {days}; "
                "nothing to resume")
        world, hs, _meta = load_checkpoint(pkl_path)
        if int(getattr(world, "day", -1)) != ckpt_day:
            raise ValueError(
                f"checkpoint world day {getattr(world, 'day', None)} != metadata day {ckpt_day}; "
                "refusing to resume a mismatched checkpoint")
        refs = Refs(world)
        initial_trade_stock = _f(hs.get("initial_trade_stock", 0.0))
        initial_stage = _f(hs.get("initial_stage", 0.0))
        acc = MonthlyAccumulator()
        acc.sums = dict(hs.get("acc_sums", {k: 0.0 for k in MONTHLY_KEYS}))
        acc.count = int(hs.get("acc_count", 0))
        acc.last = hs.get("acc_last")
        monthly_rows = list(hs.get("monthly_rows", []))
        year_snaps = list(hs.get("year_snaps", []))
        identity_rows = list(hs.get("identity_rows", []))
        thresholds = dict(hs.get("thresholds", {}))
        threshold_log = list(hs.get("threshold_log", []))
        timings = list(hs.get("timings", []))
        prev_collapsed = set(hs.get("prev_collapsed", set()))
        prev_settlements = dict(hs.get("prev_settlements", {}))
        elapsed_prior = float(hs.get("elapsed_prior", 0.0))
        # Rewrite period CSVs from checkpoint state: this
        # truncates any months/years/thresholds after the
        # checkpoint day (the named-older case) and makes
        # the latest-checkpoint case idempotent.  Year
        # files after the checkpoint year are deleted;
        # year files at or before it are already correct
        # and are left in place.
        _write_csv(monthly_path, monthly_fields, monthly_rows)
        _write_csv(threshold_path, threshold_fields, threshold_log)
        _id_rows = []
        for ident in identity_rows:
            _id_rows.append({k: ident.get(k, "") for k in identity_fields})
        _write_csv(identity_path, identity_fields, _id_rows)
        keep_year = ckpt_day // YEAR_DAYS
        for yf in output_dir.glob("Year_*.md"):
            try:
                yn = int(yf.stem.split("_")[1])
            except Exception:
                continue
            if yn > keep_year:
                yf.unlink()
        _append_progress(progress_path,
                         f"RESUME from checkpoint day {ckpt_day} "
                         f"file={pkl_path} target_days={days} seed={seed}")
        checkpoint_files = []
    else:
        _append_csv_row(monthly_path, monthly_fields, {})  # header only, via empty row trick
        # Rewrite header-only files cleanly (the trick above wrote
        # an empty row; replace with header only).
        for path, fields in ((monthly_path, monthly_fields),
                             (threshold_path, threshold_fields),
                             (identity_path, identity_fields)):
            with open(path, "w", newline="") as fh:
                csv.DictWriter(fh, fieldnames=fields).writeheader()

        # BailWorld takes seed only: its SettlementBackboneWorld
        # base defaults to expansion_mode="population_growth" and
        # capital_town=CAPITAL_TOWN, which is exactly the harness's
        # fixed config (and exactly what checkpoint metadata
        # verifies on resume).  Passing those kwargs here would
        # raise TypeError; the config is not changed, only the
        # constructor surface is narrower.
        world = BailWorld(seed=seed)
        refs = Refs(world)
        integ = refs.get("IntegrationWorld")
        initial_trade_stock = 0.0
        if integ is not None:
            try:
                initial_trade_stock = _f(integ.totals().get("trade_stock_total", 0.0))
            except Exception:
                initial_trade_stock = 0.0
        initial_stage = _f(getattr(world.cw, "academia_stage", 0))
        if _force_collapse is not None:
            env = refs.get("EnvironmentWorld")
            if env is not None:
                town, type_ = _force_collapse
                te = env._ensure(town)
                te.eco_collapsed[type_] = True

        _append_progress(progress_path,
                         f"RUN START days={days} seed={seed} mode=population_growth "
                         f"capital=the iron town first-entry-only day-22-coal-only")
        acc = MonthlyAccumulator()
        monthly_rows = []
        year_snaps = []
        identity_rows = []
        thresholds = {}
        threshold_log = []
        timings = []
        elapsed_prior = 0.0
        # Day-0 collapsed set is empty by construction (the
        # environment layer only ensures towns on its first
        # step).  Do NOT seed it from the post-force state:
        # a test-forced collapse must be recorded as new on
        # day 1, and a natural day-1 collapse is new as well.
        prev_collapsed = set()
        prev_settlements = _current_settlements(world)
        checkpoint_files = []
    t_start = time.perf_counter()
    while world.day < days:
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
        sample = light_sample(world, refs)
        acc.add(sample)
        cur_collapsed = _current_collapsed(refs)
        collapsed_new = cur_collapsed - prev_collapsed
        prev_collapsed = cur_collapsed
        cur_settlements = _current_settlements(world)
        settlements_new = {k: v for k, v in cur_settlements.items()
                           if k not in prev_settlements}
        prev_settlements = cur_settlements
        new_entries = check_thresholds(sample, world.day, thresholds, threshold_log,
                                       refs, world, collapsed_new, settlements_new,
                                       initial_stage)
        for e in new_entries:
            _append_csv_row(threshold_path, threshold_fields, e)
            if e["name"] not in ("ecosystem_collapse_event", "settlement_formation_event"):
                _append_progress(progress_path,
                                 f"THRESHOLD day {e['day']}: {e['label']} "
                                 f"town={e['town']} type={e['type']} identity={e['identity']}")
        if world.day % MONTH_DAYS == 0:
            row = acc.row(world.day, partial=False)
            monthly_rows.append(row)
            _append_csv_row(monthly_path, monthly_fields, row)
            _append_progress(progress_path,
                             f"MONTH day {world.day}: pop {sample['population']:,.1f}, "
                             f"ops {sample['operations']:.0f}, capital ${sample['capital']:,.2f}, "
                             f"settlements {sample['settlements']:.0f}, "
                             f"food {sample['food_stock']:,.1f}")
            if verbose:
                print(f"  day {world.day}: pop {sample['population']:,.1f}, "
                      f"ops {sample['operations']:.0f}, capital ${sample['capital']:,.2f}, "
                      f"settlements {sample['settlements']:.0f}", flush=True)
            acc.reset()
        if world.day % YEAR_DAYS == 0:
            snap = year_snapshot(world, refs)
            ident = identity_at_year(world, refs, initial_trade_stock)
            year_snaps.append(snap)
            identity_rows.append(ident)
            (output_dir / f"Year_{world.day // YEAR_DAYS:02d}.md").write_text(_year_md(snap, ident))
            id_row = {k: ident.get(k, "") for k in identity_fields}
            id_row["fund_max_discrepancy_fund"] = ident.get("fund_max_discrepancy_fund", "")
            _append_csv_row(identity_path, identity_fields, id_row)
            _append_progress(progress_path,
                             f"YEAR day {world.day}: pop {snap['population']:,.1f}, "
                             f"ops {snap['operations']}, capital ${snap['capital']:,.2f}, "
                             f"demographics_gap {ident['demographics_gap']:.2f}, "
                             f"float_diff {ident['float_diff']:.3g}")
            if verbose:
                print(f"Year {world.day // YEAR_DAYS} (day {world.day}): "
                      f"pop {snap['population']:,.1f}, ops {snap['operations']}, "
                      f"capital ${snap['capital']:,.2f}", flush=True)
        # Checkpoint AFTER the month row and the year row
        # for this day are written, so a resumed run never
        # re-emits a completed month or year.  Default
        # every 30 days (month boundaries); a checkpoint
        # at a non-month day would still be valid, because
        # the accumulator state travels with it, but the
        # harness only checkpoints here, at period ends.
        if checkpoint_dir is not None and checkpoint_every is not None \
                and world.day % int(checkpoint_every) == 0:
            hs = _harness_state(initial_trade_stock, initial_stage, monthly_rows,
                                year_snaps, identity_rows, thresholds, threshold_log,
                                timings, prev_collapsed, prev_settlements, acc,
                                elapsed_prior=elapsed_prior + (time.perf_counter() - t_start))
            info = save_checkpoint(checkpoint_dir, world, hs, seed=seed,
                                   expansion_mode="population_growth",
                                   capital_town=TOWN_IRON)
            checkpoint_files.append(info["path"])
            _append_progress(progress_path,
                             f"CHECKPOINT day {world.day}: {info['path']} "
                             f"size={info['size_bytes']} bytes "
                             f"write={info['write_seconds']:.3f}s")
    if acc.count > 0:
        row = acc.row(world.day, partial=True)
        monthly_rows.append(row)
        _append_csv_row(monthly_path, monthly_fields, row)
        _append_progress(progress_path,
                         f"MONTH-PARTIAL day {world.day}: {acc.count} days, "
                         f"pop {row['population_end']:,.1f}")
    # Still-0 rows, appended at the end (honest, not filled).
    for name, label in THRESHOLD_FAMILIES:
        if name not in thresholds:
            row = {"day": "", "name": name, "label": label,
                   "town": "", "type": "", "identity": "", "status": "still-0"}
            _append_csv_row(threshold_path, threshold_fields, row)
            threshold_log.append(row)
    step_wall = sum(dt for _, dt in timings)
    # Cumulative across segments on a resumed run (timings
    # are already cumulative, so total_wall must be too,
    # or a resumed RunSummary would show step_wall >
    # total_wall, which is impossible for one segment).
    total_wall = elapsed_prior + (time.perf_counter() - t_start)
    # Timing blocks (15-day blocks, step time only, as in
    # prior pilots, so the main agent's gate re-measurement
    # is comparable).
    blocks = []
    for start in range(1, days + 1, 15):
        vals = [dt for d, dt in timings if start <= d < start + 15]
        if vals:
            blocks.append({"days": f"{start}-{start + len(vals) - 1}",
                           "avg_s_per_day": sum(vals) / len(vals),
                           "total_s": sum(vals)})
    summary_lines = [
        "# Run Summary -- Long-run harness (period export only)\n\n",
        f"- Run: {days} days, seed {seed}, mode population_growth, capital the iron town, "
        "single country the first entry only.\n",
        "- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n",
        f"- Step wall time (world.step only): {step_wall:.1f} s; total harness wall: {total_wall:.1f} s.\n",
        f"- Monthly rows: {len(monthly_rows)}; year files: {len(year_snaps)}; "
        f"identity rows: {len(identity_rows)}; threshold log entries: {len(threshold_log)}.\n",
        "- No daily snapshot, no daily files, no per-entity files.  Progress log alone "
        "does not resume a run; forward-only checkpoint/resume (world_sim/checkpoint.py) "
        "does, from the last month-boundary checkpoint.  No rollback / branch-restore.\n",
        "\n## Timing blocks (step time only, 15-day blocks)\n\n",
    ]
    for b in blocks:
        summary_lines.append(f"- Days {b['days']}: {b['avg_s_per_day']:.4f} s/day, total {b['total_s']:.2f} s\n")
    summary_lines.append("\n## Threshold crossings (day, or still-0)\n\n")
    for name, label in THRESHOLD_FAMILIES:
        if name in thresholds:
            e = thresholds[name]
            summary_lines.append(f"- {label}: day {e['day']} town={e['town']} type={e['type']} identity={e['identity']}\n")
        else:
            summary_lines.append(f"- {label}: still-0 at day {days}\n")
    summary_lines.append("\n## Year boundaries\n\n")
    for snap, ident in zip(year_snaps, identity_rows):
        summary_lines.append(
            f"- Year {snap['day'] // YEAR_DAYS} day {snap['day']}: population {snap['population']:,.1f}, "
            f"operations {snap['operations']}, capital ${snap['capital']:,.2f}, "
            f"demographics_gap {ident['demographics_gap']:.2f}, "
            f"float_diff {ident['float_diff']:.3g}\n")
    summary_lines.append(
        "\n## Caveats\n\n"
        "- Monthly means are means of daily light samples; end values are the last day's sample.\n"
        "- Ecosystem collapse town/type is recorded by daily polling of the environment layer's "
        "per-town/per-type collapsed state; collapse thresholds and rules are unchanged.\n"
        "- Graduates-injected minus trades-stock change is expected to be non-zero: graduates do not "
        "write into the trades ledger (a known ledger gap, recorded, not hidden).\n"
        "- Layer ledgers are never added to backbone totals.\n"
        "- No LLM call, no voting, no god-mode interventions, no rollback, no second country. "
        "Checkpoint/resume is forward-only, from the user's own checkpoint directory.\n")
    (output_dir / "RunSummary.md").write_text("".join(summary_lines))
    _append_progress(progress_path,
                     f"RUN END days={days} step_wall={step_wall:.1f}s total_wall={total_wall:.1f}s "
                     f"monthly_rows={len(monthly_rows)} year_files={len(year_snaps)}")
    files = sorted(str(p.relative_to(output_dir)) for p in output_dir.iterdir() if p.is_file())
    return {
        "world": world, "refs": refs, "days": days,
        "monthly_rows": monthly_rows, "year_snaps": year_snaps,
        "identity_rows": identity_rows, "thresholds": thresholds,
        "threshold_log": threshold_log, "timings": timings,
        "blocks": blocks, "step_wall": step_wall, "total_wall": total_wall,
        "files": files, "output_dir": str(output_dir),
        "initial_trade_stock": initial_trade_stock,
        "checkpoint_dir": str(checkpoint_dir) if checkpoint_dir is not None else None,
        "checkpoint_files": checkpoint_files,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS)
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    ap.add_argument("--progress-path", type=Path, default=DEFAULT_PROGRESS)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--checkpoint-dir", type=Path, default=None,
                    help="Directory for month-boundary checkpoints; "
                         "default <output-dir>/checkpoints (workspace, never /tmp for a real run).")
    ap.add_argument("--checkpoint-every", type=int, default=DEFAULT_CHECKPOINT_EVERY,
                    help="Checkpoint every N days (default 30, month boundaries).")
    ap.add_argument("--resume-from", type=Path, default=None,
                    help="Checkpoint directory (latest inside it) or a single "
                         "checkpoint file to resume forward from. Config must match.")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    ckpt_dir = args.checkpoint_dir if args.checkpoint_dir is not None \
        else (args.output_dir / "checkpoints")
    result = run_long_run(args.days, args.output_dir, progress_path=args.progress_path,
                          seed=args.seed, verbose=not args.quiet,
                          checkpoint_dir=ckpt_dir,
                          checkpoint_every=args.checkpoint_every,
                          resume_from=args.resume_from)
    print(f"LONG RUN DONE: {args.days} days, step wall {result['step_wall']:.1f}s, "
          f"files {len(result['files'])} in {args.output_dir}")
    print(f"Files: {', '.join(result['files'])}")
    if result["blocks"]:
        print(f"First block: {result['blocks'][0]['avg_s_per_day']:.4f} s/day; "
              f"last block: {result['blocks'][-1]['avg_s_per_day']:.4f} s/day")


if __name__ == "__main__":
    main()
