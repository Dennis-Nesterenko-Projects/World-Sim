# Run Summary — Central bank, deposit insurance, bank failure resolution

- Run: 75 days, seed 20261024, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.
- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.
- No bank failure, central bank rate change, deposit insurance payout, or resolution was scripted for a specific entity.

## Central bank proof

- Policy rate: day 1 3.00%, day 75 3.00%; government borrowing rate at end (reported, not applied): 5.00%
- Deposit insurance fund at end: $0.00; premiums total: $0.00; payouts total: $0.00; recoveries: $0.00
- Central bank reserves at end: $20,000.00; CB loans outstanding: $0.00; interest accrued: $0.00; writeoffs: $0.00
- CB loans made in run (total lent): $0.00
- Banks failed in run: 0; resolutions: 0; payouts paid: $0.00; uninsured losses: $0.00
- Active mortgage rates at end: none
- Town credit — days without an operating bank in run: Fenley 75, Wenland 75, Corshire 75; mortgages issued in run: Fenley 0, Wenland 0, Corshire 0
- Central bank events in run: 0

## Banks at end

- (no banks)

## Construction vs demographics run

- Construction end state: 176 operations, construction investment capital $6,329.69, academia stage 4 (graduates 240).
- Demographics run (comparison): 137 operations, stage 4, capital $39,532.45, graduates 160.

## Honest caveats

- Government borrowing rate is reported, not applied to any government treasury (backbone governments do not borrow).
- Deposit insurance payouts are fund disbursements in this layer's ledger, not credits into backbone family books (which would break family book reconciliation).
- Aggregate depositors are treated as $100 depositors (institutions members proxy); uninsured loss is family deposits above the $500 cap.
- A bank failure in the run is reported as its count above, not filled; failure/payout/transfer/write-off are proved in tests with a stressed bank if the run count is 0.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or bank names.
