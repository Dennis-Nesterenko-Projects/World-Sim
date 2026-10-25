# Infrastructure

Rail, air, ports, intra-town transit, and postal service are this layer's ledgers, never backbone totals.  Backbone operations, transport companies, vehicle fleets, and telecom delays are read, never written.  Facility vehicles/vessels/aircraft are documented spec rows, not backbone vehicles, and must never be summed with them.  Passengers and mail are aggregate counts only.

## Modes

- Rail lines formed: 10, operating: 10; passengers 17,679 / 19,603 generated, queued 1,924; goods 43,366 / 50,043 generated, queued 6,677
- Air routes formed: 10, operating: 10; airports formed: 5, operating: 5; passengers 6,401 / 6,413 generated, queued 12; goods 9,700 / 12,290 generated, queued 2,591
- Airports are staffed facilities whose routes carry the fares: an airport's own cash is a cost centre (wages, no direct fare revenue), while air pair facilities carry passenger and freight fares.  Airport cash is reported separately and never merged with route cash.
- Ports formed: 5, operating: 5; goods 13,923 / 18,774 generated, queued 4,852
- Intra-town transit formed: 5, operating: 5; rides 50,592 / 58,008 generated, unmet 7,416, labour-access index 0.970 (layer outcome, NOT written into backbone labour ledgers)
- Postal formed: 5, operating: 5; mail 23,867 / 29,004 generated, expired 2,780, queued 2,358, average delivery delay 5.77 days (layer outcome, NOT written into telecom delay)
- Budgets: total cash $527,094.16, revenue $455,942.02, costs $128,847.86, staff trained 370

## First operating

- air:Harrowfield—Northfield County New Town 2 day 40, air:Harrowfield—Southport County New Town 1 day 22, air:Ironbridge—Harrowfield day 5, air:Ironbridge—Lakeside day 5, air:Ironbridge—Northfield County New Town 2 day 40, air:Ironbridge—Southport County New Town 1 day 22, air:Lakeside—Harrowfield day 5, air:Lakeside—Northfield County New Town 2 day 40, air:Lakeside—Southport County New Town 1 day 22, air:Southport County New Town 1—Northfield County New Town 2 day 40, airport:Harrowfield day 6, airport:Ironbridge day 6, airport:Lakeside day 6, airport:Northfield County New Town 2 day 49, airport:Southport County New Town 1 day 31, port:Harrowfield day 5, port:Ironbridge day 5, port:Lakeside day 5, port:Northfield County New Town 2 day 48, port:Southport County New Town 1 day 30, postal:Harrowfield day 3, postal:Ironbridge day 3, postal:Lakeside day 3, postal:Northfield County New Town 2 day 46, postal:Southport County New Town 1 day 28, rail:Harrowfield—Northfield County New Town 2 day 39, rail:Harrowfield—Southport County New Town 1 day 21, rail:Ironbridge—Harrowfield day 4, rail:Ironbridge—Lakeside day 4, rail:Ironbridge—Northfield County New Town 2 day 39, rail:Ironbridge—Southport County New Town 1 day 21, rail:Lakeside—Harrowfield day 4, rail:Lakeside—Northfield County New Town 2 day 39, rail:Lakeside—Southport County New Town 1 day 21, rail:Southport County New Town 1—Northfield County New Town 2 day 39, transit:Harrowfield day 3, transit:Ironbridge day 3, transit:Lakeside day 3, transit:Northfield County New Town 2 day 46, transit:Southport County New Town 1 day 28

## Rail passengers delivered by line

- Harrowfield — Northfield County New Town 2: 875
- Harrowfield — Southport County New Town 1: 1,185
- Ironbridge — Harrowfield: 2,053
- Ironbridge — Lakeside: 3,209
- Ironbridge — Northfield County New Town 2: 1,343
- Ironbridge — Southport County New Town 1: 2,548
- Lakeside — Harrowfield: 2,841
- Lakeside — Northfield County New Town 2: 1,494
- Lakeside — Southport County New Town 1: 1,827
- Southport County New Town 1 — Northfield County New Town 2: 304

## Rail goods delivered by line

- Harrowfield — Northfield County New Town 2: 1,797
- Harrowfield — Southport County New Town 1: 2,781
- Ironbridge — Harrowfield: 7,756
- Ironbridge — Lakeside: 8,024
- Ironbridge — Northfield County New Town 2: 3,474
- Ironbridge — Southport County New Town 1: 5,306
- Lakeside — Harrowfield: 7,103
- Lakeside — Northfield County New Town 2: 2,636
- Lakeside — Southport County New Town 1: 4,043
- Southport County New Town 1 — Northfield County New Town 2: 448

## Transit rides delivered by town

- Harrowfield: 11,855
- Ironbridge: 19,127
- Lakeside: 17,934
- Northfield County New Town 2: 569
- Southport County New Town 1: 1,106

## Mail delivered by town

- Harrowfield: 6,197
- Ironbridge: 8,961
- Lakeside: 7,820
- Northfield County New Town 2: 310
- Southport County New Town 1: 578

## Binding effects

- Capacity binds in-run: rail goods, air goods, and port goods queue in the larger towns (see queued totals above); unmet transit rides lower the labour-access index below 1.0; postal backlogs raise average delivery delay above 1 day and expire mail older than 7 days.
- Storm days (environment rainfall >= 4.0, read-only) scale capacity by 0.85 that day in the affected town.
