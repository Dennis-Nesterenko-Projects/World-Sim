# Run Summary — Environment, climate, and ecology

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No season change, drought, flood, pollution event, or ecological outcome was scripted for a specific entity; weather follows the documented cycle and thresholds.

## Environment proof

- Seasons seen: Spring only (days 1-75); Summer, Autumn, and Winter did not occur in this run (proved in tests only).
- Weather totals: rain 217 days, storm 29, flood 17, drought 55 days (11 episodes)
- Weather by town: { Harrowfield: rain 51, storm 7, flood 4, drought 19, Ironbridge: rain 48, storm 6, flood 3, drought 11, Lakeside: rain 47, storm 6, flood 1, drought 20, Northfield County New Town 2: rain 30, storm 7, flood 6, drought 2, Southport County New Town 1: rain 41, storm 3, flood 3, drought 3 }
- Pollution: avg 10.02, max 28.63; health factor max 1.072
- Resources: water 31,317, timber 25,480, soil 40,160
- Binding effects: utility multiplier max 1.371, construction multiplier max 1.047, timber-scarce days 25
- Ecology: forest 3,269.9, farmland 2,785.4, water_body 2,181.1, wildlife 2,011.3; collapsed: forest 0, farmland 0, water_body 0, wildlife 0
- Backbone starved-days total (read-only): 0

## Construction vs safety-net run

- Construction end state: 140 operations, construction investment capital $44,145.84, academia stage 4 (graduates 160).
- Safety-net run (comparison): 140 operations, stage 4.

## Honest caveats

- Climate, weather, ecology, pollution, and resource stocks are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- Only Spring occurs in a 75-day run; Summer, Autumn, and Winter are proved in tests only (season function), not from run data.
- No ecosystem collapsed in the run (collapsed counts 0); collapse is proved in tests only, with an injected low stock and high pollution.
- The health factor is a layer outcome, NOT written into health disease counts; disease deaths are never double-counted with it.
- Settlement pollution falls to 0.0 in the run: with no backbone operations and a small population, rain washout and decay exceed additions every day.  That is a run outcome, not a floor.
- Any weather type, season, or outcome that did not occur in the run is proved in tests only and reported as a zero in Environment.md, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or ecosystem/species names.
