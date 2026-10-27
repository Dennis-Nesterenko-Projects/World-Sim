# Country-registry smoke acceptance (phase 2)

75 days, seed 20261024, Valdris + Aldenmark, ZERO scenario events. Trade volume, tariffs, FX, and migration are explicitly NOT smoke criteria.

- Joint validate passed: True, gaps: []
- Cross-country shipments: 0
- Unclaimed-town entities: none
- Region-level (town-less) companies: ['Meridian Cardboard Supply', 'Meridian Spring Works', 'Meridian Packaging Company', 'Meridian Distribution']
- Operations by country: {'valdris': 27, 'aldenmark': 16} (total 43)
- Construction started/opened/stalled: 164/70/5872, sites remaining 96
- Construction capital (GLOBAL pool, shared across countries — see limitation below): $84,401.50

## Limitation (smoke criterion NOT fully met)

UnifiedConstructionWorld.materials_stock and .capital are pre-existing single global pools, NOT in the brief's per-country list (treasuries, central bank, exchange, labour, markets, queues, cohorts, tax rates, tariff slot). In two-country mode Aldenmark sites consume Valdris-produced materials and global capital with no trade mechanism, and Valdris completions fall (27 vs 148 Valdris-only). Per-country construction pools are queued work for the next build (seed-split rule needed — not invented here). All brief-listed channels show zero leakage.

## Per-country evidence

### valdris

- Towns: ['Ironbridge', 'Lakeside', 'Harrowfield']
- Gov identity worst gap: $0.000000
- Policy rate: 0.12, CB reserves $20000.29, loans $0.0, DIF $2.88
- Exchange: {'town': 'Ironbridge', 'status': 'operating', 'cash': 163.85}
- Listings/trades: 7/225
- Companies: 110 (cash $2,701,757.29)
- Families: 20 (cash+deposit $4,008.19)
- Banks operating: 1, settlements: 2, shipments: 54

### aldenmark

- Towns: ['Aldenmark City', 'Eastmarch']
- Gov identity worst gap: $0.000000
- Policy rate: 0.03350570556033912, CB reserves $20000.0, loans $0.0, DIF $0.0
- Exchange: None
- Listings/trades: 2/7
- Companies: 31 (cash $52,882.63)
- Families: 5 (cash+deposit $4,130.01)
- Banks operating: 0, settlements: 0, shipments: 0

