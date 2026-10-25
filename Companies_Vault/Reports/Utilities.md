# Utilities and Waste Hauling

## Utilities (water, sewage, garbage)

- Ironbridge water (operating, formed day 20, ownership public, price multiplier 1.00): delivered today 150.0 vs demand 155.0, delivered total 7652.0, demand total 7695.0, billed total $3,826.00, company cash $1,815.55
- Ironbridge sewage (operating, formed day 20, ownership public, price multiplier 1.00): delivered today 100.0 vs demand 113.5, delivered total 5497.5, demand total 5827.5, billed total $2,199.00, company cash $900.18
- Ironbridge garbage (operating, formed day 20, ownership public, price multiplier 1.00): delivered today 70.5 vs demand 70.5, delivered total 3628.5, demand total 3628.5, billed total $1,814.25, company cash $685.59
- Lakeside water (operating, formed day 53, ownership private, privatised day 53, price multiplier 1.20): delivered today 114.0 vs demand 114.0, delivered total 2194.0, demand total 2194.0, billed total $1,316.40, company cash $731.53
- Lakeside sewage (operating, formed day 53, ownership private, privatised day 53, price multiplier 1.20): delivered today 84.0 vs demand 84.0, delivered total 1691.0, demand total 1691.0, billed total $811.68, company cash $349.62
- Lakeside garbage (operating, formed day 53, ownership private, privatised day 53, price multiplier 1.20): delivered today 52.2 vs demand 52.2, delivered total 1054.2, demand total 1054.2, billed total $632.52, company cash $208.08
- Harrowfield water (operating, formed day 58, ownership private, privatised day 58, price multiplier 1.20): delivered today 87.0 vs demand 87.0, delivered total 1335.0, demand total 1335.0, billed total $801.00, company cash $407.46
- Harrowfield sewage (operating, formed day 58, ownership private, privatised day 58, price multiplier 1.20): delivered today 61.5 vs demand 61.5, delivered total 973.5, demand total 973.5, billed total $467.28, company cash $143.82
- Harrowfield garbage (operating, formed day 58, ownership private, privatised day 58, price multiplier 1.20): delivered today 38.1 vs demand 38.1, delivered total 604.5, demand total 604.5, billed total $362.70, company cash $61.20

Utilities default to public-leaning (town government-owned or government-chartered; town government funded their premises). A government policy change via faction influence (NOT voting) can convert a utility to private operation (billing price x1.20); corruption as a mechanism is NOT modelled in this build, and the privatisation trigger (faction influence >= 0.80 + town trust < 0.40) is a policy-pressure factor, not a corruption model.  A full corruption model is next-milestone work.

## Shortfall effects

- Water factors by town (applied next day via the grid hook): {'Ironbridge': 0.9838709677419355, 'Lakeside': 1.0, 'Harrowfield': 1.0}
- Utility grievance overlay by town: {'Ironbridge': 0.06042094299833501, 'Lakeside': 0.0, 'Harrowfield': 0.0}
- Health-demand multipliers by town (sewage shortfall): {'Ironbridge': 1.0594713656387664, 'Lakeside': 1.0, 'Harrowfield': 1.0}

## Waste hauling, by stream (generalised mechanism)

- construction: generated 746.1, hauled 746.1
- demolition: generated 787.6, hauled 670.0
- industrial: generated 372.6, hauled 344.6
- household_overflow: generated 0.0, hauled 0.0

## Waste hauling, by town (unhauled stocks at end)

- Ironbridge: site refuse 0.0, site pool 0.0, demolition 117.6, industrial 28.0, household overflow 0.0, disposal 974.4
- Lakeside: site refuse 0.0, site pool 0.0, demolition 0.0, industrial 0.0, household overflow 0.0, disposal 409.3
- Harrowfield: site refuse 0.0, site pool 0.0, demolition 0.0, industrial 0.0, household overflow 0.0, disposal 377.1

## Waste haulers

- Ironbridge (operating, formed day 13): hauled total 586.7 units, revenue $1,173.31
- Lakeside (operating, formed day 44): hauled total 289.4 units, revenue $578.88
- Harrowfield (operating, formed day 46): hauled total 274.7 units, revenue $549.41
- Ironbridge (operating, formed day 54): hauled total 205.0 units, revenue $409.98
- Lakeside (operating, formed day 54): hauled total 74.8 units, revenue $149.64
- Harrowfield (operating, formed day 54): hauled total 75.5 units, revenue $151.10
- Ironbridge (operating, formed day 55): hauled total 167.8 units, revenue $335.51
- Lakeside (operating, formed day 55): hauled total 45.0 units, revenue $90.00
- Harrowfield (closed, formed day 55): hauled total 26.8 units, revenue $53.64
- Ironbridge (operating, formed day 74): hauled total 15.0 units, revenue $30.00

## Refuse-stall proof

- Stall entries in the backbone timeline: 335, distinct sites stalled by refuse: 72 (site-level and town demolition-level blocks both fired).
- Companies-layer refuse-stalled site records: 335.
