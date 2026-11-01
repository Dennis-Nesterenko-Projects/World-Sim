# Trio-production step gates (SETT item 14, build order steps 0-8)

Base e27265a, branch trio-production. Every gate states its exact
figures. A failed gate is reported failed, never softened.
All figures below are from SHIPPED code (food-layer-gated
§2.3 scope); pre-narrowing figures are retained in the
calibration filing addendum for audit.

## Step 0 — publisher: PASS

`vespera/production_diagnostics.py` (new module, read-only) +
tracker/counters/grace record in construction.py. 10 tests.
Full suite on step-0 code: 1423 passed, 1 failed
(test_world_state_access inventory: new direct town read in the
publisher); fixed by routing through `town_water_supply`
(world_state.py), re-run 18/18 on the two files. No behaviour
change: the step-0 suite's only failure was the guard, not a
figure. Grain-stock tracker matches FoodChainWorld town_state
to <1e-9 (test).

## Step 1 — diagnostic: PASS

75-day FoodChainWorld, seed 20261024, step-0 code
(diagnostic-step1/). Soil 1.0 all towns; water 0.231-0.612;
skill 0.749-0.807; labour ~0.90; training 1.0 (mature farms);
power 0.50-0.55. Implied yield 0.16-0.49/workforce-day.
Blocked totals: grain supply exhausted 162, no supplier lumber
148, timber 99, coal 98, no supplier metal 87, iron_ore 85,
water capacity 30 (Ironbridge only). Labour headroom ample
(1840-2995/town). 1 closure (day 73, Lakeside). Base yield NOT
raised (depressed terms are water/power, owned elsewhere).

## Step 2 — water writer: PASS (mechanism + unit tests)

First live writer of Town.water_supply. Demand-proven only,
6.0/day/town cap, $5.00/unit from pool capital, partial when
short. Unit tests pass (expansion only on blocks; charge
exact; no expansion at zero capital). Measured: supply total
1400 -> 2131.9 (+731.9) over the shipped 360-day run,
Ironbridge-led. No ceiling; trajectory published and bounded
(see step 7).

## Step 3 — anchor: PASS (mechanism + attributed diffs)

Demand = max(processor need, population need) always; supply =
farm capacity + grain_stock/COVER_DAYS; UNMET_THRESHOLD 10.0
unchanged. Population read-path first gate: PASS (refresh live,
one-day lag; day-75 need 2602.6 vs seed 2700.0; no extra leg).
Attributed diffs, 75 days (step-0 diagnostic vs SHIPPED final
diagnostic, food-layer-gated scaling): farms 14 -> 16, farm
capacity ~241 -> 734.4, grain 1105.2 -> 2722.3, food 827.7 ->
1090.1, grain stock 246.8 -> 1543.3, closures 1 -> 1. All diffs
in the direction the new signal predicts; identities via suite.
(The pre-narrowing diagnostic read grain 2192.6 / food 572.5;
narrowing site scaling to food-layer worlds improved food
delivery. Superseded figures are retained in
calibration/calibration-grid.json for audit.)

## Step 4 — gate fix + step scaling + clock grace: PARTIAL

- Gate fix (A1): PASS. Stock-aware gate in try_form_site;
  unmet signal untouched (already end demand). Unit test:
  formation proceeds past the gate only with the stock term.
  Generalised via _resource_stock_cover; non-grain goods 0.0
  (no stock record exists for them).
- Step scaling (§2.3): PASS as NARROWED, 2026-11-01. Final scope:
  scaled step applies ONLY to farm formation and to
  food-processor formation in food-layer worlds (gated on
  `food_layer_active`); every other formation keeps banded
  `_capacity_for`. Evidence for the narrowing (bisect, live):
  general application broke 14 settled tests; food-only
  application in non-food chains still broke 6 (distributor
  formation 0 vs 1, no formed niche scans, archival +11,
  grievance remeasurement drift) because food sites took the
  labour-pool headroom settled chains rely on; with site
  scaling off, all 29 tests in test_market/grievance_audit/
  archival pass; with food-layer gating, 82/82 pass across
  the 7 files re-checked. General §2.3 application is NOT
  shippable without a panel ruling + pinned-test re-baseline
  (or a redesigned brake, e.g. a headroom-share cap — a new
  constant, needs a ruling). Calibrated STEP_FRACTION 0.10 /
  COVER_DAYS 30 (see calibration filing); the 0.175/0.25
  collapse was measured under general scaling and is recorded
  there. STEP_FRACTION must not be raised without fixing the
  tool-throughput cliff.
- Clock grace (§2.5): NOT MET. `grace_until_day` is recorded
  on every opened food processor and published, but the clock
  lives in food_chain.py, outside this lane's contract, and no
  live reader exists. Contract widening required (3-line read
  in FoodChainWorld._food_step). 7 closures in the 360-day run
  occurred without grace; how many grace would have prevented
  is unknown (opened_day unrecoverable post-closure).

## Step 5 — guards (§2.7): FAIL on capital, PASS on subsidy

- Capital decomposition published every run (publisher).
  Capital per operation, 360 days (acceptance-360/daily.csv):
  $761.02 (day 30) -> $138.55 (day 90) -> $1,643.35 (day
  180) -> $5,249.24 (day 270) -> $9,811.57 (day 360, max),
  while farm capacity is flat at 1217.1 after day 180.
  Gate "capital per op must not grow unboundedly": FAIL.
  Cause (diagnosed, not fixed here): capacity x margin
  booking for non-food sectors; actuals booking exists only
  for grain/food. Extension needs per-sector actuals
  publishers (outside contract). Scaling must not be called
  capital-clean until that lands.
- Subsidy gate: PASS on estimates. Cumulative farm subsidy
  estimate $208,530.86 <= cumulative food margin flow
  $410,702.66 over 360 days. Caveat: split is re-derived (no
  companies layer in the food harness); combined total +
  residual unknown. Farm/mine split published from step 0.

## Step 6 — D7 150-day acceptance: FAIL (zero trade on shipped code)

Shipped code: `run_border.py --aldenmark --days 150` completes,
exit 0, 150 days, ops 587, capital $562,678.98, validate True,
crossings [], shipments {} (D7_Vault/figures.json, complete).
R1 NOT moved, R2/R3/R4/R5 unmet: zero trade remains FAIL per
the untouched thresholds. Attributed diff vs base (ops 589,
capital $560,874.46): -2 ops, +$1,804.52, from the water
writer in a chain with no food layer (no farm anchor, no
grain stock, no site scaling — all food-layer-gated).

LATENT BUG FOUND (not on shipped path): with general site
scaling, the same command crashed in BorderCoreWorld._stage
(border_core.py:1238): `AttributeError: 'CompanyRegistry'
object has no attribute 'routes'`. `_stage` uses
`self._market()._registry()` (CompanyRegistry); `_form_crossing`
correctly uses `self._registry()` (country registry, has
`.routes`). The crash proved staging was reached on that
variant (surplus + spread pass + companies + permit approval,
days 31-60 bound by checkpoints). Base run (scratch worktree
at e27265a, removed after) completes 150 days, exit 0, zero
shipments, zero crossings, scan surplus_low 15963/16200
(98.5%). The bug will fire for ANY future change that reaches
staging; the one-line fix (use `self._registry()` in `_stage`)
is in border_core.py, outside this lane's contract (trade
code forbidden). Main-agent decision owed: widen the
contract or assign a follow-up lane. Do NOT report D7 as
passed. A food-layer two-country harness is still owed
(harness-gaps.md) before R1-R5 can be acceptance-tested end
to end.

## Step 7 — 360-day sustaining: FAIL on capital (R6)

Production legs hold: 32 farms (max 32, no runaway), farm
capacity flat 1217.1 after day 180, grain stock 14,218 at day
360, grain produced 184,064, food produced 155,157, 7
closures (all by day 125, none after), water +731.9. Hunger
persists (21,512 hungry at day 360 of ~27,000; food averages
431/day vs ~2600/day need — factor depression caps output,
not a signal failure). Grievance mean falls 0.99 (day 30/43
peak) -> 0.71 (day 360) via delivered supply, formula
byte-intact (untouched in diff); it stays above day-1 0.46
because need is mostly unmet. R6 verdict: FAIL, solely on
runaway capital (step 5). No identity breaks claimed from
this run alone; identities are gated by the full suite
(food-chain validate tests). Run duration 2,131,633ms
(~35.5 min), exit 0.

## Step 8 — town land budget (N2): SKIPPED per its own condition

No diagnostic or run shows land as the binding constraint:
the plateau is explained by water/labour/tool brakes and
factor depression. Per-farm ceilings bind (Ironbridge farms
at the 30 cap); no town-level land extent exists to compare
total capacity against. N2 stays a logged gap for a future
build; not built here.

## Invariants (verified in diff)

No threshold moved (UNMET_THRESHOLD 10.0, spread test, F2
10-in-30, STARVED_DAYS_TO_CLOSE 3, 2-site cap all untouched).
Grain price $1.00 untouched. Grievance formula untouched.
§2.2 as written NOT implemented (signal already end demand).
Mines keep banded _capacity_for. Non-food sites keep banded steps;
food-processor sites scale only in food-layer worlds (gated
on `food_layer_active`); farms scale (food-layer-gated by the
step itself). Zero-diff claim: none made; steps 2-4 diffs are
attributed above. 0 files outside the
contract touched: construction.py + 1 new module + tests +
evidence pack only.
