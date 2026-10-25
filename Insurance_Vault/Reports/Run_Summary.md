# Run Summary — Insurance

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No loss, claim, premium change, or insurer failure was scripted for a specific entity.

## Insurance proof

- Loss history: 396 events, total $198,305.15.
- Loss history by town: {'Ironbridge': (200, 96666.86), 'Lakeside': (97, 48722.97), 'Harrowfield': (99, 52915.32)} (count, total $).
- Insurers: 3 formed; operating at end: 3; failed: 0; first insurer: (20, 'Ironbridge Insurance — construction_stall in Ironbridge').
- First insurer failure: ('none in run', '').
- Policies sold: 1448; active at end: 1206; first policy: (20, 'Ironbridge Housing — Rental covers construction_stall in Ironbridge').
- Policies by class (holder kind / loss type): {('company', 'construction_stall'): 213, ('family', 'construction_stall'): 37, ('company', 'petty_crime'): 172, ('family', 'petty_crime'): 39, ('company', 'contract'): 222, ('family', 'contract'): 44, ('company', 'utility_shortfall'): 109, ('family', 'utility_shortfall'): 31, ('company', 'enterprise_closure'): 109, ('family', 'enterprise_closure'): 34, ('company', 'white_collar'): 138, ('company', 'permit'): 70, ('family', 'white_collar'): 8, ('company', 'labour'): 193, ('family', 'labour'): 28, ('family', 'permit'): 1}.
- Claims paid: 179 ($20,930.67); claims denied: 65; first paid claim: (30, '$450.00 on claim claim_0213'); first denied claim: (56, '$116.67 denied on claim claim_0660: insurer cash short').
- Premiums collected: $72,403.78.
- Insurer cash (operating/distressed) at end: $44,246.63.
- First loss: (5, 'construction_stall in Ironbridge: $75.00').
- Unpriced types (no history, no invented rate): ['housing_damage', 'fire', 'flood'].

## Construction vs housing run

- Construction end state: 159 operations, construction investment capital $22,857.23, academia stage 4 (graduates 220).
- Housing run (comparison): 159 operations, stage 4, stock 7,348, rent ~$1.90, 8 mortgages all Ironbridge.

## Honest caveats

- Insurer profit is not bracket-taxed by the backbone merge (the merge only taxes backbone operations); insurer profit is reported, not taxed, in this build.
- Utility-shortfall and construction-stall losses have no single holder, so their claims are shared: each insured holder in that town for that type receives a share of the town loss minus deductible (shares below deductible are logged in aggregate, not as one $0 claim record per holder).
- Closure loss ($100 + $5/worker) and stall cost ($25/stalled site-day) and utility unit value ($2.00) are documented proxies, not market prices.
- Policyholders are companies and families in the insurer's town; aggregate pop pools are not policyholders.
- If no insurer failed in the run, failure is proved in tests only (see Run_Summary first-failure line above).
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, insurer names, or product lists.
