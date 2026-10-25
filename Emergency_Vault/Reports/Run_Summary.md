# Run Summary — Emergency services

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No fire, accident, rescue, or station opening was scripted for a specific entity.

## Emergency proof

- Stations: 15 formed; operating at end: 15; first stations: { ambulance Harrowfield day 3, ambulance Ironbridge day 3, ambulance Lakeside day 3, ambulance Northfield County New Town 2 day 38, ambulance Southport County New Town 1 day 20, fire Harrowfield day 3, fire Ironbridge day 3, fire Lakeside day 3, fire Northfield County New Town 2 day 38, fire Southport County New Town 1 day 20, rescue Harrowfield day 3, rescue Ironbridge day 3, rescue Lakeside day 3, rescue Northfield County New Town 2 day 38, rescue Southport County New Town 1 day 20 }
- Staff at end: 172 (trained 172)
- Incidents: 371 total, by kind {'medical': 140, 'fire': 76, 'rescue': 55, 'accident': 100}, by town {'Ironbridge': 80, 'Harrowfield': 89, 'Lakeside': 87, 'Southport County New Town 1': 67, 'Northfield County New Town 2': 48}, by outcome {'failed_overwhelmed': 151, 'treated': 87, 'cleared': 67, 'rescued': 24, 'contained': 42}
- First incident by kind: {'medical': 1, 'fire': 1, 'rescue': 2, 'accident': 3}
- Queued at end: 0; avg response 1.33h
- Fire damage: 5110.0 (prevented 2520.0); fire history records: 76
- Medical treated: 87; layer deaths: 42
- Accident delay: 913.5h
- Rescued persons: 35; failed rescue persons: 90

## Construction vs wiring run

- Construction end state: 140 operations, construction investment capital $44,145.84, academia stage 4 (graduates 160).
- Wiring run (comparison, day-75 checkpoint): 140 operations, stage 4.

## Honest caveats

- Station cash, supply stocks, vehicle counts, and incident outcomes are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- Fire damage is a layer ledger, not a backbone housing-stock write-down; wiring it into backbone housing is a future hook.
- Layer medical deaths are abstract and must never be summed with backbone demographics deaths.
- Fire history is created here but NOT priced as insurance; pricing would be an insurance-layer decision.
- Any station, incident type, or outcome that did not occur in the run is proved in tests only and reported as a zero in Emergency.md, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or station names.
