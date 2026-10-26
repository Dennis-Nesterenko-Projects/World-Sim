# Distributors

A distributor is a real Company (kind distributor, sector
Distribution) with its own cash account, staff from the
town skilled pool, and inventory. It forms ONLY when all
three niche conditions hold (see Decisions.md).

## Ironbridge metal Distribution D49

- Town/good: Ironbridge / metal; formed day 49; status closed, closed day 88 (cash_distress)

- Sponsor: Ironbridge Iron Ore+Coal-to-Metal Works #1 (-$500 seed)

- Staff: 0.0 (hired 2.0); low-cash days: 30

- Stock: 0.0 units; bought 19.6 ($161.44), sold 19.6 ($161.44), spoiled 0.0

- Storage paid: $0.00; wages paid: $156.70; tax withheld on sales: $13.72

- Company cash now: $-98.63
- Niche evidence at formation: {'day': 49.0, 'unmet_days': 10.0, 'surplus_days': 10.0, 'mean_unfilled': 6.15, 'mean_demand': 10.94, 'mean_shortage_price': 10.5507, 'mean_surplus_price': 8.3613, 'cond1': 1.0, 'cond2': 1.0, 'cond3': 1.0, 'cond4': 1.0, 'clearing_days': 5.0, 'spread': 2.1895, 'cost': 0.4694, 'holding_days': 1.0, 'formed': 0.0}

- Backbone interaction: the insurance layer sells policies to every registry company, including this distributor (premiums ~$30.82/day observed at day 50). Those premiums are a real cost driver and are NOT in the market ledger; the market-step cash window identity (see Validation.md) isolates them to base steps.
