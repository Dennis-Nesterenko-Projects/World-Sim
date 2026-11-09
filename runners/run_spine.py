"""Spine evidence run (roadmap Step 0, F1).

Runs FertilityWorld wrapping the live SpineWorld (FoodChainWorld +
BorderCoreWorld on ONE shared TransportLegWorld) for 360 days at
seed 20261024 and writes a vault with the same figures shape as
run_foodchain.py, so the 12 cbbe6ba baseline fields compare
directly. Also writes the per-day spine record (SpineRecord.csv),
per-day step timings (StepTimings.csv) with the D20 ratio, and the
spine validate() verdict.

Run:  python run_spine.py [--days N] [--vault DIR]
Vault: evidence/vaults/Spine_Vault/ (default)
Days: 360 (default), seed 20261024, mode population_growth, capital
       the iron town.
Chain: FertilityWorld wrapping SpineWorld wrapping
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

from world_sim.fertility import FertilityWorld
from world_sim.spine import SpineWorld, write_spine_csv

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
    vault = Path(args.vault) if args.vault else VAULTS_ROOT / "Spine_Vault"
    vault.mkdir(parents=True, exist_ok=True)
    (vault / "Reports").mkdir(parents=True, exist_ok=True)
    (vault / "checkpoints").mkdir(parents=True, exist_ok=True)

    world = FertilityWorld(seed=SEED, base=SpineWorld(seed=SEED))
    chain = getattr(world, "base", world)
    spine = chain

    daily = []
    ckpt_info = None
    ckpt_note = None
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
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
        if day == 30:
            try:
                from world_sim.checkpoint import save_checkpoint

                ckpt_info = save_checkpoint(
                    vault / "checkpoints", world, {"run": "spine"})
            except Exception as exc:  # noqa: BLE001 - checkpoint is not gated
                ckpt_note = f"day-30 checkpoint skipped: {exc}"
                world.events.append(ckpt_note)
        write_spine_csv(vault / "SpineRecord.csv", [spine.records[-1]])

    passed, checks, gaps = world.validate()
    totals = world.totals()
    mkt = chain._market()
    base_totals = mkt.totals() if mkt is not None else {}
    fert = {}
    if hasattr(world, "totals"):
        fert = {k: v for k, v in world.totals().items()
                if k.startswith("fertility_")}
    fert["history_days"] = len(getattr(world, "history", []))
    fert["cohesion_fallback_used"] = bool(
        getattr(world, "cohesion_fallback_used", False))
    fert["trust_fallback_used"] = bool(
        getattr(world, "trust_fallback_used", False))
    early_mean, late_mean, ratio, d20_gate = _d20_ratio(daily)
    spine_rows = spine.records
    identity_verdict = all(
        r.leg_steps == r.day
        and r.border_cash_max <= 1e-6
        and r.food_identity_max <= 0.01
        for r in spine_rows
    )
    figures = {
        "days": days,
        "ops": len(world.cw.operations),
        "capital": round(world.cw.capital, 2),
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
        "fertility": fert,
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
    }
    with open(vault / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)
    with open(vault / "StepTimings.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["day", "step_seconds"])
        for r in daily:
            w.writerow([r["day"], r["step_seconds"]])

    with open(vault / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write(
            "# Spine run summary\n\n"
            f"- Days: {days}\n"
            f"- Operations: {figures['ops']}\n"
            f"- Capital: ${figures['capital']:,.2f}\n"
            f"- Demographics: {figures['demographics']}\n"
            f"- Food produced: {figures['food'].get('fc_food_produced')}\n"
            f"- Validation: passed={passed}, gaps={gaps}\n"
            f"- Spine leg_steps: {figures['spine']['leg_steps']} "
            f"(days {figures['spine']['days']})\n"
            f"- Spine identity verdict: {identity_verdict}\n"
            f"- Spine border cash max: {figures['spine']['border_cash_max']}\n"
            f"- Spine food identity max: {figures['spine']['food_identity_max']}\n"
            f"- Spine shared flow cum: {figures['spine']['shared_flow_cum']}\n"
            f"- D20 early mean: {early_mean}\n"
            f"- D20 late mean: {late_mean}\n"
            f"- D20 ratio: {ratio}\n"
            f"- D20 gate: {d20_gate}\n"
        )
    with open(vault / "Reports" / "Validation.md", "w") as fh:
        fh.write("# Spine validation\n\nPassed: "
                 f"{passed}\n\nGaps: {gaps}\n\n## Checks\n\n"
                 + "\n".join(f"- {c}" for c in checks) + "\n")
    print(f"done: days={days} ops={figures['ops']} "
          f"capital={figures['capital']} validate={passed} gaps={gaps} "
          f"leg_steps={figures['spine']['leg_steps']} "
          f"identity={identity_verdict} d20={ratio} ({d20_gate})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
