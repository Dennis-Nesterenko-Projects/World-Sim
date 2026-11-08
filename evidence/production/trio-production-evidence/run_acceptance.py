"""Step 6/7 acceptance evidence: 360-day FoodChainWorld sustaining run.

Collects, daily: publisher snapshot (formation signals, water,
factors), farm/food counts and capacity, grain/food stocks,
hungry totals, closure count, capital per operation, cumulative
farm-subsidy estimate vs food-margin flow (section 2.7 gate),
water expansion. Writes summary.md + daily.csv + snapshots.jsonl.
Grievance formula untouched: this script only READS
town_grievance; the byte-intact check is the branch diff.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from world_sim import production_diagnostics as pub
from world_sim.food_chain import FoodChainWorld


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=360)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    w = FoodChainWorld(seed=20261024)
    con = w._construction()
    rows = []
    snaps = []
    cum_farm_subsidy = 0.0
    cum_food_margin = 0.0
    max_farms = 0
    max_capital_per_op = 0.0
    for _ in range(args.days):
        w.step()
        snap = pub.collect_day(con, w.day, food=w)
        if w.day % 30 == 0 or w.day == args.days:
            snaps.append(snap)
        farms = [o for o in con.operations.values() if o.kind == "farm"]
        foods = [o for o in con.operations.values() if o.output == "food"]
        max_farms = max(max_farms, len(farms))
        ss = snap["subsidy_split"]
        cum_farm_subsidy += float(ss["farm_subsidy_estimate"])
        actual_prev = dict(getattr(con, "food_actual_prev", {}) or {})
        for op in foods:
            if op.entity_id in actual_prev:
                cum_food_margin += float(actual_prev[op.entity_id]) * float(op.margin)
        max_capital_per_op = max(max_capital_per_op, float(ss["capital_per_operation"]))
        hungry = float(sum(s.hungry_today for s in w.town_state.values()))
        grain = float(sum(s.grain_stock for s in w.town_state.values()))
        food_stock = float(sum(s.food_stock for s in w.town_state.values()))
        grievance = float(sum(con.town_grievance(t) for t in con.towns) / max(1, len(con.towns)))
        rows.append({
            "day": w.day, "farms": len(farms),
            "farm_capacity": float(sum(o.capacity for o in farms)),
            "food_ops": len(foods),
            "food_capacity": float(sum(o.capacity for o in foods)),
            "operations": len(con.operations),
            "grain_stock": grain, "food_stock": food_stock,
            "hungry_today": hungry, "grievance_mean": grievance,
            "closures": len(w.closures),
            "capital_total": float(ss["capital_total"]),
            "capital_per_op": float(ss["capital_per_operation"]),
            "cum_farm_subsidy_est": cum_farm_subsidy,
            "cum_food_margin": cum_food_margin,
            "water_supply_total": float(sum(
                float(con.towns[t].water_supply) for t in con.towns)),
            "water_expansion_total": float(sum(con.water_expansion_by_town.values())),
        })
    with open(out / "daily.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    with open(out / "snapshots.jsonl", "w") as fh:
        for snap in snaps:
            fh.write(json.dumps(snap, default=str) + "\n")
    first, last = rows[0], rows[-1]
    lines = [f"# Sustaining run: {args.days} days, FoodChainWorld, seed 20261024", ""]
    lines.append(f"- farms: day 30: {rows[29]['farms']}, day 180: {rows[179]['farms']}, "
                 f"day 360: {last['farms']} (max {max_farms}); "
                 f"farm capacity day 360: {last['farm_capacity']:.1f}")
    lines.append(f"- food ops day 360: {last['food_ops']}, food capacity: {last['food_capacity']:.1f}")
    lines.append(f"- operations day 360: {last['operations']}")
    lines.append(f"- grain stock: day 30: {rows[29]['grain_stock']:.1f}, day 180: {rows[179]['grain_stock']:.1f}, "
                 f"day 360: {last['grain_stock']:.1f}")
    lines.append(f"- hungry_today: day 1: {first['hungry_today']:.1f}, day 30: {rows[29]['hungry_today']:.1f}, "
                 f"day 180: {rows[179]['hungry_today']:.1f}, day 360: {last['hungry_today']:.1f}")
    lines.append(f"- grievance mean: day 1: {first['grievance_mean']:.4f}, day 360: {last['grievance_mean']:.4f}")
    lines.append(f"- closures total: {last['closures']}")
    lines.append(f"- capital/op: day 30: {rows[29]['capital_per_op']:.2f}, day 180: {rows[179]['capital_per_op']:.2f}, "
                 f"day 360: {last['capital_per_op']:.2f} (max {max_capital_per_op:.2f})")
    lines.append(f"- cumulative farm subsidy estimate: {cum_farm_subsidy:.2f}; "
                 f"cumulative food margin flow: {cum_food_margin:.2f}; "
                 f"subsidy <= replenishment: {cum_farm_subsidy <= cum_food_margin}")
    lines.append(f"- water supply total: {rows[29]['water_supply_total']:.1f} -> {last['water_supply_total']:.1f} "
                 f"(expansion {last['water_expansion_total']:.1f})")
    lines.append(f"- grain produced / food produced (totals): "
                 f"{w.totals().get('fc_grain_produced', 0.0):.1f} / {w.totals().get('fc_food_produced', 0.0):.1f}")
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
