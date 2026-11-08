"""Calibration grid (SETT item 14, A6): STEP_FRACTION x COVER_DAYS.

75-day FoodChainWorld runs, seed 20261024. Module constants are
set before each world is built and read at call time by the
formation code. Writes calibration-grid.json + calibration-grid.md
into the --out directory. No thresholds move; this only measures.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from world_sim import construction as con_mod
from world_sim.food_chain import FoodChainWorld


def one_run(fraction: float, cover: float, days: int) -> dict:
    con_mod.STEP_FRACTION = fraction
    con_mod.COVER_DAYS = cover
    w = FoodChainWorld(seed=20261024)
    w.run(days)
    con = w._construction()
    totals = w.totals()
    farms = [o for o in con.operations.values() if o.kind == "farm"]
    foods = [o for o in con.operations.values() if o.output == "food"]
    return {
        "step_fraction": fraction,
        "cover_days": cover,
        "days": days,
        "farms": len(farms),
        "farm_capacity": float(sum(o.capacity for o in farms)),
        "food_ops": len(foods),
        "food_capacity": float(sum(o.capacity for o in foods)),
        "operations": len(con.operations),
        "grain_produced": float(totals.get("fc_grain_produced", 0.0)),
        "food_produced": float(totals.get("fc_food_produced", 0.0)),
        "grain_stock": float(totals.get("fc_grain_stock", 0.0)),
        "hungry_today": float(totals.get("fc_hungry_today", 0.0)),
        "closures": len(w.closures),
        "capital": float(sum(con.capital_by_country.values())) if con.capital_by_country else float(con.capital),
        "capital_per_op": (float(sum(con.capital_by_country.values())) if con.capital_by_country else float(con.capital)) / max(1, len(con.operations)),
        "water_supply": {t: float(con.towns[t].water_supply) for t in sorted(con.towns)},
        "water_expansion": dict(con.water_expansion_by_town),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=75)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for fraction in (0.10, 0.175, 0.25):
        for cover in (15.0, 30.0, 60.0):
            row = one_run(fraction, cover, args.days)
            rows.append(row)
            print(row, flush=True)
    with open(out / "calibration-grid.json", "w") as fh:
        json.dump(rows, fh, indent=1)
    lines = ["# Calibration grid: 75-day FoodChainWorld, seed 20261024", ""]
    lines.append("| STEP_FRACTION | COVER_DAYS | farms | farm_cap | food_ops | grain_prod | food_prod | grain_stock | hungry | closures | capital/op | water_exp |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        lines.append(
            f"| {r['step_fraction']} | {r['cover_days']} | {r['farms']} | "
            f"{r['farm_capacity']:.1f} | {r['food_ops']} | {r['grain_produced']:.1f} | "
            f"{r['food_produced']:.1f} | {r['grain_stock']:.1f} | {r['hungry_today']:.1f} | "
            f"{r['closures']} | {r['capital_per_op']:.2f} | {r['water_expansion']} |")
    (out / "calibration-grid.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
