"""Distribution niche-lane evidence run (2026-11-11).

Runs the named composite run world for 360 days at seed
20261024 and measures the niche lane only:

  HouseholdCashWorld over F5World over FertilityWorld over
  SpineWorld (FoodChainWorld + BorderCoreWorld on ONE
  TransportLegWorld over MarketWorld).

Niche lane: wire the niche test as a module trigger. A module
attaches when the niche condition fires on the stepped chain;
the lane invents no detector. The attach is the one the
demand gate already picked (same company, kind, day, and
investment as the market route would record); only the record
type changes, so no figure moves. Each niche attach records
one NicheTriggerRecord naming the triggering system ("niche"),
the niche condition (cond1-cond4), the formation path, and
the sponsor (the max-capacity producer the niche test picked).
The record is read-only attribution, never allocation. The
demand gate still applies to every attach, so a niche trigger
never fires without a demand signal; the condition only
decides which record the attach writes. Food never triggers:
the intermediation path is food-only and food is not an
eligible module kind.

Contract-holding leg (b3): for every niche trigger the
runner captures, live during the run, the attach-time live
contract for the holder and for the sponsor (through the
fixed _live_contract_for status filter) and the next-day
outcome: whether the niche condition fired again, whether
the sponsor pick stayed the same or re-picked, whether a
distributor operates for the pair, and the next day's
distributor buy flow split (contract flow vs spot flow).
End-of-run status is never used: contracts terminate and
renew after attach, and the sponsor pick moves.

Run:  PYTHONHASHSEED=0 python runners/run_dist_niche.py
      [--days N] [--label A] [--out DIR]
Out:  <out>/figures.json, <out>/dist_niche_daily.json,
      <out>/dist_niche_report.json
Days: 360 (default), seed 20261024.
Baseline: the F3 figures (F6/F4 reproduction 12/12 exact,
no figure moved; wage leg-1 verifier reproduced 12/12 exact;
market lane reproduced 12/12 exact; contracts fix lane
reproduced 12/12 exact).

ONE labelled run-scenario event only: day-22 the iron town coal
seam thinning 300 -> 100, as in the food-chain baseline and
run_f3.py / run_f6.py / run_f4.py / run_wage.py /
run_dist_market.py / run_dist_contracts.py, so this run is
comparable to the F3 baseline.

No god-mode interventions. No LLM calls. No voting. No
rollback. The trigger record reads only: it writes no
production, no stock, no backbone cash, and no paid amount
changes. This lane closes NO gaps-log heading.

Non-certification: passing on the niche trigger certifies
nothing about the market lane, the contracts lane, the
catalog items 22 and 27 as gaps, or any distribution gap.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import REPO_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld
from world_sim.modules import (
    MODULE_KINDS,
    MODULE_NEED_DAYS,
    NICHE_MIN_UNFILLED_SHARE,
    eligible_kinds_for_sector,
)

SEED = 20261024
D20_DAYS = 360
D20_GATE_RATIO = 3.0
EARLY_WINDOW_DAYS = 15
LATE_WINDOW_START_DAY = 301

TOWNS = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)

RUN_WORLD = (
    "HouseholdCashWorld over F5World over FertilityWorld over SpineWorld "
    "(FoodChainWorld + BorderCoreWorld on ONE TransportLegWorld over "
    "MarketWorld)"
)

BASELINE = {
    "ops": 347,
    "capital": 969513.1,
    "demographics": 26596.797048209828,
    "produced": 131375.1914591619,
    "household": 157638.9549002185,
    "institutional": 3018.811354031585,
    "dist_buys": 88879.47726585723,
    "dist_sales": 88879.47726585755,
    "hungry": 20098.45807969643,
    "unmet": 805350.7356411042,
    "closures": 5,
    "farms": 22,
    "validation_passed": True,
}

TOL_TRACE = 1e-6
TOL_REPRO = 1e-9


def _d20_ratio(daily):
    """Early/late window means, D20 ratio, gate verdict."""
    early = [r["step_seconds"] for r in daily if r["day"] <= EARLY_WINDOW_DAYS]
    late = [r["step_seconds"] for r in daily if r["day"] >= LATE_WINDOW_START_DAY]
    if len(early) != EARLY_WINDOW_DAYS or len(late) != D20_DAYS - LATE_WINDOW_START_DAY + 1:
        return None, None, None, "NOT_MEASURED"
    early_mean = sum(early) / len(early)
    late_mean = sum(late) / len(late)
    ratio = late_mean / early_mean if early_mean > 0 else None
    if ratio is None:
        return early_mean, late_mean, None, "NOT_MEASURED"
    gate = "PASS" if ratio <= D20_GATE_RATIO else "FAIL"
    return early_mean, late_mean, ratio, gate


def _validate_shape(name, obj):
    try:
        result = obj.validate()
    except Exception as exc:  # noqa: BLE001 - shape table records failure
        return {"world": name, "shape": "RAISED", "passed": False,
                "error": str(exc)}
    if isinstance(result, tuple):
        return {"world": name, "shape": f"{len(result)}-tuple",
                "passed": bool(result[0]), "gaps": list(result[2])
                if len(result) > 2 else []}
    return {"world": name, "shape": type(result).__name__,
            "passed": bool(getattr(result, "passed", result))}


def _scan_fired(scan):
    """Whether a niche scan's formation condition fired.

    Same rule as the market's formation decision: all four
    conditions, or the food-only intermediation path (cond1 +
    cond3 with zero surplus days). Written here so the runner
    does not import the lane's own helper.
    """
    cond = (bool(scan.get("cond1")), bool(scan.get("cond2")),
            bool(scan.get("cond3")), bool(scan.get("cond4")))
    if cond[0] and cond[1] and cond[2] and cond[3]:
        return True
    return (scan.get("good") == "food" and cond[0] and cond[2]
            and scan.get("surplus_days") == 0)


def _runner_sponsor_pick(market, reg, town, good):
    """Max-effective-capacity producer with a live company.

    Same rule as the market's _form_distributor sponsor pick,
    written here so the runner verifies the record's sponsor
    against live state instead of trusting the record.
    """
    try:
        sellers = market._producers(town, good)
    except Exception:  # noqa: BLE001 - runner-side guard
        return None
    best = None
    best_cap = None
    for op in sellers or []:
        try:
            comp = reg.company_for_source(op.entity_id) if reg else None
        except Exception:  # noqa: BLE001 - runner-side guard
            comp = None
        if comp is None:
            continue
        cap = float(getattr(op, "effective_capacity", 0.0) or 0.0)
        if best is None or cap > best_cap:
            best, best_cap = comp, cap
    return best


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=360)
    ap.add_argument("--label", default="A")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    days = args.days
    label = args.label
    out = Path(args.out) if args.out else VAULTS_ROOT / f"DISTNICHE_360d_run{label}"
    out.mkdir(parents=True, exist_ok=True)

    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)
    fert = f5.fertility
    spine = f5.spine
    food = spine.food
    border = spine.border
    leg = spine.base
    market = f5.market
    comp_world = fert._find_obj("CompaniesWorld")
    book = comp_world.ensure_modules() if comp_world is not None else None
    reg = getattr(comp_world, "registry", None)

    daily = []
    # Per-trigger live capture: attach-day sponsor verification
    # and next-day outcomes, filled during the run, never from
    # end-of-run state.
    attach_day_info = {}
    next_day_info = {}
    seen_niche = set()
    pending_next_day = {}
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                f5.events.append(f"Day 22: labelled coal event skipped: {exc}")
            f5.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day.")
        t0 = time.perf_counter()
        world.step()
        step_seconds = time.perf_counter() - t0
        daily.append({"day": day, "step_seconds": step_seconds})
        if book is None or market is None:
            continue
        # Fill next-day outcomes for triggers from yesterday.
        for trig_id, trig in list(pending_next_day.items()):
            town, good = trig.town, trig.kind
            scans_today = [s for s in (getattr(market, "niche_scans", None) or [])
                           if s.get("day") == day and s.get("town") == town
                           and s.get("good") == good]
            rec = None
            for r in getattr(market, "day_records", []) or []:
                if (getattr(r, "day", None) == day
                        and getattr(r, "town", None) == town
                        and getattr(r, "good", None) == good):
                    rec = r
                    break
            pick = _runner_sponsor_pick(market, reg, town, good)
            dist = market._distributor_for(town, good)
            next_day_info[trig_id] = {
                "day": day,
                "scan_present": bool(scans_today),
                "scan_formed": bool(scans_today and scans_today[0].get("formed")),
                "scan_cond": ([bool(scans_today[0].get("cond1")),
                               bool(scans_today[0].get("cond2")),
                               bool(scans_today[0].get("cond3")),
                               bool(scans_today[0].get("cond4"))]
                              if scans_today else None),
                "condition_fired_next_day": bool(
                    scans_today and _scan_fired(scans_today[0])),
                "sponsor_pick_next_day": (
                    getattr(pick, "entity_id", None) if pick is not None else None),
                "sponsor_same_as_attach": (
                    pick is not None
                    and getattr(pick, "entity_id", None) == trig.sponsor_id),
                "distributor_operating": dist is not None,
                "flow_to_distributor": (
                    float(getattr(rec, "flow_to_distributor", 0.0) or 0.0)
                    if rec is not None else None),
                "flow_to_distributor_contract": (
                    float(getattr(rec, "flow_to_distributor_contract", 0.0) or 0.0)
                    if rec is not None else None),
                "day_record_present": rec is not None,
            }
            del pending_next_day[trig_id]
        # Detect niche triggers that attached today; verify the
        # sponsor pick live at end of the attach day.
        for trig in list((getattr(book, "niche_triggers", None) or {}).values()):
            if trig.day != day or trig.trigger_id in seen_niche:
                continue
            seen_niche.add(trig.trigger_id)
            pick = _runner_sponsor_pick(market, reg, trig.town, trig.kind)
            attach_day_info[trig.trigger_id] = {
                "sponsor_pick_matches_record": bool(
                    pick is not None
                    and getattr(pick, "entity_id", None) == trig.sponsor_id),
                "sponsor_pick_live": (
                    getattr(pick, "entity_id", None) if pick is not None else None),
            }
            pending_next_day[trig.trigger_id] = trig

    passed, _checks, gaps = world.validate()
    totals = world.totals()
    f5totals = f5.totals()
    mkt = f5.market
    base_totals = mkt.totals() if mkt is not None else {}
    early_mean, late_mean, ratio, d20_gate = _d20_ratio(daily)

    figures = {
        "days": days,
        "ops": len(f5.fertility.cw.operations),
        "capital": round(f5.fertility.cw.capital, 2),
        "demographics": base_totals.get("demographics_total"),
        "produced": f5totals.get("fc_food_produced"),
        "household": f5totals.get("fc_food_consumed_hh"),
        "institutional": f5totals.get("fc_food_consumed_inst"),
        "dist_buys": f5totals.get("fc_food_dist_buys"),
        "dist_sales": f5totals.get("fc_food_dist_sales"),
        "hungry": f5totals.get("fc_food_hungry_today"),
        "unmet": f5totals.get("fc_food_unmet"),
        "closures": f5totals.get("fc_closures"),
        "farms": f5totals.get("fc_farms"),
        "validation_passed": passed,
    }
    repro_keys = ["ops", "capital", "demographics", "produced", "household",
                  "institutional", "dist_buys", "dist_sales", "hungry",
                  "unmet", "closures", "farms"]
    repro_diffs = {}
    for key in repro_keys:
        want = BASELINE[key]
        got = figures[key]
        if got is None or abs(float(got) - float(want)) > TOL_REPRO:
            repro_diffs[key] = {"want": want, "got": got}
    validation_match = figures["validation_passed"] is BASELINE["validation_passed"]
    repro_exact = 12 - len(repro_diffs)

    # -- niche trigger measurement ------------------------------------
    ntriggers = sorted(
        (book.niche_triggers.values() if book is not None else []),
        key=lambda t: (t.day, t.trigger_id))
    ctriggers = sorted(
        (book.contract_triggers.values() if book is not None else []),
        key=lambda t: (t.day, t.trigger_id))
    mtriggers = sorted(
        (book.triggers.values() if book is not None else []),
        key=lambda t: (t.day, t.trigger_id))
    all_triggers = ntriggers + ctriggers + mtriggers
    modules = list(book.modules.values()) if book is not None else []
    day_index = set()
    if mkt is not None:
        day_index = {(r.day, r.town, r.good) for r in mkt.day_records}
    reg_companies = getattr(reg, "companies", {}) if reg is not None else {}
    contracts = getattr(mkt, "contracts", {}) if mkt is not None else {}
    scans = list(getattr(mkt, "niche_scans", None) or []) if mkt is not None else []
    scan_by_key = {(s.get("day"), s.get("town"), s.get("good")): s for s in scans}
    trigger_cash_max = 0.0
    for t in all_triggers:
        trigger_cash_max = max(
            trigger_cash_max,
            abs(t.cash_before - t.cash_after - t.investment_paid))
    trigger_investment_sum = sum(t.investment_paid for t in all_triggers)
    niche_investment_sum = sum(t.investment_paid for t in ntriggers)
    contract_investment_sum = sum(t.investment_paid for t in ctriggers)
    market_investment_sum = sum(t.investment_paid for t in mtriggers)
    module_investment_sum = sum(m.investment_paid for m in modules)
    book_investment = float(book.investment_total) if book is not None else 0.0
    holder_sum_trigger = abs(trigger_investment_sum - book_investment)
    holder_sum_module = abs(module_investment_sum - book_investment)
    first_day = min((t.day for t in ntriggers), default=-1)
    last_day = max((t.day for t in ntriggers), default=-1)
    # Sponsor-pick verification: every niche trigger's recorded
    # sponsor must equal the live pick at end of the attach day.
    sponsor_mismatch = [t.trigger_id for t in ntriggers
                        if not attach_day_info.get(
                            t.trigger_id, {}).get(
                            "sponsor_pick_matches_record", False)]
    # Scan match: every niche trigger must match a scan that
    # fired that day for its town and kind, with equal conds,
    # path, and formed flag.
    scan_mismatch = []
    for t in ntriggers:
        s = scan_by_key.get((t.day, t.town, t.kind))
        if s is None or not _scan_fired(s):
            scan_mismatch.append(t.trigger_id)
        elif (bool(s.get("cond1")) != t.cond1
                or bool(s.get("cond2")) != t.cond2
                or bool(s.get("cond3")) != t.cond3
                or bool(s.get("cond4")) != t.cond4
                or str(s.get("formation_path")) != t.formation_path
                or bool(s.get("formed")) != t.distributor_formed):
            scan_mismatch.append(t.trigger_id)
    trigger_stats = {
        "triggers_total": len(ntriggers),
        "market_triggers_total": len(mtriggers),
        "contract_triggers_total": len(ctriggers),
        "attaches_total": int(book.attaches_total) if book is not None else 0,
        "triggers_equal_attaches": len(all_triggers) == (
            int(book.attaches_total) if book is not None else -1),
        "first_trigger_day": first_day,
        "last_trigger_day": last_day,
        "kinds": dict(sorted(Counter(t.kind for t in ntriggers).items())),
        "towns": dict(sorted(Counter(t.town for t in ntriggers).items())),
        "formation_paths": dict(sorted(Counter(
            t.formation_path for t in ntriggers).items())),
        "systems_named": sorted({t.trigger_system for t in ntriggers}),
        "distributors_formed": sum(1 for t in ntriggers if t.distributor_formed),
        "holder_contracts_named": sum(1 for t in ntriggers if t.contract_id),
        "sponsor_contracts_named": sum(1 for t in ntriggers if t.sponsor_contract_id),
        "contract_statuses_at_attach": dict(sorted(Counter(
            getattr(t, "contract_status_at_attach", "none")
            for t in ntriggers).items())),
        "sponsor_contract_statuses_at_attach": dict(sorted(Counter(
            getattr(t, "sponsor_contract_status_at_attach", "none")
            for t in ntriggers).items())),
        "sponsor_pick_matches_record": len(ntriggers) - len(sponsor_mismatch),
        "sponsor_mismatch_ids": sponsor_mismatch,
        "scan_mismatch_ids": scan_mismatch,
        "investment_sum": niche_investment_sum,
        "contract_investment_sum": contract_investment_sum,
        "market_investment_sum": market_investment_sum,
        "all_triggers_investment_sum": trigger_investment_sum,
        "cash_identity_max": trigger_cash_max,
        "holder_sum_trigger_diff": holder_sum_trigger,
        "holder_sum_module_diff": holder_sum_module,
        "holder_tolerance": TOL_TRACE,
        "conserved": trigger_cash_max <= TOL_TRACE
            and holder_sum_trigger <= TOL_TRACE
            and holder_sum_module <= TOL_TRACE,
    }

    # -- falsifiers (b2) ----------------------------------------------
    f1_bad = [t.trigger_id for t in all_triggers
              if t.perceived_share < NICHE_MIN_UNFILLED_SHARE
              or t.perceived_streak < MODULE_NEED_DAYS]
    f2_bad = [t.trigger_id for t in all_triggers
              if t.kind not in eligible_kinds_for_sector(t.sector)]
    # Falsifier 3 (niche lane): a niche trigger fires with no
    # holding contract and re-picks the next day. Holding means
    # a live contract for the holder or for the sponsor at
    # attach (snapshotted, never end-of-run status). Re-pick
    # means the next day's sponsor pick for the same (town,
    # kind) is a DIFFERENT company than the attach-day sponsor:
    # the preferred supplier changed. The condition re-firing
    # the next day is not itself a re-pick; the pick staying
    # the same is the hold. Triggers on the last run day have
    # no next day and cannot count.
    f3_bad = []
    f3_detail = {}
    for t in ntriggers:
        nxt = next_day_info.get(t.trigger_id)
        held = bool(t.contract_id or t.sponsor_contract_id)
        repicked = bool(
            nxt is not None
            and nxt.get("sponsor_pick_next_day") is not None
            and nxt.get("sponsor_pick_next_day") != t.sponsor_id)
        f3_detail[t.trigger_id] = {
            "held_by_live_contract": held,
            "condition_fired_next_day": bool(
                nxt.get("condition_fired_next_day")) if nxt else None,
            "sponsor_same_next_day": bool(
                nxt.get("sponsor_same_as_attach")) if nxt else None,
            "sponsor_pick_next_day": (
                nxt.get("sponsor_pick_next_day") if nxt else None),
            "repicked_next_day": repicked,
            "distributor_buy_contract_next_day": (
                nxt.get("flow_to_distributor_contract") if nxt else None),
            "distributor_buy_spot_next_day": (
                nxt.get("flow_to_distributor") if nxt else None),
            "distributor_operating_next_day": (
                nxt.get("distributor_operating") if nxt else None),
        }
        if not held and repicked:
            f3_bad.append(t.trigger_id)
    # Falsifier 4 (contracts lane, reused): a contract trigger
    # fires for a non-company actor, or names a contract that
    # was not live at attach.
    formation_events = []
    if mkt is not None:
        formation_events = [ev for ev in (getattr(mkt, "events", []) or [])
                            if " forms " in ev and "contract " in ev]
    f4_bad = []
    for t in ctriggers:
        c = contracts.get(t.contract_id)
        if t.company_id not in reg_companies:
            f4_bad.append(t.trigger_id)
        elif c is None:
            f4_bad.append(t.trigger_id)
        elif t.company_id not in (c.buyer_id, c.seller_id):
            f4_bad.append(t.trigger_id)
        elif c.good != t.kind or c.town != t.town:
            f4_bad.append(t.trigger_id)
        elif getattr(t, "contract_status_at_attach", "live") != "live":
            f4_bad.append(t.trigger_id)
        elif not any(
                f"contract {t.contract_id} forms" in ev
                and f"({t.town} {t.kind})" in ev
                for ev in formation_events):
            f4_bad.append(t.trigger_id)
    f5_bad = [t.trigger_id for t in all_triggers if t.kind == "food"]
    f5_bad += [m.module_id for m in modules if m.kind == "food"]
    f5_bad += [t.trigger_id for t in ntriggers
               if t.formation_path == "intermediation-shortage"]
    f6_bad = [t.trigger_id for t in all_triggers
              if (t.day, t.town, t.kind) not in day_index]
    if mkt is not None and not mkt.market_enabled and all_triggers:
        f6_bad.append("market-disabled-with-triggers")
    if book is not None and len(all_triggers) != int(book.attaches_total):
        f6_bad.append("trigger-count-ne-attaches")
    fired_scans = [s for s in scans if _scan_fired(s)]
    fired_nonfood = [s for s in fired_scans if s.get("good") != "food"]
    fired_food = [s for s in fired_scans if s.get("good") == "food"]
    fals = {
        "1_attach_with_no_demand_signal": {
            "fired": bool(f1_bad), "count": len(f1_bad),
            "trigger_ids": f1_bad[:10],
        },
        "2_attach_to_incompatible_kind": {
            "fired": bool(f2_bad), "count": len(f2_bad),
            "trigger_ids": f2_bad[:10],
        },
        "3_niche_repick_without_contract": {
            "fired": bool(f3_bad), "count": len(f3_bad),
            "trigger_ids": f3_bad[:10],
            "detail": f3_detail,
        },
        "4_contract_for_non_company_actor": {
            "fired": bool(f4_bad), "count": len(f4_bad),
            "trigger_ids": f4_bad[:10],
            "contracts_total": len(contracts),
            "formation_events": len(formation_events),
        },
        "5_food_attaches_as_module": {
            "fired": bool(f5_bad), "count": len(f5_bad),
            "trigger_ids": f5_bad[:10],
            "food_in_module_kinds": "food" in MODULE_KINDS,
            "food_condition_firings_excluded": len(fired_food),
        },
        "6_trigger_on_disabled_layer": {
            "fired": bool(f6_bad), "count": len(f6_bad),
            "trigger_ids": f6_bad[:10],
            "market_enabled": bool(mkt.market_enabled) if mkt is not None else None,
            "market_day_records": len(day_index),
        },
    }

    # -- coverage + settling checks ------------------------------------
    coverage = {
        "niche_triggers": len(ntriggers),
        "market_triggers": len(mtriggers),
        "contract_triggers": len(ctriggers),
        "coverage_gate_trigger_fired": len(ntriggers) >= 1,
        "first_trigger_day": first_day,
    }
    settling = {
        "3_module_attaches_when_niche_fires_holding_named": bool(
            len(ntriggers) >= 1
            and not sponsor_mismatch and not scan_mismatch
            and all(
                (t.trigger_id in next_day_info or t.day == days)
                and t.contract_status_at_attach in ("live", "none")
                and t.sponsor_contract_status_at_attach in ("live", "none")
                for t in ntriggers)),
        "4_no_niche_attach_without_condition": bool(
            not scan_mismatch and len(ntriggers) >= 1),
    }
    totals_observable = {
        "mod_niche_triggers_total_in_f5_totals":
            "mod_niche_triggers_total" in f5totals,
        "mod_niche_triggers_total_value":
            f5totals.get("mod_niche_triggers_total"),
        "mod_niche_trigger_investment_total_value":
            f5totals.get("mod_niche_trigger_investment_total"),
        "mod_market_triggers_total_value":
            f5totals.get("mod_market_triggers_total"),
        "mod_contract_triggers_total_value":
            f5totals.get("mod_contract_triggers_total"),
        "mod_niche_triggers_total_in_household_cash_totals":
            "mod_niche_triggers_total" in totals,
    }
    census = {
        "niche_scans_total": len(scans),
        "niche_scans_fired": len(fired_scans),
        "niche_scans_fired_nonfood": len(fired_nonfood),
        "niche_scans_fired_food_excluded": len(fired_food),
        "niche_scans_formed": sum(1 for s in scans if s.get("formed")),
        "niche_scans_fired_not_formed": sum(
            1 for s in fired_scans if not s.get("formed")),
        "market_niche_scans_total": base_totals.get("market_niche_scans"),
        "market_niche_formed_total": base_totals.get("market_niche_formed"),
    }

    shapes = [
        _validate_shape("HouseholdCashWorld", world),
        _validate_shape("F5World", f5),
        _validate_shape("FertilityWorld", fert),
        _validate_shape("SpineWorld", spine),
        _validate_shape("FoodChainWorld", food),
        _validate_shape("BorderCoreWorld", border),
        _validate_shape("MarketWorld", market),
        _validate_shape("TransportLegWorld", leg),
    ]
    integration = None
    try:
        integration = fert._find_obj("IntegrationWorld")
    except Exception:  # noqa: BLE001 - integration context is optional
        integration = None

    report = {
        "label": label,
        "run_world": RUN_WORLD,
        "seed": SEED,
        "days": days,
        "figures": figures,
        "baseline": BASELINE,
        "reproduction_exact_of_12": repro_exact,
        "validation_match": validation_match,
        "reproduction_diffs": repro_diffs,
        "niche_trigger": trigger_stats,
        "triggers": [
            {
                "trigger_id": t.trigger_id,
                "module_id": t.module_id,
                "company_id": t.company_id,
                "town": t.town,
                "kind": t.kind,
                "sector": t.sector,
                "day": t.day,
                "trigger_system": t.trigger_system,
                "distributor_id": t.distributor_id,
                "distributor_formed": t.distributor_formed,
                "cond1": t.cond1,
                "cond2": t.cond2,
                "cond3": t.cond3,
                "cond4": t.cond4,
                "formation_path": t.formation_path,
                "sponsor_id": t.sponsor_id,
                "sponsor_name": t.sponsor_name,
                "contract_id": t.contract_id,
                "contract_status_at_attach": t.contract_status_at_attach,
                "sponsor_contract_id": t.sponsor_contract_id,
                "sponsor_contract_status_at_attach":
                    t.sponsor_contract_status_at_attach,
                "unfilled_share": t.unfilled_share,
                "perceived_share": t.perceived_share,
                "unfilled_qty": t.unfilled_qty,
                "need_days_real": t.need_days_real,
                "perceived_streak": t.perceived_streak,
                "investment_paid": t.investment_paid,
                "cash_before": t.cash_before,
                "cash_after": t.cash_after,
                "attach_day_sponsor_pick_matches_record": attach_day_info.get(
                    t.trigger_id, {}).get("sponsor_pick_matches_record"),
                "next_day": next_day_info.get(t.trigger_id),
            }
            for t in ntriggers
        ],
        "coverage": coverage,
        "falsifiers": fals,
        "settling_checks": settling,
        "totals_observable": totals_observable,
        "census": census,
        "d20": {"early_mean": early_mean, "late_mean": late_mean,
                "ratio": ratio, "gate": d20_gate,
                "note": "dist-niche composite run timing line; "
                        "canonical D20 is run_d20.py"},
        "validate_shapes": shapes,
        "validation_gaps": gaps,
        "integration_present": integration is not None,
        "gaps_closed": [],
    }
    with open(out / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    with open(out / "dist_niche_daily.json", "w") as fh:
        json.dump({"daily": daily}, fh, indent=1, default=str)
    with open(out / "dist_niche_report.json", "w") as fh:
        json.dump(report, fh, indent=1, default=str)
    print(
        f"label={label} days={days} repro={repro_exact}/12 "
        f"niche_triggers={len(ntriggers)} "
        f"market_triggers={len(mtriggers)} "
        f"contract_triggers={len(ctriggers)} first_day={first_day} "
        f"cash_max={trigger_cash_max:.3e} "
        f"holder_trigger={holder_sum_trigger:.3e} "
        f"falsifiers_fired={[k for k, v in fals.items() if v.get('fired')]} "
        f"d20_ratio={ratio} d20_gate={d20_gate} "
        f"validation={passed} gaps={len(gaps)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
