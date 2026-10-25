# Run Summary — Individualisation

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No landlord purchase, traveller trip, tenant move, or individual outcome was scripted for a specific entity.

## Individualisation proof

- Pop landlords: 8 formed; operating at end: 8; sold: 0
- First pop landlord in Harrowfield: day 1
- First pop landlord in Ironbridge: day 1
- First pop landlord in Lakeside: day 1
- First pop landlord in Northfield County New Town 2: day 36
- First pop landlord in Southport County New Town 1: day 18
- Landlords by town (operating): Harrowfield 1, Ironbridge 3, Lakeside 2, Northfield County New Town 2 1, Southport County New Town 1 1
- Pop landlord rent total: $1,020.30; personal rent tax total: $153.05; mortgage paid: $219.00; mortgage balance: $993.10
- Tenants: 15 total; active at end: 7; moved: 8; tenant rent paid: $1,020.30; vacant landlord days: 7
- Individual travellers: generated 995; delivered 929; in transit 39; queued 27; cancelled 0
- First delivery Harrowfield -> Ironbridge: day 4
- First delivery Harrowfield -> Lakeside: day 3
- First delivery Harrowfield -> Northfield County New Town 2: day 38
- First delivery Harrowfield -> Southport County New Town 1: day 20
- First delivery Ironbridge -> Harrowfield: day 4
- First delivery Ironbridge -> Lakeside: day 3
- First delivery Ironbridge -> Northfield County New Town 2: day 39
- First delivery Ironbridge -> Southport County New Town 1: day 20
- First delivery Lakeside -> Harrowfield: day 3
- First delivery Lakeside -> Ironbridge: day 3
- First delivery Lakeside -> Northfield County New Town 2: day 39
- First delivery Lakeside -> Southport County New Town 1: day 20
- First delivery Northfield County New Town 2 -> Harrowfield: day 38
- First delivery Northfield County New Town 2 -> Ironbridge: day 38
- First delivery Northfield County New Town 2 -> Lakeside: day 38
- First delivery Northfield County New Town 2 -> Southport County New Town 1: day 38
- First delivery Southport County New Town 1 -> Harrowfield: day 20
- First delivery Southport County New Town 1 -> Ironbridge: day 20
- First delivery Southport County New Town 1 -> Lakeside: day 22
- First delivery Southport County New Town 1 -> Northfield County New Town 2: day 39
- Delivered by pair: Harrowfield -> Ironbridge 66, Harrowfield -> Lakeside 64, Harrowfield -> Northfield County New Town 2 31, Harrowfield -> Southport County New Town 1 51, Ironbridge -> Harrowfield 66, Ironbridge -> Lakeside 69, Ironbridge -> Northfield County New Town 2 36, Ironbridge -> Southport County New Town 1 48, Lakeside -> Harrowfield 68, Lakeside -> Ironbridge 65, Lakeside -> Northfield County New Town 2 30, Lakeside -> Southport County New Town 1 29, Northfield County New Town 2 -> Harrowfield 26, Northfield County New Town 2 -> Ironbridge 36, Northfield County New Town 2 -> Lakeside 30, Northfield County New Town 2 -> Southport County New Town 1 37, Southport County New Town 1 -> Harrowfield 50, Southport County New Town 1 -> Ironbridge 48, Southport County New Town 1 -> Lakeside 50, Southport County New Town 1 -> Northfield County New Town 2 29
- Purpose work: 248
- Purpose trade: 249
- Purpose family: 249
- Purpose tourism: 249

## Construction vs innovation run

- Construction end state: 140 operations, construction investment capital $44,145.84, academia stage 4 (graduates 160).
- Innovation run (comparison): 140 operations, stage 4.

## Honest caveats

- Pop landlord cash, rent, tax, mortgages, tenant records, traveller records, and the three layer indices are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- Individual travellers are never summed with backbone transport passengers; pop landlords are never summed with family landlords or landlord companies; tenants are never summed with aggregate pop households.
- Any landlord, traveller, tenant, or outcome that did not occur in the run is proved in tests only and reported as a zero in Individualisation.md, not filled.
- Landlord sale is proved in tests only if sold is 0 in the run (every landlord nets positive daily in-run).
- Tenancy durations (30-59 days) are compressed sim terms, not real tenancy lengths.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or individual names.
