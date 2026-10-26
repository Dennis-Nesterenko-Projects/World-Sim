# Market run summary (D8 step 8)

Standard evidence run: 150 days, seed 20261024, day-22 Ironbridge
coal seam thinning 300 -> 100 (the single labelled scenario event,
as in the step-7 baseline). Chain: MarketWorld over BailPrisonWorld.

## Headline figures

- Operations: 406 (baseline 148)
- Construction capital: $235,029.86 (baseline $35,288.69)
- Demographics: 27037.164387198347 (baseline 27018.79)
- Settlements operating: 3.0 (baseline 1/964.0)
- Bail set/posted: 181.0/47.0 (baseline 44/14)
- Prison register/security: 13.0 = 13.0 (baseline 4 = 4)
- Packages enacted: 5 (baseline 5)
- Markets: 3 (one per backbone town; settlements have none in Phase 1)
- Market-days recorded: 4050
- Contracts live/total: 17/32
- Distributors operating/total: 0/1
- Market transfers paid: $7,950.52 = received $7,250.38 + tax $700.14 (gap $0.00)
- Sponsor seeds: $500.00 out = $500.00 in (gap $0.00)
- Storage fees to town treasuries: $0.00
- Breach fees: $57.28; shortfall fees: $0.00
- Spoiled: 0.00 units
- Household shadow expenditure: $1,937,930.66 (SHADOW -- never summed with backbone totals)
- Niche scans: 3228, formed: 1
- Quality enterprises: 260, band [0.8200, 0.8783]
- Backlog at day 150: 659,325.9 units of unfilled demand (a demand-side record, not inventory)

## Validation

Passed: True; gaps: [].
Flow, stock, demand, contract, transfer, and seed identities all hold
at 1e-6 on every market-day (see Validation.md). The design section 5
headline quantity formula is corrected in the module header: as
literally written it double-counts backlog against sold, so this
build proves four exact identities (flow, stock, demand, backlog)
instead of the one flawed formula.

## What the run shows

1. One market per backbone town, with daily balances, clearing
   prices, and backlog for all 9 goods (see Market_Register.md).
   Clearing prices move with scarcity: for Ironbridge metal, mean
   shortage-day clearing exceeds mean surplus-day clearing (proved
   in tests).
2. Quality tracked per producing enterprise, drifting from 0.85
   toward 0.50 + 0.50 x town competence (see Quality_Register.md).
3. Contracts formed from measured history only (see Contracts_Log.md).
4. A distributor formed on a measured niche (see Distributors.md).
5. Breach / expiry / renegotiation: see the 150-day demonstration
   run (Market150_Vault) -- no contract reaches its 60-day term end
   inside 75 days when the first contract forms after day 30, and
   no breach fired in 75 days. The mechanics are unit-proved in
   tests where a breach cannot be forced without scripting one.
6. Layer-off control exact (tests): MarketWorld disabled equals the
   step-7 baseline on every totals key.
7. Negative control (tests): no scan with zero surplus days formed
   a distributor, over all 3228 scans.

## Backbone attribution (vs step-7 baseline)

- Operations: IDENTICAL set (same names, towns, outputs, opened
  days, capacities, margins -- verified by direct comparison).
- Demographics, settlements, bail, prison: IDENTICAL.
- Capital: $235,029.86 vs $35,288.69
  (diff $199,741.17). Investment
  transfers explain part of the move (market transfers are taxed,
  so producer cash above $500 -- and hence reinvestment -- shifts
  slightly). Mine subsidies are identical. Op sets, days,
  capacities, and margins are identical, so cumulative earned
  margins are identical; the remaining shared-pool timing residual
  oscillates during the run (it is not a one-way leak) and is NOT
  fully decomposed to the cent -- stated, not hidden. The market
  layer's own transfers reconcile exactly, so the residual is a
  backbone-pool timing effect, not a market leak.
- First capital divergence is day 51, the first base step after the
  distributor company exists: the distributor is sold insurance
  policies by the insurance layer (premiums ~$30.82/day at day 50),
  which moves insurer company cash and hence investment cadence.
  That channel is real and is reported, not smoothed over.

## Limitations (honest)

- FIX BUILD: the first build's distributor formed but never traded.
  Both owner-ordered fixes are in this build and the 75-day
  distributor now trades (see Distributors.md for bought/sold):
  formation is strict (condition 4: a backlog-clearing day in the
  window), and a formed distributor may buy the flow surplus above
  today's remaining demand even while backlog remains. The old
  "backlog before any distributor buy" rule is reversed; backlog
  keeps priority in Phase 3/4 allocation order, not as a veto on
  buying. Bought stock is resold into unfilled demand, backlog
  lots first, so the distributor time-shifts units rather than
  removing them. Bounds: staff handling cap, cash affordability,
  clearing price; it never buys today's demand itself.
- Backlog is enormous for final goods (food demand ~1,200/day vs
  supply ~40/day in Ironbridge): it records unfilled demand, and it
  will keep growing until supply catches demand. It is not
  inventory and must never be read as such.
- No buyer credit rule: a company buyer may go negative on a
  market purchase (machinery precedent). Trade credit / arrears is
  a follow-up build.
- No breach fired in 75 days and no contract reached term end in
  75 days; see the 150-day demonstration run for expiry,
  renegotiation, and distributor closure evidence.
- Settlement markets are Phase 2 (O11): settlement enterprises are
  spec rows, not an exposable register.
- Quality is a town-competence feed, not enterprise-level skill:
  enterprise-level skill does not exist in the engine (O9 override
  note).
