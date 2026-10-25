# Communication and Tech Trees

Starting technology: 1995 (landlines, early cell, early internet, satellites already present). Morse -> radio -> cell -> internet -> satellite is the historical ladder, not the starting point; this run progresses FORWARD from 1995.

## Baseline (1995, present at start)

- landline_1995, early_cell_1995, early_internet_1995, satellite_1995

## Telecom infrastructure by town

- Ironbridge (operating, formed day 20): delivered today 204.0 vs demand 204.0, delivered total 8882.0, demand total 8882.0, billed $4,441.00, company cash $2,235.67
- Lakeside (operating, formed day 53): delivered today 136.0 vs demand 136.0, delivered total 2394.0, demand total 2394.0, billed $1,197.00, company cash $646.63
- Harrowfield (operating, formed day 57): delivered today 116.0 vs demand 116.0, delivered total 1758.0, demand total 1758.0, billed $879.00, company cash $455.82

## Tech tiers (general framework)

- Broadband Internet (communication, threshold 10.0): unlocked day 75; effect: delay bonus 1 day; telecom capacity x1.20
- Mobile Internet (communication, threshold 10.0): NOT unlocked, research output 0.5; effect: telecom demand per enterprise +0.5
- Smartphone Mobile (communication, threshold 10.0): NOT unlocked, research output 0.0; effect: telecom capacity x1.10 (further)
- Recycling Efficiency (materials_energy, threshold 8.0): unlocked day 71; effect: 5% of town disposal stock -> lumber/metal

## Information delay

- Delay days by town at end: {'Ironbridge': 0, 'Lakeside': 0, 'Harrowfield': 0}
- Delay formula: clamp(1 - broadband bonus + shortfall penalty, 0, 3); at the 1995 baseline delay is 1 day, after broadband it falls to 0 days for a well-served town.
- Delayed signals delivered in run: 900, still queued: 0.
- Families use DELIVERED signals only for relationship drift, so a worse-connected town genuinely reacts later.

## Communication events

- day 17: telecom premises building in Ironbridge (town government funded)
- day 20: telecom operating in Ironbridge: staff 5, capacity 250 units/day
- day 50: telecom premises building in Lakeside (town government funded)
- day 53: telecom operating in Lakeside: staff 5, capacity 250 units/day
- day 54: telecom premises building in Harrowfield (town government funded)
- day 57: telecom operating in Harrowfield: staff 5, capacity 250 units/day
- day 71: TECH UNLOCKED Recycling Efficiency (materials_energy): 5% of town disposal stock -> lumber/metal
- day 75: TECH UNLOCKED Broadband Internet (communication): delay bonus 1 day; telecom capacity x1.20
