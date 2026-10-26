# Run Summary -- Heavy machinery

- Run: 75 days, seed 20261024, mode population_growth, capital Ironbridge, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No specific machine, manufacturer, enterprise, or delivery was scripted for a specific day.

## Backbone end state (for the old-vs-new comparison)

- Operations: 142, construction investment capital $41,408.82, academia stage 4 (graduates 160).
- Settlements operating: 1, settlement population 964.0, migrants total 964.0, candidate in progress 0, counties promoted 0.
- Demographics total: 27018.8; expansion-ledger total: 27000.0 (must be 27,000, separate ledger, never summed with demographics).
- Capital fund: $6,500.00 (staff 12).
- Traits (town mean): fear 0.4692, radicalisation 0.3961.

## Machinery end state

- Eligible enterprises: 132; owner accounts: 143.
- Manufacturers operating: 3 of 3 formed.
- Machines manufactured: 54, delivered: 47, in transit at end: 7, live: 54 (operating 52, broken 2), scrapped: 0, resales: 26 ($8,020.48).
- Deliveries dispatched: cross-town 22, same-town 32.
- By class (live): earthmoving 9, extraction 11, agricultural 2, plant 32.
- Breakdowns: 21, repairs: 19, out-of-service days: 39.
- Haul fund: $3,928.05, supplier cash: $20,498.00, fuel consumed: 351.9 units.

## Honest caveats

- Machinery is a layer ledger: it does NOT write into backbone operation capacity, workforce, or cash, and its machine factor is a layer index only.
- Machinery does NOT reach settlements in-run (backbone operations exist only in the three backbone towns).
- The vehicle delivery leg is NOT done here (named follow-on with the exact blocker in Machinery.md); vespera/vehicles.py is untouched.
- Scrapped machines are expected to be 0 in a 75-day run (scrap bounds are age 1,000 days / condition 0.10); scrap and replacement are proved in unit tests by forced wear, not by waiting.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.
