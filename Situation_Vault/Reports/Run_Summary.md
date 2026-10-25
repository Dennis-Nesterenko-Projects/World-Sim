# Run Summary — 30-day situation report

- Run: 30 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied.
- No other event, incident, outbreak, opening, or outcome was scripted for a specific entity.

## Situation proof

- Daily files: 30 (Reports/Days/Day_001.md … Day_030.md)
- Situation.md: day-by-day, town-by-town, system-by-system narrative
- Operations: 12, construction investment capital $11,490.75, academia stage 1 (graduates 0)
- Population: 27,007.6 (births 27.0, deaths 19.4)
- Integrated labour allocated 1,603.2 of supply 12,091.2, shortage 0.0
- Integrated deaths register all-cause 19.4
- Fire damage: 1,530.0, applied 0.0133
- Health cases 340.6, hospitalisations 39.4, recovered 260.9
- Schools operating 8.0, graduates 0.0 (0 in 30 days: first primary graduation is day 33 in 75-day runs)
- Pensioners 3,797.1, unemployment claimants active 0.0 (0 in 30 days: first claim is day 56 in 75-day runs)
- Settlements operating 1 (Northfield does not form in 30 days: it forms day 36–38 in 75-day runs)
- Government debt issued $0.00 (0 in 30 days: first borrowing is day 44 in 75-day runs)

## Construction vs 75-day integration run

- Construction end state: 12 operations, construction investment capital $11,490.75, academia stage 1 (graduates 0).
- Integration run (comparison, 75 days): 140 operations, capital $44,059.00, stage 4, graduates 160.
- CAVEAT: a 30-day run is NOT directly comparable to a 75-day run; lower operations/capital here are a run-length difference, not a claimed improvement or regression, and late-run systems listed above are absent for window reasons, not as regressions.

## Honest caveats

- Layer ledgers are never added to backbone totals, except for the one bounded fire -> housing condition write from integration.
- Money and debt transfers into family books and backbone treasuries stay ledger-only (see Situation.md, Integration itself).
- Deaths are attributed within the all-cause register, never added.
- Graduates do NOT write into the trades ledger students path.
- Pollution -> disease risk is a ledger index, not a case write.
- Settlement grievance is a proxy index, not a backbone read.
- Any system, town, or outcome that did not occur in 30 days is proved in tests or by reference to its 75-day run, and reported as a zero or as absent in Situation.md, not filled.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or individual names.
