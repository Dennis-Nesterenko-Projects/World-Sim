# Run Summary — Infrastructure: rail, air, ports, intra-town transit, postal

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No station opening, route opening, flight, delivery, or postal outcome was scripted for a specific entity; facilities form from documented demand thresholds and proto days.

## Infrastructure proof

- Rail lines: 10 formed, 10 operating; passengers 17,679 / 19,603 generated, queued 1,924; goods 43,366 / 50,043 generated, queued 6,677
- Air routes: 10 formed, 10 operating; airports: 5 formed, 5 operating; passengers 6,401 / 6,413 generated, queued 12; goods 9,700 / 12,290 generated, queued 2,591
- Ports: 5 formed, 5 operating; goods 13,923 / 18,774 generated, queued 4,852
- Intra-town transit: 5 formed, 5 operating; rides 50,592 / 58,008 generated, unmet 7,416, labour-access index 0.970
- Postal: 5 formed, 5 operating; mail 23,867 / 29,004 generated, expired 2,780, queued 2,358, average delivery delay 5.77 days
- First operating: air:Harrowfield—Northfield County New Town 2 day 40, air:Harrowfield—Southport County New Town 1 day 22, air:Ironbridge—Harrowfield day 5, air:Ironbridge—Lakeside day 5, air:Ironbridge—Northfield County New Town 2 day 40, air:Ironbridge—Southport County New Town 1 day 22, air:Lakeside—Harrowfield day 5, air:Lakeside—Northfield County New Town 2 day 40, air:Lakeside—Southport County New Town 1 day 22, air:Southport County New Town 1—Northfield County New Town 2 day 40, airport:Harrowfield day 6, airport:Ironbridge day 6, airport:Lakeside day 6, airport:Northfield County New Town 2 day 49, airport:Southport County New Town 1 day 31, port:Harrowfield day 5, port:Ironbridge day 5, port:Lakeside day 5, port:Northfield County New Town 2 day 48, port:Southport County New Town 1 day 30, postal:Harrowfield day 3, postal:Ironbridge day 3, postal:Lakeside day 3, postal:Northfield County New Town 2 day 46, postal:Southport County New Town 1 day 28, rail:Harrowfield—Northfield County New Town 2 day 39, rail:Harrowfield—Southport County New Town 1 day 21, rail:Ironbridge—Harrowfield day 4, rail:Ironbridge—Lakeside day 4, rail:Ironbridge—Northfield County New Town 2 day 39, rail:Ironbridge—Southport County New Town 1 day 21, rail:Lakeside—Harrowfield day 4, rail:Lakeside—Northfield County New Town 2 day 39, rail:Lakeside—Southport County New Town 1 day 21, rail:Southport County New Town 1—Northfield County New Town 2 day 39, transit:Harrowfield day 3, transit:Ironbridge day 3, transit:Lakeside day 3, transit:Northfield County New Town 2 day 46, transit:Southport County New Town 1 day 28
- Budgets: total cash $527,094.16, revenue $455,942.02, costs $128,847.86, staff trained 370

## Construction vs environment run

- Construction end state: 140 operations, construction investment capital $44,145.84, academia stage 4 (graduates 160).
- Environment run (comparison): 140 operations, stage 4.

## Honest caveats

- Facility cash, staff, queues, and outcomes are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- Facility vehicles/vessels/aircraft are documented spec rows, not backbone vehicles, and must never be summed with them.
- Airports are staffed cost centres; air fares sit on air pair facilities, not on airports — airport cash is reported separately, never merged with route cash.
- Ports in inland towns are river/lake harbours in this abstract layer; the layer does not claim a coastline for every town.
- Labour-access and postal-delay are layer outcomes, NOT written into backbone labour ledgers or telecom delay.
- Any mode, route, or outcome that did not occur in the run is proved in tests only and reported as a zero in Infrastructure.md, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or station/route names.
