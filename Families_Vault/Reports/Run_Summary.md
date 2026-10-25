# Run Summary — Communication/Tech Trees (1995), Budgets (all three), Families/Dynasties

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No family formation, tech unlock, communication build, inheritance, or budget outcome was scripted for a specific entity.

## Families and dynasties

- Families total: 23 (important 17, pop 6).
- First important family: (2, 'Voss family — Ironbridge'); first pop family: (26, 'Shortage family — Ironbridge').
- Successions total: 18; first: (47, 'day 47: SUCCESSION in Voss family — Ironbridge: Chancellor Elena Voss -> Voss kin 3 (relationship 0.83, trigger: headship term ended (45 days)); office Chancellor of Valdris -> Chancellor of Valdris; family wealth $2,644.60 -> $2,644.60 (wealth held at family level, control passes, cash does not move between persons)').
- Dynasty corporate control: (21, 'Whitfield family — Ironbridge controls IRO-IRO (60/80 = 75%)'); families controlling a corporation at end: ['Marsh family — Ironbridge controls IRO-IRO (207/1000 = 21%), IRO-IRO3 (114/1000 = 11%)', 'Whitfield family — Ironbridge controls IRO-IRO2 (114/1000 = 11%)', 'Lindqvist family — Ironbridge controls IRO-IRO4 (100/1000 = 10%)', 'Tanaka family — Lakeside controls LAK-LAK (210/1000 = 21%)'].
- Families holding a government office at end: ['Voss family — Ironbridge — Chancellor of Valdris', 'Whitfield family — Ironbridge — County Executive of Northfield County', 'Fontaine family — Lakeside — County Executive of Southport County', 'Keller family — Ironbridge — Mayor of Ironbridge', 'Nair family — Lakeside — Mayor of Lakeside', 'Ortiz family — Harrowfield — Mayor of Harrowfield'].
- Family wealth total: $175,337.80 (cash $7,253.95, deposits $1,041.96, shares $167,041.89).
- Pop-pool cash at end: $46,750.46 (seeded $54,000, minus family seeds, plus trades/dividends).
- Individual pop investing moved from aggregate pools toward family accounts where families exist; aggregate pools REMAIN for non-family pops, so individual investing is NOT claimed complete.

## Communication and tech trees

- Telecom operating at end: 3 ([('Ironbridge', 20), ('Lakeside', 53), ('Harrowfield', 57)]).
- Tech tiers unlocked: [('Broadband Internet', 75), ('Recycling Efficiency', 71)].
- Tech tiers not unlocked: [('Mobile Internet', 0.5), ('Smartphone Mobile', 0.0)].
- Information delay by town at end: {'Ironbridge': 0, 'Lakeside': 0, 'Harrowfield': 0}; delayed signals delivered: 900, queued: 0.
- Starting technology is 1995, not morse; forward tiers are broadband, mobile internet, smartphone mobile, plus one non-communication tier (recycling efficiency) through the same framework.

## Budgets

- Household/family budgets: 23 families with income/spending/tax/savings reported in Budgets.md.
- Company budgets: 167 operating companies with planned vs actual and a decision in Budgets.md.
- Government budgets: 7 governments with planned vs actual and a response in Budgets.md; all reconcile: True.
- Income factor by town at end: {'Ironbridge': 1.0, 'Lakeside': 0.9999608836830912, 'Harrowfield': 0.9959831915277018} — service demand is multiplied by this factor (floor 0.75).
- Family bank deposits at end: $1,041.96 (household-savings component of bank deposits, where a bank operates in the family's town).

## Construction vs companies run

- Construction end state: 93 operations, construction investment capital $1,957.69, academia stage 4 (graduates 160).
- Companies run (comparison): 86 operations, stage 4.
- Exchange at end: Valdris Stock Exchange, listings 24, trades 383 (plus 621 direct family trades and 208 family appearances in exchange-round trades).

## Honest caveats

- Succession is NOT by ageing: age cohorts are not built. Succession triggers are headship term (45 days), home-company closure, or court role removal naming the home company.
- Family office succession updates the backbone government holder to the heir; if the heir's relationship < 0.60, the office is recorded as lost to the family and the backbone holder is left unchanged.
- Control stake is 10% + largest holder (documented sim proxy), not a claim that US law sets control at 10%.
- Family income/spending are external flows documented like service revenue (the backbone wage is $2/day for all workers and does not contain office pay or dividend income); family tax, dividends, share trades, and bank deposits ARE real transfers and reconcile.
- Aggregate pop pools remain for non-family pops; bank deposits for non-family pops are still the backbone's town-margin proxy, plus the new family-deposit component.
- Within-town wiring detail is not modelled (as with within-town grid distribution).
- Other tech branches beyond communication + recycling are framework-only in this milestone: a technology can be defined as a research problem, but only the tiers listed above were proved.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or ticker lists.
