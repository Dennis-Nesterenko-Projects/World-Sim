# Central Bank

One central bank for the first entry only.  Policy rule, deposit insurance cap ($500), premium (0.10% of deposits/day), lender-of-last-resort terms, and resolution order are documented in world_sim/central_bank.py.

## Policy rate

- Day 1: 3.00%; day 75: 3.00%; government borrowing rate at end (reported, not applied to any treasury): 5.00%
- Credit ratio at end: 0.000; rent inflation at end: -0.308
- Binding effect: new commercial loan rates = base supply/demand rate + (policy - 0.03), clamped [0.03, 0.30], one-day lag (institutions hook).

## Deposit insurance

- Fund at end: $0.00; premiums: $0.00; payouts: $0.00; recoveries: $0.00
- Resolutions: 0; payouts paid: $0.00; uninsured losses: $0.00

## Banks at end

- (no banks)

## Town credit

- Fenley: days without an operating bank in run: 75; mortgages issued in run: 0
- Wenland: days without an operating bank in run: 75; mortgages issued in run: 0
- Corshire: days without an operating bank in run: 75; mortgages issued in run: 0

## Active mortgage rates at end

- none

## Central bank events

- none

## Caveats

- Government borrowing rate is reported, not applied: backbone governments do not borrow, so applying it would invent a treasury transfer.
- Deposit insurance payouts are fund disbursements recorded in this layer's ledger, not credits into backbone family books (which would break family book reconciliation); see world_sim/central_bank.py.
- Aggregate depositors are treated as $100 depositors (the institutions members proxy), so the uninsured amount is exactly family deposits above the $500 cap.
- A bank failure in the run is resolved only if the backbone actually fails a bank; failure, payout up to the cap, uninsured loss, loan transfer, and write-off are proved in tests with a stressed bank if the run count is 0.
