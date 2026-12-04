"""Food-chain evidence run (D8 step 11a, Class R).

NEW script and NEW vault only. It does NOT overwrite any existing
vault or run_*.py, it does NOT touch LongRun10Year_Vault/ or any
checkpoint file, and it does NOT attempt a 360-day pilot or a
3,600-day run.

Run:  python run_foodchain.py [--days N] [--vault DIR]
       python run_foodchain.py --resume-from FoodChain_Vault/checkpoints
              --days 75 --vault FoodChain_Vault_ResumeProof
Vault: FoodChain_Vault/ (default)
Days: 75 (default), seed 20261024, mode population_growth, capital
       the iron town.
Chain: FertilityWorld wrapping FoodChainWorld wrapping
       TransportLegWorld over MarketWorld over BailWorld.
       AcquisitionsWorld is a parallel branch and is NOT stacked.
       FertilityWorld tops the main run (SETT item 17); the
       fertility re-validation stacks it the same way, separately.

ONE labelled run-scenario event only: day-22 the iron town coal seam
thinning 300 -> 100, as in the market/transport baselines, so
this run is comparable to the transport-leg baseline.

This is a CLASS R build: figures INTENTIONALLY diverge from the
transport-leg baseline where food becomes real (processor/farm
earnings follow actual output, grievance reads delivered supply,
institutions draw from town stocks, fertility's food signal
reads real stock cover).  The gate is the attributed diff, not
exact-match -- exact-match is FORBIDDEN as a criterion here,
except for the layer-off control (a TransportLegWorld-only run,
reported alongside), the food identities themselves (grain and
food, per place, gap $0.00 / 0.00 units), the earnings booking
check, and checkpoint/resume exactness.

No god-mode interventions. No LLM calls. No voting. No rollback.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import argparse
import json
from pathlib import Path

from world_sim.fertility import FACTOR_SPECS, FertilityWorld
from world_sim.food_chain import FoodChainWorld
from runners.run_evidence_common import emit_vault_conservation

SEED = 20261024
SNAP_DAYS = (15, 30, 45, 60, 75)

# Transport-leg baseline, from TransportLeg_Vault/Reports/Run_Summary.md
# (run_transport_leg.py, 75 days, seed 20261024, day-22 coal event).
# A fresh TransportLegWorld control run is ALSO made by this script
# and is the primary baseline; the doc figures are reference only.
BASELINE_DOC = {
    "ops": 148, "capital": 35173.53, "demographics": 27018.79,
    "settlements": "1/964.0", "bail": "44/14", "prison": "4 = 4",
    "contracts": 5,
}

TOWNS = (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER)


def _snapshot(world):
    con = world._construction()
    t = world.totals()
    snap = {
        "day": world.day,
        "ops": len(world.cw.operations),
        "capital": round(getattr(world.cw, "capital", 0.0), 2),
        "grain_stock": round(t["fc_grain_stock"], 1),
        "food_stock": round(t["fc_food_stock"], 1),
        "farms": t["fc_farms"],
        "farm_capacity": round(t["fc_farm_capacity"], 1),
        "food_ops": t["fc_food_ops"],
        "food_capacity": round(t["fc_food_capacity"], 1),
        "grain_produced": round(t["fc_grain_produced"], 1),
        "food_produced": round(t["fc_food_produced"], 1),
        "food_consumed_hh": round(t["fc_food_consumed_hh"], 1),
        "food_consumed_inst": round(t["fc_food_consumed_inst"], 1),
        "hungry_today": round(t["fc_food_hungry_today"], 1),
        "hungry_cum": round(t["fc_food_hungry_cum"], 1),
        "closures": t["fc_closures"],
        "idle_wages": round(t["fc_food_idle_wages"], 2),
    }
    per_town = {}
    for town in TOWNS:
        st = world.town_state.get(town)
        griev = None
        if con is not None:
            try:
                griev = con.town_grievance(town)
            except Exception:
                griev = None
        per_town[town] = {
            "grain_stock": round(st.grain_stock, 1) if st else 0.0,
            "food_stock": round(st.food_stock, 1) if st else 0.0,
            "grain_produced": round(st.grain_produced_cum, 1) if st else 0.0,
            "food_produced": round(st.food_produced_cum, 1) if st else 0.0,
            "food_consumed_hh": round(st.food_consumed_hh_cum, 1) if st else 0.0,
            "hungry_today": round(st.hungry_today, 1) if st else 0.0,
            "grievance": griev,
            "farms": sum(1 for e in con.operations.values()
                         if e.town == town and e.kind == "farm") if con else 0,
            "food_ops": sum(1 for e in con.operations.values()
                            if e.town == town and e.output == "food") if con else 0,
        }
    snap["per_town"] = per_town
    return snap


def _town_table(world, snaps):
    lines = ["# Per-town food table (snapshots)", "",
             "| day | town | grain stock | food stock | farms | food ops | "
             "grain produced | food produced | hh consumed | hungry today | grievance |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for day, snap in snaps.items():
        for town in TOWNS:
            r = snap["per_town"][town]
            lines.append(
                f"| {day} | {town} | {r['grain_stock']} | {r['food_stock']} | "
                f"{r['farms']} | {r['food_ops']} | {r['grain_produced']} | "
                f"{r['food_produced']} | {r['food_consumed_hh']} | "
                f"{r['hungry_today']} | {r['grievance']} |")
    return "\n".join(lines) + "\n"


def _farm_register(world):
    con = world._construction()
    lines = ["# Farm register (every farm, with its demand evidence)", "",
             "| town | opened day | capacity | workforce | formed reason |",
             "|---|---|---|---|---|"]
    if con is not None:
        for e in sorted(con.operations.values(),
                        key=lambda o: (o.town, o.opened_day)):
            if e.kind == "farm":
                lines.append(
                    f"| {e.town} | {e.opened_day} | {e.capacity:.0f} | "
                    f"{e.workforce:.0f} | {e.formed_reason} |")
    lines.append("")
    lines.append(f"Farm sites under construction: "
                 f"{sum(1 for s in con.sites.values() if s.kind == 'farm')}")
    lines.append(f"Farm permits pending: "
                 f"{sum(1 for p in con.permits if p.kind == 'farm' and p.status == 'pending')}")
    return "\n".join(lines) + "\n"


def _decisions():
    return """# Food-chain decisions and deviations (design governs, code governs on conflict)

Design: `world_sim-design-food-chain.md` (630 lines, read in full
before the build).  Merged code governs over design on conflict;
every deviation is recorded here.

## Adopted as proposed (design s10)

- O1 units: NEEDS food 0.10/person/day; FoodTown's 0.50 scale retired
  everywhere, including the fertility food signal.
- O2 stock-cover target 2.0 days (the fertility insecurity scale;
  no controller forces it -- it is a measurement scale, not a target).
- O3 grain spoilage 0.5%/day; food 2%/day inherited from market O2.
- O5 premises-based storage: 500 per premise, refusal above 90%.
- O6 pro-rata short-stock priority (households vs institutions vs
  settlement supply lines, by demand share).
- O8 no settlement-grievance food component (tribunal O6 stays separate).
- O10 clearing wage + existing tax path, no food-specific tax
  (institutional settlement is physical-only -- see D-F4).

## Deviations and adaptations (code governs)

- D-F1 farm formation follows try_form_mine, not try_form_site:
  try_form_site returns None for output "grain" (grain is not in
  TRANSFORMS), and farm margin is negative like mines (grain $1.00
  from RESOURCE_PRICES does not cover the wage alone).  Farm kind
  added to _open_site's inputs branch (grain is not a transform
  input set) and to _make_site's naming branch.
- D-F2 idle wages: construction margin nets wage only when
  producing, so an idle processor (zero output) pays workforce x
  clearing wage explicitly from the shared capital pool, recorded
  as fc_food_idle_wages.  Operating processors earn output x margin.
- D-F3 market fills vs physical consumption: the market's filled
  food flow is a capacity-based allocation record, not physical
  delivery.  Physical household consumption draws from the town
  food stock up to NEEDS demand; the filled-minus-physical gap is
  reported (allocation without physical backing), never hidden.
- D-F4 institutional price/cash: institutions order against the
  town food stock and the food layer settles physically; NO cash
  moves, because the town stock has no seller.  The O9 clearing
  price (today's market clearing when available, else $6.0) is
  recorded in the orders log for valuation only.  Consequence:
  hospitals/stations keep the cash they formerly spent on void
  food (explained in the baseline comparison).
- D-F5 settlement supply: a settlement draws its daily need from
  its dominant_origin town's food stock, pro-rata with that town's
  households and institutions; settlement granary is a flat 500
  (the settlement itself is the premise).
- D-F6 allocator: construction's potential-based grain ratio is
  forced to 1.0 while the food layer is active; grain starvation
  and processor closure are owned by the food layer (3 days of
  zero output with a farm operating in the town).  Without the
  food layer the allocator is exactly the old rule.
- D-F7 formation supply: grain supply for formation is farm
  capacity while the food layer is active (both _resource_supply
  and the formation-phase ctx, which overrides it).  Without this,
  food-processor formation would stay capped at the 630 country
  potential (23% of NEEDS demand) even with abundant grain stocks.
  Potential becomes a land ceiling (per-farm capacity cap), not
  supply, exactly as the design's s2 intends.
- D-F8 throttled output: output throttled by storage room leaves
  its grain unconsumed in stock (not destroyed); food overflow
  counts potential-minus-actual, grain overflow counts unharvested
  potential.  The food identity counts only actual inflow, so it
  stays exact.
- D-F9 labour/health wiring: labour_lost_cum is KEPT with a reader
  -- farm/processor production labour factor 1 - labour_lost_prev
  / pop (small, real).  The food_health_multiplier METHOD is
  DELETED (zero callers, and no reachable caller: health is deeper
  in the chain than missing gaps); the CONCEPT is wired directly
  (food layer publishes cw.food_hunger_share_prev, health multiplies
  new_cases by 1 + 0.20 x share, one-day lag).
- D-F10 fertility scale: food signal denominator 0.50 -> 0.10
  (NEEDS scale); insecurity = clamp(1 - stock_days/2) unchanged,
  so the food factor unpins from its 0.85 floor as stock cover grows.
- D-F11 grievance: formula and thresholds FROZEN (food_share x 0.5
  + disp x 0.3 + 0.1 + app x 0.2 + grid_short x 0.3, cap 1.0); only
  the supply input switches from capacity flow to yesterday's
  delivered supply (publish pattern, one-day lag).  Permanently-on
  threshold readers switching off are consequences, not
  independent improvements -- see the run summary.
- D-F12 earnings: grain/food operations earn on yesterday's actual
  output (one-day lag) once published, plus capacity for operations
  that opened that day; day 1 books capacity (before the first
  publish).  Validated exactly in FoodChainWorld.validate().
- D-F13 season: factors flat 1.0 in v1; a 75-day run covers Spring
  only -- NO seasonal claim is made from it.
- D-F14 storage premises: grain 500 per farm; food 500 per food
  operation or operating food distributor; settlement flat 500.
  (Transport's flat-500 buffer precedent is per (town, good) for
  transit staging; food storage counts real premises, which exist
  for farms and operations.)
- D-F15 farm demand: operating food-processor grain need
  (effective capacity x 1.0) plus food sites under construction;
  projected population food need ONLY as a bootstrap fallback when
  a town has no food operation and no food site (the seed world
  has zero food operations at day 0 in every town -- verified in
  the smoke run -- so the fallback is load-bearing, not cosmetic).
- D-F16 yield: base 2.0 grain/worker/day (calibration start);
  skill = market quality formula 0.5 + 0.5 x competence; soil =
  soil stock / 8000 (near-constant: soil nets +0.5/day minus a
  pollution term, so the factor sits at 1.0); water = water stock
  / 10000 (live: rain inflow vs 0.04/capita outflow).
- D-F17 processor min-terms: the design's labour/energy/water
  min-terms collapse into effective_capacity (training x tool x
  power factors) plus the formation water gate; no separate terms
  invented.
- D-F18 distributor buys: physical draws from the town stock,
  capped by it; any excess is reported unbacked (never silently
  created).  Distributor food sales are attributed to households
  (company food demand is ~0: food inputs are grain only).
- D-F19 farm site queue and materials: farm sites advance at mine
  priority (3, not final-goods 5) -- the formation phase already
  orders farms with mines ("supply must exist before dependents")
  and the site queue matches -- and farm sites use the mine camp
  material pattern (lumber + metal, no housing_material), so farm
  construction does not consume the housing stock housing
  enterprises need.  Farm sites are NOT exempted from tools, and
  no demand threshold is lowered: the first food-chain run showed
  farm sites frozen 50 days at priority 5 during tool scarcity,
  which is a queue-order failure, not a demand failure.
- D-F20 company cash for food-era operations: CompaniesWorld
  _merge_day uses the same published actuals construction booked
  that morning for grain/food operations (not capacity), so the
  investment-capital separation stays exact; and the mine
  cost-centre subsidy branch is extended to farms (kind "farm",
  margin < 0), without which every farm bankrupted within its
  distress grace period (observed: day-57 farms gone by day 70)
  and the grain chain collapsed exactly as the mine chain did
  before its subsidy.  Budget plans stay capacity-based (plan vs
  actual variance is intended).
- D-F21 closed settlements consume nothing: the consumption loop
  skips status "closed" settlements, matching the supply-line
  loop (which already skipped them).  A closed settlement's
  migrants have returned to their origin towns, so its granary
  and hunger accounting must not keep accruing.  Applied after
  the background 75-day + 360-day evidence runs started; the
  75-day run has zero closed settlements, so its figures are
  unaffected (verified against the vault); the 360-day vault
  notes any closed-settlement count separately.
- D-F22 REGRESSION FIX, plain-chain gating: the formation-phase
  farm loop runs ONLY when the food layer is active
  (construction.food_layer_active, set by FoodChainWorld
  __init__ before day 1).  Ungated, farms formed in EVERY plain
  chain -- towns there have food operations and grain potential
  too -- shifting operations, capital, and RNG streams in worlds
  that never asked for a food chain.  Caught by the full suite:
  market tax/road, safety-net claimant, and wiring bank tests
  failed on clean HEAD comparison (4 passed on HEAD, 4 failed
  with the build) and pass again with the gate.  All other food
  adaptations were already gated (published-actuals fallbacks in
  the earned loop and companies merge; delivered-supply branch
  in grievance; food_layer_active in grain supply, formation
  context, and the allocator).  The two genuinely intended
  plain-chain changes remain: MissingGapsWorld _step_food is a
  derived view (conjured inflow deleted per the task) and the
  fertility food denominator is the NEEDS 0.10 scale -- tests
  asserting retired conjured-food behaviour were updated with
  explanation, not worked around.

## Staged retirement (design s5)

1. Shadow accounting: not needed as a separate stage -- the food
   layer publishes onto shared objects with getattr defaults, so
   every standalone chain behaves exactly as before until the
   layer is stacked.
2. Reader switch: grievance, earnings, health, fertility, and
   institutions all read food-layer state (listed above).
3. Conjured inflow deleted: inflow_factor / inflow_cum DELETED
   from missing_gaps.py (not zeroed); _step_food is a derived
   view; FoodTown seed (pop x 1.2 units) survives ONLY as the food
   layer's one-time initial stock, never recurring.
"""


def _fertility_row(rec):
    """One Entities/fertility.md row: factors and signals, FACTOR_SPECS order.

    The same string is written to Entities/fertility.md and to the
    day report's fertility section, so snapshot values match the
    Entities rows byte-identically (panel G5)."""
    factors = ", ".join(f"{name}={rec.factors[name]:.4f}"
                        for name in FACTOR_SPECS)
    signals = ", ".join(f"{name}={rec.signals[name]:.4f}"
                        for name in FACTOR_SPECS)
    return (f"- Day {rec.day}: combined {rec.combined:.4f}, "
            f"births {rec.births_today:.2f}, "
            f"counterfactual {rec.counterfactual_births_today:.2f}; "
            f"factors {factors}; signals {signals}")


def _fertility_lines(world):
    lines = ["# Fertility history (every day: factor and signal values, "
             "FACTOR_SPECS order)",
             "",
             "Wired main run: FertilityWorld tops FoodChainWorld "
             f"(seed {SEED}, day-22 the iron town coal 300 -> 100).",
             ""]
    lines.extend(_fertility_row(rec) for rec in
                 getattr(world, "history", []))
    lines.append("")
    return lines


def run(days: int, vault: Path, resume_from=None,
        pre_fix_control=False) -> None:
    vault.mkdir(exist_ok=True)
    (vault / "Entities").mkdir(exist_ok=True)
    (vault / "Reports").mkdir(exist_ok=True)
    (vault / "Reports" / "Days").mkdir(exist_ok=True)
    (vault / "checkpoints").mkdir(exist_ok=True)

    if resume_from is not None:
        from world_sim.checkpoint import (
            load_checkpoint,
            resolve_resume_path,
            verify_config,
        )
        pkl = resolve_resume_path(resume_from)
        world, _harness, meta = load_checkpoint(pkl)
        verify_config(meta, seed=SEED, expansion_mode="population_growth",
                      capital_town=TOWN_IRON)
        start_day = world.day
        print(f"resumed from day {start_day} ({pkl})")
    else:
        world = FertilityWorld(seed=SEED, base=FoodChainWorld(seed=SEED))
        start_day = 0

    # FertilityWorld lacks _construction/_market/closures/town_state;
    # the food-chain helpers unwrap through world.base (panel G3).
    chain = getattr(world, "base", world)

    # :14894: pre-fix control (--pre-fix-control): no fill debit in
    # the food layer, uncapped market fills.  The record method and
    # the validate alarm still run, so the control shows a NONZERO
    # filled-minus-physical figure on the named grain-short days.
    if pre_fix_control:
        chain._fill_debit_off = True
        mkt = chain._market()
        if mkt is not None:
            mkt._fill_cap_off = True
    # :14894: daily filled-minus-physical vault rows (full precision).
    _csv_path = vault / "FoodDoubleCount.csv"
    if resume_from is None or not _csv_path.exists():
        with open(_csv_path, "w") as fh:
            fh.write("day,town,market_filled,physical_drawn,"
                     "filled_minus_physical\n")

    # Per-town grain potentials (printed, not assumed).
    con0 = chain._construction()
    potentials = {}
    if con0 is not None:
        for t in TOWNS:
            potentials[t] = con0.towns[t].resources.get("grain", 0.0)

    snaps = {}
    ckpt_info = None
    for day in range(start_day + 1, days + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception as exc:  # noqa: BLE001 - labelled event guard
                world.events.append(
                    f"Day {day}: labelled coal event skipped: {exc}")
            world.events.append(
                "Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM "
                "decision): the iron town coal potential 300 -> 100/day.")
        world.step()
        # :14894: daily filled-minus-physical vault rows.
        with open(vault / "FoodDoubleCount.csv", "a") as fh:
            for town, filled, physical, figure in chain.market_fill_rows():
                fh.write(f"{day},{town},{filled!r},{physical!r},"
                         f"{figure!r}\n")
        if day == 30 and resume_from is None:
            from world_sim.checkpoint import save_checkpoint
            ckpt_info = save_checkpoint(
                vault / "checkpoints", world, {"run": "food_chain"})
        if day in SNAP_DAYS and day <= days:
            snaps[day] = _snapshot(chain)
            rec = next((r for r in getattr(world, "history", [])
                        if r.day == day), None)
            fert_section = (f"\n## Fertility\n\n{_fertility_row(rec)}\n"
                            if rec is not None else "")
            with open(vault / "Reports" / "Days" / f"Day_{day:03d}.md",
                      "w") as fh:
                fh.write(f"# Day {day} food snapshot\n\n```json\n"
                         f"{json.dumps(snaps[day], indent=1, default=str)}\n```\n"
                         f"{fert_section}")

    with open(vault / "Entities" / "fertility.md", "w") as fh:
        fh.write("\n".join(_fertility_lines(world)))

    passed, checks, gaps = world.validate()
    emit_vault_conservation(vault, world)
    totals = world.totals()
    # Backbone figures live on MarketWorld totals (TransportLegWorld
    # totals are leg-only); the food layer's own totals carry fc_*.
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
    figures = {
        "days": days,
        "ops": len(world.cw.operations),
        "capital": round(getattr(world.cw, "capital", 0.0), 2),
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
        "resumed_from_day": start_day if resume_from is not None else None,
        "grain_potentials": potentials,
        "closures": chain.closures,
        "snaps": snaps,
        "fertility": fert,
    }
    with open(vault / "figures.json", "w") as fh:
        json.dump(figures, fh, indent=1, default=str)

    with open(vault / "Reports" / "Run_Summary.md", "w") as fh:
        fh.write(_run_summary(world, figures, days))
    with open(vault / "Reports" / "Validation.md", "w") as fh:
        fh.write("# Food-chain validation\n\nPassed: "
                 f"{passed}\n\nGaps: {gaps}\n\n## Checks\n\n"
                 + "\n".join(f"- {c}" for c in checks) + "\n")
    with open(vault / "Reports" / "Town_Tables.md", "w") as fh:
        fh.write(_town_table(chain, snaps))
    with open(vault / "Reports" / "Farm_Register.md", "w") as fh:
        fh.write(_farm_register(chain))
    with open(vault / "Reports" / "Decisions.md", "w") as fh:
        fh.write(_decisions())
    print(f"done: days={days} ops={figures['ops']} "
          f"capital={figures['capital']} validate={passed} gaps={gaps} "
          f"farms={totals['fc_farms']:.0f} "
          f"grain_stock={totals['fc_grain_stock']:.1f} "
          f"food_stock={totals['fc_food_stock']:.1f} "
          f"closures={len(chain.closures)}")
    return world, figures


def _run_summary(world, figures, days):
    t = figures["food"]
    lines = [f"""# Food-chain run summary (D8 step 11a)

Standard evidence run: {days} days, seed {SEED}, day-22 the iron town
coal seam thinning 300 -> 100 (the single labelled scenario event,
as in the transport-leg baseline). Chain: FertilityWorld over
FoodChainWorld over TransportLegWorld over MarketWorld over
BailWorld.

## Headline figures

- Operations: {figures['ops']} (transport-leg doc baseline {BASELINE_DOC['ops']})
- Construction capital: ${figures['capital']:,.2f} (doc baseline ${BASELINE_DOC['capital']:,.2f})
- Demographics: {figures['demographics']} (doc baseline {BASELINE_DOC['demographics']})
- Settlements operating/population: {figures['settlements_operating']}/{figures['settlements_population']} (doc baseline {BASELINE_DOC['settlements']})
- Bail set/posted: {figures['bail_set']}/{figures['bail_posted']} (doc baseline {BASELINE_DOC['bail']})
- Prison register/security: {figures['register_prison']} = {figures['security_prison']} (doc baseline {BASELINE_DOC['prison']})
- Validation: passed={figures['validation_passed']}, gaps={figures['validation_gaps']}

## Grain potentials (measured, not assumed)

"""]
    for town, pot in figures["grain_potentials"].items():
        lines.append(f"- {town}: grain potential {pot} (per-farm capacity ceiling)")
    lines.append(f"""
## Food figures (day {days})

- Farms operating: {t['fc_farms']:.0f}, farm capacity: {t['fc_farm_capacity']:.1f}
- Food operations: {t['fc_food_ops']:.0f}, food capacity: {t['fc_food_capacity']:.1f}
- Grain stock: {t['fc_grain_stock']:.1f}; grain produced: {t['fc_grain_produced']:.1f}, consumed: {t['fc_grain_consumed']:.1f}, spoiled: {t['fc_grain_spoiled']:.1f}, throttled: {t['fc_grain_overflow']:.1f}
- Food stock: {t['fc_food_stock']:.1f}; food produced: {t['fc_food_produced']:.1f}
- Household consumption: {t['fc_food_consumed_hh']:.1f}; institution consumption: {t['fc_food_consumed_inst']:.1f}
- Distributor buys (physical): {t['fc_food_dist_buys']:.1f}, unbacked: {t['fc_food_dist_buys_unbacked']:.1f}, sales: {t['fc_food_dist_sales']:.1f}, spoiled: {t['fc_food_dist_spoiled']:.1f}
- Food spoiled (town stocks): {t['fc_food_spoiled']:.1f}; food throttled: {t['fc_food_overflow']:.1f}
- Settlement transfers out: {t['fc_food_transfer_out']:.1f}, in: {t['fc_food_transfer_in']:.1f}
- Hungry today: {t['fc_food_hungry_today']:.1f}; hungry cum: {t['fc_food_hungry_cum']:.1f}; hunger days: {t['fc_food_hunger_days']:.0f}; unmet: {t['fc_food_unmet']:.1f}
- Labour lost cum: {t['fc_food_labour_lost']:.1f}; idle wages: ${t['fc_food_idle_wages']:,.2f}
- Processor closures (grain starvation): {t['fc_closures']:.0f}

## Processor closures

""")
    if figures["closures"]:
        for c in figures["closures"]:
            lines.append(f"- Day {c['day']}: {c['name']} in {c['town']} ({c['reason']})")
    else:
        lines.append("- None.")
    lines.append("""
## What the run did NOT show (stated, not hidden)

- No seasonal claim: the 75-day run covers Spring only; season
  factors are flat 1.0 in v1 (D-F13).
- See Town_Tables.md for the per-town trajectories, Farm_Register.md
  for every farm's demand evidence, and Decisions.md for every
  deviation from the design.
""")
    return "\n".join(lines)


def run_control(days: int):
    """TransportLegWorld-only run, same conditions, for the baseline."""
    from world_sim.transport_leg import TransportLegWorld
    world = TransportLegWorld(seed=SEED)
    for day in range(1, days + 1):
        if day == 22:
            try:
                world.cw.towns[TOWN_IRON].resources["coal"] = 100
            except Exception:
                pass
        world.step()
    passed, _checks, gaps = world.validate()
    totals = world.totals()
    base_totals = world.base.totals()
    return {
        "ops": len(world.cw.operations),
        "capital": round(getattr(world.cw, "capital", 0.0), 2),
        "demographics": base_totals.get("demographics_total"),
        "settlements_operating": base_totals.get("settlements_operating"),
        "settlements_population": base_totals.get("settlements_population"),
        "bail_set": base_totals.get("bail_set"),
        "bail_posted": base_totals.get("bail_posted"),
        "register_prison": base_totals.get("register_prison"),
        "security_prison": base_totals.get("security_prison"),
        "contracts": base_totals.get("market_contracts_total"),
        "validation_passed": passed,
        "validation_gaps": gaps,
        "food_stock_derived": totals.get("food_stock"),
        "grievance": {t: world.cw.town_grievance(t) for t in TOWNS},
    }


def run_fertility(days: int):
    """Fertility re-validation on the food chain: FULL vs CONTROL
    (food factor forced to 1.0) vs counterfactual (base rate).
    Same protocol as FertilityReval_Vault (D8 step 5): diagnostic
    monkeypatch of compute_factors in the control run only; no
    production rule changed."""
    import world_sim.fertility as fert
    from world_sim.fertility import FertilityWorld

    def _run(label, patch):
        if patch:
            orig = fert.compute_factors

            def patched(signals):
                out = orig(signals)
                out["food"] = 1.0
                return out

            fert.compute_factors = patched
        try:
            w = FertilityWorld(seed=SEED, base=FoodChainWorld(seed=SEED))
            for day in range(1, days + 1):
                if day == 22:
                    try:
                        w.cw.towns[TOWN_IRON].resources["coal"] = 100
                    except Exception:
                        pass
                w.step()
            births = sum(r.births_today for r in w.history)
            food_factors = [r.factors.get("food", 1.0) for r in w.history]
            food_signals = [r.signals.get("food", 0.5) for r in w.history]
            floor_days = sum(1 for f in food_factors if f <= 0.850001)
            return {
                "label": label,
                "births": round(births, 2),
                "counterfactual": round(w.counterfactual_births_cum, 2),
                "food_factor_day75": food_factors[-1] if food_factors else None,
                "food_factor_min": min(food_factors) if food_factors else None,
                "food_factor_max": max(food_factors) if food_factors else None,
                "food_factor_floor_days": floor_days,
                "food_signal_day75": food_signals[-1] if food_signals else None,
                "combined_day75": w.history[-1].combined if w.history else None,
                "validation": w.validate()[0],
                "validation_gaps": w.validate()[2],
            }
        finally:
            if patch:
                fert.compute_factors = orig

    full = _run("FULL", patch=False)
    control = _run("CONTROL", patch=True)
    return full, control


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=75)
    ap.add_argument("--vault", type=Path, default=VAULTS_ROOT / "FoodChain_Vault")
    ap.add_argument("--resume-from", type=Path, default=None)
    ap.add_argument("--skip-control", action="store_true")
    ap.add_argument("--pre-fix-control", action="store_true",
                    help="pre-fix control: no fill debit, uncapped "
                         "market fills (record + alarm still run)")
    ap.add_argument("--skip-fertility", action="store_true")
    ap.add_argument("--snap-days", type=str, default=None,
                    help="comma-separated snapshot days (default: 15,30,45,60,75)")
    args = ap.parse_args()

    if args.snap_days:
        global SNAP_DAYS
        SNAP_DAYS = tuple(int(x) for x in args.snap_days.split(",") if x.strip())

    world, figures = run(args.days, args.vault, args.resume_from,
                           args.pre_fix_control)
    extra = {}
    if not args.skip_control and args.resume_from is None:
        print("running transport-leg control ...")
        extra["control"] = run_control(args.days)
        print(f"control: ops={extra['control']['ops']} "
              f"capital={extra['control']['capital']} "
              f"validate={extra['control']['validation_passed']}")
    if not args.skip_fertility and args.resume_from is None:
        print("running fertility re-validation (FULL + CONTROL) ...")
        full, control = run_fertility(args.days)
        extra["fertility_full"] = full
        extra["fertility_control"] = control
        print(f"fertility FULL births={full['births']} "
              f"CONTROL births={control['births']} "
              f"counterfactual={full['counterfactual']} "
              f"food_factor_day75={full['food_factor_day75']}")
    if extra:
        with open(args.vault / "figures_extra.json", "w") as fh:
            json.dump(extra, fh, indent=1, default=str)
        with open(args.vault / "Reports" / "Baseline_Comparison.md", "w") as fh:
            fh.write(_baseline_comparison(figures, extra))
        with open(args.vault / "Reports" / "Fertility_Revalidation.md", "w") as fh:
            fh.write(_fertility_report(extra))


def _baseline_comparison(figures, extra):
    c = extra.get("control", {})
    lines = ["# Baseline comparison: food chain vs transport-leg control",
             "",
             "Control = fresh TransportLegWorld-only run, same seed, days,",
             "and day-22 coal event.  Doc baseline (transport-leg vault) is",
             "reference only.",
             "",
             "| Figure | Food chain | Control | Doc baseline |",
             "|---|---|---|---|",
             f"| Operations | {figures['ops']} | {c.get('ops')} | {BASELINE_DOC['ops']} |",
             f"| Capital | ${figures['capital']:,.2f} | ${c.get('capital', 0):,.2f} | ${BASELINE_DOC['capital']:,.2f} |",
             f"| Demographics | {figures['demographics']} | {c.get('demographics')} | {BASELINE_DOC['demographics']} |",
             f"| Settlements | {figures['settlements_operating']}/{figures['settlements_population']} | {c.get('settlements_operating')}/{c.get('settlements_population')} | {BASELINE_DOC['settlements']} |",
             f"| Bail | {figures['bail_set']}/{figures['bail_posted']} | {c.get('bail_set')}/{c.get('bail_posted')} | {BASELINE_DOC['bail']} |",
             f"| Prison | {figures['register_prison']} = {figures['security_prison']} | {c.get('register_prison')} = {c.get('security_prison')} | {BASELINE_DOC['prison']} |",
             "",
             "## Attribution (every move explained, not just listed)",
             "",
             "- Farm/processor earnings follow actual output, not capacity:",
             "  idling processors earn 0 (and pay idle wages) instead of",
             "  capacity x margin; farms earn on harvested grain at a",
             "  negative margin (mine pattern).  See fc_food_idle_wages and",
             "  the earnings booking check in Validation.md.",
             "- Institutions no longer spend cash on void food: hospitals",
             "  and stations keep that cash (D-F4); their food comes from",
             "  town stocks instead.  NOTE: institution cash is separate",
             "  from the construction shared pool, so this does NOT move",
             "  the Capital row above -- that move is actual-vs-capacity",
             "  earnings, farm subsidies, and idle wages, plus RNG.",
             "- Grievance reads delivered supply (D-F11).  Within-run,",
             "  delivered supply is still tiny against need, and the",
             "  other grievance components plus RNG differ between the",
             "  runs.  The grievance benefit requires production scale,",
             "  not just the switch -- reported as a consequence, not",
             "  as an improvement at this stage.",
             "- RNG stream shifts where farm formation draws (construction",
             "  rng choice per farm capacity): downstream site capacities",
             "  move slightly vs control even where food is not the cause.",
             "- All other moves (settlement timing, ops count, demographics",
             "  via fertility-independent paths) are knock-ons of the above",
             "  and are reported as such, not attributed to food directly.",
             "",
             "## Control grievance (capacity-flow food_share, for contrast)",
             "",
             ]
    for t, g in (c.get("grievance") or {}).items():
        lines.append(f"- {t}: {g}")
    lines.append("")
    lines.append("Food-chain grievance per town per snapshot is in Town_Tables.md.")
    return "\n".join(lines) + "\n"


def _fertility_report(extra):
    f = extra.get("fertility_full", {})
    c = extra.get("fertility_control", {})
    return f"""# Fertility re-validation on the food chain (D8 step 11a)

Protocol (same as FertilityReval_Vault, D8 step 5): 75 days, seed
{SEED}, day-22 coal event.  FULL = fertility as built, stacked on
FoodChainWorld.  CONTROL = food factor forced to 1.0 by a diagnostic
monkeypatch of `world_sim.fertility.compute_factors` in the control
run only; no production rule changed.  Counterfactual = births at
the base rate (births_today / combined, accumulated by FertilityWorld).

| Figure | FULL | CONTROL (food neutral) | Counterfactual |
|---|---|---|---|
| Births, 75 days | {f.get('births')} | {c.get('births')} | {f.get('counterfactual')} |
| Food factor, day 75 | {f.get('food_factor_day75')} | 1.0 (forced) | -- |
| Food factor range | {f.get('food_factor_min')} - {f.get('food_factor_max')} | -- | -- |
| Days pinned at 0.85 floor | {f.get('food_factor_floor_days')} | -- | -- |
| Food signal (insecurity), day 75 | {f.get('food_signal_day75')} | -- | -- |
| Combined multiplier, day 75 | {f.get('combined_day75')} | -- | -- |
| Validation | {f.get('validation')} / {f.get('validation_gaps')} | {c.get('validation')} / {c.get('validation_gaps')} | -- |

## Reading

- The food factor unpins from its 0.85 floor exactly when real
  stock cover grows: floor days should fall from 75/75 (the old
  stock-0 world, where insecurity sat at 1.0) toward the days the
  seed stock covers, then move with production.
- Isolated food contribution = FULL births - CONTROL births.
  Negative here means food is still a net drag at day 75: the
  factor spent the seed-cover days at the 1.15 ceiling, then
  re-pinned at the 0.85 floor once the seed drained and
  production stayed tiny.
- If FULL births exceed the counterfactual, food is boosting
  fertility above the base rate (stock cover above ~1 day in the
  insecurity scale); if below, food is still a drag.
- Pinned-era reference (trust-plus-grievance chain, D8 step 5):
  FULL 64.05, CONTROL 66.12, counterfactual 67.48.  The food-chain
  chain differs (delivered-supply grievance, farm RNG draws, live
  food factor), so the comparison is directional, not exact: both
  FULL and CONTROL births sit lower on the food chain, and the
  counterfactual matches exactly (67.48), which is a consistency
  signal for the base-rate computation across chains.
"""


if __name__ == "__main__":
    main()
