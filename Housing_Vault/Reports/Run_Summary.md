# Run Summary — Housing Market

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No housing build, rent change, mortgage, default, foreclosure, sale, or family move was scripted for a specific entity.

## Housing proof

- Housing stock at end: {'Ironbridge': 3270, 'Lakeside': 2443, 'Harrowfield': 1635} units (start Ironbridge 3,150 / Lakeside 2,363 / Harrowfield 1,575).
- Vacancy at end: {'Ironbridge': 404, 'Lakeside': 298, 'Harrowfield': 207} units ({'Ironbridge': 0.1235, 'Lakeside': 0.1222, 'Harrowfield': 0.1266}).
- Rent at end: {'Ironbridge': 1.9, 'Lakeside': 1.9, 'Harrowfield': 1.88} per unit per day (start $2.50 everywhere).
- Build projects completed: 13 (total started 13); first: (1, '20 units in Ironbridge').
- Families owning housing at end: 8 (families total 26).
- Rent collected (all towns, cumulative): $158,205.80.

## Mortgages

- Mortgages issued: 8; active at end: 8; repaid: 0; foreclosed: 0; sold (distress sale): 0.
- First mortgage: (56, 'day 56: MORTGAGE: Shortage family III — Ironbridge buys a small unit in Ironbridge for $289.67 (down $57.93, loan $231.74 at 3.00% from Credit — Ironbridge — Capital Shortage, payment $3.98/day over 60 days)').
- First foreclosure: ('none in run', '').
- First sale: ('none in run', '').
- First housing inheritance: (71, 'day 71: HOUSING INHERITED: housing_unit_0016 in Ironbridge passes to new head Shortage kin 1 of Shortage family — Ironbridge (family-level ownership, control passes, unit owner unchanged)').

## Construction vs families run

- Construction end state: 159 operations, construction investment capital $16,582.57, academia stage 4 (graduates 220).
- Families run (comparison): 93 operations, stage 4, 23 families.

## Honest caveats

- Aggregate occupancy remains for non-family pops: pop rental income is aggregate, not deducted from pop pools (see Housing.md); individual occupancy is modelled for families only.
- Family rent is the housing component of already-recorded family spending, re-routed to the landlord, not a second deduction — see vespera/housing.py for the accounting.
- Family landlords are not a run outcome: families own at most one unit, which they occupy, so landlord rent in the run goes to landlord companies.
- Build labour is part of the project cost, not a separate staff ledger (documented simplification, as with bank premises).
- Build materials are priced into project cost and recorded in a housing ledger, NOT drawn from the shared enterprise materials stock — bisecting the first housing run showed even a 1-unit shared-stock draw flipped operations 22 -> 14 at day 45, because the shared stock is a knife-edge bottleneck; see vespera/housing.py.
- Operations are HIGHER than the families run (159 vs 93, graduates 220 vs 160, capital $16,583 vs $1,958, academia stage 4 in both) — a trajectory difference, not a claimed improvement: previous runs have swung 29-157 operations between layers, and this run's late surge follows tools production unlocking after the bank chartered. It is reported, not smoothed over.
- Mortgages occur only in Ironbridge in the run, because it is the only town with an operating bank (chartered day 56); Lakeside/Harrowfield families could not borrow in the run, and that zero is reported, not filled in.
- Foreclosures (0 in run) and distress sales (0 in run) are proved in tests only; mortgage repayment is also unproved in the run (all 8 mortgages are still active at day 75, term 60 days, none yet matured).
- No ageing: succession and inheritance follow the families layer (headship term / company closure / court role removal), not age cohorts.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or housing types.
