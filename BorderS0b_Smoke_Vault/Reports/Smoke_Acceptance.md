# Country-registry smoke acceptance (phase 2)

75 days, seed 20261024, Valdris + Aldenmark, ZERO scenario events. Trade volume, tariffs, FX, and migration are explicitly NOT smoke criteria.

- Joint validate passed: True, gaps: []
- Cross-country shipments: 0
- Unclaimed-town entities: none
- Region-level (town-less) companies: ['Meridian Cardboard Supply', 'Meridian Spring Works', 'Meridian Packaging Company', 'Meridian Distribution']
- Operations by country: {'aldenmark': 4, 'valdris': 133} (total 137)
- Construction started/opened/stalled: 210/149/5471, sites remaining 68
- Construction capital (GLOBAL pool, shared across countries — see limitation below): $40,124.06

## Limitation (smoke criterion NOT fully met)

UnifiedConstructionWorld.materials_stock and .capital are pre-existing single global pools, NOT in the brief's per-country list (treasuries, central bank, exchange, labour, markets, queues, cohorts, tax rates, tariff slot). In two-country mode Aldenmark sites consume Valdris-produced materials and global capital with no trade mechanism, and Valdris completions fall (27 vs 148 Valdris-only). Per-country construction pools are queued work for the next build (seed-split rule needed — not invented here). All brief-listed channels show zero leakage.

## Per-country evidence

### valdris

- Towns: ['Ironbridge', 'Lakeside', 'Harrowfield']
- Gov identity worst gap: $0.000000
- Policy rate: 0.10383259844717617, CB reserves $20000.15, loans $0.0, DIF $9.56
- Exchange: {'town': 'Ironbridge', 'status': 'operating', 'cash': 1589.52}
- Listings/trades: 24/320
- Companies: 218 (cash $2,738,712.56)
- Families: 21 (cash+deposit $3,879.09)
- Banks operating: 1, settlements: 2, shipments: 63

### aldenmark

- Towns: ['Aldenmark City', 'Eastmarch']
- Gov identity worst gap: $0.000000
- Policy rate: 0.03442730451503608, CB reserves $20000.0, loans $0.0, DIF $0.0
- Exchange: None
- Listings/trades: 3/98
- Companies: 13 (cash $51,253.22)
- Families: 5 (cash+deposit $982.32)
- Banks operating: 0, settlements: 0, shipments: 0

