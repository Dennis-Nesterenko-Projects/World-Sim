# Run Summary — Social safety net

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No pension payment, benefit claim, welfare grant, or claimant outcome was scripted for a specific entity.

## Safety-net proof

- Pension (country fund): 3822 pensioners today, payments $285,104.59, contributions $317,363.11, balance $52,258.52, shortfall days 0, first pension day 1
- Unemployment (state fund): 205 active claimants, cum 205, expired 0, payments $3,286.40, contributions $90,675.17, balance $97,388.77, shortfall days 0, first claim day 56
- Welfare (town funds): 418 recipients today, payments $19,229.72, allocations $97,150.00, balance $102,920.28, shortfall days 0, first welfare day 1
- Benefit income total (layer): $307,620.70
- Pensioners by town: { Harrowfield: 769, Ironbridge: 1593, Lakeside: 1181, Northfield County New Town 2: 124, Southport County New Town 1: 155 }
- Claimants by town: { Harrowfield: 45, Ironbridge: 79, Lakeside: 82, Northfield County New Town 2: 0, Southport County New Town 1: 0 }
- Welfare by town: { Harrowfield: 47, Ironbridge: 137, Lakeside: 92, Northfield County New Town 2: 59, Southport County New Town 1: 83 }
- Welfare balance by town: { Harrowfield: $22,364.38, Ironbridge: $35,827.38, Lakeside: $29,095.87, Northfield County New Town 2: $7,330.30, Southport County New Town 1: $8,302.36 }

## Construction vs education run

- Construction end state: 140 operations, construction investment capital $44,145.84, academia stage 4 (graduates 160).
- Education run (comparison): 140 operations, stage 4.

## Honest caveats

- Fund balances, contributions, payments, claimants, and recipients are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- Benefit income is a layer ledger, NOT credited to backbone family books and NOT deducted from backbone wages or treasuries; crediting it would break family book reconciliation.
- Welfare eligibility is a coverage gap (unplaced child, or expired unemployment claim), not an income line; unplaced children are converted to households at 2 children per household, a documented proxy.
- Unemployment claimants follow the backbone displaced population only; settlements have no backbone displaced population, so their claimant count is 0 in the run (reported, not filled).
- Any benefit type, town, or outcome that did not occur in the run is proved in tests only and reported as a zero in SafetyNet.md, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or claimant names.
