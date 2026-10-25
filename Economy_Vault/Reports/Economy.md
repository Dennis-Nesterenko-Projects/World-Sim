# Economy

Wages, the price index, government debt, tax recomputation, and corporate dissolution are this layer's ledgers, never backbone totals.  Backbone treasuries, registry cash, and company profit are read, never written.  Wages are aggregate by town/band only.

## Wages

- Bands: unskilled $1.50/day (0.75x), skilled $2.50/day (1.25x), professional $4.00/day (2.00x), against the $2/day backbone flat wage.
- Band shares per town come from the education layer's skill index (professional 0.10x skill, skilled 0.45x skill, unskilled the remainder; 0.50 fallback).
- Employed total (backbone ledgers + settlement estimates): 3,266.9
- Wage bill (layer, cumulative): $151,150.55 vs flat bill $160,041.24; differentiation effect $-8,890.69
- Harrowfield: mean wage $2.03/day; real unskilled $1.43, skilled $2.38, professional $3.81/day
- Ironbridge: mean wage $1.86/day; real unskilled $1.43, skilled $2.38, professional $3.81/day
- Lakeside: mean wage $1.90/day; real unskilled $1.43, skilled $2.38, professional $3.81/day
- Northfield County New Town 2: mean wage $1.79/day; real unskilled $1.43, skilled $2.38, professional $3.81/day
- Southport County New Town 1: mean wage $1.97/day; real unskilled $1.43, skilled $2.38, professional $3.81/day

## Price index

- Basket (documented, not a real CPI): 40% rent (daily housing rent increment per capita), 30% wages (layer mean wage / $2 flat), 30% service prices (mean price_last of operating service businesses).
- Index by day:
- Day 1: 100.00
- Day 15: 98.27
- Day 30: 108.87
- Day 45: 108.04
- Day 60: 101.94
- Day 75: 105.03
- Inflation, days 1-30: +8.87 points; days 30-75: -3.84 points.

## Government borrowing

- Rule: at day end, if a backbone treasury is negative, layer debt tops up to the shortfall (capped $10,000 per issue); interest accrues daily at the central-bank government borrowing rate / 360 as interest_due (not capitalised); repayment is 10% of total owed per day once the treasury is positive; 30 consecutive negative days default 50% of principal and forgive interest.
- Debt issued total: $4,858.60; principal outstanding: $2,809.80; interest due: $1.54; total owed: $2,811.34; repaid: $84.26; written off: $1,964.59; defaults: 1
- Harrowfield Town Council (town): treasury $2,273.13, owed $25.00, net $2,248.13, first borrow day 59
- Lakeside Town Council (town): treasury $-2,671.02, owed $2,786.35, net $-5,457.37, first borrow day 44

## Tax gaps

- Corporate tax paid (registry, non-lantern, non-insurer): $138,849.98; recomputed 21% on positive profit: $138,814.70; recomputed 21% on summed profit: $138,321.49; loss-exclusion gap: $528.49
- Lantern gap NOT closed in-run: lantern profit total $0.00 on lantern cash $4,407,835.94; layer tax $0.00.  Levying 21% on starting balances would not be a profit tax, so the base is reported, not taxed; the tax path is proved in tests.
- Insurer gap NOT closed in-run: registry insurer profit total $0.00 on insurer cash $44,118.34; layer tax $0.00.  Real insurer profit lives in the insurance layer's ledgers, which this backbone chain does not wrap; the tax path is proved in tests on a synthetic insurer profit.

## Corporate dissolution

- Dissolutions in the main run: 0; active corporations in the layer at end: 27
- No corporation met a trigger in-run (no corporation had all members closed, none had no members, and the longest zero-cash streak observed in probing was 1 day against a 30-day zombie trigger).  Dissolution is proved in tests and in the separately labelled stressed demonstration in Entities/stressed_dissolution.md, not filled.

## Binding effects

- Wage differentiation changes the layer wage bill versus the flat bill by the amount above, and the price index changes real wages by town/band (see real wages above).
- The cumulative differentiation effect is negative in this run because the run starts with a skill index of 0 (no school graduates until primary graduations on day 33), so every worker is unskilled at 0.75x in the early period; end mean wages by town ($1.79-$2.03/day) are the cumulative means, not end-of-run spot wages.
- Borrowing is driven by real backbone shortfalls (negative treasuries), and the net position (treasury - total owed) is the government's true layer position; interest and default are layer obligations, not backbone treasury deductions, for the identity reason stated at the top of this file.
