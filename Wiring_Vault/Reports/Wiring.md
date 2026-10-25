# Wiring

## 1. Labour supply wiring

Formula (before the backbone step, one-day lag): construction ledger population = demographics labour supply / LABOUR_SHARE (0.45), so the backbone labour pool property equals the demographics labour supply. The town population object is unchanged; only the labour ledger is wired.  No employed worker is removed by wiring (employment sits far below either pool).

- Ironbridge: wired pool at end 4985 (unwired constant 5400, delta -415); demographics supply 4985
- Lakeside: wired pool at end 3682 (unwired constant 4050, delta -368); demographics supply 3682
- Harrowfield: wired pool at end 2380 (unwired constant 2700, delta -320); demographics supply 2380

## 2. School demand wiring

Formula: trade-school cohort target = clamp(children * 0.01, 6, 24) per town, drawn from non_labour_population through the existing led.students path (counted once; the child cohort is a demand index, never a second subtraction). Academia intake is NOT wired (it happens only at site opening, not daily).

- Day 54: Ironbridge Housing_Material — Ironbridge — Skilled Demand: intake 24 (target 24, children 2511)
- Day 59: Ironbridge Lumber — Ironbridge — Skilled Demand: intake 24 (target 24, children 2503)
- Day 61: Ironbridge Metal — Ironbridge — Skilled Demand: intake 24 (target 24, children 2499)
- Day 65: Ironbridge Housing_Material — Ironbridge — Skilled Demand: intake 24 (target 24, children 2492)
- Day 70: Ironbridge Lumber — Ironbridge — Skilled Demand: intake 24 (target 24, children 2483)
- Day 72: Ironbridge Metal — Ironbridge — Skilled Demand: intake 24 (target 24, children 2479)
- Day 72: Ironbridge Tools — Ironbridge — Skilled Demand: intake 24 (target 24, children 2479)
- Day 73: Lakeside Housing_Material — Lakeside — Skilled Demand: intake 18 (target 18, children 1838)
- Day 76: Ironbridge Housing_Material — Ironbridge — Skilled Demand: intake 24 (target 24, children 2472)
- Day 81: Ironbridge Lumber — Ironbridge — Skilled Demand: intake 24 (target 24, children 2463)
- Day 82: Lakeside Lumber — Lakeside — Skilled Demand: intake 18 (target 18, children 1822)
- Day 83: Ironbridge Metal — Ironbridge — Skilled Demand: intake 24 (target 24, children 2460)
- Day 83: Ironbridge Tools — Ironbridge — Skilled Demand: intake 24 (target 24, children 2460)
- Day 83: Lakeside Tools — Lakeside — Skilled Demand: intake 18 (target 18, children 1820)
- Day 84: Lakeside Housing_Material — Lakeside — Skilled Demand: intake 18 (target 18, children 1818)
- Day 86: Ironbridge Cloth — Ironbridge — Skilled Demand: intake 24 (target 24, children 2455)
- Day 87: Ironbridge Housing_Material — Ironbridge — Skilled Demand: intake 24 (target 24, children 2453)

## 3. Settlement registry promotion

Each operating settlement enterprise is promoted to a registry Company (kind settlement_enterprise, cash mirrored, never added to a backbone total). Registry lookups (company_for_party / company_for_source) resolve them.  Backbone sponsor/advertiser selections iterate backbone towns only, so selections involving a settlement entity are counted below, not filled.

- Southport County New Town 1: Southport County New Town 1 General Goods (company company_0036, formed day 18)
- Southport County New Town 1: Southport County New Town 1 Transport Link (company company_0052, formed day 26)
- Northfield County New Town 2: Northfield County New Town 2 General Goods (company company_0064, formed day 36)
- Southport County New Town 1: Southport County New Town 1 General Services (company company_0072, formed day 42)
- Northfield County New Town 2: Northfield County New Town 2 Transport Link (company company_0075, formed day 44)
- Northfield County New Town 2: Northfield County New Town 2 General Services (company company_0136, formed day 60)

- Registry lookups: 640/640 successful
- Backbone selections involving a settlement entity: 0 (selections iterate backbone towns only)

## 4. Broadcast/online media in-run

Wiring hook: allow_medium_upgrade on the media world — a print outlet may be joined by a broadcast outlet once a telecom operates in its town, and by an online outlet once broadband unlocks.  No formation is scripted; proto days, sponsor cash, and premises days still apply.  Main run is 90 days because broadband unlocks on day 75 and an online outlet then still needs proto + premises days.

- Broadband unlocked day: 76
- Harrowfield broadcast: first operating day 60
- Harrowfield online: first operating day 78
- Harrowfield print: first operating day 57
- Ironbridge broadcast: first operating day 22
- Ironbridge online: first operating day 78
- Ironbridge print: first operating day 19
- Lakeside broadcast: first operating day 70
- Lakeside online: first operating day 78
- Lakeside print: first operating day 67

## 5. Bank failure in-run

Main-run bank failures: 0 (the main-run bank is healthy, so no organic failure is claimed).  Failure/resolution is proved in the separately labelled stressed run (see StressedBankRun.md), never presented as an organic failure.
