# Border-core run summary (D8 step 11)

Standard evidence run: 75 days, seed 20261024. Chain: BorderCoreWorld over TransportLegWorld over MarketWorld over BailPrisonWorld.

## Headline figures

- Operations: 137
- Construction capital: $40,124.06 (by country: {'valdris': 40124.06, 'aldenmark': 36309.43})
- Demographics: 46400.1136277057
- Settlements operating/population: 2.0/1688.0
- Bail set/posted: 44.0/19.0
- Prison register/security: 3.0 = 3.0
- Validation passed: True, gaps: []
- Registry countries: {'countries': ['valdris', 'aldenmark']}

## Border figures

- Crossings: none
- Shipments by status: {}
- Shipments by class: {}
- Volumes per good per direction: {}
- Tariff revenue per country: {}
- Queue stats: {}
- Tariff moves: [{'day': 1, 'country': 'valdris', 'good': 'food', 'old': 0.0, 'new': 0.05, 'direction': 'up', 'support': 0.04000000000000001, 'gains': 0.22, 'losses': 0.18, 'factor': 1.0, 'margin_delta': 0.0, 'treasury_need': 0.0, 'detail': [('Industrial Bloc', 0.0, 0.0), ('Agrarian League', 1.0, 0.22), ('Fiscal Conservatives', -1.0, -0.18), ('Labour Alliance', 0.0, 0.0), ('Green Accord', 0.0, 0.0)]}, {'day': 1, 'country': 'valdris', 'good': 'fuel', 'old': 0.0, 'new': 0.05, 'direction': 'up', 'support': 0.10000000000000003, 'gains': 0.28, 'losses': 0.18, 'factor': 1.0, 'margin_delta': 0.0, 'treasury_need': 0.0, 'detail': [('Industrial Bloc', 1.0, 0.28), ('Agrarian League', 0.0, 0.0), ('Fiscal Conservatives', -1.0, -0.18), ('Labour Alliance', 0.0, 0.0), ('Green Accord', 0.0, 0.0)]}, {'day': 1, 'country': 'valdris', 'good': 'metal', 'old': 0.0, 'new': 0.05, 'direction': 'up', 'support': 0.10000000000000003, 'gains': 0.28, 'losses': 0.18, 'factor': 1.0, 'margin_delta': 0.0, 'treasury_need': 0.0, 'detail': [('Industrial Bloc', 1.0, 0.28), ('Agrarian League', 0.0, 0.0), ('Fiscal Conservatives', -1.0, -0.18), ('Labour Alliance', 0.0, 0.0), ('Green Accord', 0.0, 0.0)]}, {'day': 1, 'country': 'valdris', 'good': 'lumber', 'old': 0.0, 'new': 0.05, 'direction': 'up', 'support': 0.10000000000000003, 'gains': 0.28, 'losses': 0.18, 'factor': 1.0, 'margin_delta': 0.0, 'treasury_need': 0.0, 'detail': [('Industrial Bloc', 1.0, 0.28), ('Agrarian League', 0.0, 0.0), ('Fiscal Conservatives', -1.0, -0.18), ('Labour Alliance', 0.0, 0.0), ('Green Accord', 0.0, 0.0)]}, {'day': 1, 'country': 'valdris', 'good': 'tools', 'old': 0.0, 'new': 0.05, 'direction': 'up', 'support': 0.10000000000000003, 'gains': 0.28, 'losses': 0.18, 'factor': 1.0, 'margin_delta': 0.0, 'treasury_need': 0.0, 'detail': [('Industrial Bloc', 1.0, 0.28), ('Agrarian League', 0.0, 0.0), ('Fiscal Conservatives', -1.0, -0.18), ('Labour Alliance', 0.0, 0.0), ('Green Accord', 0.0, 0.0)]}, {'day': 1, 'country': 'valdris', 'good': 'housing_material', 'old': 0.0, 'new': 0.05, 'direction': 'up', 'support': 0.10000000000000003, 'gains': 0.28, 'losses': 0.18, 'factor': 1.0, 'margin_delta': 0.0, 'treasury_need': 0.0, 'detail': [('Industrial Bloc', 1.0, 0.28), ('Agrarian League', 0.0, 0.0), ('Fiscal Conservatives', -1.0, -0.18), ('Labour Alliance', 0.0, 0.0), ('Green Accord', 0.0, 0.0)]}, {'day': 2, 'country': 'valdris', 'good': 'medicine', 'old': 0.0, 'new': 0.05, 'direction': 'up', 'support': 0.06000000000000011, 'gains': 0.2400000000000001, 'losses': 0.18, 'factor': 1.0, 'margin_delta': 0.0, 'treasury_need': 0.0, 'detail': [('Industrial Bloc', 0.0, 0.0), ('Agrarian League', 0.0, 0.0), ('Fiscal Conservatives', -1.0, -0.18), ('Labour Alliance', 0.0, 0.0), ('Green Accord', 1.0, 0.2400000000000001)]}]
- Final tariffs: {'valdris|food': 0.05, 'valdris|fuel': 0.05, 'valdris|metal': 0.05, 'valdris|lumber': 0.05, 'valdris|tools': 0.05, 'valdris|housing_material': 0.05, 'valdris|medicine': 0.05}
- Permits granted/pending/denied: 0/0/0
- Scan outcomes: {'surplus_low': 8080, 'shortage_low': 20}
- FX final rate: 1.0700612183411764 (series length 76)

## Trade diagnosis — why zero trade is structural, not a bug (2026-10-26)

Post-fix re-run (freight-per-unit fix D-B17) reproduces the zero-trade
outcome exactly: 8,100 scan cells, 8,080 surplus_low, 20 shortage_low,
0 spread tests run. No cell ever has surplus > 10 AND shortage > 10
together, so the spread test, permits, crossings, and shipments never
engage. Three independent blockers, each sufficient on its own:

1. **Surplus scarcity (Valdris side).** Surplus > 10 exists ONLY for
   lumber (Lakeside max 33.04, Harrowfield max 22.52, ~5 days around
   days 47–51). Ironbridge metal peaks at 9.95, just under threshold.
   Every other (town, good) max surplus is ≤ 6.38; food/fuel/medicine/
   cloth/furniture/tools/housing_material surpluses are 0.0.
2. **No company importer (Aldenmark side).** Every Aldenmark backlog
   lot buyer is "household" — zero company buyers for any good — so no
   spot importer exists, and no Aldenmark distributor exists (cond3
   needs a local producing enterprise with allocation history, which
   Aldenmark lacks for food/lumber/metal/tools/furniture/housing; cond4
   needs a backlog-clearing day, impossible with food supply 0 against
   backlog ~70k). On the lumber-surplus days, Aldenmark lumber shortage
   is 0.0 (lumber is not a NEEDS good and Aldenmark has no
   lumber-consuming operations).
3. **Aldenmark tools trap (industrialisation blocker).** At day 75
   Aldenmark has 46 sites under construction but only 4 completed
   operations, and its pool tools are exactly 0.0 with no replenishment
   path (no tools operations; salvage/recycling returns lumber/metal
   only). Sites need tools daily to advance, so completions stall;
   without completions there are no lumber/metal operations to supply
   ALD→VAL trade and no furniture/housing operations to demand
   VAL→ALD lumber/metal. 10 of the 46 sites show partial progress
   (early progress before tools ran out); the rest sit at 0.

Consequence for the acceptance criteria: criteria 2 (volumes per good
per direction) and 5 (at least one flow reversing on a spread flip)
cannot be met in a 75-day run under the current economy — no
legitimate supply shock (E1/E2) within the design's rules creates a
company importer or a tools replenishment path, and thresholds were
not lowered nor outcomes scripted to manufacture volume. This is a
parent decision point, not a builder tuning: fix the tools trap,
specify the §5.3 cross-border distributor rule (see Decisions.md),
or extend the acceptance window past Aldenmark's industrialisation.
The border core itself — crossings, customs, tariffs, FX, permits,
settlement identities — is implemented, tested (17 border tests), and
validated (joint validate passed, gaps []); it simply never engages
because no trade candidate ever clears the scan.
