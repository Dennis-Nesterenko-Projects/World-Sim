"""Production-scaling diagnostic publisher (SETT item 14, A3, step 0).

Read-only collectors for the production-scaling diagnostic. Every
function reads world state and returns plain JSON-serialisable data;
nothing here mutates a world, opens a site, moves capital, or changes
a decision. The diagnostic run (step 1) runs on this output, not on
hope: factor distributions, formation-signal values, blocked-gate
counts, material waits, labour headroom, closure + grain-stock
series, water series, training/power distributions, the stock-cover
term per town per day, the subsidy split, and the capital
decomposition.

Sources, stated per collector: the construction world (cw) is the
only required input. The food world (FoodChainWorld) supplies exact
grain stocks and yield factors when present; without it the
publisher falls back to the construction world's grain-stock
estimate (one-day lag, see ConstructionWorld._update_grain_stock_
estimate) and reports the source used. The companies world supplies
the combined subsidy total when present; the farm/mine split is
re-derived per operation (see subsidy_split) and labelled estimated.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
)

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from world_sim import construction as _construction
from world_sim.world_state import town_water_supply

GRAIN_SPOILAGE_PER_DAY = 0.005  # mirror of food_chain.py; test-checked


def formation_signals(cw: Any, cover_days: Optional[float] = None) -> List[Dict[str, Any]]:
    """Per-town formation-signal values for the farm anchor (§2.1).

    processor_grain_need = operating food-processor effective
    capacity + food sites under construction (today's rule).
    population_food_need = final_demand(town, "food") (end demand).
    farm_supply = operating farm capacity in the town.
    grain_stock = the construction world's estimate (one-day lag).
    effective_supply = farm_supply + grain_stock / cover_days.
    gap = max(processor need, population need) - effective_supply.
    """
    if cover_days is None:
        cover_days = _construction.COVER_DAYS
    rows = []
    for town in sorted(cw.towns):
        processor_need = 0.0
        for e in cw.operations.values():
            if e.town == town and e.output == "food":
                processor_need += float(e.effective_capacity)
        for st in cw.sites.values():
            if st.town == town and st.output == "food":
                processor_need += float(st.planned_capacity)
        population_need = float(cw.final_demand(town, "food"))
        farm_supply = float(sum(
            e.capacity for e in cw.operations.values()
            if e.town == town and e.kind == "farm"))
        stock = float(cw.grain_stock_estimate(town)) if hasattr(
            cw, "grain_stock_estimate") else 0.0
        cover = stock / cover_days if cover_days else 0.0
        effective = farm_supply + cover
        demand = max(processor_need, population_need)
        rows.append({
            "town": town,
            "processor_grain_need": processor_need,
            "population_food_need": population_need,
            "farm_supply": farm_supply,
            "grain_stock_estimate": stock,
            "stock_cover_term": cover,
            "effective_supply": effective,
            "gap": demand - effective,
            "gap_exceeds_threshold": (demand - effective) > 10.0,
        })
    return rows


def blocked_counts(cw: Any) -> Dict[str, Any]:
    """Blocked-gate counts from _blocked_log plus water counters.

    _blocked_log entries read "day D: <output> in <town> blocked:
    <reason>". The water-gate counts are the structured counters
    maintained beside the log (construction.py step-0 state); the
    Step-6 formation-gate blocks (town_gates.py) are a separate
    mechanism and are NOT counted here.
    """
    counts: Counter = Counter()
    per_town: Dict[str, Counter] = {}
    for entry in getattr(cw, "_blocked_log", []) or []:
        reason = entry.split("blocked:")[-1].strip() if "blocked:" in entry else entry
        counts[reason] += 1
        town = ""
        if " in " in entry:
            town = entry.split(" in ", 1)[1].split(" blocked")[0].strip()
        if town:
            per_town.setdefault(town, Counter())[reason] += 1
    return {
        "total": dict(counts),
        "per_town": {t: dict(c) for t, c in sorted(per_town.items())},
        "water_blocks_today": dict(getattr(cw, "_water_blocks_today", {}) or {}),
        "water_blocks_total": dict(getattr(cw, "_water_blocks_total", {}) or {}),
        "blocked_log_entries": len(getattr(cw, "_blocked_log", []) or []),
    }


def material_waits(cw: Any) -> List[Dict[str, Any]]:
    """Per-site construction waits: stalled days + stall reasons."""
    rows = []
    for site in sorted(cw.sites.values(), key=lambda s: s.entity_id):
        rows.append({
            "site": site.entity_id,
            "town": site.town,
            "output": site.output,
            "kind": site.kind,
            "progress": site.progress,
            "duration": site.duration,
            "stalled_days": site.stalled_days,
            "stall_reasons": list(site.stall_reasons),
            "materials_delivered": dict(site.materials_delivered),
            "tools_delivered": float(site.tools_delivered),
        })
    rows.append({"_totals": {
        "sites": len(cw.sites),
        "sites_stalled_days": int(getattr(cw, "sites_stalled_days", 0)),
    }})
    return rows


def labour_headroom(cw: Any) -> List[Dict[str, Any]]:
    """Per-town labour-pool headroom (pool minus workforce in use)."""
    rows = []
    for town in sorted(cw.towns):
        led = cw.ledgers[town]
        used = (float(led.employed_lab) + float(led.employed_skilled)
                + float(led.construction_lab) + float(led.construction_skilled))
        pool = float(led.labour_pool)
        rows.append({
            "town": town,
            "labour_pool": pool,
            "employed_lab": float(led.employed_lab),
            "employed_skilled": float(led.employed_skilled),
            "construction_lab": float(led.construction_lab),
            "construction_skilled": float(led.construction_skilled),
            "used": used,
            "headroom": pool - used,
        })
    return rows


def water_series(cw: Any) -> List[Dict[str, Any]]:
    """Per-town water supply, use, headroom, and expansion ledger."""
    rows = []
    for town in sorted(cw.towns):
        supply = float(town_water_supply(cw.towns[town]))
        used = float(cw.water_used(town))
        rows.append({
            "town": town,
            "water_supply": supply,
            "water_supply_base": float(
                getattr(cw, "water_supply_base", {}).get(town, supply)),
            "water_expansion": float(
                getattr(cw, "water_expansion_by_town", {}).get(town, 0.0)),
            "water_used": used,
            "water_headroom": supply - used,
            "water_blocks_today": int(
                getattr(cw, "_water_blocks_today", {}).get(town, 0)),
            "water_blocks_total": int(
                getattr(cw, "_water_blocks_total", {}).get(town, 0)),
        })
    return rows


def factor_snapshot(food: Any) -> List[Dict[str, Any]]:
    """Per-town yield-factor distributions (food world required).

    Soil/water from the environment layer, skill from market
    competence, labour from yesterday's hunger loss, training/power
    per farm operation. Implied yield is grain per workforce-day at
    the town's factors (FARM_BASE_YIELD x factor product, season
    flat 1.0). Returns [] without a food world; the caller records
    the absence instead of inventing factors.
    """
    if food is None:
        return []
    from world_sim.food_chain import FARM_BASE_YIELD, SEASON_FACTOR
    con = food._construction()
    env = food._environment()
    mkt = food._market()
    rows = []
    for town in sorted(food._backbone_towns()):
        soil, water = food._soil_water_factors(town, env)
        skill = food._skill_factor(town, mkt)
        pop = float(food._town_population(town))
        lost = float(food._labour_lost_prev.get(town, 0.0))
        labour = max(0.0, min(1.0, 1.0 - (lost / pop if pop > 0 else 0.0)))
        farms = [op for op in con.operations.values()
                 if op.town == town and op.kind == "farm"]
        trainings = [float(getattr(op, "training_factor", 1.0)) for op in farms]
        powers = [float(getattr(op, "power_factor", 1.0)) for op in farms]

        def _dist(values: List[float]) -> Dict[str, Any]:
            if not values:
                return {"n": 0, "min": None, "mean": None, "max": None}
            ordered = sorted(values)
            return {"n": len(values), "min": ordered[0],
                    "mean": sum(values) / len(values), "max": ordered[-1]}

        train = _dist(trainings)
        power = _dist(powers)
        train_mean = train["mean"] if train["mean"] is not None else 1.0
        power_mean = power["mean"] if power["mean"] is not None else 1.0
        product = (soil * water * SEASON_FACTOR * skill * labour
                   * train_mean * power_mean)
        rows.append({
            "town": town,
            "soil_factor": float(soil),
            "water_factor": float(water),
            "skill_factor": float(skill),
            "labour_factor": float(labour),
            "training": train,
            "power": power,
            "factor_product_mean": float(product),
            "implied_yield_per_workforce_day": float(FARM_BASE_YIELD * product),
            "farm_count": len(farms),
        })
    return rows


def closure_series(food: Any, cw: Any) -> Dict[str, Any]:
    """Starvation closures with the grain-stock series (§2.5 gate).

    Grain stocks are exact (food town_state) when a food world is
    given, else the construction world's estimate with source noted.
    """
    if food is not None:
        stocks = {t: float(s.grain_stock)
                  for t, s in food.town_state.items()}
        source = "food_town_state"
        closures = [dict(c) for c in getattr(food, "closures", [])]
        grace = [{"entity_id": op.entity_id, "town": op.town,
                  "grace_until_day": int(getattr(op, "grace_until_day", 0)),
                  "opened_day": int(getattr(op, "opened_day", 0))}
                 for op in cw.operations.values()
                 if getattr(op, "grace_until_day", 0)]
    else:
        stocks = {t: float(cw.grain_stock_estimate(t)) for t in cw.towns}
        source = "construction_estimate"
        closures = []
        grace = []
    return {
        "grain_stock_source": source,
        "grain_stock_by_town": stocks,
        "grain_stock_total": float(sum(stocks.values())),
        "closures": closures,
        "closure_count": len(closures),
        "grace_records": grace,
    }


def subsidy_split(cw: Any, companies: Any = None,
                  food: Any = None) -> Dict[str, Any]:
    """Farm/mine subsidy split + capital decomposition (§2.7).

    The combined subsidy total is exact when a companies world is
    given (mine_subsidies_total, cumulative). The split is
    RE-DERIVED per operation from the same booking rule the
    companies layer applies (actuals for grain/food, capacity x
    margin otherwise; subsidy = -margin when margin < 0, before
    the sponsor-balance cap), so it is an estimate whenever
    the cap binds; the residual (combined - split) measures the
    cap effect. Sponsor-paid capital per operation is the
    runaway tripwire.
    """
    actual_prev = dict(getattr(cw, "food_actual_prev", {}) or {})
    farm_subsidy = 0.0
    mine_subsidy = 0.0
    farm_margin = 0.0
    mine_margin = 0.0
    for op in cw.operations.values():
        if op.kind in ("generator", "distributor"):
            continue
        if op.output in ("grain", "food") and op.entity_id in actual_prev:
            margin = float(actual_prev[op.entity_id]) * float(op.margin)
        else:
            margin = float(op.capacity) * float(op.margin)
        if op.kind == "farm":
            farm_margin += margin
            if margin < 0:
                farm_subsidy += -margin
        elif op.kind == "mine":
            mine_margin += margin
            if margin < 0:
                mine_subsidy += -margin
    combined = None
    if companies is not None:
        combined = float(getattr(companies, "mine_subsidies_total", 0.0))
    # Capital-pool replacement: per-country totals of
    # SponsorDecision paid amounts (payment kinds only: "found"
    # is a commitment and "residual" is a migration credit,
    # neither is sponsor-paid construction funding). Key names
    # stay for shape-compat.
    capital = {}
    for row in getattr(cw, "sponsor_decisions", []) or []:
        if row.decision_kind not in ("daily", "seed", "premises",
                                     "subsidy", "topup"):
            continue
        capital[row.country_id] = (
            capital.get(row.country_id, 0.0) + float(row.amount))
    if not capital:
        capital = {PRIMARY_COUNTRY_ID: 0.0}
    total_capital = float(sum(capital.values()))
    ops = len([op for op in cw.operations.values()
               if op.kind not in ("generator", "distributor")])
    return {
        "farm_subsidy_estimate": farm_subsidy,
        "mine_subsidy_estimate": mine_subsidy,
        "farm_margin_today": farm_margin,
        "mine_margin_today": mine_margin,
        "combined_subsidy_total": combined,
        "split_residual_vs_combined": (
            None if combined is None
            else combined - (farm_subsidy + mine_subsidy)),
        "sponsor_paid_by_country": capital,
        "sponsor_paid_total": total_capital,
        "operations_count": ops,
        "sponsor_paid_per_operation": (total_capital / ops if ops else 0.0),
        "idle_wages_cum": (float(getattr(food, "_idle_wages_cum", 0.0))
                           if food is not None else None),
    }


def collect_day(cw: Any, day: int, food: Any = None,
                companies: Any = None) -> Dict[str, Any]:
    """One day's full diagnostic snapshot. Read-only."""
    return {
        "day": int(day),
        "formation_signals": formation_signals(cw),
        "blocked_counts": blocked_counts(cw),
        "material_waits": material_waits(cw),
        "labour_headroom": labour_headroom(cw),
        "water_series": water_series(cw),
        "factor_snapshot": factor_snapshot(food),
        "closure_series": closure_series(food, cw),
        "subsidy_split": subsidy_split(cw, companies, food),
    }


def write_daily_csv(rows: List[Dict[str, Any]], path: Any) -> None:
    """Write per-town-per-day formation-signal rows to CSV."""
    path = Path(path)
    fieldnames = ["day", "town", "processor_grain_need",
                  "population_food_need", "farm_supply",
                  "grain_stock_estimate", "stock_cover_term",
                  "effective_supply", "gap", "gap_exceeds_threshold"]
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row[k] for k in fieldnames})


def write_snapshot_json(snapshot: Dict[str, Any], path: Any) -> None:
    with open(path, "w") as fh:
        json.dump(snapshot, fh, indent=1, default=str)
