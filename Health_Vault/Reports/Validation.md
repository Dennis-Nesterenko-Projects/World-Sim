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
- labour wiring Ironbridge: wired pool 5040, demo supply 5036
- labour wiring Lakeside: wired pool 3737, demo supply 3733
- labour wiring Harrowfield: wired pool 2434, demo supply 2430
- school intakes recorded: 8
- settlement companies promoted: 6, registry lookups 460/460
- station fire Ironbridge: cash $3,531.60 reconciles (seed $2,000 + allocations $6,000.00 - costs)
- station ambulance Ironbridge: cash $2,854.80 reconciles (seed $1,500 + allocations $5,100.00 - costs)
- station rescue Ironbridge: cash $2,321.25 reconciles (seed $1,200 + allocations $3,750.00 - costs)
- station fire Lakeside: cash $3,522.55 reconciles (seed $2,000 + allocations $4,875.00 - costs)
- station ambulance Lakeside: cash $2,645.60 reconciles (seed $1,500 + allocations $4,200.00 - costs)
- station rescue Lakeside: cash $2,171.78 reconciles (seed $1,200 + allocations $3,187.50 - costs)
- station fire Harrowfield: cash $3,279.65 reconciles (seed $2,000 + allocations $3,750.00 - costs)
- station ambulance Harrowfield: cash $2,549.90 reconciles (seed $1,500 + allocations $3,300.00 - costs)
- station rescue Harrowfield: cash $2,304.60 reconciles (seed $1,200 + allocations $2,625.00 - costs)
- station fire Southport County New Town 1: cash $1,914.80 reconciles (seed $1,000 + allocations $1,508.00 - costs)
- station ambulance Southport County New Town 1: cash $1,647.80 reconciles (seed $800 + allocations $1,508.00 - costs)
- station rescue Southport County New Town 1: cash $1,382.90 reconciles (seed $600 + allocations $1,508.00 - costs)
- station fire Northfield County New Town 2: cash $1,658.00 reconciles (seed $1,000 + allocations $1,040.00 - costs)
- station ambulance Northfield County New Town 2: cash $1,331.00 reconciles (seed $800 + allocations $1,040.00 - costs)
- station rescue Northfield County New Town 2: cash $1,152.10 reconciles (seed $600 + allocations $1,040.00 - costs)
- incidents accounted: 371 total, 0 still queued
- fire history: 76 records for 76 fire incidents
- hospital Ironbridge: cash $10,419.44 reconciles (seed $5,000 + allocations $7,350.00 + fees $263.90 - costs)
- hospital Lakeside: cash $9,913.95 reconciles (seed $5,000 + allocations $6,450.00 + fees $204.48 - costs)
- hospital Harrowfield: cash $9,423.46 reconciles (seed $5,000 + allocations $5,550.00 + fees $180.18 - costs)
- hospital Southport County New Town 1: cash $5,840.13 reconciles (seed $2,500 + allocations $4,060.00 + fees $145.82 - costs)
- hospital Northfield County New Town 2: cash $4,901.66 reconciles (seed $2,500 + allocations $2,800.00 + fees $178.32 - costs)
- disease totals: {'cases': 722.992041094162, 'hospitalisations': 97.27026427498008, 'recovered': 673.350010761397, 'deaths': 14.882268944913227, 'turned_away': 0.0, 'active': 34.75976138785169, 'community': 31.502595764590314, 'hospitalised': 3.2571656232613755}
