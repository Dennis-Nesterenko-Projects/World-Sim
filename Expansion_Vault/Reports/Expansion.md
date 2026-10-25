# Expansion — in-country growth inside Valdris

New towns inside Valdris only, under the same country government, currency, and national systems.  No borders, customs, tariffs, exchange rates, or inter-country trade are built.  Formation is proto (10 pressured days: crowding >= 4.0 persons/occupied unit, unmet service demand >= 40/day, town grievance >= 0.50) -> charter (3 days, routed by scale: county if origins sit in one county, state if they span counties; score 0.5*trust + 0.5*holder approval, bar 0.50) -> building (5 days) -> operating.  Migrants are aggregate population, not named individuals, and are subtracted from origin remaining population, so origin-remaining + settlement populations sum to the original 27,000.  Migrants' origin rental units become vacant in the backbone housing stock (rental_pop down, vacant up, total unchanged), so the next day's backbone rent update sees the higher vacancy.  Settlement enterprises, government, and links are expansion-layer ledgers with exact balances, NOT shared-registry Companies (the registry's town-keyed lookups assume the three backbone towns — see vespera/expansion.py).  Settlement housing is built at the backbone unit cost ($18.20/unit), funded by arriving households' contributions (one unit cost per 4 migrants).

## Settlements

- Southport County New Town 1 (operating, formed day 18, county Southport County, origins ['Ironbridge', 'Lakeside', 'Harrowfield'], charter state state_central_province score 0.61): population 1,096, migrants 1,096 {'Ironbridge': 410, 'Lakeside': 365, 'Harrowfield': 321}, housing 274 units (built 274), vacant 0 (0.0%), unhoused 0, gov treasury $4,188.36 (revenue $2,428.36, contributions $4,986.80, services $1,740.00, building $4,986.80, seeds $1,500.00), media coverage via origin outlets 88, new counties 0
  - Enterprise Southport County New Town 1 General Goods (general_goods, operating, formed day 18, staff 5): cash $2,527.10, revenue $3,480.00, wages $580.00, maintenance $290.00, taxes $582.90
  - Enterprise Southport County New Town 1 Transport Link (transport_link, operating, formed day 26, staff 5): cash $5,797.44, revenue $7,551.20, wages $500.00, maintenance $250.00, taxes $1,503.76
  - Enterprise Southport County New Town 1 General Services (general_services, operating, formed day 42, staff 5): cash $1,688.30, revenue $2,040.00, wages $340.00, maintenance $170.00, taxes $341.70
  - Link to Ironbridge: 62 km, 2 day(s), passengers generated 524 = delivered 501 + in transit 23 + queued 0, freight generated 95 = delivered 91 + in transit 4 + queued 0, fares $2,617.73, freight $189.33
  - Link to Lakeside: 83 km, 2 day(s), passengers generated 466 = delivered 445 + in transit 21 + queued 0, freight generated 95 = delivered 91 + in transit 4 + queued 0, fares $2,327.73, freight $189.33
  - Link to Harrowfield: 88 km, 2 day(s), passengers generated 408 = delivered 389 + in transit 19 + queued 0, freight generated 95 = delivered 91 + in transit 4 + queued 0, fares $2,037.73, freight $189.33
- Northfield County New Town 2 (operating, formed day 36, county Northfield County, origins ['Ironbridge', 'Lakeside', 'Harrowfield'], charter state state_central_province score 0.62): population 880, migrants 880 {'Ironbridge': 338, 'Lakeside': 293, 'Harrowfield': 249}, housing 220 units (built 220), vacant 0 (0.0%), unhoused 0, gov treasury $3,803.92 (revenue $1,503.92, contributions $4,004.00, services $1,200.00, building $4,004.00, seeds $1,500.00), media coverage via origin outlets 70, new counties 0
  - Enterprise Northfield County New Town 2 General Goods (general_goods, operating, formed day 36, staff 5): cash $1,898.00, revenue $2,400.00, wages $400.00, maintenance $200.00, taxes $402.00
  - Enterprise Northfield County New Town 2 Transport Link (transport_link, operating, formed day 44, staff 5): cash $3,814.88, revenue $4,736.00, wages $320.00, maintenance $160.00, taxes $941.12
  - Enterprise Northfield County New Town 2 General Services (general_services, operating, formed day 60, staff 5): cash $1,059.20, revenue $960.00, wages $160.00, maintenance $80.00, taxes $160.80
  - Link to Ironbridge: 97 km, 2 day(s), passengers generated 332 = delivered 313 + in transit 20 + queued 0, freight generated 59 = delivered 55 + in transit 4 + queued 0, fares $1,661.33, freight $117.33
  - Link to Lakeside: 55 km, 1 day(s), passengers generated 292 = delivered 283 + in transit 9 + queued 0, freight generated 59 = delivered 57 + in transit 2 + queued 0, fares $1,461.33, freight $117.33
  - Link to Harrowfield: 77 km, 2 day(s), passengers generated 252 = delivered 237 + in transit 16 + queued 0, freight generated 59 = delivered 55 + in transit 4 + queued 0, fares $1,261.33, freight $117.33

## Origin towns — migration effects

- Ironbridge: original population 12,000, remaining 11,252, migrants out 748, rental units freed 186.9, rent now $1.73/day (media run end: Ironbridge $1.89, Lakeside $1.90, Harrowfield $1.87), vacancy now 17.5% (media run end: 12.3%/12.2%/12.7%), crowding remaining 4.20 persons/occupied unit (essentially unchanged — migrants leave at 4 persons per freed unit, so crowding is NOT claimed as relief; the relief is vacancy and rent)
- Lakeside: original population 9,000, remaining 8,341, migrants out 659, rental units freed 164.7, rent now $1.69/day (media run end: Ironbridge $1.89, Lakeside $1.90, Harrowfield $1.87), vacancy now 19.0% (media run end: 12.3%/12.2%/12.7%), crowding remaining 4.21 persons/occupied unit (essentially unchanged — migrants leave at 4 persons per freed unit, so crowding is NOT claimed as relief; the relief is vacancy and rent)
- Harrowfield: original population 6,000, remaining 5,430, migrants out 570, rental units freed 142.4, rent now $1.62/day (media run end: Ironbridge $1.89, Lakeside $1.90, Harrowfield $1.87), vacancy now 21.4% (media run end: 12.3%/12.2%/12.7%), crowding remaining 4.22 persons/occupied unit (essentially unchanged — migrants leave at 4 persons per freed unit, so crowding is NOT claimed as relief; the relief is vacancy and rent)

## Expansion events

- day 10: expansion candidate Southport County New Town 1: proto complete in Lakeside (origins ['Ironbridge', 'Lakeside', 'Harrowfield'], charter routed to state authority state_central_province)
- day 13: CHARTER APPROVED for Southport County New Town 1 by state authority state_central_province (score 0.61 >= 0.50)
- day 18: SETTLEMENT OPERATING: Southport County New Town 1 in Southport County (origins ['Ironbridge', 'Lakeside', 'Harrowfield'], migrants moved 400, population 400, housing 110 units, gov treasury $4,818.00)
- day 18: settlement enterprise in Southport County New Town 1: Southport County New Town 1 General Goods (seed $500.00 from settlement government)
- day 26: settlement enterprise in Southport County New Town 1: Southport County New Town 1 Transport Link (seed $500.00 from settlement government)
- day 28: expansion candidate Northfield County New Town 2: proto complete in Harrowfield (origins ['Ironbridge', 'Lakeside', 'Harrowfield'], charter routed to state authority state_central_province)
- day 31: CHARTER APPROVED for Northfield County New Town 2 by state authority state_central_province (score 0.62 >= 0.50)
- day 36: SETTLEMENT OPERATING: Northfield County New Town 2 in Northfield County (origins ['Ironbridge', 'Lakeside', 'Harrowfield'], migrants moved 400, population 400, housing 110 units, gov treasury $4,818.00)
- day 36: settlement enterprise in Northfield County New Town 2: Northfield County New Town 2 General Goods (seed $500.00 from settlement government)
- day 42: settlement enterprise in Southport County New Town 1: Southport County New Town 1 General Services (seed $500.00 from settlement government)
- day 44: settlement enterprise in Northfield County New Town 2: Northfield County New Town 2 Transport Link (seed $500.00 from settlement government)
- day 60: settlement enterprise in Northfield County New Town 2: Northfield County New Town 2 General Services (seed $500.00 from settlement government)
- No new county formed in the run (no settlement reached 2,000 population); county formation is proved in tests only, reported as a zero, not filled
