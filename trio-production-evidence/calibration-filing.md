# Trio-production calibration filing (SETT item 14, A6 + A2)

Base: e27265a. Diagnostic: FoodChainWorld, seed 20261024, 75 days,
step-0 code (publisher + tracker only, no behaviour change).
Source: trio-production-evidence/diagnostic-step1/summary.md,
daily_signals.csv, snapshots.jsonl, totals.json.

## Step-3 first gate: Town.population read path — PASS, no extra leg

Verified live on e27265a. `refresh_town_populations`
(population_refresh.py:104-131) is the single write site. It is
called each step at demographics.py:919, after the base step and
before any outer formation step reads. `final_demand` reads
`towns[town].population` (construction.py:1153-1155). Formation
therefore reads the previous day's refreshed population (one-day
lag, the documented refresh lag), never a frozen seed value.
Empirical: day-75 total population food need is 2602.6/day
(571.6 + 1163.7 + 867.3), not the seed 2700.0/day. No
sync-direction refresh leg is needed. The anchor lands on the live
denominator.

## Re-derived Valdris arithmetic (A2; Earth filed separately)

Water supply at creation (country_registry.py:153; confirmed live
via publisher water series): Ironbridge 400, Lakeside 600,
Harrowfield 400. Total 1400.
Water gate: water_used = total town capacity x 0.3
(construction.py:1288-1291). Maximum total capacity at creation
supply: 1400 / 0.3 = 4666.7 (1333.3 / 2000.0 / 1333.3).
Population food need at day 75: 2602.6/day. Measured median
factor product (population-weighted, day 75): 0.123
(Harrowfield 0.245, Ironbridge 0.096, Lakeside 0.080). Implied
yield per workforce-day: 2.0 x 0.123 = 0.247.
Farm workforce for grain need at measured factors: 2602.6 / 0.247
= 10,537. Processor capacity for food need: 2602.6.
Total capacity for full need: ~13,140. Water need: ~3942.
Shortfall vs creation supply: ~2542 water units.
Labour pool at day 75: 11,635 total (pool = population x 0.45);
used 3964; headroom 7671. Labour binds before full need even
with water expanded: full need is not the gate; R1-R6 are.
Ironbridge binds first: 30 water blocks in 75 days, day-75
headroom -79.8 (used 479.8 > supply 400). Lakeside/Harrowfield:
0 water blocks.

Earth arithmetic: NOT filed here. Valdris numbers never transfer
to Earth (SETT A2). Earth arithmetic is owed from an Earth-chain
diagnostic; the Earth chain has no food layer, the same harness
gap as D7 (see step-6 note). No Earth figure is claimed.

## Base yield: NOT raised (A4)

Soil factor is 1.0 in every town (confirmed). Depressed terms are
water (0.231-0.612) and power (0.500-0.548), then skill
(0.749-0.807) and labour (0.901-0.904). Median factor product is
far below 0.5. Per A4 the fix for a depressed factor is that
factor's own model (environment water stock; grid power
delivery), not the base yield. FARM_BASE_YIELD stays 2.0.
Water/power ownership sits outside this lane's contract; the
diagnostic publishes both series every run so the plateau they
impose is measured, not hidden.

## COVER_DAYS and STEP_FRACTION: probe values + calibration plan

Probe values in code (construction.py): COVER_DAYS = 30,
STEP_FRACTION = 0.175 (midpoint of the 0.10-0.25 probe range).
Final values are set by calibration runs AFTER steps 2-4 land,
before the acceptance run, and this filing is then amended with
the measured figures. Calibration grid: 75-day FoodChainWorld
runs at STEP_FRACTION {0.10, 0.175, 0.25} x COVER_DAYS {15, 30, 60}.
Selection criteria, in order: (1) farms form and grain/food
production rises vs the step-0 diagnostic (attributed diffs);
(2) no runaway: farm count and capital per operation bounded
across the run; (3) stock-cover term published per town per day
in every run. Spoilage-adjusted justification for COVER_DAYS:
grain spoils 0.5%/day, so a stock held 30 days loses
1 - 0.995^30 = 13.9% to spoilage; counting stock at stock/30
per day already discounts the buffer heavily (a 7761 stock
counts as 258.7/day against a 2602.6/day need), and the term is
a formation throttle, not a forecast of days of cover
(7761 / 2602.6 = 3.0 days of actual cover). Larger COVER_DAYS
suppresses formation longer while buffers exist; the grid
measures that suppression directly.

## Water writer: probe sizing (step 2)

Trigger: proven demand only — a water-capacity block in the
formation phase that day. Increment cap: 6.0 supply units per
town per day. At 6.0/day across 3 towns, the 2542-unit
shortfall closes in ~141 blocked days at most; Ironbridge
(blocked 30/75 days) expands first. Cost: $5.00 per supply
unit, charged to the town's country capital pool, partial
expansion when capital is short, never negative capital.
Full-shortfall cost at $5.00: $12,710, spread over the run as
capital grows (day-75 capital $22,722 in the diagnostic run).
Cost and cap are probe parameters: the acceptance run reports
the expansion series and the capital trajectory, and any
revisit is evidence-based, never a silent retune. No ceiling:
supply chases proven blocked demand only, so unbounded growth
requires unbounded proven blocks at unbounded capital; R6
checks the trajectory.

## Calibration decision (grid measured 2026-11-01, step 2-4 code)

Grid: 75-day FoodChainWorld, STEP_FRACTION {0.10, 0.175, 0.25} x
COVER_DAYS {15, 30, 60} (calibration-grid.md). Step-0 baseline
for comparison: 14 farms, farm capacity ~241, grain 1105.2,
food 827.7, grain stock 246.8, 1 closure, capital/op $139.40.

- STEP_FRACTION 0.10: 16 farms, farm capacity ~720, grain
  ~2200, food ~572-619, grain stock ~1510-1538, 0 closures,
  capital/op ~$145, water expansion Ironbridge 18-24 units.
  Grain doubles; food lags at 75 days (processors open later)
  and explodes by 150 days (see below). No runaway.
- STEP_FRACTION 0.175 and 0.25: ZERO farms, ZERO food ops, 9
  operations, grain 0.0 in all six runs. The larger steps
  cross a construction-throughput cliff: farm/site tool
  requirements (0.5 tools per workforce) drain the seed tool
  stock to 0.0 by day 5 and the stalled sites never recover
  (0.175 at 150 days: 0 farms, 84 stalled sites, 8521 stalled
  days, capital $316,386 on 14 ops = $22,599/op — runaway
  capital on giant capacity-booked ops). The cliff is a
  tools/material throughput limit, not this programme's to fix
  by raising constants: raising STEP_FRACTION past it destroys
  the capacity it is meant to build.
- Intermediate 0.125/0.15 at 75 days: 15 farms, grain 2645 /
  3373, but food only 96 / 279 — processors stall harder than
  at 0.10. Rejected: worse food delivery than 0.10.
- 0.10 at 150 days: 41 farms, farm capacity 1382.8, grain
  41,349, food 33,383, 7 closures, capital/op $273. Scaling
  holds and food delivery follows grain with a lag.
- COVER_DAYS 15/30/60 at 0.10: figures identical within noise
  (grain 2208.5 / 2192.6 / 2193.1) because the stock term is
  small against gaps until buffers build. COVER_DAYS = 30
  stands (mid value; spoilage justification above).

FINAL VALUES, set in construction.py before the acceptance
run: STEP_FRACTION = 0.10, COVER_DAYS = 30. No threshold
moved. The 0.175+ collapse is filed here as measured evidence,
not tuned away: any future proposal to raise STEP_FRACTION
must first fix the tool-throughput cliff it exposes.

## Step-1 diagnostic verdict: PASS

Publisher output covers every A3 item: factor distributions,
formation-signal values, blocked-gate counts, material waits
(open sites; completed-site stall history is not retained —
sites_stalled_days counter only, stated limitation), labour
headroom, closure + grain-stock series, water series,
training/power distributions, stock-cover term per town per
day (daily_signals.csv), subsidy split estimate, capital
decomposition. One closure in 75 days (day 73, Lakeside).
Blocked totals: grain supply exhausted 162, no supplier lumber
148, timber 99, coal 98, no supplier metal 87, iron_ore 85,
water capacity 30. The stock-aware gate's target (grain blocks
with stock present) is small at day 75 (grain stock 246.8,
all in Harrowfield) and grows with the anchor.

## Addendum 2026-11-01: §2.3 scope narrowed after final-suite bisect

The calibration grid above was measured under GENERAL site
scaling (every try_form_site output). The final full suite on
that code failed 14 tests; bisect proved site scaling alone
caused all 14 (scaling off: 73/73 pass in the 8 files), and
food-only site scaling in non-food chains still broke 6
(distributor formation 0 vs 1, no formed niche scans,
archival +11, grievance drift; site scaling off: 29/29 pass).
Shipped scope: scaled step only for farm formation and for
food-processor formation in food-layer worlds (gated on
`food_layer_active`); all other formation keeps banded steps.
FINAL VALUES UNCHANGED: STEP_FRACTION = 0.10, COVER_DAYS = 30.
Re-verified on shipped code, 75 days (diagnostic-final/):
16 farms, farm capacity 734.4, grain 2722.3, food 1090.1,
grain stock 1543.3, 1 closure, 42 sites under construction.
Food delivery is BETTER than the general-scaling grid row
(food 572.5) because banded non-food sites hog less labour
and material. The 0.175+ cliff evidence stands as measured
under general scaling; under the narrowed scope the cliff
was not re-probed — 0.10 is retained on the shipped
diagnostic, not on a re-probe at 0.175. The 360-day run was
re-run on shipped code (acceptance-360/); its figures are
finalised in step-gates.md steps 5/7.
