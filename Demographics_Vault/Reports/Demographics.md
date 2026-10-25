# Demographics

Cohorts: children 0-17, young_working 18-34, prime_working 35-54, older_working 55-64, elderly 65+; sim year 360 days; births 12/1,000/year; mortality children 0.002, young 0.001, prime 0.002, older 0.008, elderly 0.045 per year; participation young 0.65, prime 0.80, older 0.60.

## Effects: wired vs measured

- WIRED — health demand: elderly share moves health_services demand via the services hook (factor 1 + 2.0 * (elderly share - 0.14), clamped [0.80, 1.50]), set after each step for the next backbone day.
- WIRED (mechanism, tests only in run) — ageing-death succession: trigger_ageing_death(town) queues a succession consumed by the families layer; the run never queues one from aggregate deaths.
- MEASURED — labour supply (working-age only, participation-weighted) and dependency ratio, per town, start vs end.  This does NOT overwrite the backbone labour-pool ledgers.
- MEASURED — school-age demand index (one place per child).  Not wired into trade-school intake, which draws from the backbone non-labour ledger; wiring a second intake source would double-count students.

## Cohorts at end of run

- Ironbridge: children 2,474, young_working 2,696, prime_working 2,927, older_working 1,570, elderly 1,593; total 11,261; working-age 7,193; labour supply 5,036; dependency 0.565; elderly share 0.141; child share 0.220; health factor 1.003; school demand 2,474; births 29.1; deaths 21.0; retirements 33.9; labour change vs day 0: -340; dependency change vs day 0: +0.003
- Lakeside: children 1,834, young_working 1,998, prime_working 2,170, older_working 1,164, elderly 1,181; total 8,347; working-age 5,332; labour supply 3,733; dependency 0.565; elderly share 0.141; child share 0.220; health factor 1.003; school demand 1,834; births 21.7; deaths 15.7; retirements 25.3; labour change vs day 0: -299; dependency change vs day 0: +0.003
- Harrowfield: children 1,194, young_working 1,301, prime_working 1,413, older_working 758, elderly 769; total 5,434; working-age 3,471; labour supply 2,430; dependency 0.565; elderly share 0.141; child share 0.220; health factor 1.003; school demand 1,194; births 14.4; deaths 10.4; retirements 16.7; labour change vs day 0: -258; dependency change vs day 0: +0.003
- Settlement Northfield County New Town 2: children 194, young_working 211, prime_working 229, older_working 123, elderly 124; total 880; working-age 563; labour supply 394; dependency 0.564; elderly share 0.141; child share 0.220; health factor 1.002; school demand 194; births 0.9; deaths 0.6; retirements 1.0
- Settlement Southport County New Town 1: children 241, young_working 263, prime_working 285, older_working 153, elderly 155; total 1,096; working-age 701; labour supply 491; dependency 0.565; elderly share 0.141; child share 0.220; health factor 1.002; school demand 241; births 1.5; deaths 1.1; retirements 1.7

## Successions by trigger

- ageing_death: 0
- headship_term: 18
- home_company_closed: 0
- court_role_removal: 0
- other: 0

## Caveats

- A 75-day run is ~0.21 sim years, not a lifetime; long-horizon ageing is proved in tests with the pure cohort engine.
- Ageing-death successions in this run are expected to be 0 (the run never queues one); the mechanism is proved in tests.
- Migration is rescaled proportionally across cohorts (backbone migrants are aggregate, not by age).
- Cohort counts are floats; fractional daily flows are real, not rounded to whole persons.
- Settlement cohorts are aggregate, not named individuals; no family move to a settlement is claimed.
