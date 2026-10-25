# Validation

- Passed: True
- Gaps: 0

## Gaps

- none

## Checks

- vehicles: manufactured 55 - scrapped 0 = live 55
- passengers: generated 6989.4 = delivered 6317.8 + in transit 223.4 + queued 448.2
- goods: generated 1395.1 = delivered 1247.2 + in transit 45.8 + queued 102.0
- personal: generated 2092.7 = delivered 828.5 + in transit 20.7 + queued 1243.5
- cash ledgers reconcile: manufacturers, operators, private pools, fuel fund, road fund, supplier
- roads: 10 segments, condition in [0, 1]
- in-transit vehicles excluded from present capacity by construction (present_vehicles filters location)
