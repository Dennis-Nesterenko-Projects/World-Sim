# Run Summary — Vehicle backbone

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No vehicle purchase, breakdown, sale, manufacture, or road opening was scripted for a specific entity.

## Vehicle proof

- Vehicles manufactured: 55; live at end: 55 (operator 36, private 19); scrapped: 0
- Breakdowns: 31; repairs: 26; out-of-service days: 56
- Resales: 2 totalling $993.01
- Manufacturers: 5 operating; operators: 4 operating; private pools: 5
- Passengers delivered: 6318 (generated 6989, in transit 223); goods delivered: 1247 (generated 1395, in transit 46); personal delivered: 828 (generated 2093)
- Fuel consumed: 7558.7 units; grounded days: 45; fuel shortage days by town: {'Ironbridge': 45, 'Lakeside': 0, 'Harrowfield': 0, 'Southport County New Town 1': 0, 'Northfield County New Town 2': 0}
- Roads: 10 segments

## Construction vs security-forces run

- Construction end state: 137 operations, construction investment capital $39,207.06, academia stage 4 (graduates 160).
- Security-forces run (comparison): 137 operations, stage 4.

## Honest caveats

- This layer is NOT wired into the backbone transport layer: backbone transport companies keep their fleet-sum fleets and cash, and this layer's demand is its own.  Layer totals and backbone transport totals must never be summed.
- Private pools are aggregate households, not named family cash; individual private drivers are NOT claimed.
- Manufacturer materials are a manufacturing ledger, not backbone construction materials.
- Any vehicle element that did not occur in the run is proved in tests only and reported as a zero in Vehicles.md, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or vehicle/owner names.
