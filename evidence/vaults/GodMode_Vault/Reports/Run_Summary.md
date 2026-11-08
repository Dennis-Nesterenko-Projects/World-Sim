# Run Summary — God-mode operator interventions

- Run: 75 days, seed 20261024, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.
- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100, plus the documented god-mode interventions below (labelled GOD-MODE, not organic).
- No downstream cascade was scripted for any intervention.

## God-mode proof

- Interventions applied: 5; rejected: 0
- Storm: 3 storm-effect days in Fenley (the iron town storm day 25, severity 0.80, 3 days; other towns 0 storm-effect days)
- Spawned objects: 1, mass 19,250 tonnes, hauling loads 963
- Transfers: 1 totalling $500.00
- Spawned facilities operating at end: 1; operator fund at end: $8,000.00
- Debris by town: {'Fenley': 80.0}

## Audit trail

- Day 25: weather in Fenley: storm severity 0.80 for 3 days; housing condition 0.87 -> 0.83; debris +80.0 tonnes
- Day 30: spawn_object in Fenley: spawned tungsten cube side 10.0m in Fenley: volume 1,000 m3, mass 19,250 tonnes, site 100 m2, hauling demand 963 loads
- Day 35: transfer in Wenland: $500.00 from Wenland General Store (Wenland) to Fenley Iron Ore-to-Iron Ore Works #1 (Fenley); total registry cash unchanged
- Day 40: force_policy in Fenley,Wenland,Corshire: Norshire Province policy env_standard 0.25 -> 0.30 (forced, not faction influence)
- Day 45: spawn_facility in Fenley: spawned warehouse facility in Fenley: staff 8, capacity 40, cost $2,000.00 from operator fund

## Construction vs central bank run

- Construction end state: 176 operations, construction investment capital $6,479.25, academia stage 4 (graduates 240).
- Central bank run (comparison): 137 operations, stage 4, capital $39,207.06, graduates 160.

## Honest caveats

- Weather factors are measured in this layer; the wired backbone effect is the housing-condition channel.
- The spawned cube's hauling demand is reported but no hauling actually moves it in the run; hauling movement is proved in tests.
- Spawned facility staff is a ledger count, not a draw on the backbone labour pool.
- A forced policy change's downstream effect is not claimed as a single-day outcome.
- Validation: passed; gaps: []
- No LLM call, no voting, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or town names in the god-mode API.
