"""Distribution contracts-lane evidence run (2026-11-11).

Runs the named composite run world for 360 days at seed
20261024 and measures the contracts lane only:

  HouseholdCashWorld over F5World over FertilityWorld over
  SpineWorld (FoodChainWorld + BorderCoreWorld on ONE
  TransportLegWorld over MarketWorld).

Contracts lane: wire the Contract class as a module trigger.
A module attaches when a contract forms on the canonical
chain; the lane invents no contract system. Each attach
records exactly one trigger: a ContractTriggerRecord naming
the triggering system ("contract") and the live contract
observed at attach when the holder is party to a live
contract for the kind in its town, else a
MarketTriggerRecord as in the market lane. The record is
read-only attribution, never allocation. The demand gate
still applies to every attach, so a contract trigger never
fires without a demand signal; the contract only decides
which record the attach writes.

Run:  PYTHONHASHSEED=0 python runners/run_dist_contracts.py
      [--days N] [--label A] [--out DIR]
Out:  <out>/figures.json, <out>/dist_contracts_daily.json,
      <out>/dist_contracts_report.json
Days: 360 (default), seed 20261024.
Baseline: the TC13 fixed figures at 86d3d6ab (ops 363, capital
831972.12, ...; the unmodified runner reproduces them 12/12
exact). The :19942 fixed figures (bde98fa9) are retired for this
lane; the lane records its own new baseline.

ONE labelled run-scenario event only: day-22 the iron town coal
seam thinning 300 -> 100, as in the food-chain baseline and
run_f3.py / run_f6.py / run_f4.py / run_wage_trace_leg1.py / run_dist_market.py,
so this run is comparable to the F3 baseline.

No god-mode interventions. No LLM calls. No voting. No
rollback. The trigger record reads only: it writes no
production, no stock, no backbone cash, and no paid amount
changes. This lane closes NO gaps-log heading.

Non-certification: passing on the contract trigger certifies
nothing about the niche or market lanes, catalog items
22/27 as gaps, or any distribution gap.

TC13 extension (2026-11-13): the fiscal-step tax is paid by the
taxed enterprises out of their own cash (world_sim/governments.py
TaxPayment record; see the TC13 brief). This runner writes
TaxPayments.csv (one row per taxed operation per stepped day) and
accepts --tamper-tax (inflates the first row's tax_paid by +1.0,
diagnostic only, never a default). This lane closes
gaps-log:15712.

TC1 extension (2026-11-13): tool replenishment routes through the
market / distributor chain (see the TC1 brief): operation tool
deficits become market demand items, the country pool buys its
tool need on the market, and the pool buys the remaining tool
surplus, so the producing enterprise is paid and filled ==
produced on every tools day. This runner writes ToolsChain.csv
(one row per town per stepped day) and accepts
--tc1-pre-fix-control (restores the old pool-draw replenishment
and pool-add production; the control run must reproduce the TC13
base figures 12/12). This lane closes gaps-log:14694.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import argparse
import csv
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


RUN_WORLD = (
    "HouseholdCashWorld over F5World over FertilityWorld over SpineWorld "
    "(FoodChainWorld + BorderCoreWorld on ONE TransportLegWorld over "
    "MarketWorld)"
)

BASELINE = {
    # TC1 dispatch baseline = the TC13 fixed baseline at 86d3d6ab
    # (verified: the unmodified runner reproduces it 12/12 exact;
    # probe hidden_files/tc1-tool-chain-baseline-probe.json).
    # The :19942 fixed baseline (bde98fa9) is retired; the lane's
    # own new baseline is recorded by the verifier from runs A/B.
    "ops": 363,
    "capital": 831972.12,
    "demographics": 26650.809705116983,
    "produced": 126243.91783028484,
    "household": 153413.02393890993,
    "institutional": 2113.4686864630617,
    "dist_buys": 91933.94317620342,
    "dist_sales": 91933.94317620371,
    "hungry": 21059.403543797216,
    "unmet": 810688.8781248527,
    "closures": 1.0,
    "farms": 30.0,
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=360)
    ap.add_argument("--label", default="A")
    ap.add_argument("--out", default=None)
    # :19942 diagnostic flags, never defaults, never shipped
    # behaviour. --pre-fix-control reproduces the bypass this lane
    # replaces (fills without settlement, margin booked in full).
    # --tamper-spot inflates the first settlement amount_paid by
    # +1.0 so the settlement identity must fail.
    ap.add_argument("--pre-fix-control", action="store_true")
    ap.add_argument("--tamper-spot", action="store_true")
    # TC13 diagnostic flag, never a default, never shipped
    # behaviour. --tamper-tax inflates the first tax payment's
    # tax_paid by +1.0 so the tax identity must fail.
    ap.add_argument("--tamper-tax", action="store_true")
    # TC1 diagnostic flag, never a default, never shipped
    # behaviour. --tc1-pre-fix-control restores the old pool-draw
    # replenishment and the old pool-add production (the bypass
    # this lane replaces): the control run must reproduce the
    # TC13 base figures 12/12 on the new code.
    ap.add_argument("--tc1-pre-fix-control", action="store_true")
    args = ap.parse_args()
    days = args.days
    label = args.label
    out = Path(args.out) if args.out else VAULTS_ROOT / f"DISTCONTRACTS_360d_run{label}"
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
    if args.pre_fix_control and market is not None:
        market._spot_settle_off = True
    if args.tc1_pre_fix_control:
        fert.cw._tc1_pre_fix_control = True
        if market is not None:
            market._tc1_pre_fix_control = True

    daily = []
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

    # :19942 tamper control: inflate the first spot settlement
    # amount_paid by +1.0, and the same figure on its day record,
    # so the settlement identity must fail (in the CSVs and in
    # validate()). Diagnostic only, never a default.
    tampered = None
    if args.tamper_spot and market is not None and market.spot_settlements:
        row = market.spot_settlements[0]
        row["amount_paid"] = float(row["amount_paid"]) + 1.0
        for rec in market.day_records:
            if (rec.day == row["day"] and rec.town == row["town"]
                    and rec.good == row["good"]):
                rec.spot_settled_cash = float(rec.spot_settled_cash) + 1.0
                break
        tampered = {"day": row["day"], "town": row["town"],
                    "good": row["good"], "buyer_id": row["buyer_id"],
                    "seller_id": row["seller_id"], "inflation": 1.0}

    # TC13 tamper control: inflate the first tax payment's tax_paid
    # by +1.0, so the row identity (due == paid + uncollected) and
    # the paid-vs-credited identity must both fail (in the CSV and
    # in validate()). Diagnostic only, never a default.
    tampered_tax = None
    gov = fert._find_obj("GovernmentsWorld")
    if args.tamper_tax and gov is not None and gov.tax_payments:
        trow = gov.tax_payments[0]
        trow.tax_paid = float(trow.tax_paid) + 1.0
        tampered_tax = {"day": trow.day, "enterprise": trow.enterprise,
                        "operation": trow.operation, "inflation": 1.0}

    passed, _checks, gaps = world.validate()
    # :19942 fix (SE-panel ruling register 2652-2688 Q3 R4): the
    # runner reports MarketWorld.validate() directly, mirroring
    # the FOOD lane's f5_validation_* keys in run_f3.py. The
    # top-level validation_passed stays the HouseholdCashWorld
    # verdict (its validate() never delegates, household_cash.py:
    # 762), so the market verdict rides its own keys and never
    # silently flips the baseline comparison: CONTROL and TAMPER
    # report market validation False, clean runs report True.
    # Why MarketWorld.validate() is False on control/tamper
    # (established by this lane, fix report §4): on CONTROL the
    # pre-fix bypass leaves spot fills unsettled, first gap day
    # 34 Fenley metal with unpaid 10.0; on TAMPER the inflated
    # amount_paid breaks the settlement identity by exactly 1.0;
    # on clean runs every identity holds, 0 gaps. The call sits
    # after the tamper mutation above, so the tamper is visible
    # to it, exactly as it is to world.validate().
    if market is not None:
        try:
            market_passed, _mkt_checks, market_gaps = market.validate()
        except Exception as exc:  # noqa: BLE001 - loud, never silent
            market_passed, market_gaps = False, [
                f"market.validate() raised: {exc}"]
    else:
        market_passed, market_gaps = False, ["no MarketWorld attached"]
    # TC13 tax-payment measurement: recomputed from the §2.1 record
    # rows alone (the verifier's channel), independent of the
    # builder's code path. Rows with an enterprise, due > 0, and
    # paid == 0 are zero-cash enterprise-days: tax_paid is
    # min(due, cash), so a positive due paid at zero means the
    # enterprise held no cash visible at payment time.
    tax_rows = list(getattr(gov, "tax_payments", []) or [])
    tax_rev_by_day = dict(
        getattr(gov, "fiscal_tax_revenue_by_day", {}) or {})
    tax_row_gap = max(
        (abs(float(r.tax_due)
             - (float(r.tax_paid) + float(r.tax_uncollected)))
         for r in tax_rows), default=0.0)
    tax_credit_gap = 0.0
    tax_paid_total = 0.0
    tax_due_total = 0.0
    tax_uncollected_total = 0.0
    tax_payers_total = 0
    tax_zero_cash_days = []
    for _d in sorted({int(r.day) for r in tax_rows}):
        _drows = [r for r in tax_rows if int(r.day) == _d]
        _paid = sum(float(r.tax_paid) for r in _drows)
        _credited = sum((tax_rev_by_day.get(_d) or {}).values())
        tax_credit_gap = max(tax_credit_gap, abs(_paid - _credited))
        tax_paid_total += _paid
        tax_due_total += sum(float(r.tax_due) for r in _drows)
        tax_uncollected_total += sum(float(r.tax_uncollected)
                                     for r in _drows)
        tax_payers_total += len(
            {r.enterprise for r in _drows
             if float(r.tax_paid) > 0 and r.enterprise})
        for r in _drows:
            if (r.enterprise and float(r.tax_due) > 0
                    and float(r.tax_paid) == 0.0):
                tax_zero_cash_days.append(
                    {"day": int(r.day), "enterprise": r.enterprise,
                     "operation": r.operation,
                     "tax_due": float(r.tax_due)})
    tax_gaps = []
    if tax_row_gap > TOL_TRACE:
        tax_gaps.append(f"tax row identity worst gap {tax_row_gap:.6f}")
    if tax_credit_gap > TOL_TRACE:
        tax_gaps.append(f"tax paid-vs-credited worst gap {tax_credit_gap:.6f}")
    tax_passed = not tax_gaps
    # TC1 tool-chain measurement: recomputed from the §2.1 record
    # rows alone (the verifier's channel), independent of the
    # builder's code path. Merges the construction per-day record
    # (worn / pool-drawn, per town) with the market per-(day, town)
    # record (bought via market, producer cash, filled - physical).
    # The lantern column is 0.0 on the canonical chain (no lantern
    # exists where a market exists; the lantern leg is measured on
    # the unified runner).
    cw = fert.cw
    tc1_towns = sorted({t for (_d, t) in
                        (getattr(market, "tool_day", {}) or {}).keys()})
    if not tc1_towns:
        tc1_towns = sorted(cw.towns.keys())
    tc1_rows = []
    for _day in range(1, days + 1):
        _cwrec = (getattr(cw, "tools_day", {}) or {}).get(_day, {}) or {}
        for _town in tc1_towns:
            _mrec = (getattr(market, "tool_day", {}) or {}).get(
                (_day, _town), {}) or {}
            tc1_rows.append({
                "day": _day, "town": _town,
                "tools_worn": float(
                    (_cwrec.get("worn_by_town", {}) or {}).get(_town, 0.0)),
                "tools_bought_via_market": float(
                    _mrec.get("bought", 0.0)),
                "tools_pool_drawn": float(
                    (_cwrec.get("pool_drawn_by_town", {}) or {}).get(
                        _town, 0.0)),
                "tools_producer_cash_from_sales": float(
                    _mrec.get("producer_cash", 0.0)),
                "tools_lantern_drawn": 0.0,
                "tools_filled_minus_physical": float(
                    _mrec.get("filled_minus_physical", 0.0))})
    tc1_worn_total = sum(r["tools_worn"] for r in tc1_rows)
    tc1_bought_total = sum(r["tools_bought_via_market"] for r in tc1_rows)
    tc1_pool_drawn_total = sum(r["tools_pool_drawn"] for r in tc1_rows)
    tc1_producer_cash_total = sum(
        r["tools_producer_cash_from_sales"] for r in tc1_rows)
    tc1_identity_worst = max(
        (abs(r["tools_filled_minus_physical"]) for r in tc1_rows),
        default=0.0)
    tc1_identity_bad_days = sorted(
        {(r["day"], r["town"]) for r in tc1_rows
         if abs(r["tools_filled_minus_physical"]) > TOL_TRACE})
    tc1_pool_draw_days = sorted(
        {r["day"] for r in tc1_rows if r["tools_pool_drawn"] > 1e-9})
    tc1 = {
        "mode": ("tc1-pre-fix-control" if args.tc1_pre_fix_control
                 else "post-fix"),
        "rows": len(tc1_rows),
        "totals": {
            "tools_worn": tc1_worn_total,
            "tools_bought_via_market": tc1_bought_total,
            "tools_pool_drawn": tc1_pool_drawn_total,
            "tools_producer_cash": tc1_producer_cash_total,
        },
        "csv_identity_worst_gap": tc1_identity_worst,
        "csv_identity_bad_days": tc1_identity_bad_days[:10],
        "csv_identity_bad_days_total": len(tc1_identity_bad_days),
        "pool_draw_days": tc1_pool_draw_days[:10],
        "pool_draw_days_total": len(tc1_pool_draw_days),
        "closing": bool(
            (tc1_pool_drawn_total <= 1e-9
             if not args.tc1_pre_fix_control
             else tc1_pool_drawn_total > 0)
            and tc1_identity_worst <= TOL_TRACE
            and tc1_producer_cash_total > 0),
    }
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
        "market_validation_passed": market_passed,
        "market_validation_gaps": market_gaps,
        "gov_tax_validation_passed": tax_passed,
        "gov_tax_validation_gaps": tax_gaps,
        "tools_worn_total": tc1_worn_total,
        "tools_bought_via_market_total": tc1_bought_total,
        "tools_pool_drawn_total": tc1_pool_drawn_total,
        "tools_producer_cash_total": tc1_producer_cash_total,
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

    # -- contract trigger measurement ----------------------------------
    book = comp_world.ensure_modules() if comp_world is not None else None
    ctriggers = sorted(
        (book.contract_triggers.values() if book is not None else []),
        key=lambda t: (t.day, t.trigger_id))
    mtriggers = sorted(
        (book.triggers.values() if book is not None else []),
        key=lambda t: (t.day, t.trigger_id))
    all_triggers = ctriggers + mtriggers
    modules = list(book.modules.values()) if book is not None else []
    day_index = set()
    if mkt is not None:
        day_index = {(r.day, r.town, r.good) for r in mkt.day_records}
    reg = getattr(comp_world, "registry", None)
    companies = getattr(reg, "companies", {}) if reg is not None else {}
    contracts = getattr(mkt, "contracts", {}) if mkt is not None else {}
    trigger_cash_max = 0.0
    for t in all_triggers:
        trigger_cash_max = max(
            trigger_cash_max,
            abs(t.cash_before - t.cash_after - t.investment_paid))
    trigger_investment_sum = sum(t.investment_paid for t in all_triggers)
    contract_investment_sum = sum(t.investment_paid for t in ctriggers)
    market_investment_sum = sum(t.investment_paid for t in mtriggers)
    module_investment_sum = sum(m.investment_paid for m in modules)
    book_investment = float(book.investment_total) if book is not None else 0.0
    holder_sum_trigger = abs(trigger_investment_sum - book_investment)
    holder_sum_module = abs(module_investment_sum - book_investment)
    first_day = min((t.day for t in ctriggers), default=-1)
    last_day = max((t.day for t in ctriggers), default=-1)
    trigger_stats = {
        "triggers_total": len(ctriggers),
        "market_triggers_total": len(mtriggers),
        "attaches_total": int(book.attaches_total) if book is not None else 0,
        "triggers_equal_attaches": len(all_triggers) == (
            int(book.attaches_total) if book is not None else -1),
        "market_triggers_not_inflated": len(mtriggers) + len(ctriggers) == (
            int(book.attaches_total) if book is not None else -1),
        "first_trigger_day": first_day,
        "last_trigger_day": last_day,
        "kinds": dict(sorted(Counter(t.kind for t in ctriggers).items())),
        "towns": dict(sorted(Counter(t.town for t in ctriggers).items())),
        "roles": dict(sorted(Counter(t.contract_role for t in ctriggers).items())),
        "systems_named": sorted({t.trigger_system for t in ctriggers}),
        "contract_ids": sorted({t.contract_id for t in ctriggers}),
        "contract_statuses_at_attach": dict(sorted(Counter(
            getattr(t, "contract_status_at_attach", "live")
            for t in ctriggers).items())),
        "non_live_contract_triggers": sum(
            1 for t in ctriggers
            if getattr(t, "contract_status_at_attach", "live") != "live"),
        "investment_sum": contract_investment_sum,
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
    # Demand gate as built (modules.py step): the PERCEIVED share,
    # share * (1 + impulse) capped at 1.0, at or above 0.05, with a
    # 10-day perceived streak. It applies to every attach, market
    # or contract: a contract trigger never fires without it.
    f1_bad = [t.trigger_id for t in all_triggers
              if t.perceived_share < NICHE_MIN_UNFILLED_SHARE
              or t.perceived_streak < MODULE_NEED_DAYS]
    f2_bad = [t.trigger_id for t in all_triggers
              if t.kind not in eligible_kinds_for_sector(t.sector)]
    # Falsifier 4 (contracts lane): a contract trigger fires for a
    # non-company actor, or names a contract that was not live at
    # attach. Each contract trigger's holder must be a live company
    # AND buyer or seller of the named contract, with the contract's
    # good and town matching the trigger, AND the trigger's
    # snapshotted attach-time status must be "live" (a terminated,
    # declined, or expired contract never names a trigger). The
    # trigger's stored term is NOT compared against the
    # end-of-run contract object: _expire_contract renews in
    # place (market.py:911+), resetting start_day/end_day on
    # the same contract_id, so the dict holds the latest term,
    # not the term at attach. Formation is verified against
    # the append-only market event log instead, by contract id
    # and town/good only, never by formation day == start_day - 1:
    # renewal resets the term in place, so a renewed-legit trigger
    # still has its original formation event, while a forged
    # trigger names a contract id with no formation event at all.
    formation_events = []
    if mkt is not None:
        formation_events = [ev for ev in (getattr(mkt, "events", []) or [])
                            if " forms " in ev and "contract " in ev]
    f4_bad = []
    for t in ctriggers:
        c = contracts.get(t.contract_id)
        if t.company_id not in companies:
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
    f6_bad = [t.trigger_id for t in all_triggers
              if (t.day, t.town, t.kind) not in day_index]
    if mkt is not None and not mkt.market_enabled and all_triggers:
        f6_bad.append("market-disabled-with-triggers")
    if book is not None and len(all_triggers) != int(book.attaches_total):
        f6_bad.append("trigger-count-ne-attaches")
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
            "fired": False, "applicable": False,
            "reason": "niche lane owns falsifier 3; this lane adds "
                      "no niche logic and cannot fire it",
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
        "contract_triggers": len(ctriggers),
        "market_triggers": len(mtriggers),
        "coverage_gate_trigger_fired": len(ctriggers) >= 1,
        "first_trigger_day": first_day,
    }
    settling = {
        "5_module_attaches_when_contract_forms_company_only": bool(
            len(ctriggers) >= 1 and not fals["4_contract_for_non_company_actor"]["fired"]
            and all(t.company_id in companies for t in ctriggers)),
        "6_no_contract_trigger_for_non_company_actor": bool(
            not fals["4_contract_for_non_company_actor"]["fired"]),
    }
    totals_observable = {
        "mod_contract_triggers_total_in_f5_totals":
            "mod_contract_triggers_total" in f5totals,
        "mod_contract_triggers_total_value":
            f5totals.get("mod_contract_triggers_total"),
        "mod_contract_trigger_investment_total_value":
            f5totals.get("mod_contract_trigger_investment_total"),
        "mod_market_triggers_total_value":
            f5totals.get("mod_market_triggers_total"),
        "mod_contract_triggers_total_in_household_cash_totals":
            "mod_contract_triggers_total" in totals,
    }

    # -- :19942 spot settlement measurement ---------------------------
    # Recomputed from the §2.1 record rows alone (the verifier's
    # channel), independent of the builder's code path.
    spot_rows = list(market.spot_settlements) if market is not None else []
    margin_rows = (list(comp_world.spot_margin_rows)
                   if comp_world is not None else [])
    spot_groups = {}
    for r in spot_rows:
        key = (int(r["day"]), str(r["town"]), str(r["good"]))
        g = spot_groups.setdefault(key, {"cash": 0.0, "recv": 0.0,
                                         "tax": 0.0, "qty": 0.0,
                                         "unpaid": 0.0})
        g["cash"] += float(r["amount_paid"])
        g["recv"] += float(r["seller_received"])
        g["tax"] += float(r["tax"])
        if float(r["amount_paid"]) > 0:
            g["qty"] += float(r["qty"])
        else:
            g["unpaid"] += float(r["qty"])
    spot_cash_gap = max(
        (abs(g["cash"] - (g["recv"] + g["tax"]))
         for g in spot_groups.values()), default=0.0)
    spot_csv_unpaid = sum(g["unpaid"] for g in spot_groups.values())
    spot_margin_gap = max(
        (abs(float(m["margin_paid_from_capital"])
             - (float(m["margin_due"]) - float(m["margin_on_sold"])))
         for m in margin_rows), default=0.0)
    spot = {
        "mode": "pre-fix-control" if args.pre_fix_control else "post-fix",
        "tampered": tampered,
        "settlement_rows": len(spot_rows),
        "margin_rows": len(margin_rows),
        "totals": {
            "settled_qty": base_totals.get("market_spot_settled_qty"),
            "settled_cash": base_totals.get("market_spot_settled_cash"),
            "settled_tax": base_totals.get("market_spot_settled_tax"),
            "seller_received": base_totals.get(
                "market_spot_seller_received"),
            "unpaid_qty": base_totals.get("market_spot_unpaid_qty"),
        },
        "csv_settled_qty": sum(g["qty"] for g in spot_groups.values()),
        "csv_unpaid_qty": spot_csv_unpaid,
        "csv_settled_cash": sum(g["cash"] for g in spot_groups.values()),
        "csv_settled_tax": sum(g["tax"] for g in spot_groups.values()),
        "csv_seller_received": sum(g["recv"] for g in spot_groups.values()),
        "csv_cash_identity_worst_gap": spot_cash_gap,
        "csv_margin_identity_worst_gap": spot_margin_gap,
        "margin_paid_from_capital_total": sum(
            float(m["margin_paid_from_capital"]) for m in margin_rows),
        "margin_due_total": sum(float(m["margin_due"])
                                for m in margin_rows),
        "margin_on_sold_total": sum(float(m["margin_on_sold"])
                                    for m in margin_rows),
        "transfer_tax_total": base_totals.get("market_transfer_tax"),
        "transfer_paid_total": base_totals.get("market_transfer_paid"),
        "first_settlement": (dict(spot_rows[0]) if spot_rows else None),
        # Runner-level proxies; the verifier proves the full
        # no-double-taxation claim from the CSVs plus treasury
        # revenue_total movement.
        "all_company_fills_settle": bool(
            not args.pre_fix_control and spot_csv_unpaid <= TOL_TRACE
            and spot_cash_gap <= TOL_TRACE),
        "no_double_payment": bool(spot_margin_gap <= TOL_TRACE),
        "no_double_taxation": bool(
            abs(float(base_totals.get("market_spot_settled_tax") or 0.0)
                - sum(g["tax"] for g in spot_groups.values()))
            <= TOL_TRACE
            and not any("spot settlement" in g or "spot margin" in g
                        for g in gaps)),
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
        "contract_trigger": trigger_stats,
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
                "contract_id": t.contract_id,
                "contract_role": t.contract_role,
                "contract_start_day": t.contract_start_day,
                "contract_end_day": t.contract_end_day,
                "contract_status_at_attach": getattr(
                    t, "contract_status_at_attach", "live"),
                "formation_price": t.formation_price,
                "formation_volume": t.formation_volume,
                "unfilled_share": t.unfilled_share,
                "perceived_share": t.perceived_share,
                "unfilled_qty": t.unfilled_qty,
                "need_days_real": t.need_days_real,
                "perceived_streak": t.perceived_streak,
                "investment_paid": t.investment_paid,
                "cash_before": t.cash_before,
                "cash_after": t.cash_after,
            }
            for t in ctriggers
        ],
        "coverage": coverage,
        "falsifiers": fals,
        "settling_checks": settling,
        "spot_settlement": spot,
        "tool_chain": tc1,
        "tax_payment": {
            "mode": "post-fix",
            "tampered": tampered_tax,
            "payment_rows": len(tax_rows),
            "totals": {
                "tax_due": tax_due_total,
                "tax_paid": tax_paid_total,
                "tax_uncollected": tax_uncollected_total,
                "tax_payers": tax_payers_total,
            },
            "csv_row_identity_worst_gap": tax_row_gap,
            "csv_paid_vs_credited_worst_gap": tax_credit_gap,
            "zero_cash_enterprise_days": len(tax_zero_cash_days),
            "zero_cash_enterprise_days_sample": tax_zero_cash_days[:10],
            "closing": bool(
                tax_row_gap <= TOL_TRACE
                and tax_credit_gap <= TOL_TRACE),
        },
        "totals_observable": totals_observable,
        "d20": {"early_mean": early_mean, "late_mean": late_mean,
                "ratio": ratio, "gate": d20_gate,
                "note": "dist-contracts composite run timing line; "
                        "canonical D20 is run_d20.py"},
        "validate_shapes": shapes,
        "validation_gaps": gaps,
        "market_validation_passed": market_passed,
        "market_validation_gaps": market_gaps,
        "gov_tax_validation_passed": tax_passed,
        "gov_tax_validation_gaps": tax_gaps,
        "integration_present": integration is not None,
        "gaps_closed": [],
    }
    with open(out / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    with open(out / "dist_contracts_daily.json", "w") as fh:
        json.dump({"daily": daily}, fh, indent=1, default=str)
    with open(out / "dist_contracts_report.json", "w") as fh:
        json.dump(report, fh, indent=1, default=str)
    # :19942 CSV vaults (floats written with repr() so the exact
    # figure survives a read-back).
    with open(out / "SpotSettlements.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "town", "good", "buyer_id", "seller_id",
                    "seller_op_id", "vintage", "qty", "clearing_price",
                    "amount_paid", "tax", "seller_received"])
        for r in spot_rows:
            w.writerow([int(r["day"]), str(r["town"]), str(r["good"]),
                        str(r["buyer_id"]), str(r["seller_id"]),
                        str(r["seller_op_id"]), str(r["vintage"]),
                        repr(float(r["qty"])),
                        (repr(float(r["clearing_price"]))
                         if r["clearing_price"] is not None else ""),
                        repr(float(r["amount_paid"])),
                        repr(float(r["tax"])),
                        repr(float(r["seller_received"]))])
    with open(out / "SpotMargin.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "operation_id", "town", "output_basis",
                    "margin_rate", "margin_due", "sold_qty",
                    "margin_on_sold", "margin_paid_from_capital"])
        for m in margin_rows:
            w.writerow([int(m["day"]), str(m["operation_id"]),
                        str(m["town"]), str(m["output_basis"]),
                        repr(float(m["margin_rate"])),
                        repr(float(m["margin_due"])),
                        repr(float(m["sold_qty"])),
                        repr(float(m["margin_on_sold"])),
                        repr(float(m["margin_paid_from_capital"]))])
    # TC13 CSV vault (floats written with repr() so the exact
    # figure survives a read-back).
    with open(out / "TaxPayments.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "enterprise", "operation", "town", "country",
                    "tax_due", "tax_paid", "tax_uncollected"])
        for r in tax_rows:
            w.writerow([int(r.day), str(r.enterprise),
                        str(r.operation), str(r.town), str(r.country),
                        repr(float(r.tax_due)), repr(float(r.tax_paid)),
                        repr(float(r.tax_uncollected))])
    # TC1 CSV vault (floats written with repr() so the exact
    # figure survives a read-back). One row per town per stepped
    # day, single-sourced from the §2.1 records.
    with open(out / "ToolsChain.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "town", "tools_worn",
                    "tools_bought_via_market", "tools_pool_drawn",
                    "tools_producer_cash_from_sales",
                    "tools_lantern_drawn",
                    "tools_filled_minus_physical"])
        for r in tc1_rows:
            w.writerow([int(r["day"]), str(r["town"]),
                        repr(float(r["tools_worn"])),
                        repr(float(r["tools_bought_via_market"])),
                        repr(float(r["tools_pool_drawn"])),
                        repr(float(r["tools_producer_cash_from_sales"])),
                        repr(float(r["tools_lantern_drawn"])),
                        repr(float(r["tools_filled_minus_physical"]))])
    print(
        f"label={label} days={days} repro={repro_exact}/12 "
        f"contract_triggers={len(ctriggers)} "
        f"market_triggers={len(mtriggers)} first_day={first_day} "
        f"cash_max={trigger_cash_max:.3e} "
        f"holder_trigger={holder_sum_trigger:.3e} "
        f"falsifiers_fired={[k for k, v in fals.items() if v.get('fired')]} "
        f"d20_ratio={ratio} d20_gate={d20_gate} "
        f"validation={passed} gaps={len(gaps)} "
        f"market_validation={market_passed} "
        f"mkt_gaps={len(market_gaps)} "
        f"spot_rows={len(spot_rows)} spot_unpaid={spot_csv_unpaid:.6f} "
        f"spot_cash_gap={spot_cash_gap:.3e} "
        f"spot_margin_gap={spot_margin_gap:.3e} "
        f"tax_rows={len(tax_rows)} tax_paid={tax_paid_total:.2f} "
        f"tax_row_gap={tax_row_gap:.3e} tax_credit_gap={tax_credit_gap:.3e} "
        f"tax_zero_cash_days={len(tax_zero_cash_days)} "
        f"tc1_rows={len(tc1_rows)} tc1_worn={tc1_worn_total:.2f} "
        f"tc1_bought={tc1_bought_total:.2f} "
        f"tc1_pool_drawn={tc1_pool_drawn_total:.2f} "
        f"tc1_producer_cash={tc1_producer_cash_total:.2f} "
        f"tc1_id_gap={tc1_identity_worst:.3e} "
        f"tc1_closing={tc1['closing']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
