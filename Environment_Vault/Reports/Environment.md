# Environment

Climate, weather, ecology, pollution, and resource stocks are this layer's ledgers, never backbone totals.  Backbone operations are read, never written; demographics cohorts are read, never written; health disease counts are read, never written.  The health factor is a layer outcome, NOT written into health disease counts.

## Calendar

- Sim calendar: week 7d, month 30d, quarter 90d, year 360d; seasons are 90-day blocks (Spring 1-90, Summer 91-180, Autumn 181-270, Winter 271-360).
- Seasons seen in this 75-day run: Spring only (days 1-75); Summer, Autumn, and Winter did not occur and are proved in tests only.

## Weather by town

- Ironbridge: rain 48 days, storm 6, flood 3, drought 11 days (1 episodes), temperature at end 11.8C, pollution 28.6, utility x1.371, construction x1.047, health factor 1.072
- Lakeside: rain 47 days, storm 6, flood 1, drought 20 days (3 episodes), temperature at end 10.4C, pollution 11.9, utility x1.352, construction x1.000, health factor 1.030
- Harrowfield: rain 51 days, storm 7, flood 4, drought 19 days (3 episodes), temperature at end 9.6C, pollution 9.6, utility x1.000, construction x1.000, health factor 1.024
- Southport County New Town 1: rain 41 days, storm 3, flood 3, drought 3 days (2 episodes), temperature at end 8.9C, pollution 0.0, utility x1.000, construction x1.000, health factor 1.000
- Northfield County New Town 2: rain 30 days, storm 7, flood 6, drought 2 days (2 episodes), temperature at end 10.1C, pollution 0.0, utility x1.000, construction x1.000, health factor 1.000

## Totals and binding effects

- Weather totals: rain 217 days, storm 29, flood 17, drought 55 days (11 episodes)
- Pollution: avg 10.02, max 28.63; health factor max 1.072
- Resources: water 31,317, timber 25,480, soil 40,160; utility multiplier max 1.371, construction multiplier max 1.047; timber-scarce days 25
- Ecology: forest 3,269.9, farmland 2,785.4, water_body 2,181.1, wildlife 2,011.3; collapsed: forest 0, farmland 0, water_body 0, wildlife 0
- Backbone starved-days total (read-only): 0
- Water scarcity binds in-run: the largest towns' water stocks fall below one unit per resident, so their utility multipliers rise above 1.0 (see per-town rows above).
- Timber scarcity binds in-run: Ironbridge timber falls below the 5,000 comfortable stock, so its construction multiplier rises above 1.0 on timber-scarce days.
- Pollution binds in-run: the health factor rises with pollution, and ecology stocks lose a pollution term daily.
