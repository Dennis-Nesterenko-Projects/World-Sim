# Vehicles

This layer is SEPARATE from the backbone transport layer: its vehicles, passengers, goods, fuel, and roads are this layer's ledgers, seeded as documented primitives, and are never added to a backbone total.  Backbone transport companies keep their own fleet-sum fleets and cash.  Layer totals and backbone transport totals overlap by design (both move people and goods between the same towns) and must NEVER be summed.

## Vehicles by spec (live)

- bus: 36
- car: 19

## Vehicles by location (live)

- Harrowfield: 1
- Ironbridge: 11
- Lakeside: 2
- Southport County New Town 1: 3
- in_transit: 38

## Manufacturers

- Harrowfield: operating, formed day 3, builds 14, cash $2,265.40
- Ironbridge: operating, formed day 3, builds 15, cash $2,411.40
- Lakeside: operating, formed day 3, builds 15, cash $2,411.40
- Northfield County New Town 2: operating, formed day 38, builds 6, cash $1,415.00
- Southport County New Town 1: operating, formed day 20, builds 5, cash $1,089.00

## Operators

- Harrowfield: operating, formed day 7, revenue $10,871.94, cash $6,850.65
- Ironbridge: operating, formed day 6, revenue $12,834.15, cash $8,360.18
- Lakeside: operating, formed day 6, revenue $11,200.27, cash $7,748.71
- Northfield County New Town 2: operating, formed day 69, revenue $385.81, cash $31.52

## Private pools

- Harrowfield: 3 vehicles, cash $-368.00 (contributions $50.00)
- Ironbridge: 3 vehicles, cash $-487.42 (contributions $50.00)
- Lakeside: 3 vehicles, cash $-337.70 (contributions $50.00)
- Northfield County New Town 2: 5 vehicles, cash $-557.70 (contributions $50.00)
- Southport County New Town 1: 5 vehicles, cash $-612.64 (contributions $50.00)

## Drivers

- Ironbridge: licensed available 6, in training 0
- Lakeside: licensed available 0, in training 0
- Harrowfield: licensed available 1, in training 0
- Southport County New Town 1: licensed available 3, in training 0
- Northfield County New Town 2: licensed available 2, in training 0

## Fuel

- Ironbridge: stock 150.7 units, shortage days 45
- Lakeside: stock 915.0 units, shortage days 0
- Harrowfield: stock 765.8 units, shortage days 0
- Southport County New Town 1: stock 1516.4 units, shortage days 0
- Northfield County New Town 2: stock 1343.4 units, shortage days 0

- Fuel consumed total: 7558.7 units; grounded days total: 45

## Roads

- Harrowfield <-> Ironbridge: 180.0 km, condition 0.88, maintenance $80.00
- Harrowfield <-> Lakeside: 90.0 km, condition 0.88, maintenance $60.00
- Harrowfield <-> Northfield County New Town 2: 77.0 km, condition 0.89, maintenance $0.00
- Harrowfield <-> Southport County New Town 1: 88.0 km, condition 0.89, maintenance $20.00
- Ironbridge <-> Lakeside: 120.0 km, condition 0.88, maintenance $100.00
- Ironbridge <-> Northfield County New Town 2: 97.0 km, condition 0.89, maintenance $20.00
- Ironbridge <-> Southport County New Town 1: 62.0 km, condition 0.88, maintenance $40.00
- Lakeside <-> Northfield County New Town 2: 55.0 km, condition 0.87, maintenance $0.00
- Lakeside <-> Southport County New Town 1: 83.0 km, condition 0.86, maintenance $20.00
- Northfield County New Town 2 <-> Southport County New Town 1: 89.2 km, condition 0.90, maintenance $0.00

## Measured interactions

- Present capacity vs fleet: 17 of 55 live vehicles are present in a town at end of run; the rest are in transit and cannot carry in their origin town that day.
- Breakdowns: 31; repairs: 26; out-of-service days: 56
- Resales: 2 totalling $993.01; scrapped: 0
- Road travel-time effect (Ironbridge <-> Harrowfield, van, 180 km): base 3 days at perfect roads, 4 days at condition 0.88 (factor 0.971).
