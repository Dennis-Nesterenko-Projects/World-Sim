# Utilities and Waste Hauling

## Utilities (water, sewage, garbage)

- Ironbridge water (operating, formed day 20): delivered today 150.0 vs demand 193.0, delivered total 7664.0, demand total 8073.0, billed total $3,832.00, company cash $2,431.39
- Ironbridge sewage (operating, formed day 20): delivered today 100.0 vs demand 132.5, delivered total 5497.5, demand total 6016.5, billed total $2,199.00, company cash $1,130.38
- Ironbridge garbage (operating, formed day 20): delivered today 75.0 vs demand 81.9, delivered total 3701.7, demand total 3741.9, billed total $1,850.85, company cash $910.04
- Lakeside water (operating, formed day 53): delivered today 123.0 vs demand 123.0, delivered total 2368.0, demand total 2368.0, billed total $1,184.00, company cash $788.91
- Lakeside sewage (operating, formed day 53): delivered today 88.5 vs demand 88.5, delivered total 1778.0, demand total 1778.0, billed total $711.20, company cash $358.72
- Lakeside garbage (operating, formed day 53): delivered today 54.9 vs demand 54.9, delivered total 1106.4, demand total 1106.4, billed total $553.20, company cash $208.62
- Harrowfield water (operating, formed day 58): delivered today 97.0 vs demand 97.0, delivered total 1414.0, demand total 1414.0, billed total $707.00, company cash $426.76
- Harrowfield sewage (operating, formed day 58): delivered today 66.5 vs demand 66.5, delivered total 1013.0, demand total 1013.0, billed total $405.20, company cash $140.05
- Harrowfield garbage (operating, formed day 58): delivered today 41.1 vs demand 41.1, delivered total 628.2, demand total 628.2, billed total $314.10, company cash $53.50

## Shortfall effects

- Water factors by town (applied next day via the grid hook): {'Ironbridge': 0.8886010362694301, 'Lakeside': 1.0, 'Harrowfield': 1.0}
- Utility grievance overlay by town: {'Ironbridge': 0.09732153503671315, 'Lakeside': 0.0, 'Harrowfield': 0.0}
- Health-demand multipliers by town (sewage shortfall): {'Ironbridge': 1.1226415094339623, 'Lakeside': 1.0, 'Harrowfield': 1.0}

## Waste hauling, by stream (generalised mechanism)

- construction: generated 1056.9, hauled 1056.9
- demolition: generated 534.8, hauled 534.8
- industrial: generated 498.8, hauled 472.8
- household_overflow: generated 40.2, hauled 15.0

## Waste hauling, by town (unhauled stocks at end)

- Ironbridge: site refuse 0.0, site pool 0.0, demolition 0.0, industrial 26.0, household overflow 25.2, disposal 1125.4
- Lakeside: site refuse 0.0, site pool 0.0, demolition 0.0, industrial 0.0, household overflow 0.0, disposal 519.7
- Harrowfield: site refuse 0.0, site pool 0.0, demolition 0.0, industrial 0.0, household overflow 0.0, disposal 434.3

## Waste haulers

- Ironbridge (operating, formed day 13): hauled total 616.0 units, revenue $1,232.09
- Lakeside (operating, formed day 44): hauled total 380.4 units, revenue $760.84
- Harrowfield (operating, formed day 46): hauled total 312.9 units, revenue $625.76
- Ironbridge (operating, formed day 54): hauled total 279.8 units, revenue $559.67
- Lakeside (operating, formed day 54): hauled total 94.3 units, revenue $188.60
- Harrowfield (operating, formed day 54): hauled total 94.6 units, revenue $189.17
- Ironbridge (operating, formed day 55): hauled total 229.6 units, revenue $459.12
- Lakeside (operating, formed day 55): hauled total 45.0 units, revenue $90.00
- Harrowfield (closed, formed day 55): hauled total 26.8 units, revenue $53.64

## Refuse-stall proof

- Stall entries in the backbone timeline: 263, distinct sites stalled by refuse: 63 (site-level and town demolition-level blocks both fired).
- Companies-layer refuse-stalled site records: 263.
