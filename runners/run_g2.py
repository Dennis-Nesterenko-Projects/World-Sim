"""Gap 2 evidence run (distributor churn / negative cash / exemption).

Runs F5World for 360 days at seed 20261024, identical stepping to
run_f5.py (same seed, same day-22 coal event), and writes the same
figures shape plus a per-distributor daily sample and summary under
figures["distributors"] (cash, ledger, wages, handling, distress).

Run:  python run_g2.py [--days N] [--vault DIR]

F5 evidence run (roadmap Step 0, F5).

Runs F5World (FertilityWorld over the live SpineWorld, plus the
SharedStockBook and the G1 price reader) for 360 days at seed
20261024 and writes a vault with the same figures shape as
run_spine.py, so the 12 cbbe6ba baseline fields compare directly.
Also writes the per-day F5 record (F5Record.csv), per-day step
timings (StepTimings.csv) with the D20 ratio, the shared-stock
identity maxima, and the F5 validate() verdict.

Run:  python run_f5.py [--days N] [--vault DIR]
Vault: evidence/vaults/F5_Vault/ (default)
Days: 360 (default), seed 20261024, mode population_growth, capital
       the iron town.
Chain: F5World wrapping FertilityWorld wrapping SpineWorld wrapping
       TransportLegWorld over MarketWorld over BailPrisonWorld.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the food-chain baseline, so this run is
comparable to the cbbe6ba baseline.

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
    vault = Path(args.vault) if args.vault else VAULTS_ROOT / "G2_Vault"
    vault.mkdir(parents=True, exist_ok=True)
    (vault / "Reports").mkdir(parents=True, exist_ok=True)
    (vault / "checkpoints").mkdir(parents=True, exist_ok=True)

    world = F5World(seed=SEED)
    chain = getattr(world, "spine", world)
    spine = chain
    fert = world.fertility

    daily = []
    dist_samples = []
    companies_samples = []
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
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
