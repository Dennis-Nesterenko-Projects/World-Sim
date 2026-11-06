# Run Summary — Central bank, deposit insurance, bank failure resolution

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No bank failure, central bank rate change, deposit insurance payout, or resolution was scripted for a specific entity.

## Central bank proof

- Policy rate: day 1 3.00%, day 75 8.58%; government borrowing rate at end (reported, not applied): 10.58%
- Deposit insurance fund at end: $16.70; premiums total: $16.70; payouts total: $0.00; recoveries: $0.00
- Central bank reserves at end: $19,569.89; CB loans outstanding: $430.57; interest accrued: $0.46; writeoffs: $0.00
- CB loans made in run (total lent): $1,344.94
- Banks failed in run: 0; resolutions: 0; payouts paid: $0.00; uninsured losses: $0.00
- Active mortgage rates at end: 3.00%, 10.98%, 11.61%, 11.83%, 12.19%, 12.71%, 12.86%, 13.71%
- Town credit — days without an operating bank in run: Ironbridge 0, Lakeside 75, Harrowfield 75; mortgages issued in run: Ironbridge 10, Lakeside 0, Harrowfield 0
- Central bank events in run: 3

## Banks at end

- Credit — Ironbridge — Capital Shortage (Ironbridge, operating): cash $500.00, deposits $2,326.51, loans $3,243.44, equity $1,082.49, central bank loans $430.57, defaults 0, staff 10

## Construction vs demographics run

- Construction end state: 137 operations, construction investment capital $39,207.06, academia stage 4 (graduates 160).
- Demographics run (comparison): 137 operations, stage 4, capital $39,532.45, graduates 160.

## Honest caveats

- Government borrowing rate is reported, not applied to any government treasury (backbone governments do not borrow).
- Deposit insurance payouts are fund disbursements in this layer's ledger, not credits into backbone family books (which would break family book reconciliation).
- Aggregate depositors are treated as $100 depositors (institutions members proxy); uninsured loss is family deposits above the $500 cap.
- A bank failure in the run is reported as its count above, not filled; failure/payout/transfer/write-off are proved in tests with a stressed bank if the run count is 0.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or bank names.
