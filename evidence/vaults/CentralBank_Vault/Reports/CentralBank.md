# Central Bank

One central bank for Valdris only.  Policy rule, deposit insurance cap ($500), premium (0.10% of deposits/day), lender-of-last-resort terms, and resolution order are documented in vespera/central_bank.py.

## Policy rate

- Day 1: 3.00%; day 75: 8.58%; government borrowing rate at end (reported, not applied to any treasury): 10.58%
- Credit ratio at end: 1.394; rent inflation at end: -0.329
- Binding effect: new commercial loan rates = base supply/demand rate + (policy - 0.03), clamped [0.03, 0.30], one-day lag (institutions hook).

## Deposit insurance

- Fund at end: $16.70; premiums: $16.70; payouts: $0.00; recoveries: $0.00
- Resolutions: 0; payouts paid: $0.00; uninsured losses: $0.00

## Banks at end

- Credit — Ironbridge — Capital Shortage (Ironbridge, operating): cash $500.00, deposits $2,326.51, loans $3,243.44, equity $1,082.49, central bank loans $430.57, defaults 0, staff 10

## Town credit

- Ironbridge: days without an operating bank in run: 0; mortgages issued in run: 10
- Lakeside: days without an operating bank in run: 75; mortgages issued in run: 0
- Harrowfield: days without an operating bank in run: 75; mortgages issued in run: 0

## Active mortgage rates at end

- 3.00%, 10.98%, 11.61%, 11.83%, 12.19%, 12.71%, 12.86%, 13.71%

## Central bank events

- Day 62: LENDER OF LAST RESORT: central bank lends $464.39 to Credit — Ironbridge — Capital Shortage in Ironbridge at policy 12.00% (cash was $35.61, equity $969.66, deposits $241.19)
- Day 68: LENDER OF LAST RESORT: central bank lends $449.98 to Credit — Ironbridge — Capital Shortage in Ironbridge at policy 7.88% (cash was $50.02, equity $1,008.30, deposits $1,047.77)
- Day 75: LENDER OF LAST RESORT: central bank lends $430.57 to Credit — Ironbridge — Capital Shortage in Ironbridge at policy 7.38% (cash was $69.43, equity $1,082.49, deposits $2,326.51)

## Caveats

- Government borrowing rate is reported, not applied: backbone governments do not borrow, so applying it would invent a treasury transfer.
- Deposit insurance payouts are fund disbursements recorded in this layer's ledger, not credits into backbone family books (which would break family book reconciliation); see vespera/central_bank.py.
- Aggregate depositors are treated as $100 depositors (the institutions members proxy), so the uninsured amount is exactly family deposits above the $500 cap.
- A bank failure in the run is resolved only if the backbone actually fails a bank; failure, payout up to the cap, uninsured loss, loan transfer, and write-off are proved in tests with a stressed bank if the run count is 0.
