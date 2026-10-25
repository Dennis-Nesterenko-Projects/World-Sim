# Run Summary — Companies, Corporations, Exchange, Bracket Taxes, Utilities, Generalised Waste Hauling

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No company formation, listing, trade, price move, or bankruptcy was scripted for a specific company.

## The fix for the courts-run regression — plainly

- Construction end state: 143 operations, construction investment capital $4,890.46, academia stage 4 (graduates 240).
- Services run (comparison): 157 operations, $43,747, stage 3. Courts run (comparison): 29 operations, $1,753, stage 0.
- Verdict: THE FIX WORKED on operations and academia -- 143 operations is not the courts collapse (29), and academia stage 4 beats both the services stage 3 and the courts stage 0. Capital is NOT directly comparable: services/courts capital included operating margins, while companies capital is INVESTMENT capital only (seed + documented investment inflows, minus site spending, mine subsidies, and hauling fees), so a lower capital figure here does not mean collapse -- operations and academia are the like-for-like measures.
- Court payments from company/corporation cash (total): $47,656.61; assessed but unpaid (party with no cash account, e.g. pop groups and 'Offender — town'): $12,111.42; court payments to untracked payees held in the shared pool: $10,703.37.
- First court payment from company cash in this run: day 23, Ironbridge -to-Power Distribution Works #1 (Ironbridge): fines rose by $510.00 that day; company cash $657.29 -> $639.29 (cash after includes that day's operating flows, so the fine is shown as the fines delta, not as the cash delta alone); construction investment capital $4,738.97 -> $4,409.89 (it did NOT fall by the fine amount -- the fine was paid from company cash, and capital moved that day only by its own investment flows).
- Court payments from shared construction capital in the whole run: $0.00 (zero by construction when the registry is active).

## Companies and corporations

- Companies total: 220, operating: 203, closed: 11 (including bankruptcies; see Companies.md).
- Corporations: 19 formed organically (first: (32, 'Ironbridge Timber Corporation — Ironbridge Timber-to-Lumber Works #1')).
- Total company cash: $4,772,209.42; total corporation cash: $18,216.32; governments treasuries total: $262,131.08; bank cash total: $1,097.86; construction investment capital: $4,890.46.
- Investment transfers (operating cash -> investment capital): $66,721.14; mine subsidies from investment capital: $8,492.32.
- Reconciliation: every transfer is accounted for as company cash, corporation cash, government treasuries, bank cash, or investment capital, except by documented production margins (operating revenue, utility billing, service revenue) and government spending/taxation.  Lantern company cash deltas are their own supply-chain flows, not bracket-taxed (see Caveats).

## Bracket taxes (replacing the flat 11%)

- Profit brackets (invented for this simulation, NOT a real country's code), on cumulative profit: first $500 at 5%, $500-$2,000 at 10%, $2,000-$5,000 at 15%, above $5,000 at 20%.  Tax due on cumulative profit is levied incrementally, capped at available cash (the remainder stays due).
- Personal/wage brackets by class tier (proxy, because individual wage data does not exist yet -- no household budgets): low 0% (exempt), medium 5%, high 10%, elite 15%, withheld by the employer company using the town's tier mix.
- Split across government levels in the old 5/3/2/1 ratio (shares 5/11, 3/11, 2/11, 1/11 of the bracket total).  The backbone's flat 11% for the day is reversed out of government revenue and back into investment capital before the bracket tax is levied, so no company pays both.
- Tax revenue by bracket: {'profit_5pct': 2901.8018974584, 'profit_10pct': 11261.808932574217, 'profit_15pct': 13820.21731983135, 'profit_20pct': 53307.66892828279, 'personal_low': 0.0, 'personal_medium': 1010.7350666666537, 'personal_high': 62.735280000000316, 'personal_elite': 10.455880000000013}
- Tax revenue by government level: {'country': 37443.374229460234, 'state': 22466.02453767637, 'county': 14977.349691784546, 'town': 7488.674845892273}
- Companies by cumulative-profit band at end: {'<=500': 106, '500-2000': 64, '2000-5000': 25, '>5000': 25}
- Policy interaction: brackets were fixed in this run; no policy change that shifted a bracket rate/threshold occurred in the run (policy-driven bracket shifts are proved in tests only, via the bracket functions, without voting).

## Stock exchange

- Exchange: Valdris Stock Exchange, operating, formed day 67, proto trading days 8.
- Listings: 31 total, 31 operating at end; trades: 318; dividends total: $18,871.87; delisted: [].
- Traders are cash-holding entities only (companies, corporations, banks). There are NO household retail investors in this build: there are no household budgets/savings yet, so pops do not buy shares individually.  An aggregate elite pool was NOT invented as a substitute.
- Shareholder register reconciles for every operating listing at end of run (see Exchange.md; validation passed: True).

## Utilities

- Utilities operating at end: 9 (see Utilities.md for delivered vs demand by town and kind).
- Water shortfall slows production next day via the grid hook (water factor multiplies the power factor); sewage shortfall raises next-day health-service demand; garbage shortfall raises the utility-grievance overlay and, above 50% shortfall, lowers authority trust.
- Within-town pipe/network detail is NOT modelled (as with within-town grid distribution) -- a stated simplification.

## Waste hauling, generalised (not junk-only)

- Streams modelled, all through the same hauling-demand mechanism: construction, demolition, industrial, household_overflow.  Construction/demolition refuse was Dennis's example; it is one stream among these, not a special category, and the hauler is a generic waste hauler.
- Generated by stream: {'construction': 1056.8806666666646, 'demolition': 534.8000000000001, 'industrial': 498.80000000000035, 'household_overflow': 40.20000000000002}
- Hauled by stream: {'construction': 1056.880666666665, 'demolition': 534.8000000000002, 'industrial': 472.76500000000016, 'household_overflow': 15.000000000000014}
- Waste haulers operating at end: 8; total hauled: 2079.4 units; disposal totals by town: {'Ironbridge': 1125.4416666666664, 'Lakeside': 519.7200000000006, 'Harrowfield': 434.28400000000056}
- Refuse-stall proof in this run: 263 backbone timeline stall entries with a refuse reason, 63 distinct sites stalled by refuse (site-level and town demolition-level blocks both fired).

## Generalisation rule, applied

- Examples were implemented as general mechanisms, not preset lists: every enterprise gets a company; tax brackets are a general schedule; utilities are a spec table (a new utility type is a new spec row); tickers and corporation names are generated; waste hauling is stream-general.
- Previously 'blocked' business types are blocked UNTIL their prerequisites exist, not permanently banned: bail bonds was blocked for lack of courts/bail/prisons -- courts now exist, so it is no longer blocked by courts, but it is still unformed because bail and prison prerequisites still do not exist; insurance is likewise unformed because a full loss-history model for insurable events does not yet exist.  Neither is built in this run.

## Honest caveats

- Lantern companies are NOT bracket-taxed in this build (their cash model predates the tax layer and includes large starting balances); they are also excluded from corporation mergers and from investment transfers (their starting balances are not construction investment -- reinvesting them once flooded investment capital to $2.17M in an early version).
- Public service companies (libraries) pay no profit tax and cannot bankrupt: their cost is paid by the town government in the backbone.
- Mines are subsidised from investment capital when their margin is negative (backbone design: mines enable downstream production); without the subsidy every mine bankrupted and construction collapsed in an early version.
- Grid generator/distributor companies are exempt from bankruptcy (their cash is backbone grid cash with a maintenance fallback).
- Service revenue and utility billing are not income-constrained (no household budgets yet -- household/family budgets are the NEXT milestone after companies, alongside communication/tech trees, and are NOT built here).
- Bank share assets are tracked at last trade value; a bank's balance sheet reconciles with that book value, not with current market value.
- Some service businesses bankrupted in the run (market businesses with no goods input, e.g. meals with no food supply yet) -- bankruptcy is proved in the run as well as in tests, and workers were displaced, not deleted.
- Validation: passed; gaps: []
- No LLM call, no voting, no families/dynasties, no god-mode, no rollback, no second country, no hardcoded ethnic identities, company/corporation names, or ticker lists.
