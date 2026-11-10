"""Module lane evidence run (modular entities, M1/M2/M4).

Runs F5World for 360 days at seed 20261024, identical stepping to
run_f5.py (same seed, same day-22 coal event), and writes the same
figures shape plus a per-module daily sample and summary under
figures["modules"] (attach/drop gates, impulse falsifiers, churn
check, lifetimes, firm costs). Distributor sampling from run_g2.py
is kept so the figures shape stays comparable.

Run:  python run_mod.py [--days N] [--vault DIR]
Vault: evidence/vaults/MOD_Vault/ (default)
Days: 360 (default), seed 20261024.
Chain: F5World wrapping FertilityWorld wrapping SpineWorld wrapping
       TransportLegWorld over MarketWorld over BailPrisonWorld.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the food-chain baseline, so this run is
comparable to the 1ecbf2da baseline.

No god-mode interventions. No LLM calls. No voting. No rollback.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import argparse
import csv
import json
import time
from pathlib import Path

from world_sim.f5_world import F5World
from world_sim.modules import MODULE_KINDS

SEED = 20261024
SNAP_DAYS = (15, 30, 45, 60, 75)
D20_DAYS = 360
D20_GATE_RATIO = 3.0
EARLY_WINDOW_DAYS = 15
LATE_WINDOW_START_DAY = 301

TOWNS = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)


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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=360)
    ap.add_argument("--vault", default=None)
    args = ap.parse_args()
    days = args.days
    vault = Path(args.vault) if args.vault else VAULTS_ROOT / "MOD_Vault"
    vault.mkdir(parents=True, exist_ok=True)
    (vault / "Reports").mkdir(parents=True, exist_ok=True)
    (vault / "checkpoints").mkdir(parents=True, exist_ok=True)

    world = F5World(seed=SEED)
    chain = getattr(world, "spine", world)
    spine = chain
    fert = world.fertility
    comp_world = world.fertility._find_obj("CompaniesWorld")

    daily = []
    dist_samples = []
    companies_samples = []
    mod_samples = []
    mod_daily = []
    ckpt_info = None
    ckpt_note = None
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day.")
        t0 = time.perf_counter()
        world.step()
        step_seconds = time.perf_counter() - t0
        daily.append({"day": day, "step_seconds": step_seconds})
        mkt = world.market
        reg = mkt._registry() if mkt is not None else None
        for d in list(getattr(mkt, "distributors", {}).values()):
            comp = reg.companies.get(d.company_id) if reg is not None else None
            dist_samples.append({
                "day": day, "dist_id": d.dist_id, "town": d.town,
                "good": d.good, "status": d.status,
                "formed_day": d.formed_day, "closed_day": d.closed_day,
                "close_reason": d.close_reason,
                "formation_path": getattr(d, "formation_path", ""),
                "cash": float(comp.cash) if comp is not None else None,
                "distress_days": int(comp.distress_days) if comp is not None else None,
                "comp_status": comp.status if comp is not None else None,
                "cash_ledger": float(d.cash_ledger),
                "wages_paid": float(d.wages_paid),
                "storage_paid": float(d.storage_paid),
                "handled_total": float(d.handled_total),
                "sold_total": float(d.sold_total),
                "bought_total": float(d.bought_total),
                "stock": float(d.stock), "staff": float(d.staff),
                "handling_earned": float(getattr(d, "handling_earned", 0.0)),
            })
        if reg is not None:
            mkt_dist_ids = {d.company_id for d in getattr(mkt, "distributors", {}).values()}
            nondist = [c for c in reg.companies.values()
                       if c.entity_id not in mkt_dist_ids]
            mkt_dist = [c for cid, c in reg.companies.items()
                        if cid in mkt_dist_ids]
            companies_samples.append({
                "day": day,
                "n_negative": sum(1 for c in reg.companies.values() if c.cash < 0),
                "n_negative_nondist": sum(1 for c in nondist if c.cash < 0),
                "nondist_distress_max": max([c.distress_days for c in nondist], default=0),
                "mktdist_distress_max": max([c.distress_days for c in mkt_dist], default=0),
                "nondist_closed": sum(1 for c in nondist if c.status == "closed"),
            })
        book = comp_world.modules if comp_world is not None else None
        if book is not None:
            mod_daily.append({
                "day": day,
                "attached": int(book.attaches_total),
                "operating": sum(1 for m in book.modules.values()
                                 if m.status == "operating"),
                "closed": sum(1 for m in book.modules.values()
                              if m.status == "closed"),
                "dropped": int(book.drops_total),
                "drops_blocked": int(book.drops_blocked_total),
                "investment_total": float(book.investment_total),
                "revenue_total": float(book.revenue_total),
                "wages_total": float(book.wages_total),
                "removal_total": float(book.removal_total),
                "input_cost_total": float(book.input_cost_total),
                "produced_total": float(sum(
                    m.produced_total for m in book.modules.values())),
                "sold_total": float(sum(
                    m.sold_total for m in book.modules.values())),
                "spoiled_total": float(sum(
                    m.spoiled_total for m in book.modules.values())),
                "preferences_total": len(book.preferences),
                "pressures_total": len(book.pressures),
                "sellable_total": float(sum(book.sellable_stock().values())),
            })
            for m in sorted(book.modules.values(),
                            key=lambda x: x.module_id):
                comp = reg.companies.get(m.company_id)
                mod_samples.append({
                    "day": day, "module_id": m.module_id,
                    "company_id": m.company_id, "town": m.town,
                    "kind": m.kind, "status": m.status,
                    "attached_day": m.attached_day,
                    "closed_day": m.closed_day,
                    "close_reason": m.close_reason,
                    "investment_paid": float(m.investment_paid),
                    "investment_expected": float(m.investment_expected),
                    "removal_paid": float(m.removal_paid),
                    "need_days_real_at_attach": m.need_days_real_at_attach,
                    "perceived_streak_at_attach": m.perceived_streak_at_attach,
                    "stock": float(m.stock),
                    "sold_total": float(m.sold_total),
                    "revenue_total": float(m.revenue_total),
                    "input_cost_total": float(m.input_cost_total),
                    "profit_streak": m.profit_streak,
                    "need_gone_streak": m.need_gone_streak,
                    "cash": float(comp.cash) if comp is not None else None,
                    "sector": comp.sector if comp is not None else None,
                })
        if day == 30:
            try:
                from world_sim.checkpoint import save_checkpoint

                ckpt_info = save_checkpoint(
                    vault / "checkpoints", world, {"run": "f5"})
            except Exception as exc:  # noqa: BLE001 - checkpoint is not gated
                ckpt_note = f"day-30 checkpoint skipped: {exc}"
                world.events.append(ckpt_note)

    passed, checks, gaps = world.validate()
    totals = world.totals()
    mkt = chain._market()
    base_totals = mkt.totals() if mkt is not None else {}
    fert_totals = {}
    if hasattr(fert, "totals"):
        fert_totals = {k: v for k, v in fert.totals().items()
                       if k.startswith("fertility_")}
    fert_totals["history_days"] = len(getattr(fert, "history", []))
    fert_totals["cohesion_fallback_used"] = bool(
        getattr(fert, "cohesion_fallback_used", False))
    fert_totals["trust_fallback_used"] = bool(
        getattr(fert, "trust_fallback_used", False))
    early_mean, late_mean, ratio, d20_gate = _d20_ratio(daily)
    spine_rows = spine.records
    identity_verdict = all(
        r.leg_steps == r.day
        and r.border_cash_max <= 1e-6
        and r.food_identity_max <= 0.01
        for r in spine_rows
    )
    f5_rows = world.records
    f5_stepped = all(
        r.housing_day == r.day and r.market_day == r.day
        and r.food_day == r.day for r in f5_rows)
    figures = {
        "days": days,
        "ops": len(world.fertility.cw.operations),
        "capital": round(world.fertility.cw.capital, 2),
        "demographics": base_totals.get("demographics_total"),
        "settlements_operating": base_totals.get("settlements_operating"),
        "settlements_population": base_totals.get("settlements_population"),
        "bail_set": base_totals.get("bail_set"),
        "bail_posted": base_totals.get("bail_posted"),
        "register_prison": base_totals.get("register_prison"),
        "security_prison": base_totals.get("security_prison"),
        "contracts": base_totals.get("market_contracts_total"),
        "food": {k: v for k, v in totals.items() if k.startswith("fc_")},
        "validation_passed": passed,
        "validation_gaps": gaps,
        "checkpoint_day30": ckpt_info,
        "checkpoint_note": ckpt_note,
        "resumed_from_day": None,
        "closures": chain.closures,
        "fertility": fert_totals,
        "spine": {
            "leg_steps": int(getattr(spine.base, "leg_steps", 0)),
            "days": int(spine.day),
            "records": len(spine_rows),
            "identity_verdict": identity_verdict,
            "border_cash_max": max((r.border_cash_max for r in spine_rows), default=0.0),
            "food_identity_max": max((r.food_identity_max for r in spine_rows), default=0.0),
            "shared_flow_cum": float(spine.base.totals()["shipped_qty"]),
            "shared_flow_nonzero": bool(
                float(spine.base.totals()["shipped_qty"]) > 0.0
            ),
            "border_shipments": int(totals.get("cb_shipments", 0)),
            "border_delivered_qty": float(totals.get("cb_delivered_qty", 0.0)),
            "d20_early_mean": early_mean,
            "d20_late_mean": late_mean,
            "d20_ratio": ratio,
            "d20_gate": d20_gate,
        },
        "f5": {
            "days": int(world.day),
            "records": len(f5_rows),
            "all_three_stepped": bool(f5_stepped),
            "market_filled_total": float(
                totals.get("f5_market_filled_total", 0.0)),
            "market_filled_nonzero": bool(
                float(totals.get("f5_market_filled_total", 0.0)) > 0.0),
            "shared_records": int(totals.get("shared_records", 0)),
            "shared_market_filled_food": float(
                totals.get("shared_market_filled_food", 0.0)),
            "shared_unbacked_buys_food": float(
                totals.get("shared_unbacked_buys_food", 0.0)),
            "shared_sold_total": float(
                totals.get("shared_sold_total", 0.0)),
            "shared_balance_food": float(
                totals.get("shared_balance_food", 0.0)),
            "shared_settling_max_food": float(
                totals.get("shared_settling_max_food", 0.0)),
            "shared_settling_alarms_food": float(
                totals.get("shared_settling_alarms_food", 0.0)),
            "shared_settling_max": float(
                totals.get("shared_settling_max", 0.0)),
            "shared_settling_alarms": float(
                totals.get("shared_settling_alarms", 0.0)),
            "identity_gap_max_food": float(
                totals.get("f5_identity_gap_max_food", 0.0)),
            "sale_gap_max": float(totals.get("f5_sale_gap_max", 0.0)),
            "housing_check_errors": int(
                totals.get("f5_housing_check_errors", 0)),
            "g1_read_days": int(totals.get("g1_read_days", 0)),
            "g1_defaults_emitted": int(
                totals.get("g1_defaults_emitted", 0)),
            "g1_signals_delivered": int(
                totals.get("g1_signals_delivered", 0)),
            "g1_gaps": int(totals.get("g1_gaps", 0)),
            "g1_delivered_price_food_mean": totals.get(
                "g1_delivered_price_food_mean"),
            "holder_records": int(totals.get("holder_records", 0)),
            "holder_days_min": int(totals.get("holder_days_min", 0)),
            "holder_gap_max_food": float(
                totals.get("holder_gap_max_food", 0.0)),
            "holder_gap_max_grain": float(
                totals.get("holder_gap_max_grain", 0.0)),
            "holder_sales_total": float(
                totals.get("holder_sales_total", 0.0)),
            "holder_sales_food": float(
                totals.get("holder_sales_food", 0.0)),
            "holder_sales_to_households": float(
                totals.get("holder_sales_to_households", 0.0)),
            "holder_buys_from_shelf": float(
                totals.get("holder_buys_from_shelf", 0.0)),
            "holder_sales_holder_identified": int(
                totals.get("holder_sales_holder_identified", 0)),
            "holder_sellable_food": float(
                totals.get("holder_sellable_food", 0.0)),
            "shared_holder_gap_max_food": float(
                totals.get("shared_holder_gap_max_food", 0.0)),
            "shared_holder_gap_max_grain": float(
                totals.get("shared_holder_gap_max_grain", 0.0)),
        },
    }
    dist_by_id = {}
    for s in dist_samples:
        dist_by_id.setdefault(s["dist_id"], []).append(s)
    dist_rows = []
    for dist_id, rows in sorted(dist_by_id.items()):
        last = rows[-1]
        cashes = [r["cash"] for r in rows if r["cash"] is not None]
        dist_rows.append({
            "dist_id": dist_id, "town": last["town"], "good": last["good"],
            "formation_path": last["formation_path"],
            "formed_day": last["formed_day"], "closed_day": last["closed_day"],
            "close_reason": last["close_reason"], "status": last["status"],
            "cash_final": last["cash"],
            "cash_min": min(cashes) if cashes else None,
            "cash_ledger_final": last["cash_ledger"],
            "distress_days_max": max([r["distress_days"] for r in rows if r["distress_days"] is not None], default=0),
            "comp_status_final": last["comp_status"],
            "wages_paid_total": last["wages_paid"],
            "storage_paid_total": last["storage_paid"],
            "handled_total": last["handled_total"],
            "sold_total": last["sold_total"],
            "bought_total": last["bought_total"],
            "stock_final": last["stock"],
            "days_negative": sum(1 for r in rows if r["cash"] is not None and r["cash"] < 0),
            "days_below_100": sum(1 for r in rows if r["cash"] is not None and r["cash"] < 100.0),
            "handling_earned_total": last["handling_earned"],
        })
    operating = [r for r in dist_rows if r["status"] == "operating"]
    closed = [r for r in dist_rows if r["status"] == "closed"]
    figures["distributors"] = {
        "formed": len(dist_rows),
        "operating": len(operating),
        "closed": len(closed),
        "closed_reasons": {reason: sum(1 for r in closed if r["close_reason"] == reason) for reason in sorted({r["close_reason"] for r in closed})},
        "deepest_cash": min([r["cash_min"] for r in dist_rows if r["cash_min"] is not None], default=None),
        "min_cash_final": min([r["cash_final"] for r in dist_rows if r["cash_final"] is not None], default=None),
        "total_wages_paid": sum(r["wages_paid_total"] for r in dist_rows),
        "total_storage_paid": sum(r["storage_paid_total"] for r in dist_rows),
        "total_handled": sum(r["handled_total"] for r in dist_rows),
        "total_sold": sum(r["sold_total"] for r in dist_rows),
        "total_handling_earned": sum(r["handling_earned_total"] for r in dist_rows),
        "distress_days_max": max([r["distress_days_max"] for r in dist_rows], default=0),
        "rows": dist_rows,
    }
    figures["companies_control"] = {
        "n_negative_max": max([s["n_negative"] for s in companies_samples], default=0),
        "n_negative_nondist_max": max([s["n_negative_nondist"] for s in companies_samples], default=0),
        "nondist_distress_max": max([s["nondist_distress_max"] for s in companies_samples], default=0),
        "mktdist_distress_max": max([s["mktdist_distress_max"] for s in companies_samples], default=0),
        "nondist_closed_final": companies_samples[-1]["nondist_closed"] if companies_samples else 0,
        "daily": companies_samples,
    }
    # Module summary (M1/M2/M4 closing measurements).
    mod_by_id = {}
    for sm in mod_samples:
        mod_by_id.setdefault(sm["module_id"], []).append(sm)
    mod_rows = []
    attaches = []
    drops = []
    for mod_id, rows in sorted(mod_by_id.items()):
        last = rows[-1]
        mod_rows.append({
            "module_id": mod_id, "company_id": last["company_id"],
            "town": last["town"], "kind": last["kind"],
            "status": last["status"],
            "attached_day": last["attached_day"],
            "closed_day": last["closed_day"],
            "close_reason": last["close_reason"],
            "investment_paid": last["investment_paid"],
            "investment_expected": last["investment_expected"],
            "removal_paid": last["removal_paid"],
            "need_days_real_at_attach": last["need_days_real_at_attach"],
            "perceived_streak_at_attach": last["perceived_streak_at_attach"],
            "sold_total": last["sold_total"],
            "revenue_total": last["revenue_total"],
            "cash_at_attach": next(
                (r["cash"] for r in rows
                 if r["day"] == last["attached_day"]), None),
            "sector": last["sector"],
        })
        attaches.append(mod_rows[-1])
        if last["status"] == "closed":
            drops.append(mod_rows[-1])
    attach_violations = [
        a for a in attaches
        if a["investment_paid"] < 500.0 - 1e-9
        or abs(a["investment_paid"] - a["investment_expected"]) > 1e-9
        or a["perceived_streak_at_attach"] < 10.0]
    drop_violations = [
        d for d in drops
        if d["close_reason"] in ("unprofitable", "need-gone")
        and d["removal_paid"] <= 0.0]
    attach_days_by_company = {}
    for a in attaches:
        attach_days_by_company.setdefault(a["company_id"], []).append(
            a["attached_day"])
    attach_rate_max = 0
    for c_days in attach_days_by_company.values():
        c_days = sorted(c_days)
        for i, d0 in enumerate(c_days):
            n = sum(1 for d1 in c_days if d0 <= d1 < d0 + 30)
            attach_rate_max = max(attach_rate_max, n)
    lifetimes = sorted(
        d["closed_day"] - d["attached_day"]
        for d in drops if d["closed_day"] is not None)
    median_lifetime = None
    if lifetimes:
        n = len(lifetimes)
        median_lifetime = (lifetimes[n // 2] if n % 2 == 1
                           else (lifetimes[n // 2 - 1] + lifetimes[n // 2]) / 2)
    book_final = comp_world.modules if comp_world is not None else None
    impulse_vals = [pr.impulse for pr in book_final.preferences.values()] \
        if book_final is not None else []
    horizon_vals = [pr.horizon_days for pr in book_final.preferences.values()] \
        if book_final is not None else []
    growth_vals = [pr.growth_weight for pr in book_final.preferences.values()] \
        if book_final is not None else []
    last_daily = mod_daily[-1] if mod_daily else {}
    figures["modules"] = {
        "attached": len(attaches),
        "operating": sum(1 for r in mod_rows if r["status"] == "operating"),
        "closed": len(drops),
        "close_reasons": {reason: sum(1 for r in drops
                                      if r["close_reason"] == reason)
                          for reason in sorted({r["close_reason"] for r in drops})},
        "attach_violations": len(attach_violations),
        "attach_violation_rows": attach_violations,
        "drop_violations": len(drop_violations),
        "drop_violation_rows": drop_violations,
        "attach_rate_max_per_30d": attach_rate_max,
        "median_lifetime_closed": median_lifetime,
        "lifetimes_closed": lifetimes,
        "investment_total": last_daily.get("investment_total"),
        "revenue_total": last_daily.get("revenue_total"),
        "wages_total": last_daily.get("wages_total"),
        "removal_total": last_daily.get("removal_total"),
        "input_cost_total": last_daily.get("input_cost_total"),
        "produced_total": last_daily.get("produced_total"),
        "sold_total": last_daily.get("sold_total"),
        "spoiled_total": last_daily.get("spoiled_total"),
        "preferences_total": last_daily.get("preferences_total"),
        "pressures_total": last_daily.get("pressures_total"),
        "sellable_total_final": last_daily.get("sellable_total"),
        "impulse_min": min(impulse_vals) if impulse_vals else None,
        "impulse_max": max(impulse_vals) if impulse_vals else None,
        "horizon_min": min(horizon_vals) if horizon_vals else None,
        "horizon_max": max(horizon_vals) if horizon_vals else None,
        "growth_min": min(growth_vals) if growth_vals else None,
        "growth_max": max(growth_vals) if growth_vals else None,
        "rows": mod_rows,
        "daily": mod_daily,
    }
    with open(vault / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    # Holder maxima table (HL1 lane): the 27 shared records plus
    # the holder records, for the closing measurement's maxima
    # table.  validate() above already populated the holder
    # identity maxima.
    maxima = []
    for (town, good), rec in sorted(world.book.records.items()):
        maxima.append({
            "town": town, "good": good,
            "days_present": rec.days_present,
            "identity_gap_max": rec.identity_gap_max,
            "sale_gap_max": rec.sale_gap_max,
            "settling_max": rec.settling_max,
            "settling_alarms": rec.settling_alarms,
            "sold": rec.sold, "bought_in": rec.bought_in,
            "market_filled": rec.market_filled,
            "settling_days": len(rec.settling_days)})
    holder_rows = []
    holders = getattr(getattr(world, "food", None), "holders", None)
    if holders is not None:
        for (town, kind, good), rec in sorted(
                holders.records.items()):
            holder_rows.append({
                "town": town, "kind": kind, "good": good,
                "days_present": rec.days_present,
                "balance": rec.balance, "hoarded": rec.hoarded,
                "identity_gap_max": rec.identity_gap_max,
                "holder_ids": rec.holder_ids})
    with open(vault / "g2-distributors.json", "w") as fh:
        json.dump({"samples": dist_samples,
                   "summary": figures["distributors"]}, fh, indent=1, default=str)
    with open(vault / "mod-modules.json", "w") as fh:
        json.dump({"samples": mod_samples,
                   "summary": figures["modules"]}, fh, indent=1, default=str)
    with open(vault / "holder_maxima.json", "w") as fh:
        json.dump({"shared": maxima, "holders": holder_rows},
                  fh, indent=1, default=str)
    with open(vault / "StepTimings.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "step_seconds"])
        for r in daily:
            w.writerow([r["day"], r["step_seconds"]])
    with open(vault / "F5Record.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "housing_day", "market_day", "food_day",
                    "identity_gap_max_food", "sale_gap_max",
                    "market_filled_day", "g1_read"])
        for r in f5_rows:
            w.writerow([r.day, r.housing_day, r.market_day, r.food_day,
                        r.identity_gap_max_food, r.sale_gap_max,
                        r.market_filled_day, r.g1_read])

    with open(vault / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write(
            "# F5 run summary\n\n"
            f"- Days: {days}\n"
            f"- Operations: {figures['ops']}\n"
            f"- Capital: ${figures['capital']:,.2f}\n"
            f"- Demographics: {figures['demographics']}\n"
            f"- Food produced: {figures['food'].get('fc_food_produced')}\n"
            f"- Validation: passed={passed}, gaps={gaps}\n"
            f"- Spine leg_steps: {figures['spine']['leg_steps']} "
            f"(days {figures['spine']['days']})\n"
            f"- Spine identity verdict: {identity_verdict}\n"
            f"- F5 all three stepped: {f5_stepped}\n"
            f"- F5 market filled total: "
            f"{figures['f5']['market_filled_total']}\n"
            f"- F5 identity gap max (food): "
            f"{figures['f5']['identity_gap_max_food']}\n"
            f"- F5 sale gap max: {figures['f5']['sale_gap_max']}\n"
            f"- F5 unbacked buys (food): "
            f"{figures['f5']['shared_unbacked_buys_food']}\n"
            f"- G1 read days: {figures['f5']['g1_read_days']}\n"
            f"- G1 defaults emitted: {figures['f5']['g1_defaults_emitted']}\n"
            f"- G1 signals delivered: "
            f"{figures['f5']['g1_signals_delivered']}\n"
            f"- D20 early mean: {early_mean}\n"
            f"- D20 late mean: {late_mean}\n"
            f"- D20 ratio: {ratio} (gate {d20_gate})\n"
            f"- Modules attached: {figures['modules']['attached']} "
            f"(operating {figures['modules']['operating']}, "
            f"closed {figures['modules']['closed']})\n"
            f"- Module attach violations: "
            f"{figures['modules']['attach_violations']}\n"
            f"- Module drop violations: "
            f"{figures['modules']['drop_violations']}\n"
            f"- Module attach rate max per 30d: "
            f"{figures['modules']['attach_rate_max_per_30d']}\n"
            f"- Module median lifetime (closed): "
            f"{figures['modules']['median_lifetime_closed']}\n"
            f"- Module investment: {figures['modules']['investment_total']} "
            f"revenue: {figures['modules']['revenue_total']} "
            f"wages: {figures['modules']['wages_total']}\n"
        )

    print(f"days={days} ops={figures['ops']} "
          f"capital={figures['capital']} "
          f"food_produced={figures['food'].get('fc_food_produced')} "
          f"validation_passed={passed}")
    print(f"f5: stepped={f5_stepped} "
          f"filled={figures['f5']['market_filled_total']:.2f} "
          f"identity_max={figures['f5']['identity_gap_max_food']:.2e} "
          f"sale_max={figures['f5']['sale_gap_max']:.2e} "
          f"unbacked={figures['f5']['shared_unbacked_buys_food']:.6f}")
    print(f"g1: read_days={figures['f5']['g1_read_days']} "
          f"defaults={figures['f5']['g1_defaults_emitted']} "
          f"delivered={figures['f5']['g1_signals_delivered']}")
    print(f"d20: ratio={ratio} gate={d20_gate}")
    ds = figures["distributors"]
    print(f"distributors: formed={ds["formed"]} operating={ds["operating"]} "
          f"closed={ds["closed"]} deepest_cash={ds["deepest_cash"]} "
          f"wages={ds["total_wages_paid"]:.2f} handled={ds["total_handled"]:.2f} "
          f"distress_max={ds["distress_days_max"]}")
    ms = figures["modules"]
    print(f"modules: attached={ms["attached"]} operating={ms["operating"]} "
          f"closed={ms["closed"]} attach_viol={ms["attach_violations"]} "
          f"drop_viol={ms["drop_violations"]} "
          f"rate_max_30d={ms["attach_rate_max_per_30d"]} "
          f"median_life={ms["median_lifetime_closed"]} "
          f"inv={ms["investment_total"]} rev={ms["revenue_total"]} "
          f"wages={ms["wages_total"]} input={ms["input_cost_total"]} "
          f"sold={ms["sold_total"]}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
