# Run Summary — Age cohorts and demographics

- Run: 75 days, seed 20261024, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.
- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.
- No birth, ageing event, retirement, death, or succession was scripted for a specific entity.

## Demographic proof

- Population at end: 27,019 (27,000 + births 67.5 - deaths 48.7).
- Births: 67.5; deaths: 48.7; retirements (older_working -> elderly): 78.6.
- Labour supply (working-age, participation-weighted): 12,084.
- Ageing-death successions in run: 0 (mechanism proved in tests; the run never queues one).
- Successions by trigger: ageing_death 0, headship_term 0, home_company_closed 0, court_role_removal 0, other 0.
## Cohorts by town at end

- Fenley: children 2,474, young_working 2,696, prime_working 2,927, older_working 1,570, elderly 1,593; total 11,261; working-age 7,193; labour supply 5,036; dependency 0.565; elderly share 0.141; child share 0.220; health factor 1.003; school demand 2,474; births 29.1; deaths 21.0; retirements 33.9
- Wenland: children 1,834, young_working 1,998, prime_working 2,170, older_working 1,164, elderly 1,181; total 8,347; working-age 5,332; labour supply 3,733; dependency 0.565; elderly share 0.141; child share 0.220; health factor 1.003; school demand 1,834; births 21.7; deaths 15.7; retirements 25.3
- Corshire: children 1,194, young_working 1,301, prime_working 1,413, older_working 758, elderly 769; total 5,434; working-age 3,471; labour supply 2,430; dependency 0.565; elderly share 0.141; child share 0.220; health factor 1.003; school demand 1,194; births 14.4; deaths 10.4; retirements 16.7
- Settlement Brenford County New Town 1: children 241, young_working 262, prime_working 285, older_working 153, elderly 155; total 1,096; working-age 700; labour supply 490; dependency 0.565; elderly share 0.141; child share 0.220; health factor 1.003; school demand 241; births 1.5; deaths 1.1; retirements 1.7
- Settlement Thornwick County New Town 2: children 193, young_working 211, prime_working 229, older_working 123, elderly 125; total 880; working-age 562; labour supply 394; dependency 0.565; elderly share 0.141; child share 0.220; health factor 1.003; school demand 193; births 0.9; deaths 0.6; retirements 1.0

## Construction vs reporting run

- Construction end state: 176 operations, construction investment capital $6,329.69, academia stage 4 (graduates 240).
- Reporting run (comparison): 137 operations, stage 4, capital $39,520.14, graduates 160.

## Honest caveats

- A 75-day run is ~0.21 sim years, not a lifetime; long-horizon ageing is proved in tests, not claimed from this run.
- Ageing-death succession is proved in tests only; the run count is reported above, not filled.
- Labour supply is reported, not wired into backbone labour-pool ledgers; school-age demand is reported, not wired into trade-school intake.
- Health demand factor movement in this run is small, because the elderly share moves little in 75 days; it is reported exactly, not inflated.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or town names.
