"""Step-1 diagnostic run (no behaviour change): FoodChainWorld, 75 days.

Usage: python trio-production-evidence/run_diagnostic.py --days 75 --out DIR
Run from the worktree root so `world_sim` resolves to that worktree.
Writes: daily_signals.csv, snapshots.jsonl, summary.md, totals.json.
"""
import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from world_sim import production_diagnostics as pub
from world_sim.food_chain import FoodChainWorld


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=75)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    w = FoodChainWorld(seed=20261024)
    con = w._construction()
    csv_rows = []
    snaps = []
    for _ in range(args.days):
        w.step()
        snap = pub.collect_day(con, w.day, food=w)
        for row in snap["formation_signals"]:
            csv_rows.append({"day": w.day, **row})
        if w.day % 15 == 0 or w.day == args.days:
            snaps.append(snap)
    pub.write_daily_csv(csv_rows, out / "daily_signals.csv")
    with open(out / "snapshots.jsonl", "w") as fh:
        for snap in snaps:
            fh.write(json.dumps(snap, default=str) + "\n")
    totals = w.totals()
    with open(out / "totals.json", "w") as fh:
        json.dump(totals, fh, indent=1, default=str)

    # Summary statistics from the collected series.
    factors = [s for snap in snaps for s in snap["factor_snapshot"]]
    water_rows = [s for snap in snaps for s in snap["water_series"]]
    blocked_total = {}
    for snap in snaps:
        for k, v in snap["blocked_counts"]["total"].items():
            blocked_total[k] = blocked_total.get(k, 0) + v
    # NOTE: snapshots are every-15-day samples; blocked totals below
    # are sampled, not cumulative. Cumulative counts come from the
    # final snapshot's water_blocks_total + final _blocked_log parse.
    final = snaps[-1]
    waits = [r for r in final["material_waits"] if "_totals" not in r]
    lines = []
    lines.append(f"# Diagnostic summary: {args.days} days, FoodChainWorld, seed 20261024")
    lines.append("")
    lines.append(f"Final day: {w.day}. Towns: {sorted(con.towns)}.")
    lines.append(f"Operations: {len(con.operations)} "
                 f"(farms: {sum(1 for o in con.operations.values() if o.kind == 'farm')}, "
                 f"food ops: {sum(1 for o in con.operations.values() if o.output == 'food')}).")
    lines.append(f"Sites under construction: {len(con.sites)}.")
    lines.append("")
    lines.append("## Yield factors (final snapshot, per town)")
    for f in final["factor_snapshot"]:
        lines.append(
            f"- {f['town']}: soil={f['soil_factor']:.3f} water={f['water_factor']:.3f} "
            f"skill={f['skill_factor']:.3f} labour={f['labour_factor']:.3f} "
            f"training_mean={f['training']['mean']} power_mean={f['power']['mean']} "
            f"product={f['factor_product_mean']:.4f} "
            f"implied_yield={f['implied_yield_per_workforce_day']:.4f} farms={f['farm_count']}")
    lines.append("")
    lines.append("## Formation signals (final day)")
    for r in final["formation_signals"]:
        lines.append(
            f"- {r['town']}: processor_need={r['processor_grain_need']:.1f} "
            f"population_need={r['population_food_need']:.1f} farm_supply={r['farm_supply']:.1f} "
            f"grain_stock={r['grain_stock_estimate']:.1f} cover={r['stock_cover_term']:.2f} "
            f"effective={r['effective_supply']:.1f} gap={r['gap']:.1f}")
    lines.append("")
    lines.append("## Water (final day)")
    for r in final["water_series"]:
        lines.append(
            f"- {r['town']}: supply={r['water_supply']:.1f} used={r['water_used']:.1f} "
            f"headroom={r['water_headroom']:.1f} blocks_total={r['water_blocks_total']}")
    lines.append("")
    lines.append("## Blocked log (final, cumulative over the run)")
    for k, v in sorted(final["blocked_counts"]["total"].items()):
        lines.append(f"- {k}: {v}")
    lines.append("")
    lines.append("## Material waits (final day, open sites)")
    lines.append(f"- open sites: {len(waits)}, total stalled days: "
                 f"{final['material_waits'][-1]['_totals']['sites_stalled_days']}")
    for r in waits:
        lines.append(f"- {r['site']} {r['town']} {r['output']}: stalled={r['stalled_days']} "
                     f"progress={r['progress']}/{r['duration']} reasons={r['stall_reasons']}")
    lines.append("")
    lines.append("## Labour headroom (final day)")
    for r in final["labour_headroom"]:
        lines.append(f"- {r['town']}: pool={r['labour_pool']:.1f} used={r['used']:.1f} "
                     f"headroom={r['headroom']:.1f}")
    lines.append("")
    lines.append("## Closures + grain stock (final day)")
    cs = final["closure_series"]
    lines.append(f"- closures: {cs['closure_count']}, grain stock total: {cs['grain_stock_total']:.1f} "
                 f"(source: {cs['grain_stock_source']})")
    for c in cs["closures"]:
        lines.append(f"  - day {c['day']} {c['town']} {c['name']}: {c['reason']}")
    lines.append("")
    lines.append("## Capital / subsidy (final day, estimates; no companies layer)")
    ss = final["subsidy_split"]
    lines.append(f"- capital_total={ss['capital_total']:.2f} ops={ss['operations_count']} "
                 f"capital_per_op={ss['capital_per_operation']:.2f}")
    lines.append(f"- farm_subsidy_estimate={ss['farm_subsidy_estimate']:.2f} "
                 f"mine_subsidy_estimate={ss['mine_subsidy_estimate']:.2f} "
                 f"farm_margin={ss['farm_margin_today']:.2f} mine_margin={ss['mine_margin_today']:.2f}")
    lines.append(f"- idle_wages_cum={ss['idle_wages_cum']}")
    lines.append("")
    lines.append("## Totals (FoodChainWorld.totals, selected)")
    for k in ("fc_grain_stock", "fc_grain_produced", "fc_food_produced",
              "fc_food_consumed", "fc_hungry_today"):
        if k in totals:
            lines.append(f"- {k}: {totals[k]}")
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
