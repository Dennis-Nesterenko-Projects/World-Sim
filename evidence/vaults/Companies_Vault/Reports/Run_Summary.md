# Run Summary — Companies, Corporations, Exchange, Bracket Taxes, Utilities, Generalised Waste Hauling

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No company formation, listing, trade, price move, or bankruptcy was scripted for a specific company.

## The fix for the courts-run regression — plainly

- Construction end state: 86 operations, construction investment capital $1,908.09, academia stage 4 (graduates 160).
- Services run (comparison): 157 operations, $43,747, stage 3. Courts run (comparison): 29 operations, $1,753, stage 0.
- Verdict: THE FIX WORKED on operations and academia -- 86 operations is not the courts collapse (29), and academia stage 4 beats both the services stage 3 and the courts stage 0. Capital is NOT directly comparable: services/courts capital included operating margins, while companies capital is INVESTMENT capital only (seed + documented investment inflows, minus site spending, mine subsidies, and hauling fees), so a lower capital figure here does not mean collapse -- operations and academia are the like-for-like measures.
- Court payments from company/corporation cash (total): $45,576.92; assessed but unpaid (party with no cash account, e.g. pop groups and 'Offender — town'): $11,091.20; court payments to untracked payees held in the shared pool: $10,508.27.
- First court payment from company cash in this run: day 23, Ironbridge -to-Power Distribution Works #1 (Ironbridge): fines rose by $510.00 that day; company cash $751.24 -> $733.24 (cash after includes that day's operating flows, so the fine is shown as the fines delta, not as the cash delta alone); construction investment capital $4,882.04 -> $4,552.95 (it did NOT fall by the fine amount -- the fine was paid from company cash, and capital moved that day only by its own investment flows).
- Court payments from shared construction capital in the whole run: $0.00 (zero by construction when the registry is active).

## Companies and corporations

- Companies total: 172, operating: 147, closed: 15 (including bankruptcies; see Companies.md).
- Corporations: 20 formed organically (first: (21, 'Ironbridge personal_care Corporation — Personal Care — Ironbridge — Care Shortage')).
- Total company cash: $4,616,769.42; total corporation cash: $74,621.79; governments treasuries total: $269,072.71; bank cash total: $2,154.37; construction investment capital: $1,908.09.
- Investment transfers (operating cash -> investment capital): $41,393.08; mine subsidies from investment capital: $6,508.48.
- Reconciliation: every transfer is accounted for as company cash, corporation cash, government treasuries, bank cash, or investment capital, except by documented production margins (operating revenue, utility billing, service revenue) and government spending/taxation.  Lantern company cash deltas are their own supply-chain flows, not bracket-taxed (see Caveats).

## Bracket taxes (replacing the flat 11%) — US-inspired schedules

- Corporate income tax: FLAT 21% on cumulative profit.  Current US federal corporate tax is a flat 21% rate, NOT a graduated schedule, so this build does NOT claim a graduated corporate bracket exists in current US federal law; the 21% is the combined-rate benchmark, split across levels by the 5/3/2/1 sharing rule (not a claim that US federal + state + local combined rates equal exactly 21% in any particular state).  Tax due is levied incrementally, capped at available cash (the remainder stays due).
- Personal/wage income tax: graduated brackets, US-inspired, on income by class tier (proxy, because individual wage data does not exist yet -- no household budgets): tier daily incomes low $2, medium $4, high $10, elite $30, annualised and taxed by a simplified US-inspired schedule (first $1,000 at 10%, $1,000-$3,000 at 12%, $3,000-$10,000 at 22%, above $10,000 at 24%) -- NOT current US federal law in full.  Withheld by the employer company using the town's tier mix.
- Split across government levels in the old 5/3/2/1 ratio (shares 5/11, 3/11, 2/11, 1/11 of the bracket total).  The backbone's flat 11% for the day is reversed out of government revenue and back into investment capital before the bracket tax is levied, so no company pays both.
- Tax revenue by bracket: {'corporate_flat_21pct': 91291.89420374863, 'personal_low': 3740.426666666655, 'personal_medium': 3293.713815525124, 'personal_high': 318.08527397260065, 'personal_elite': 154.24977168949948}
- Tax revenue by government level: {'country': 44908.34987800234, 'state': 26945.009926801293, 'county': 17963.339951200942, 'town': 8981.669975600471}
- Companies by cumulative-profit band at end: {'<=500': 89, '500-2000': 43, '2000-5000': 22, '>5000': 18}
- Policy interaction: brackets were fixed in this run; no policy change that shifted a bracket rate/threshold occurred in the run (policy-driven bracket shifts are proved in tests only, via the bracket functions, without voting).

## Stock exchange

- Exchange: Valdris Stock Exchange, operating, formed day 52, proto trading days 8.
- Listings: 20 total, 20 operating at end; trades: 359; dividends total: $21,682.55; delisted: [].
- Corporations are the normal listing entities (US-law distinction): a standalone company must incorporate before listing, and no exception is used in this build.  Every listing in this run is a corporation listing; standalone companies are never listed directly by the run step.
- Traders are cash-holding entities plus pop investor wealth pools (companies, corporations, banks, and pop pools).  Pops do NOT buy shares individually: there are no household budgets/savings yet, so pop investing runs through aggregate pools (one per town per class tier, seeded at $2 per capita split by tier mix, clearly labelled as an aggregate proxy, NOT individual household accounts).  Pop holdings are reported separately in Exchange.md; pop pool cash at end: $55,402.03 (seeded $54,000.00).
- Shareholder register reconciles for every operating listing at end of run (see Exchange.md; validation passed: True).

## Company budgets

- Every company/corporation has a documented daily budget plan (planned revenue, wages, maintenance, tax, investment) against which actual daily averages are reported, with variance, in Companies.md.  Household/family budgets and full government budget planning are NEXT-milestone work (with families/dynasties) and are NOT built here.

## Utilities

- Utilities operating at end: 9 (see Utilities.md for delivered vs demand by town and kind).
- Water shortfall slows production next day via the grid hook (water factor multiplies the power factor); sewage shortfall raises next-day health-service demand; garbage shortfall raises the utility-grievance overlay and, above 50% shortfall, lowers authority trust.
- Utilities default to public-leaning (town government-owned or government-chartered; town government funded their premises).  A government policy change via faction influence (NOT voting) can convert a utility to private operation (billing price x1.20); corruption as a mechanism is NOT modelled in this build -- the privatisation trigger (faction influence >= 0.80 + town trust < 0.40) is a policy-pressure factor, not a corruption model, and a full corruption model is next-milestone work.  Privatised utilities at end: 6 (see Utilities.md).
- Within-town pipe/network detail is NOT modelled (as with within-town grid distribution) -- a stated simplification.

## Waste hauling, generalised (not junk-only)

- Streams modelled, all through the same hauling-demand mechanism: construction, demolition, industrial, household_overflow.  Construction/demolition refuse was Dennis's example; it is one stream among these, not a special category, and the hauler is a generic waste hauler.
- Generated by stream: {'construction': 746.0994166666648, 'demolition': 787.6000000000001, 'industrial': 372.6, 'household_overflow': 0.0}
- Hauled by stream: {'construction': 746.0994166666651, 'demolition': 670.0350000000001, 'industrial': 344.59999999999997, 'household_overflow': 0.0}
- Waste haulers operating at end: 9; total hauled: 1760.7 units; disposal totals by town: {'Ironbridge': 974.4016666666661, 'Lakeside': 409.2600000000003, 'Harrowfield': 377.07275000000027}
- Refuse-stall proof in this run: 335 backbone timeline stall entries with a refuse reason, 72 distinct sites stalled by refuse (site-level and town demolition-level blocks both fired).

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
- Delisting of a listed company is proved in tests only, not in the run (delisted [] in the previous run; see Exchange.md for this run's delisted list).
- Pop investor pools are an aggregate proxy, NOT individual household accounts; individual household/family investing comes in the next milestone with budgets and families.  Pop dividends are untaxed in this build (personal tax on pop investment income awaits household budgets).
- Corporations persist even if all their members close (perpetual existence); no dissolution mechanism is built in this run.
- Validation: passed; gaps: []
- No LLM call, no voting, no families/dynasties, no god-mode, no rollback, no second country, no hardcoded ethnic identities, company/corporation names, or ticker lists.
