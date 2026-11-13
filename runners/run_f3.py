"""F3 evidence run (roadmap Step 0, F3).

Runs HouseholdCashWorld over F5World (FertilityWorld over the live
SpineWorld, plus the SharedStockBook and the G1 price reader) for
360 days at seed 20261024 and writes a vault with the same 12-field
figures shape as run_f5.py, so the module-branch baseline compares
directly, PLUS the F3 closing measurements: per-town per-day debit
rows, market-spending debit vs shadow diff vs day-record
shadow_expenditure, fund pay-in vs treasury debit, fund payments
vs pool fund-inflows, pool and treasury identity maxima, and the
zero-activity counts per kind.

Run:  PYTHONHASHSEED=0 python runners/run_f3.py [--days N] [--vault DIR]
Vault: evidence/vaults/F3_360d_runA (default)
Days: 360 (default), seed 20261024.
Chain: HouseholdCashWorld over F5World over FertilityWorld over
       SpineWorld over TransportLegWorld over MarketWorld.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the food-chain baseline and run_f5.py,
so this run is comparable to the module-branch baseline.

No god-mode interventions. No LLM calls. No voting. No rollback.

The wrapper moves no backbone cash and changes no base decision:
fills, formation, and fund settlement run exactly as in the base
world. On the base tree (no F3 code) the F3-specific measurements
report absent; the 12 fields must reproduce the module baseline.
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
from pathlib import Path

from world_sim.f5_world import F5World
from world_sim.household_cash import HouseholdCashWorld

SEED = 20261024
D20_DAYS = 360
D20_GATE_RATIO = 3.0
EARLY_WINDOW_DAYS = 15
LATE_WINDOW_START_DAY = 301

FUND_KINDS = ("welfare", "pension", "unemployment")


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


def _diff_cum(prev, cur):
    """Per-key diff of two cumulative dicts (missing keys read 0.0)."""
    out = {}
    for k in set(prev) | set(cur):
        out[k] = float(cur.get(k, 0.0)) - float(prev.get(k, 0.0))
    return out




class F3Probe:
    """Per-day F3 measurement reader for one wrapped run.

    Reads live values only: ledger pools and rows, market day
    records and shadow, safety-net cumulative fund records,
    government treasuries. Never writes to the world.
    """

    def __init__(self, wrapped):
        self.wrapped = wrapped
        self.ledger = wrapped.ledger
        self.market = wrapped._market
        self.sn = wrapped._safety_net
        self.govs = wrapped._find_obj("GovernmentsWorld")
        self.prev_shadow = {}
        self.prev_pool_in = {}
        self.prev_pool_out = {}
        self.prev_fund_payin = {}
        self.prev_fund_paid = {}
        self.prev_treasury = {}
        self.rows = []

    def _fund_cum(self):
        """Cumulative per-town fund pay-in and paid, by kind."""
        payin = {k: {} for k in FUND_KINDS}
        paid = {k: {} for k in FUND_KINDS}
        sn = self.sn
        if sn is None:
            return payin, paid
        for town in sn.places():
            payin["pension"][town] = float(
                sn.pension_fund.contrib_by_town.get(town, 0.0))
            paid["pension"][town] = float(
                sn.pension_fund.payments_by_town.get(town, 0.0))
            payin["unemployment"][town] = float(
                sn.unemployment_fund.contrib_by_town.get(town, 0.0))
            paid["unemployment"][town] = float(
                sn.unemployment_fund.payments_by_town.get(town, 0.0))
            fund = sn.welfare_funds.get(town)
            if fund is not None:
                payin["welfare"][town] = float(fund.allocations_total)
                paid["welfare"][town] = float(fund.payments_total)
            else:
                payin["welfare"][town] = 0.0
                paid["welfare"][town] = 0.0
        return payin, paid

    def _treasuries(self):
        out = {}
        if self.govs is None:
            return out
        for gid, gov in sorted(self.govs.governments.items()):
            out[gid] = {
                "level": gov.level,
                "name": gov.name,
                "towns": list(gov.towns),
                "treasury": float(gov.treasury),
                "start": float(gov.start_treasury),
                "revenue": float(gov.revenue_total),
                "spending": float(gov.spending_total),
            }
        return out

    def _day_shadow(self, day):
        """Day-record shadow_expenditure per town for today.

        Summed over ALL goods: the market cumulative shadow is
        keyed by town only, so the food-only record understates
        it (grain household sales carry shadow before food
        production starts, day 86). All-goods matches the
        cumulative diff to ~1e-12 (probe, days 34-45).
        """
        out = {}
        if self.market is None:
            return out
        for r in getattr(self.market, "day_records", []) or []:
            if r.day == day:
                out[str(r.town)] = out.get(str(r.town), 0.0) + float(
                    getattr(r, "shadow_expenditure", 0.0))
        return out

    def step(self, day):
        """Read one day's F3 measurements; append one record."""
        wrapped = self.wrapped
        ledger = self.ledger
        # Market shadow diff (reader's independent recomputation).
        shadow_now = {}
        if self.market is not None:
            shadow_now = {str(k): float(v) for k, v in
                          self.market.household_shadow_by_town().items()}
        shadow_diff = _diff_cum(self.prev_shadow, shadow_now)
        self.prev_shadow = shadow_now
        # Pool inflow/outflow diffs per town per kind.
        pool_in_today = {}
        pool_out_today = {}
        for town, pool in sorted(ledger.pools.items()):
            prev_in = self.prev_pool_in.get(town, {})
            prev_out = self.prev_pool_out.get(town, {})
            pool_in_today[town] = _diff_cum(
                prev_in, {k: float(v) for k, v in pool.inflows.items()})
            pool_out_today[town] = _diff_cum(
                prev_out, {k: float(v) for k, v in pool.outflows.items()})
            self.prev_pool_in[town] = {k: float(v) for k, v in
                                       pool.inflows.items()}
            self.prev_pool_out[town] = {k: float(v) for k, v in
                                        pool.outflows.items()}
        # Fund flows today (diffs of cumulative records).
        payin_cum, paid_cum = self._fund_cum()
        fund_today = {k: {} for k in FUND_KINDS}
        for kind in FUND_KINDS:
            d_in = _diff_cum(self.prev_fund_payin.get(kind, {}),
                             payin_cum[kind])
            d_paid = _diff_cum(self.prev_fund_paid.get(kind, {}),
                               paid_cum[kind])
            for town in set(d_in) | set(d_paid):
                fund_today[kind][town] = {
                    "payin": d_in.get(town, 0.0),
                    "paid": d_paid.get(town, 0.0)}
        self.prev_fund_payin = payin_cum
        self.prev_fund_paid = paid_cum
        # Treasury snapshot + deltas.
        treas_now = self._treasuries()
        treas_delta = {}
        for gid, t in treas_now.items():
            prev = self.prev_treasury.get(gid, {}).get("treasury", t["start"])
            treas_delta[gid] = float(t["treasury"]) - float(prev)
        self.prev_treasury = treas_now
        # Ledger debit rows for today (absent on the base tree).
        rows_today = []
        all_rows = getattr(ledger, "debit_rows", None)
        if all_rows is not None:
            rows_today = [r for r in all_rows if int(r.get("day", -1)) == day]
        # Reader verdicts (absent on the base tree).
        reader = getattr(wrapped, "reader", None)
        reader_totals = None
        reader_gaps = None
        if reader is not None:
            reader_totals = reader.totals()
            reader_gaps = reader.validate()[2]
        rec = {
            "day": int(day),
            "shadow_diff": shadow_diff,
            "day_record_shadow": self._day_shadow(day),
            "pool_in_today": pool_in_today,
            "pool_out_today": pool_out_today,
            "fund_today": fund_today,
            "treasury_now": treas_now,
            "treasury_delta": treas_delta,
            "pool_balances": {t: float(p.balance)
                              for t, p in sorted(ledger.pools.items())},
            "pool_identity_gaps": {t: float(p.identity_gap())
                                   for t, p in sorted(ledger.pools.items())},
            "debit_rows_today": len(rows_today),
            "debit_rows": [dict(r) for r in rows_today],
            "reader_totals": reader_totals,
            "reader_gaps": reader_gaps,
        }
        self.rows.append(rec)
        return rec


def summarize_f3(probe_rows, wrapped):
    """Aggregate the per-day F3 records into closing measurements."""
    f3 = {
        "days": len(probe_rows),
        "debit_rows_present": bool(getattr(
            wrapped.ledger, "debit_rows", None)),
        "reader_present": getattr(wrapped, "reader", None) is not None,
        "market_spending_total": 0.0,
        "market_spending_days_nonzero": 0,
        "market_spending_towns_days": 0,
        "shadow_diff_max": 0.0,
        "day_record_check_max": 0.0,
        "day_record_divergent_days": [],
        "fund_payin_total": {k: 0.0 for k in FUND_KINDS},
        "fund_paid_total": {k: 0.0 for k in FUND_KINDS},
        "fund_days_nonzero": {k: 0 for k in FUND_KINDS},
        "fund_vs_pool_max": 0.0,
        "treasury_debit_total": 0.0,
        "payin_vs_treasury_max": 0.0,
        "pool_identity_max": 0.0,
        "treasury_identity_max": 0.0,
        "pool_balance_end": {},
        "pool_balance_min": {},
        "pool_deficit_end": 0.0,
        "treasury_end": {},
        "treasury_min": {},
    }
    towns_seen = set()
    div_days = set()
    for rec in probe_rows:
        day = rec["day"]
        for town, diff in rec["shadow_diff"].items():
            towns_seen.add(town)
            f3["shadow_diff_max"] = max(
                f3["shadow_diff_max"], abs(float(diff)))
            out = rec["pool_out_today"].get(town, {}).get(
                "market_spending", 0.0)
            f3["market_spending_total"] += float(out)
            if float(out) > 0.0:
                f3["market_spending_towns_days"] += 1
            # (b1): debit vs day-record shadow expenditure.
            # Diverges only on distributor closure days: a
            # closure sale adds shadow after the record is
            # written (market.py:1972-1988).
            want = rec["day_record_shadow"].get(town, 0.0)
            d_rec = abs(float(out) - float(want))
            f3["day_record_check_max"] = max(
                f3["day_record_check_max"], d_rec)
            if d_rec > 1e-6:
                div_days.add(int(day))
        day_nonzero = any(
            float(rec["pool_out_today"].get(t, {}).get(
                "market_spending", 0.0)) > 0.0
            for t in towns_seen)
        if day_nonzero:
            f3["market_spending_days_nonzero"] += 1
        for kind in FUND_KINDS:
            kind_nonzero = False
            for town, fl in rec["fund_today"].get(kind, {}).items():
                payin = float(fl["payin"])
                paid = float(fl["paid"])
                f3["fund_payin_total"][kind] += payin
                f3["fund_paid_total"][kind] += paid
                if paid > 0.0:
                    kind_nonzero = True
                # (b2): fund payments vs pool fund-inflows.
                inflow = float(rec["pool_in_today"].get(town, {}).get(
                    kind, 0.0))
                f3["fund_vs_pool_max"] = max(
                    f3["fund_vs_pool_max"], abs(paid - inflow))
            if kind_nonzero:
                f3["fund_days_nonzero"][kind] += 1
        for town, gap in rec["pool_identity_gaps"].items():
            f3["pool_identity_max"] = max(
                f3["pool_identity_max"], abs(float(gap)))
        for gid, t in rec["treasury_now"].items():
            gap = (float(t["treasury"])
                   - (float(t["start"]) + float(t["revenue"])
                      - float(t["spending"])))
            f3["treasury_identity_max"] = max(
                f3["treasury_identity_max"], abs(gap))
            f3["treasury_end"][gid] = float(t["treasury"])
            f3["treasury_min"][gid] = min(
                f3["treasury_min"].get(gid, float("inf")),
                float(t["treasury"]))
    f3["day_record_divergent_days"] = sorted(div_days)
    for town, pool in sorted(wrapped.ledger.pools.items()):
        f3["pool_balance_end"][town] = float(pool.balance)
        f3["pool_balance_min"][town] = min(
            (float(r["pool_balances"].get(town, 0.0))
             for r in probe_rows), default=float(pool.balance))
        f3["pool_deficit_end"] += float(pool.deficit)
    # Treasury debit totals come from the rows (absent on base).
    rows = getattr(wrapped.ledger, "debit_rows", None) or []
    for r in rows:
        if r.get("edge") == "treasury_to_fund":
            f3["treasury_debit_total"] += float(r.get("amount", 0.0))
    # Pay-in vs treasury debit per town-day-kind (rows only).
    by_key = {}
    for r in rows:
        if r.get("edge") == "treasury_to_fund":
            key = (int(r["day"]), str(r["town"]), str(r["kind"]))
            by_key[key] = by_key.get(key, 0.0) + float(r["amount"])
    for rec in probe_rows:
        for kind in FUND_KINDS:
            for town, fl in rec["fund_today"].get(kind, {}).items():
                key = (int(rec["day"]), str(town), str(kind))
                f3["payin_vs_treasury_max"] = max(
                    f3["payin_vs_treasury_max"],
                    abs(float(fl["payin"]) - by_key.get(key, 0.0))
                    if key in by_key else 0.0)
    return f3


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=360)
    ap.add_argument("--vault", default=None)
    ap.add_argument("--pre-fix-control", action="store_true",
                    help="pre-fix control: no fill debit, uncapped "
                         "market fills (record + alarm still run)")
    args = ap.parse_args()
    days = args.days
    vault = Path(args.vault) if args.vault else VAULTS_ROOT / "F3_360d_runA"
    vault.mkdir(parents=True, exist_ok=True)
    (vault / "Reports").mkdir(parents=True, exist_ok=True)
    (vault / "checkpoints").mkdir(parents=True, exist_ok=True)

    f5 = F5World(seed=SEED)
    world = HouseholdCashWorld(base=f5)

    # :14894: pre-fix control (--pre-fix-control): no fill debit in
    # the food layer, uncapped market fills.  The record method and
    # the validate alarm still run, so the control shows a NONZERO
    # filled-minus-physical figure on the named grain-short days.
    if args.pre_fix_control:
        f5.food._fill_debit_off = True
        f5.market._fill_cap_off = True
    # :14894: daily filled-minus-physical vault rows (full precision).
    with open(vault / "FoodDoubleCount.csv", "w") as fh:
        fh.write("day,town,market_filled,physical_drawn,"
                 "filled_minus_physical\n")
    fert = f5.fertility
    probe = F3Probe(world)

    daily = []
    ckpt_info = None
    ckpt_note = None
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.base.fertility.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                f5.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            f5.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day.")
        t0 = time.perf_counter()
        world.step()
        step_seconds = time.perf_counter() - t0
        # :14894: daily filled-minus-physical vault rows.
        with open(vault / "FoodDoubleCount.csv", "a") as fh:
            for town, filled, physical, figure in f5.food.market_fill_rows():
                fh.write(f"{day},{town},{filled!r},{physical!r},"
                         f"{figure!r}\n")
        daily.append({"day": day, "step_seconds": step_seconds})
        probe.step(day)
        if day == 30:
            try:
                from world_sim.checkpoint import save_checkpoint

                ckpt_info = save_checkpoint(
                    vault / "checkpoints", world, {"run": "f3"})
            except Exception as exc:  # noqa: BLE001 - checkpoint is not gated
                ckpt_note = f"day-30 checkpoint skipped: {exc}"
                f5.events.append(ckpt_note)

    passed, checks, gaps = world.validate()
    # :14894: the F5/food validation, reported alongside the
    # HouseholdCashWorld verdict (which does not delegate to the
    # base chain).  The food alarm lives here: spine validate()
    # calls FoodChainWorld.validate(), so a pre-fix control shows
    # the "food market fill exceeds physical" gap and a fixed run
    # shows none.
    f5_passed, f5_checks, f5_gaps = f5.validate()
    totals = world.totals() if hasattr(world, "totals") else {}
    f5totals = f5.totals()
    mkt = f5.market
    base_totals = mkt.totals() if mkt is not None else {}
    fert_totals = {}
    if fert is not None and hasattr(fert, "totals"):
        fert_totals = {k: v for k, v in fert.totals().items()
                       if k.startswith("fertility_")}
    fert_totals["history_days"] = len(getattr(fert, "history", []))
    early_mean, late_mean, ratio, d20_gate = _d20_ratio(daily)
    spine = f5.spine
    spine_rows = spine.records
    identity_verdict = all(
        r.leg_steps == r.day
        and r.border_cash_max <= 1e-6
        and r.food_identity_max <= 0.01
        for r in spine_rows
    )
    f5_rows = f5.records
    f5_stepped = all(
        r.housing_day == r.day and r.market_day == r.day
        and r.food_day == r.day for r in f5_rows)
    f3 = summarize_f3(probe.rows, world)
    # Determinism: F5Record.csv md5 is written by the caller run;
    # here the 12 fields plus f3 totals are the comparison surface.
    figures = {
        "days": days,
        "ops": len(f5.fertility.cw.operations),
        "capital": round(f5.fertility.cw.capital, 2),
        "demographics": base_totals.get("demographics_total"),
        "settlements_operating": base_totals.get("settlements_operating"),
        "settlements_population": base_totals.get("settlements_population"),
        "bail_set": base_totals.get("bail_set"),
        "bail_posted": base_totals.get("bail_posted"),
        "register_prison": base_totals.get("register_prison"),
        "security_prison": base_totals.get("security_prison"),
        "contracts": base_totals.get("market_contracts_total"),
        "food": {k: v for k, v in f5totals.items() if k.startswith("fc_")},
        "validation_passed": passed,
        "validation_gaps": gaps,
        "f5_validation_passed": f5_passed,
        "f5_validation_gaps": f5_gaps,
        "checkpoint_day30": ckpt_info,
        "checkpoint_note": ckpt_note,
        "resumed_from_day": None,
        "closures": f5.spine.closures,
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
            "border_shipments": int(f5totals.get("cb_shipments", 0)),
            "border_delivered_qty": float(f5totals.get("cb_delivered_qty", 0.0)),
            "d20_early_mean": early_mean,
            "d20_late_mean": late_mean,
            "d20_ratio": ratio,
            "d20_gate": d20_gate,
        },
        "f5": {
            "days": int(f5.day),
            "records": len(f5_rows),
            "all_three_stepped": bool(f5_stepped),
            "market_filled_total": float(
                f5totals.get("f5_market_filled_total", 0.0)),
            "market_filled_nonzero": bool(
                float(f5totals.get("f5_market_filled_total", 0.0)) > 0.0),
            "shared_records": int(f5totals.get("shared_records", 0)),
            "shared_market_filled_food": float(
                f5totals.get("shared_market_filled_food", 0.0)),
            "shared_unbacked_buys_food": float(
                f5totals.get("shared_unbacked_buys_food", 0.0)),
            "shared_sold_total": float(
                f5totals.get("shared_sold_total", 0.0)),
            "shared_balance_food": float(
                f5totals.get("shared_balance_food", 0.0)),
            "shared_settling_max_food": float(
                f5totals.get("shared_settling_max_food", 0.0)),
            "shared_settling_alarms_food": float(
                f5totals.get("shared_settling_alarms_food", 0.0)),
            "shared_settling_max": float(
                f5totals.get("shared_settling_max", 0.0)),
            "shared_settling_alarms": float(
                f5totals.get("shared_settling_alarms", 0.0)),
            "identity_gap_max_food": float(
                f5totals.get("f5_identity_gap_max_food", 0.0)),
            "sale_gap_max": float(f5totals.get("f5_sale_gap_max", 0.0)),
            "housing_check_errors": int(
                f5totals.get("f5_housing_check_errors", 0)),
            "g1_read_days": int(f5totals.get("g1_read_days", 0)),
            "g1_defaults_emitted": int(
                f5totals.get("g1_defaults_emitted", 0)),
            "g1_signals_delivered": int(
                f5totals.get("g1_signals_delivered", 0)),
            "g1_gaps": int(f5totals.get("g1_gaps", 0)),
            "g1_delivered_price_food_mean": f5totals.get(
                "g1_delivered_price_food_mean"),
            "holder_records": int(f5totals.get("holder_records", 0)),
            "holder_days_min": int(f5totals.get("holder_days_min", 0)),
            "holder_gap_max_food": float(
                f5totals.get("holder_gap_max_food", 0.0)),
            "holder_gap_max_grain": float(
                f5totals.get("holder_gap_max_grain", 0.0)),
            "holder_sales_total": float(
                f5totals.get("holder_sales_total", 0.0)),
            "holder_sales_food": float(
                f5totals.get("holder_sales_food", 0.0)),
            "holder_sales_to_households": float(
                f5totals.get("holder_sales_to_households", 0.0)),
            "holder_buys_from_shelf": float(
                f5totals.get("holder_buys_from_shelf", 0.0)),
            "holder_sales_holder_identified": int(
                f5totals.get("holder_sales_holder_identified", 0)),
            "holder_sellable_food": float(
                f5totals.get("holder_sellable_food", 0.0)),
            "shared_holder_gap_max_food": float(
                f5totals.get("shared_holder_gap_max_food", 0.0)),
            "shared_holder_gap_max_grain": float(
                f5totals.get("shared_holder_gap_max_grain", 0.0)),
        },
        "f3": f3,
        "household_cash_totals": totals,
    }
    with open(vault / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    with open(vault / "f3_daily.json", "w") as fh:
        json.dump(probe.rows, fh, indent=1, default=str)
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
    with open(vault / "F3Record.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "shadow_diff_total", "market_spending_total",
                    "fund_payin_total", "fund_paid_total",
                    "pool_balance_total", "pool_identity_max",
                    "treasury_identity_max", "debit_rows_today"])
        for r in probe.rows:
            treas_gap = 0.0
            for t in r["treasury_now"].values():
                treas_gap = max(treas_gap, abs(
                    float(t["treasury"]) - (float(t["start"])
                                            + float(t["revenue"])
                                            - float(t["spending"]))))
            w.writerow([
                r["day"],
                round(sum(r["shadow_diff"].values()), 2),
                round(sum(v.get("market_spending", 0.0)
                          for v in r["pool_out_today"].values()), 2),
                round(sum(fl["payin"] for k in r["fund_today"]
                          for fl in r["fund_today"][k].values()), 2),
                round(sum(fl["paid"] for k in r["fund_today"]
                          for fl in r["fund_today"][k].values()), 2),
                round(sum(r["pool_balances"].values()), 2),
                max((abs(v) for v in r["pool_identity_gaps"].values()),
                    default=0.0),
                treas_gap,
                r["debit_rows_today"]])
    with open(vault / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write(
            "# F3 run summary\n\n"
            f"- Days: {days}\n"
            f"- Operations: {figures['ops']}\n"
            f"- Capital: ${figures['capital']:,.2f}\n"
            f"- Food produced: {figures['food'].get('fc_food_produced')}\n"
            f"- Validation: passed={passed}, gaps={gaps}\n"
            f"- F5 all three stepped: {f5_stepped}\n"
            f"- F3 debit rows present: {f3['debit_rows_present']}\n"
            f"- F3 reader present: {f3['reader_present']}\n"
            f"- F3 market spending total: {f3['market_spending_total']:,.2f}\n"
            f"- F3 market spending days nonzero: "
            f"{f3['market_spending_days_nonzero']}/360\n"
            f"- F3 day-record check max: {f3['day_record_check_max']:.2e}\n"
            f"- F3 fund vs pool max: {f3['fund_vs_pool_max']:.2e}\n"
            f"- F3 pool identity max: {f3['pool_identity_max']:.2e}\n"
            f"- F3 treasury identity max: {f3['treasury_identity_max']:.2e}\n"
            f"- F5-world own D20 ratio: {ratio} (gate {d20_gate})\n"
        )

    print(f"days={days} ops={figures['ops']} "
          f"capital={figures['capital']} "
          f"food_produced={figures['food'].get('fc_food_produced')} "
          f"validation_passed={passed}")
    print(f"f3: rows_present={f3['debit_rows_present']} "
          f"reader_present={f3['reader_present']} "
          f"mkt_spending={f3['market_spending_total']:.2f} "
          f"mkt_days={f3['market_spending_days_nonzero']} "
          f"dayrec_max={f3['day_record_check_max']:.2e} "
          f"fundpool_max={f3['fund_vs_pool_max']:.2e}")
    print(f"d20: ratio={ratio} gate={d20_gate}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
