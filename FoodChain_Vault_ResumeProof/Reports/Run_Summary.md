# Food-chain run summary (D8 step 11a)

Standard evidence run: 75 days, seed 20261024, day-22 Ironbridge
coal seam thinning 300 -> 100 (the single labelled scenario event,
as in the transport-leg baseline). Chain: FoodChainWorld over
TransportLegWorld over MarketWorld over BailPrisonWorld.

## Headline figures

- Operations: 185 (transport-leg doc baseline 148)
- Construction capital: $10,327.49 (doc baseline $35,173.53)
- Demographics: 27018.792938123803 (doc baseline 27018.79)
- Settlements operating/population: 1.0/964.0 (doc baseline 1/964.0)
- Bail set/posted: 51.0/18.0 (doc baseline 44/14)
- Prison register/security: 9.0 = 9.0 (doc baseline 4 = 4)
- Validation: passed=True, gaps=[]

## Grain potentials (measured, not assumed)


- Ironbridge: grain potential 30 (per-farm capacity ceiling)
- Lakeside: grain potential 400 (per-farm capacity ceiling)
- Harrowfield: grain potential 200 (per-farm capacity ceiling)

## Food figures (day 75)

- Farms operating: 14, farm capacity: 212.0
- Food operations: 8, food capacity: 89.7
- Grain stock: 262.0; grain produced: 1122.2, consumed: 819.5, spoiled: 40.7, throttled: 0.0
- Food stock: -0.0; food produced: 819.5
- Household consumption: 29724.4; institution consumption: 377.2
- Distributor buys (physical): -0.0, unbacked: 0.0, sales: 0.0, spoiled: 0.0
- Food spoiled (town stocks): 3117.9; food throttled: 0.0
- Settlement transfers out: 15.3, in: 15.3
- Hungry today: 27507.8; hungry cum: 1760091.6; hunger days: 242; unmet: 176009.2
- Labour lost cum: 176009.2; idle wages: $328.86
- Processor closures (grain starvation): 2

## Processor closures


- Day 71: Lakeside Grain-to-Food Works #3 in Lakeside (grain-starved: zero output for 3 days with a farm operating in Lakeside)
- Day 72: Ironbridge Grain-to-Food Works #3 in Ironbridge (grain-starved: zero output for 3 days with a farm operating in Ironbridge)

## What the run did NOT show (stated, not hidden)

- No seasonal claim: the 75-day run covers Spring only; season
  factors are flat 1.0 in v1 (D-F13).
- See Town_Tables.md for the per-town trajectories, Farm_Register.md
  for every farm's demand evidence, and Decisions.md for every
  deviation from the design.
