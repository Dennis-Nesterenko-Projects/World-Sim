# Run Summary — Economy deepening

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No wage change, inflation spike, borrowing event, tax payment, or dissolution was scripted for a specific entity.

## Economy proof

- Wage bill (layer, cumulative): $151,150.55 vs flat bill $160,041.24; differentiation effect $-8,890.69
- Employed total: 3,266.9
- Harrowfield: mean wage $2.03/day
- Ironbridge: mean wage $1.86/day
- Lakeside: mean wage $1.90/day
- Northfield County New Town 2: mean wage $1.79/day
- Southport County New Town 1: mean wage $1.97/day
- Price index: start 100.00, end 105.03; inflation days 1-30 +8.87 points, days 30-75 -3.84 points
- Government debt: issued $4,858.60, principal $2,809.80, interest due $1.54, total owed $2,811.34, repaid $84.26, written off $1,964.59, defaults 1
- Debt Harrowfield Town Council (town): first borrow day 59, owed $25.00
- Debt Lakeside Town Council (town): first borrow day 44, owed $2,786.35
- Corporate tax paid (registry): $138,849.98; recomputed 21% on positive profit: $138,814.70; loss-exclusion gap: $528.49
- Lantern tax: $0.00 on profit $0.00 (cash $4,407,835.94) — gap NOT closed in-run
- Insurer tax: $0.00 on profit $0.00 (cash $44,118.34) — gap NOT closed in-run
- Dissolutions in the main run: 0; active corporations in the layer at end: 27

## Construction vs infrastructure run

- Construction end state: 140 operations, construction investment capital $44,145.84, academia stage 4 (graduates 160).
- Infrastructure run (comparison): 140 operations, stage 4.

## Honest caveats

- Wage bills, the price index, government debt, tax recomputation, and dissolutions are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- Layer wages are NOT credited to family books and NOT deducted from company cash; the measured budget effect is the layer wage bill versus the flat bill and the real wage after the index.
- Settlement employed workers are estimates (settlement labour cap x the backbone employment rate), flagged in Economy.md; original-town employed workers are backbone ledger reads.
- Government debt is a layer obligation ledger: interest and repayment are NOT deducted from backbone treasuries, because the backbone treasury identity (start + revenue - spending = treasury) is exact; the net position (treasury - total owed) is the government's true layer position.
- The lantern and insurer tax gaps are NOT closed in-run (both registry profit totals are $0, for the reasons in Economy.md); their tax paths are proved in tests only.
- Main-run dissolutions are 0; dissolution is proved in tests and in the separately labelled stressed demonstration (Entities/stressed_dissolution.md), not filled.
- Debt default is reported from the run itself (see Economy.md for the run's default count); the default rule is additionally proved in tests.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or corporation names.
