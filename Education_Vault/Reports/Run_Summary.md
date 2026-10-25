# Run Summary — Education system

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No school opening, class intake, graduation, or student outcome was scripted for a specific entity.

## Education proof

- Schools: 10 formed; operating at end: 10; first schools: {('Ironbridge', 'primary'): 3, ('Ironbridge', 'secondary'): 3, ('Lakeside', 'primary'): 3, ('Lakeside', 'secondary'): 3, ('Harrowfield', 'primary'): 3, ('Harrowfield', 'secondary'): 3, ('Southport County New Town 1', 'primary'): 20, ('Southport County New Town 1', 'secondary'): 20, ('Northfield County New Town 2', 'primary'): 38, ('Northfield County New Town 2', 'secondary'): 38}
- Capacity: 5101; enrolled: 5101 (cum 13544); graduates: 8443; skill index: 0.775
- Teachers at end: 218 (graduates 218); support 107
- Unplaced today: 835; unplaced-days cum: 64671
- Skill index by town: {'Harrowfield': 0.822, 'Ironbridge': 0.74, 'Lakeside': 0.786, 'Northfield County New Town 2': 0.915, 'Southport County New Town 1': 0.891}
- Trade feed (measured, NOT injected): 6545.4
- First graduations: {('Ironbridge', 'primary'): 33, ('Lakeside', 'primary'): 33, ('Harrowfield', 'primary'): 33, ('Ironbridge', 'secondary'): 48, ('Lakeside', 'secondary'): 48, ('Harrowfield', 'secondary'): 48, ('Southport County New Town 1', 'primary'): 50, ('Southport County New Town 1', 'secondary'): 65, ('Northfield County New Town 2', 'primary'): 68}

## Construction vs health run

- Construction end state: 140 operations, construction investment capital $44,145.84, academia stage 4 (graduates 160).
- Health run (comparison): 140 operations, stage 4.

## Honest caveats

- School cash, supply stocks, enrolment, graduations, and skill points are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- The child cohort is a demand index only, never subtracted by this layer; school graduates are NOT injected into the trade-school ledger students path or any backbone graduate pool.
- Programme lengths (primary 30 days, secondary 45 days) are compressed sim terms, not real school years, so graduations occur inside a 75-day run.
- Any school, band, or outcome that did not occur in the run is proved in tests only and reported as a zero in Education.md, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or school names.
