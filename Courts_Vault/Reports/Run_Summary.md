# Courts, trades, class, and cultures run summary (75 days, organic mode)

## Mode
- Main run mode: ORGANIC.  No quick-start seeding was called in this script.  Courts, trade schools, and cultures emerged from thresholds / trait drift in-run.  Quick-start counts are reported separately in Reports/QuickStart.md from a separate 10-day demonstration world; they do not feed this run.

## Design (see vespera/courts.py and vespera/trades.py)
- Disputes come only from existing systems: permit challenges, contract/supply disputes, loan disputes, labour/wage disputes. No dispute is scripted for a specific plaintiff, defendant, or day.
- Courts emerge: proto-mediation, then charter via routed permits, then premises, then staff from the skilled pool. Jurisdiction: town < $2,000, county $2,000-$10,000, state >= $10,000 or white-collar.  Fallback after 5 waiting days to the highest operating court available.
- Crime is abstract only: petty loss amounts, detection probabilities, fines, restitution, detention days, and white-collar fine multiples / restitution / role removal.  No method detail, no evasion tactics, in code, tests, or vault.
- Trade schools emerge like other institutions, for physical-goods outputs in the backbone taxonomy.  Students are drawn from the non-labour population (ledger students), instructors from the skilled pool (ledger faculty), graduates enter graduates_skilled_pool and the trade stock.  Informal skill gain is separate: employed labourers convert to skilled at town-ledger level, capped per town/trade per day, with a mentor ratio from the trade stock.
- Class tiers are derived from roles each day (see tier distribution below), not preset.  Low = labourers + all displaced; medium = remaining skilled; high = managers / professionals / faculty; elite = named holders + bank directors.
- Cultures are trait clusters, NOT event labels: generic continuous traits drift toward interacted-with pops under ONE generic rule, and a culture is recognised only when units have converged (distance < 0.20, size >= 100, age >= 20 days). There is NO lookup table, dict, or if/then chain mapping a named event to a named ethic or agenda in vespera/trades.py or vespera/courts.py.  Ethics/agendas in the vault are read out from measured trait centroids after clustering, in generic practice terms, and are not used as decision inputs; the only culture input to a court/dispute decision is the measured trait distance, bounded at 0.10.

## Courts
- Town Court — Ironbridge — petty_crime (town, Ironbridge, operating): charter day 20, formed day 23, staff 6, legitimacy 1.00, cases heard 130, fees $862, quick_started: False
- Town Court — Lakeside — permit (town, Lakeside, operating): charter day 61, formed day 64, staff 6, legitimacy 0.79, cases heard 14, fees $90, quick_started: False

## Disputes and cases
- Disputes filed total: 150, by kind: {'petty_crime': 35, 'contract': 26, 'white_collar': 20, 'permit': 55, 'labour': 14}
- Decided: 144, by outcome: {'dismissed_on_delay': 1, 'punished_petty': 34, 'settle': 30, 'punished_white_collar': 18, 'permit_reversed': 21, 'permit_upheld': 31, 'award': 2, 'dismiss': 7}
- Waiting (filed/appealed): 6
- Court fees total: $952, damages total: $9,037, fines total: $28,516, restitution total: $4,563
- Transfers conserve: in $51,068 = out $51,068
- Uncaught losses total: $72,271
- Clash cases (measured trait distance > 0): 4

## Crime proof
- Petty crimes filed (caught): 35, punished: 34
- White-collar crimes filed (caught): 20, punished: 18
- Detained at end by town: {'Ironbridge': 1.0, 'Lakeside': 0.0, 'Harrowfield': 0.0}
- Removed roles at end: 12

## Permit challenges
- Permit disputes filed: 55, upheld: 31, reversed: 21
- Reversed permits leading to a site starting: 3
- Reversed permits leading to documented compensation instead: 16

## Trade schools
- Housing_Material — Ironbridge — Skilled Demand (housing_material, Ironbridge, operating): charter day 58, formed day 60, instructors 4, graduates 12, cohorts 1, quick_started: False
- Metal — Ironbridge — Skilled Demand (metal, Ironbridge, operating): charter day 62, formed day 64, instructors 4, graduates 12, cohorts 1, quick_started: False
- School graduates total: 24
- Informal skill gains total: 95
- Trade stock by town/trade: {'Harrowfield/lumber': 1.9, 'Harrowfield/tools': 3.7, 'Ironbridge/housing_material': 29.1, 'Ironbridge/lumber': 16.6, 'Ironbridge/metal': 37.5, 'Ironbridge/tools': 12.1, 'Lakeside/housing_material': 2.6, 'Lakeside/lumber': 13.6, 'Lakeside/tools': 2.2}

## Class tiers per town (derived, workforce partition)
- Ironbridge: low 3780, medium 1615, high 26, elite 3, total 5424 (labour pool 5400 + graduates 24 + displaced 0)
- Lakeside: low 2835, medium 1210, high 4, elite 1, total 4050 (labour pool 4050 + graduates 0 + displaced 0)
- Harrowfield: low 1890, medium 807, high 2, elite 1, total 2700 (labour pool 2700 + graduates 0 + displaced 0)

## Cultures (trait clusters)
- Ironbridge — Intertown Exchange (Ironbridge, formed day 33): size 489, sectors ['Construction', 'Energy', 'Metal', 'Mine', 'Timber', 'Timber Camp', 'Tools'], dominant practice Intertown Exchange, centroid [0.62, 0.65, 0.29, 0.57], description: practices in this cluster, measured from trait centroid: Local Provision high (0.62); Intertown Exchange high (0.65); Shared Services low (0.29); Workshop Scale moderate (0.57)
- Lakeside — Shared Services (Lakeside, formed day 68): size 101, sectors ['Energy', 'Timber'], dominant practice Shared Services, centroid [0.47, 0.39, 0.76, 0.36], description: practices in this cluster, measured from trait centroid: Local Provision moderate (0.47); Intertown Exchange low (0.39); Shared Services high (0.76); Workshop Scale low (0.36)
- Culture events total: 2 (formed/merged/dissolved, see Timeline.md)

## Backbone end state (not broken)
- Construction operations: 29 across 8 outputs: {'power_distribution': 2, 'iron_ore': 2, 'coal': 2, 'timber': 2, 'metal': 5, 'tools': 8, 'housing_material': 4, 'energy': 4}
- Mines: 6, generators: 4, lines: 2
- Banks operating: 1, unions operating: 1
- Service businesses operating: 19
- Grid delivered vs demand at end: {'Ironbridge': (123.4, 37.1, 86.3, 0.65), 'Lakeside': (32.6, 0.0, 32.6, 0.5), 'Harrowfield': (19.6, 0.0, 19.6, 0.5)}
- Lantern assembly output (last day): 23.60 (quota 48), store price: $187.65
- Construction capital: $1,753.45, unified workforce: 1,005.60, graduates: 0, academia stage: 0
- Government budgets: Government of Valdris $87,899 (start $120,000, revenue $15,499, spending $47,600); Central Province $20,949 (start $30,000, revenue $9,699, spending $18,750); Northfield County $11,754 (start $15,000, revenue $5,754, spending $9,000); Southport County $7,046 (start $15,000, revenue $1,046, spending $9,000); Ironbridge Town Council $28,627 (start $5,000, revenue $32,224, spending $8,597); Lakeside Town Council $-3,574 (start $5,000, revenue $3,438, spending $12,012); Harrowfield Town Council $5,456 (start $5,000, revenue $2,706, spending $2,250)
- Validation passed: True; gaps: none
- Entity notes written incrementally: 59

## What was NOT built / honest caveats
- No LLM call, no voting/elections, no families/dynasties, no god-mode force/spawn notes, no second country, no rollback, no quarterly/yearly reports, no age cohorts.
- No bail bonds and no prison enterprise: detention is a labour-pool removal with a release day, not a prison system; bail bonds remain blocked.
- No household budgets: court fees/damages are paid from business cash, construction capital (enterprise/pop proxy), bank cash, or government treasuries, as documented per case; individual household cash is not tracked.
- Trade-school graduates are assumed to complete a cohort after 10 days (documented simplification); informal gains are town-level conversions, not per-worker tracking.
- Culture traits are town/sector aggregates, not individual people; a culture's size is the workforce in its member sectors, not a census of individuals.
- If a court, school, or culture did not form in a town in this run, that is stated by its absence above, not invented.
- BACKBONE REGRESSION, stated plainly: court transfers total $51,068 (fines $28,516 to governments, damages $9,037, restitution $4,563, fees $952), paid largely from the shared construction-capital proxy pool, because construction operations have no individual cash accounts in the backbone. Construction capital therefore ends at $1,753 (vs $43,747 in the services run), construction operations at 29 (vs 157), academia stage 0 (vs 3), and no food/medicine/cloth/furniture/fuel outputs formed in this run.  The court proofs still pass, but the courts layer starves the construction takeoff that the services run shows at days 60-70.  Government fine revenue is not recycled into construction in this build.  Separating enterprise cash from construction investment capital (or recycling fine revenue) is the recommended next accounting fix; it is NOT papered over here.
- Lakeside Town Council ends with a negative treasury (-$3,574: start $5,000 + revenue $3,438 - spending $12,012). Budgets still reconcile exactly; government spending is not capped at treasury in this build, so a council can overspend.
