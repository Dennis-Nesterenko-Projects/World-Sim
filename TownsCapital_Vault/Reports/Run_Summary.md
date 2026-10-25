# Run Summary — Towns + capital

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- Expansion mode run: population_growth; growth threshold demographics total >= 27,005 and births > deaths; no total cap on settlements, one candidate at a time.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No specific town's formation, charter approval, or capital event was scripted for a specific entity.

## Towns formed

- Northfield County New Town 1: trigger population_growth, formed day 29, county Northfield County, charter state state_central_province (score 0.62), population 936.0, housing 234 units, gov treasury $3,941.33, enterprises 3 operating, counties promoted 0
- Northfield County New Town 2: trigger population_growth, formed day 38, county Northfield County, charter state state_central_province (score 0.63), population 828.0, housing 207 units, gov treasury $3,764.55, enterprises 3 operating, counties promoted 0
- Northfield County New Town 3: trigger population_growth, formed day 47, county Northfield County, charter state state_central_province (score 0.63), population 718.0, housing 180 units, gov treasury $3,589.13, enterprises 3 operating, counties promoted 0
- Northfield County New Town 4: trigger population_growth, formed day 56, county Northfield County, charter state state_central_province (score 0.64), population 607.6, housing 152 units, gov treasury $4,016.57, enterprises 2 operating, counties promoted 0
- Northfield County New Town 5: trigger population_growth, formed day 65, county Northfield County, charter state state_central_province (score 0.64), population 496.0, housing 124 units, gov treasury $4,280.55, enterprises 1 operating, counties promoted 0
- Northfield County New Town 6: trigger population_growth, formed day 74, county Northfield County, charter state state_central_province (score 0.65), population 319.1, housing 110 units, gov treasury $4,389.95, enterprises 0 operating, counties promoted 0
- Candidate in progress: Northfield County New Town 7 (trigger population_growth, status charter)
- Total operating towns: 6 (growth-triggered 6, pressure-triggered 0); counties promoted: 0 (threshold unchanged at 2,000).
- Expansion-ledger population: 27000.0 (origin-remaining + settlements = 27,000, validated); demographics total: 27018.8 (separate growing ledger, never summed with the expansion ledger).

## Capital

- Capital city: Ironbridge, designated day 1, seat of Government of Valdris, holder Chancellor Elena Voss.
- Capital staff (aggregate): 12; capital fund balance: $6,500.00 (seed $5,000.00 + allocations $3,750.00 - spending $2,250.00).
- Capital effect: designation + budget + reporting layer only; no backbone write is claimed.

## Construction vs missing-gaps run

- Construction end state: 140 operations, construction investment capital $41,556.75, academia stage 4 (graduates 160).
- Missing-gaps run (comparison): 140 operations, capital $44,059.00, stage 4, graduates 160.

## Honest caveats

- The capital fund and staff claim are layer ledgers, seeded as documented primitives, never added to backbone totals; backbone ledgers are never mutated by this layer (except the integration layer's bounded fire -> housing write, which runs underneath and is not new here).
- Capital staff are NOT subtracted from backbone construction labour ledgers, and the wrapped integration labour allocation does not include capital staff.
- Any system, town, or outcome that did not occur in the run is proved in tests only and reported as a zero in TownsCapital.md, not filled.
- Any system listed as not reaching a new town is a remaining gap, not filled by assertion.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or individual names.
