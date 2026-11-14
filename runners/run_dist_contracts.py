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
Baseline: the TC1 dispatch baseline md5 319d1ff3 (ops 375, capital
1731493.47) is the post-TC1 canonical this runner must reproduce
12/12. The BASELINE dict below stays the TC13 control baseline
(ops 363, capital 831972.12, md5 92e1d7cc), reproduced 12/12 by
--tc1-pre-fix-control. The :19942 fixed figures (bde98fa9) are
retired for this lane.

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
import importlib.util
import tempfile
from dataclasses import dataclass, replace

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



_FIGURES_KEY_ORDER = [
    "days", "ops", "capital", "demographics", "produced", "household",
    "institutional", "dist_buys", "dist_sales", "hungry", "unmet",
    "closures", "farms", "validation_passed",
    "market_validation_passed", "market_validation_gaps",
    "gov_tax_validation_passed", "gov_tax_validation_gaps",
    "tools_worn_total", "tools_bought_via_market_total",
    "tools_pool_drawn_total", "tools_producer_cash_total",
]

_REPORT_KEY_ORDER = [
    "label", "run_world", "seed", "days", "figures", "baseline",
    "reproduction_exact_of_12", "validation_match",
    "reproduction_diffs", "contract_trigger", "triggers", "coverage",
    "falsifiers", "settling_checks", "spot_settlement", "tool_chain",
    "tax_payment", "totals_observable", "d20", "validate_shapes",
    "validation_gaps", "market_validation_passed",
    "market_validation_gaps", "gov_tax_validation_passed",
    "gov_tax_validation_gaps", "integration_present", "gaps_closed",
]

# Q3 ctx shape (builder's choice, brief 4b.2): a dataclass built by
# main() after the day loop and the validate calls. Modules read
# only attributes; they never import this runner (no cycle: the
# runner imports the modules by file path, never by package).


@dataclass
class LaneFiguresContext:
    days: int
    label: str
    out: object
    args: object
    tol_trace: float
    tol_repro: float
    totals: dict
    f5totals: dict
    base_totals: dict
    daily: list
    passed: bool
    market_passed: bool
    market_gaps: list
    gaps: list
    world: object
    f5: object
    fert: object
    market: object
    comp_world: object
    gov: object
    cw: object
    baseline: dict
    tampered: object
    tampered_tax: object
    mkt: object


def _discover_lane_modules():
    """Sorted-glob discovery of runners/lane_figures/*.py."""
    lane_dir = Path(__file__).resolve().parent / "lane_figures"
    discovered = []
    for path in sorted(lane_dir.glob("*.py"), key=lambda p: p.name):
        spec = importlib.util.spec_from_file_location(
            f"lane_figures_{path.stem}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not callable(getattr(module, "register", None)):
            raise ValueError(
                f"lane figures module {path.name} exposes no register(ctx)")
        discovered.append((path.name, module))
    return discovered


def _merge_lane_outputs(outputs):
    """Merge register() outputs; duplicate figures/report keys fail
    loudly in main(), naming the key and both module filenames."""
    figures = {}
    figures_owner = {}
    sections = {}
    sections_owner = {}
    for name, out in outputs:
        if set(out) != {"figures", "report", "csvs"}:
            raise ValueError(
                f"lane figures module {name} register(ctx) must return "
                "exactly figures / report / csvs")
        for key in out["figures"]:
            if key in figures:
                raise ValueError(
                    f"duplicate figures key {key!r} claimed by "
                    f"{figures_owner[key]} and {name}")
            figures[key] = out["figures"][key]
            figures_owner[key] = name
        for key in out["report"]:
            if key in sections:
                raise ValueError(
                    f"duplicate report section {key!r} claimed by "
                    f"{sections_owner[key]} and {name}")
            sections[key] = out["report"][key]
            sections_owner[key] = name
    return figures, sections


def _assemble_figures(figures):
    if set(figures) != set(_FIGURES_KEY_ORDER):
        raise ValueError(
            "figures keys mismatch: missing="
            f"{sorted(set(_FIGURES_KEY_ORDER) - set(figures))} "
            f"extra={sorted(set(figures) - set(_FIGURES_KEY_ORDER))}")
    return {key: figures[key] for key in _FIGURES_KEY_ORDER}


def _assemble_report(sections, main_values):
    overlap = set(sections) & set(main_values)
    if overlap:
        raise ValueError(
            f"report keys claimed by both a module and main(): {sorted(overlap)}")
    combined = dict(sections)
    combined.update(main_values)
    if set(combined) != set(_REPORT_KEY_ORDER):
        raise ValueError(
            "report keys mismatch: missing="
            f"{sorted(set(_REPORT_KEY_ORDER) - set(combined))} "
            f"extra={sorted(set(combined) - set(_REPORT_KEY_ORDER))}")
    return {key: combined[key] for key in _REPORT_KEY_ORDER}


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
    # :23601 diagnostic flag, never a default, never shipped
    # behaviour. --tamper-trueup inflates the first true-up margin
    # row's margin_on_sold by +1.0 so the margin identity must
    # fail (in the CSVs and in validate()).
    ap.add_argument("--tamper-trueup", action="store_true")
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
        market._margin_netting_off = True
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

    # :23601 terminal true-up (admitted single-use exception,
    # ruling register 2934-2973): exactly one call, after the day
    # loop and before validation. Nets the final day's sales,
    # which have no next-day booking; closure booking stays in
    # world code (CompaniesWorld._merge_day). No figures computed
    # here, no CSVs written, no validate() called.
    # :23625: pass the other netted legs too -- the terminal rows
    # carry their leg split (contract + Phase 2); Phase 2b is
    # never passed (never netted, never clawed back).
    if comp_world is not None and market is not None:
        comp_world.true_up_terminal(
            market.spot_sold_by_op, days,
            contract_by_op=getattr(market, "contract_sold_by_op", None),
            distributor_by_op=getattr(
                market, "distributor_bought_by_op", None))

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

    # :23601 diagnostic tamper control: inflate the first true-up
    # row's margin_on_sold by +1.0, so the margin identity must
    # fail in the CSVs and in validate(). Diagnostic only, never
    # a default. (The record verdict stays False on a tampered run.)
    if args.tamper_trueup and comp_world is not None:
        _tu = [r for r in comp_world.spot_margin_rows if r.get("true_up")]
        if _tu:
            _tu[0]["margin_on_sold"] = float(_tu[0]["margin_on_sold"]) + 1.0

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

    totals = world.totals()
    f5totals = f5.totals()
    mkt = f5.market
    base_totals = mkt.totals() if mkt is not None else {}
    early_mean, late_mean, ratio, d20_gate = _d20_ratio(daily)
    ctx = LaneFiguresContext(
        days=days, label=label, out=out, args=args,
        tol_trace=TOL_TRACE, tol_repro=TOL_REPRO,
        totals=totals, f5totals=f5totals, base_totals=base_totals,
        daily=daily, passed=passed, market_passed=market_passed,
        market_gaps=market_gaps, gaps=gaps, world=world, f5=f5,
        fert=fert, market=market, comp_world=comp_world, gov=gov,
        cw=fert.cw, baseline=BASELINE, tampered=tampered,
        tampered_tax=tampered_tax, mkt=mkt,
    )
    modules = _discover_lane_modules()
    # Validation pass: every module registers into a staging
    # directory first, so a duplicate figures/report key raises in
    # main() before any file is written to out. The execution pass
    # below re-registers into out; the measurement code is
    # read-only, so both passes return identical outputs.
    with tempfile.TemporaryDirectory(prefix="q3-lane-figures-") as _staging:
        _staged_ctx = replace(ctx, out=Path(_staging))
        _staged = [(name, mod.register(_staged_ctx))
                   for name, mod in modules]
        _merge_lane_outputs(_staged)
    outputs = [(name, mod.register(ctx)) for name, mod in modules]
    _figures_merged, sections = _merge_lane_outputs(outputs)
    figures = _assemble_figures(_figures_merged)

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

    report = _assemble_report(
        sections,
        {
            "label": label,
            "run_world": RUN_WORLD,
            "seed": SEED,
            "days": days,
            "figures": figures,
            "d20": {"early_mean": early_mean, "late_mean": late_mean,
                    "ratio": ratio, "gate": d20_gate,
                    "note": "dist-contracts composite run timing line; "
                            "canonical D20 is run_d20.py"},
            "validate_shapes": shapes,
            "validation_gaps": gaps,
            "market_validation_passed": market_passed,
            "market_validation_gaps": market_gaps,
            "gov_tax_validation_passed": figures["gov_tax_validation_passed"],
            "gov_tax_validation_gaps": figures["gov_tax_validation_gaps"],
            "integration_present": integration is not None,
            "gaps_closed": [],
        },
    )
    with open(out / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    with open(out / "dist_contracts_daily.json", "w") as fh:
        json.dump({"daily": daily}, fh, indent=1, default=str)
    with open(out / "dist_contracts_report.json", "w") as fh:
        json.dump(report, fh, indent=1, default=str)

    trigger_stats = sections["contract_trigger"]
    fals = sections["falsifiers"]
    spot = sections["spot_settlement"]
    tax_payment = sections["tax_payment"]
    tc1 = sections["tool_chain"]
    repro_exact = sections["reproduction_exact_of_12"]
    print(
        f"label={label} days={days} repro={repro_exact}/12 "
        f"contract_triggers={trigger_stats["triggers_total"]} "
        f"market_triggers={trigger_stats["market_triggers_total"]} first_day={trigger_stats["first_trigger_day"]} "
        f"cash_max={trigger_stats["cash_identity_max"]:.3e} "
        f"holder_trigger={trigger_stats["holder_sum_trigger_diff"]:.3e} "
        f"falsifiers_fired={[k for k, v in fals.items() if v.get('fired')]} "
        f"d20_ratio={ratio} d20_gate={d20_gate} "
        f"validation={passed} gaps={len(gaps)} "
        f"market_validation={market_passed} "
        f"mkt_gaps={len(market_gaps)} "
        f"spot_rows={spot["settlement_rows"]} spot_unpaid={spot["csv_unpaid_qty"]:.6f} "
        f"spot_cash_gap={spot["csv_cash_identity_worst_gap"]:.3e} "
        f"spot_margin_gap={spot["csv_margin_identity_worst_gap"]:.3e} "
        f"true_up_rows={spot["true_up_rows"]} true_up_terminal={spot["true_up_terminal_total"]:.2f} "
        f"true_up_closure={spot["true_up_closure_total"]:.2f} coverage_unnetted={spot["csv_coverage_unnetted"]} "
        f"tax_rows={tax_payment["payment_rows"]} tax_paid={tax_payment["totals"]["tax_paid"]:.2f} "
        f"tax_row_gap={tax_payment["csv_row_identity_worst_gap"]:.3e} tax_credit_gap={tax_payment["csv_paid_vs_credited_worst_gap"]:.3e} "
        f"tax_zero_cash_days={tax_payment["zero_cash_enterprise_days"]} "
        f"tc1_rows={tc1["rows"]} tc1_worn={tc1["totals"]["tools_worn"]:.2f} "
        f"tc1_bought={tc1["totals"]["tools_bought_via_market"]:.2f} "
        f"tc1_pool_drawn={tc1["totals"]["tools_pool_drawn"]:.2f} "
        f"tc1_producer_cash={tc1["totals"]["tools_producer_cash"]:.2f} "
        f"tc1_id_gap={tc1["csv_identity_worst_gap"]:.3e} "
        f"tc1_closing={tc1['closing']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
