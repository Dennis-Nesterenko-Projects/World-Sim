# Food-chain decisions and deviations (design governs, code governs on conflict)

Design: `vespera-design-food-chain.md` (630 lines, read in full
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
