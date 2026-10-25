# Validation

- Passed: True
- Gaps: 0

## Gaps

- none

## Checks

- vehicles: manufactured 55 - scrapped 0 = live 55
- passengers: generated 8783.4 = delivered 7773.5 + in transit 121.6 + queued 888.3
- goods: generated 1753.2 = delivered 1536.2 + in transit 25.6 + queued 191.5
- personal: generated 2629.9 = delivered 1122.0 + in transit 30.8 + queued 1477.1
- cash ledgers reconcile: manufacturers, operators, private pools, fuel fund, road fund, supplier
- roads: 10 segments, condition in [0, 1]
- in-transit vehicles excluded from present capacity by construction (present_vehicles filters location)
- labour wiring Ironbridge: wired pool 4985, demo supply 4981
- labour wiring Lakeside: wired pool 3682, demo supply 3679
- labour wiring Harrowfield: wired pool 2380, demo supply 2376
- school intakes recorded: 17
- settlement companies promoted: 6, registry lookups 640/640
