# Situation report — Valdris, 30 days

Seed 20261024, single country Valdris only.  This is a narrative of what actually happened in 30 days, with every number cited from the run snapshots in Reports/Days/ — nothing here is invented, and a day with no recorded event says so plainly.

## Headline

- Days 1–30: operations 0 -> 12, construction investment capital $8,908.00 -> $11,490.75, academia stage 0 -> 1 (graduates 0 -> 0).
- Population 27,000.3 -> 27,007.6 (births 27.0, deaths 19.4 cumulative; labour supply 12,091.2).
- Integrated labour allocated 1,603.2 of supply 12,091.2, shortage 0.0 — no labour shortage in 30 days.
- Integrated deaths register all-cause 19.4 (disease 6.4, emergency 11.5, other 1.5; naive total 40.0, double-counted eliminated 20.6).
- First operations day: 5; first media company day: 19; first court day: 23; first exchange listing day: 21; first exchange trade day: 21; first settlement operating day: 18; first lab breakthrough day: 19; first patent granted day: 24.

## System by system

### Population and demographics

- Opening (day 1): population 27,000.3, labour supply 12,095.8
- Key changes over 30 days: births 27.0 and deaths 19.4 over 30 days; the deaths register attributes them within the all-cause total, never added.
- Closing (day 30): population 27,007.6, births 27.0, deaths 19.4, retirements 31.5, labour supply 12,091.2

### Construction and operations

- Opening (day 1): 0 operations, capital $8,908.00, stage 0
- Key changes over 30 days: operations build from day 5; capital moves with the backbone construction cycle, not with any layer ledger.
- Closing (day 30): 12 operations, capital $11,490.75, stage 1, graduates 0

### Governments and factions

- Opening (day 1): 5 factions, 0 policy changes
- Key changes over 30 days: faction influences and policy changes are in the daily files; no voting occurs (policy changes come through faction influence, by design).
- Closing (day 30): policy changes 1, treasuries total $191,133.16

### Companies, corporations, and the stock exchange

- Opening (day 1): 0 listings, 0 trades
- Key changes over 30 days: the exchange forms only once eligible companies exist; see the first-listing and first-trade days in the headline.
- Closing (day 30): 3 listings, 18 trades, 0 delisted; families 19; corporate tax paid $24,571.62 (loss-exclusion gap $205.87); dissolutions 0 in 30 days

### Taxes and utilities

- Opening (day 1): corporate tax paid $503.84
- Key changes over 30 days: utility demand is reported through the environment layer's utility multiplier (max 1.265 in 30 days).
- Closing (day 30): corporate tax paid $24,571.62; lantern tax $0.00 on lantern profit $0.00 (gap not closed in-run, as in the 75-day economy run); insurer tax $0.00 on insurer profit $0.00 (gap not closed in-run)

### Housing

- Opening (day 1): backbone housing stocks in the three original towns
- Key changes over 30 days: fire damage applied to housing condition 0.0133 (bounded write, cap 0.05 per town) — the one real backbone write in the integration layer, and the reason 30-day capital differs from a layer-only run.
- Closing (day 30): Ironbridge: stock 3,250, vacant 444.4, rent $2.26, condition 0.864; Lakeside: stock 2,443, vacant 348.8, rent $2.24, condition 0.865; Harrowfield: stock 1,635, vacant 242.2, rent $2.23, condition 0.862

### Insurance

- Opening (day 1): registry insurer cash and profit are read through the economy layer, not through a separate insurance snapshot
- Key changes over 30 days: insurance pricing still needs loss history; fire history is now created by the emergency layer (damage 1,530.0 in 30 days) but pricing it remains an insurance-layer decision.
- Closing (day 30): registry insurer cash $1,499.37, registry insurer profit $0.00 (insurer tax $0.00 — gap not closed in-run, as in the 75-day economy run); detailed insurer, policy, and claim records are NOT in this chain's snapshots (the insurance layer's ledgers are not wrapped by this backbone chain), so no policy or claim number is claimed for 30 days here — that is a snapshot boundary, not a claim that no policies exist

### Transport, vehicles, and infrastructure

- Opening (day 1): transport companies operating 0
- Key changes over 30 days: queues are the binding signal: rail, air, port, transit, and postal queues all grow where demand exceeds capacity, and are reported as queues, not filled.
- Closing (day 30): backbone transport passengers delivered 2,779.1 (fares $19,857.94); vehicle layer passengers delivered 1,371.1, manufactured 39.0; rail passengers delivered 3,314.5 (queued 1,134.6), air 1,288.2 (queued 112.4), ports goods 4,596.3 (queued 2,090.8); intra-town rides delivered 17,467.5 (unmet 4,246.7, labour access 0.942); mail delivered 8,491.6 (expired 146.0, queued 2,219.5, average delay 4.49 days)

### Media and communication

- Opening (day 1): 0 media companies
- Key changes over 30 days: media forms in Ironbridge first in 75-day runs; in 30 days see the first-media day in the headline.
- Closing (day 30): 4 media companies, spread events 52.0, spread grievance 9.516

### Security, emergency, health, and education

- Opening (day 1): emergency stations operating 0, health cases 0.0
- Key changes over 30 days: cross-system: disease deaths and emergency medical deaths are attributed WITHIN the all-cause register, never added; school graduations are 0 in 30 days (first primary graduation is day 33 in 75-day runs), so the skill feed is 0 here; unplaced children feed welfare eligibility in the safety-net layer.
- Closing (day 30): emergency stations operating 12, incidents 100 by kind {'medical': 35.0, 'fire': 23.0, 'rescue': 20.0, 'accident': 22.0}; medical treated 11.0, medical layer deaths 14.0, rescued 13.0, failed rescues 34.0; security forces operating 5, prison population 6.0, cases 31, deployments 12, oversight cases 7; health cases 340.6, hospitalisations 39.4, recovered 260.9, disease deaths 6.6, turned away 0, active 73.0, labour-days lost 0.0; schools operating 8.0, capacity 5,025.5, enrolled 5,025.5, graduates 0.0, unplaced today 913.1, teachers 102.0

### Safety net

- Opening (day 1): pensioners 3,780.6
- Key changes over 30 days: unemployment claims are 0 in 30 days (first claim is day 56 in 75-day runs) — the unemployment fund grows on contributions alone in this window.
- Closing (day 30): pensioners 3,797.1, pension payments $113,665.81, pension balance $33,315.96; unemployment claimants active 0.0, payments $0.00; welfare recipients 456.5, payments $9,686.92, balance $47,863.08; benefit income total $123,352.74

### Environment and weather

- Opening (day 1): Spring (the only season in a 30-day run; seasons are 90-day blocks)
- Key changes over 30 days: pollution -> disease risk is a ledger index (pollution-attributable 0.115 per 1,000), not a case write, so cases are never double-counted.
- Closing (day 30): rain 67 town-days, storm 6, flood 1, drought 20 days (3 episodes); pollution average 0.814, maximum 2.737; water 31,110.6, timber 20,554.3, soil 32,051.1; ecology forest 2,764.2, farmland 2,108.6, water body 1,610.7, wildlife 1,453.1, collapsed 0 for all types; utility multiplier maximum 1.265, construction multiplier maximum 1.000, health factor maximum 1.0068

### Religion and culture

- Opening (day 1): 0.0 organisations
- Key changes over 30 days: splits are 0 in 30 days (first split is around day 45 in 75-day runs); no organisation has dissolved or merged in this window.
- Closing (day 30): 6.0 organisations operating (religious 3.0, cultural 3.0), members 4,067.2 (memberships, not unique persons), leaders 47.0, events 12.0, attendance 3,222.9, splits 0.0, merges 0.0, dissolutions 0.0

### Innovation

- Opening (day 1): 0.0 labs
- Key changes over 30 days: patent holders are labs only; royalties are a layer ledger, not backbone company revenue.
- Closing (day 30): 3.0 labs operating, researchers 9.0, projects started 7.0, completed 6.0, breakthroughs 6.0, incremental 0.0, failures 0.0; patents filed 6.0, granted 2.0, pending 3.0, rejected 1.0, expired 0.0; licensing $16.50, grants $3,630.00

### Individualisation

- Opening (day 1): 3.0 pop landlords
- Key changes over 30 days: individual travellers are never summed with backbone transport passengers; pop landlords are never summed with family landlords or landlord companies; tenant rent is the same flow as landlord rent, counted once in the integrated ledger.
- Closing (day 30): 7.0 pop landlords operating, rent $359.10, personal rent tax $53.87 (15%, not corporate 21%), mortgage paid $87.00, mortgage balance $1,118.08; tenants 7.0 total, 7.0 active, 0.0 moved; individual travellers generated 233.0, delivered 196.0, in transit 19.0, queued 18.0, cancelled 0.0

### Integration itself

- Opening (day 1): layers run in parallel, reconciled after each backbone step
- Key changes over 30 days: money and debt transfers into family books and backbone treasuries stay ledger-only, for the stated reason in the integration run: both backbone identities are exact, and crediting a layer flow into either would break them unless the backbone were re-run with the new income.
- Closing (day 30): unified labour allocated 1,603.2 of 12,091.2 (shortage 0.0); unified money distinct transfers $123,728.34 (duplicate tenant-rent records eliminated $359.10); debt issued $0.00 (no government borrowing in 30 days — first borrowing is day 44 in 75-day runs); fire applied 0.0133 condition, unapplied 200.0 damage

## Town by town

The three original towns close below their starting populations (Ironbridge 12,000, Lakeside 9,000, Harrowfield 6,000) because 556.0 people migrated to Southport County New Town 1 (plus births and deaths in each town, listed below); Northfield County New Town 2 has no population in 30 days because it does not form until day 36–38 in 75-day runs.

- Harrowfield: population 5,860.8 (children 1,288.7, elderly 824.0, births 6.0, deaths 4.3); labour supply 2,623.8; deaths register all-cause 4.3; graduates injected 0.0; fire damage 620.0; housing stock 1,635, vacant 242.2, rent $2.23, condition 0.862
- Ironbridge: population 11,773.6 (children 2,588.8, elderly 1,655.4, births 11.9, deaths 8.6); labour supply 5,270.9; deaths register all-cause 8.6; graduates injected 0.0; fire damage 420.0; housing stock 3,250, vacant 444.4, rent $2.26, condition 0.864
- Lakeside: population 8,817.2 (children 1,938.8, elderly 1,239.7, births 8.9, deaths 6.4); labour supply 3,947.4; deaths register all-cause 6.4; graduates injected 0.0; fire damage 290.0; housing stock 2,443, vacant 348.8, rent $2.24, condition 0.865
- Southport County New Town 1: population 556.1 (children 122.3, elderly 78.0, births 0.2, deaths 0.2); labour supply 249.0; deaths register all-cause 0.2; graduates injected 0.0; fire damage 200.0; no backbone housing stock (settlement)

## Day by day

### Day 1

- Operations 0, capital $8,908.00, population 27,000.3.
- Day 1: first pop landlord in Ironbridge (mortgage $400.00)
- Day 1: first pop landlord in Lakeside (mortgage $0.00)
- Day 1: first pop landlord in Harrowfield (mortgage $0.00)
- Day 1: lab formed in Ironbridge (demand 240.0, researchers target 4)
- Day 1: lab formed in Lakeside (demand 180.0, researchers target 3)
- Day 1: lab formed in Harrowfield (demand 120.0, researchers target 2)
- Day 1: security_patrol Ironbridge Police — patrol effectiveness 9.0 (capacity 40, loyalty 0.90, budget $100,000); Valdris Army Detachment patrol 71.2 (capacity 300, loyalty 0.95, budget $500,000); no radical group active, response available not deployed
- Day 1: routed_permit_applied Ironbridge Workshop — Ironbridge Workshop applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 4
- Day 1: routed_permit_applied Northfield Inter-town Road — Northfield Inter-town Road applied at county level to Northfield County (County Executive Nora Whitfield), towns Ironbridge, Harrowfield, decision day 4
- Day 1: routed_permit_applied Ironbridge-Lakeside Power Line — Ironbridge-Lakeside Power Line applied at state level to Central Province (Governor Helena Marsh), towns Ironbridge, Lakeside, decision day 4
- Day 1: routed_permit_applied Valdris National Grid Backbone — Valdris National Grid Backbone applied at country level to Government of Valdris (Chancellor Elena Voss), towns Ironbridge, Lakeside, Harrowfield, decision day 4
- Day 1: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 1: petty_crime_caught dispute_0001 — petty crime in Ironbridge caught: loss $184, victim Store — Ironbridge, detection probability 0.41, case filed
- day 1: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- day 1: housing build started in Lakeside: 20 units, 3 days, cost $364.00
- day 1: housing build started in Harrowfield: 20 units, 3 days, cost $364.00
- Day 1: first storm in Lakeside (rain 4.2)
- Day 1: first pension payments in Ironbridge (1680 pensioners)
- Day 1: first welfare payments in Ironbridge (1320 recipients)
- Day 1: force forming: military in Valdris (target staff 150, base capacity 180)
- Day 1: force forming: police in Ironbridge (target staff 40, base capacity 48)
- Day 1: force forming: police in Lakeside (target staff 30, base capacity 36)
- Day 1: force forming: police in Harrowfield (target staff 20, base capacity 24)

### Day 2

- Operations 0, capital $8,908.00, population 27,000.5.
- day 2: FAMILY formed: Voss family — Ironbridge (important, founder Chancellor Elena Voss, tier elite, seed $300.00 transferred from pop pools in Ironbridge, office Chancellor of Valdris)
- day 2: FAMILY formed: Marsh family — Ironbridge (important, founder Governor Helena Marsh, tier elite, seed $300.00 transferred from pop pools in Ironbridge, office Governor of Central Province)
- day 2: FAMILY formed: Whitfield family — Ironbridge (important, founder County Executive Nora Whitfield, tier high, seed $300.00 transferred from pop pools in Ironbridge, office County Executive of Northfield County)
- day 2: FAMILY formed: Fontaine family — Lakeside (important, founder County Executive Dario Fontaine, tier high, seed $300.00 transferred from pop pools in Lakeside, office County Executive of Southport County)
- day 2: FAMILY formed: Keller family — Ironbridge (important, founder Mayor Tomas Keller of Ironbridge, tier high, seed $300.00 transferred from pop pools in Ironbridge, office Mayor of Ironbridge)
- day 2: FAMILY formed: Nair family — Lakeside (important, founder Mayor Priya Nair of Lakeside, tier high, seed $300.00 transferred from pop pools in Lakeside, office Mayor of Lakeside)
- day 2: FAMILY formed: Ortiz family — Harrowfield (important, founder Mayor Samuel Ortiz of Harrowfield, tier high, seed $300.00 transferred from pop pools in Harrowfield, office Mayor of Harrowfield)
- day 2: FAMILY formed: Thorne family — Ironbridge (important, founder Marcus Thorne, Industrial Bloc Leader, tier high, seed $300.00 transferred from pop pools in Ironbridge)
- day 2: FAMILY formed: Lindqvist family — Ironbridge (important, founder Ada Lindqvist, Agrarian League Leader, tier high, seed $300.00 transferred from pop pools in Ironbridge)
- day 2: FAMILY formed: Reyes family — Ironbridge (important, founder Hugo Reyes, Fiscal Conservative Leader, tier high, seed $300.00 transferred from pop pools in Ironbridge)
- day 2: FAMILY formed: Okonkwo family — Ironbridge (important, founder Mara Okonkwo, Labour Alliance Leader, tier high, seed $300.00 transferred from pop pools in Ironbridge)
- day 2: FAMILY formed: Berg family — Ironbridge (important, founder Jonas Berg, Green Accord Leader, tier high, seed $300.00 transferred from pop pools in Ironbridge)
- day 2: FAMILY formed: Halvorsen family — Ironbridge (important, founder Ingrid Halvorsen, Steel Works Director, tier high, seed $300.00 transferred from pop pools in Ironbridge)
- day 2: FAMILY formed: Tanaka family — Lakeside (important, founder Kenji Tanaka, Bottling Plant Director, tier high, seed $300.00 transferred from pop pools in Lakeside)
- day 2: FAMILY formed: Fernandez family — Harrowfield (important, founder Lucia Fernandez, Farm Cooperative Director, tier high, seed $300.00 transferred from pop pools in Harrowfield)
- day 2: FAMILY formed: Haddad family — Ironbridge (important, founder Dr. Amara Haddad, Hospital Director, tier high, seed $300.00 transferred from pop pools in Ironbridge)
- day 2: FAMILY formed: Adler family — Harrowfield (important, founder Principal Ruth Adler, Harrowfield High, tier high, seed $300.00 transferred from pop pools in Harrowfield)
- Day 2: proto_started Labour — Ironbridge — Shortage — proto-union practice in Ironbridge: cause Shortage
- Day 2: emergent_group Assembly Labourers — Quota Push, Shortage — Ironbridge — formed by threshold rule: 29 members, influence 0.37, output factor 0.81; demand $15,335 from tags ['quota_push', 'shortage']
- Day 2: seam_decision Director Selma Vance — seam action negotiate via mock_pragmatic (stand-in, NOT a model), rejected=False, effects {'quota': 48.0, 'wage_multiplier': 1.12, 'rehire_count': 20.0}; quota now 48, conflict stage negotiation
- Day 2: security_patrol Ironbridge Police — patrol effectiveness 9.0 (capacity 40, loyalty 0.90, budget $100,000); Valdris Army Detachment patrol 71.2 (capacity 300, loyalty 0.95, budget $500,000); no radical group active, response available not deployed
- Day 2: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 2: petty_crime_uncaught Store — Ironbridge — petty crime in Ironbridge uncaught: loss $76, victim Store — Ironbridge, detection probability 0.41
- Day 2: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $152, victim Store — Lakeside, detection probability 0.20
- day 2: Voss family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Marsh family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Whitfield family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Fontaine family — Lakeside rents a unit in Lakeside (rent $2.36/day)
- day 2: Keller family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Nair family — Lakeside rents a unit in Lakeside (rent $2.36/day)
- day 2: Ortiz family — Harrowfield rents a unit in Harrowfield (rent $2.36/day)
- day 2: Thorne family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Lindqvist family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Reyes family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Okonkwo family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Berg family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Halvorsen family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Tanaka family — Lakeside rents a unit in Lakeside (rent $2.36/day)
- day 2: Fernandez family — Harrowfield rents a unit in Harrowfield (rent $2.36/day)
- day 2: Haddad family — Ironbridge rents a unit in Ironbridge (rent $2.36/day)
- day 2: Adler family — Harrowfield rents a unit in Harrowfield (rent $2.36/day)

### Day 3

- Operations 0, capital $8,603.78, population 27,000.8.
- Day 3: R&D lab operating in Ironbridge (researchers target 4)
- Day 3: R&D lab operating in Lakeside (researchers target 3)
- Day 3: R&D lab operating in Harrowfield (researchers target 2)
- Day 3: religious organisation operating in Ironbridge (capacity 1200)
- Day 3: cultural organisation operating in Ironbridge (capacity 960)
- Day 3: religious organisation operating in Lakeside (capacity 900)
- Day 3: cultural organisation operating in Lakeside (capacity 720)
- Day 3: religious organisation operating in Harrowfield (capacity 600)
- Day 3: cultural organisation operating in Harrowfield (capacity 480)
- Day 3: transit operating in Ironbridge
- Day 3: postal operating in Ironbridge
- Day 3: transit operating in Lakeside
- Day 3: postal operating in Lakeside
- Day 3: transit operating in Harrowfield
- Day 3: postal operating in Harrowfield
- Day 3: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 3: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $186, victim Store — Lakeside, detection probability 0.20
- day 3: transport company premises building in Ironbridge: Ironbridge Transport (sponsor Ironbridge Steel Supply transferred $1,000.00 seed capital)
- Day 3: primary school operating in Harrowfield (capacity 748)
- Day 3: secondary school operating in Harrowfield (capacity 352)
- Day 3: primary school operating in Ironbridge (capacity 1496)
- Day 3: secondary school operating in Ironbridge (capacity 704)
- Day 3: primary school operating in Lakeside (capacity 1122)
- Day 3: secondary school operating in Lakeside (capacity 528)
- Day 3: hospital operating in Ironbridge (24 beds)
- Day 3: hospital operating in Lakeside (18 beds)
- Day 3: hospital operating in Harrowfield (12 beds)
- Day 3: fire station operating in Ironbridge (target staff 30)
- Day 3: ambulance station operating in Ironbridge (target staff 24)
- Day 3: rescue station operating in Ironbridge (target staff 15)
- Day 3: fire station operating in Lakeside (target staff 22)
- Day 3: ambulance station operating in Lakeside (target staff 18)
- Day 3: rescue station operating in Lakeside (target staff 11)
- Day 3: fire station operating in Harrowfield (target staff 15)
- Day 3: ambulance station operating in Harrowfield (target staff 12)
- Day 3: rescue station operating in Harrowfield (target staff 8)
- Day 3: vehicle manufacturer formed in Ironbridge (seed $1,000).
- Day 3: vehicle manufacturer formed in Lakeside (seed $1,000).
- Day 3: vehicle manufacturer formed in Harrowfield (seed $1,000).
- Day 3: force operating: military in Valdris
- Day 3: force operating: police in Ironbridge
- Day 3: force operating: police in Lakeside
- Day 3: force operating: police in Harrowfield

### Day 4

- Operations 0, capital $7,617.30, population 27,001.0.
- Day 4: rail operating in Ironbridge — Lakeside
- Day 4: rail operating in Ironbridge — Harrowfield
- Day 4: rail operating in Lakeside — Harrowfield
- Day 4: policy_change Central Province env_standard — Green Accord influence 0.22 reached 0.2: env_standard 0.1 -> 0.25; reference high-risk score 0.499 -> 0.472
- Day 4: routed_permit_approved_with_conditions Ironbridge Workshop — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.58): score 0.67, breakdown {'baseline': 0.5, 'economic': 0.076, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.044, 'support': 0.044, 'opposition': 0.0, 'trust': 0.02, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 4: routed_permit_approved_with_conditions Northfield Inter-town Road — decided at county level by Northfield County (County Executive Nora Whitfield, influence 0.62, approval 0.59): score 0.60, breakdown {'baseline': 0.5, 'economic': 0.095, 'safety_risk': -0.121, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.044, 'support': 0.044, 'opposition': 0.0, 'trust': 0.02, 'saturation': 0.0, 'office_holder': 0.024, 'country_backing': 0.0, 'effective_safety': 0.675}
- Day 4: routed_permit_approved_with_conditions Ironbridge-Lakeside Power Line — decided at state level by Central Province (Governor Helena Marsh, influence 0.68, approval 0.61): score 0.59, breakdown {'baseline': 0.5, 'economic': 0.079, 'safety_risk': -0.131, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.044, 'support': 0.044, 'opposition': 0.0, 'trust': 0.02, 'saturation': 0.0, 'office_holder': 0.036, 'country_backing': 0.0, 'effective_safety': 0.725}
- Day 4: routed_permit_approved_with_conditions Valdris National Grid Backbone — decided at country level by Government of Valdris (Chancellor Elena Voss, influence 0.90, approval 0.63): score 0.64, breakdown {'baseline': 0.5, 'economic': 0.135, 'safety_risk': -0.174, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.044, 'support': 0.044, 'opposition': 0.0, 'trust': 0.02, 'saturation': 0.0, 'office_holder': 0.08, 'country_backing': 0.0, 'effective_safety': 0.725}
- Day 4: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 4: petty_crime_uncaught Store — Harrowfield — petty crime in Harrowfield uncaught: loss $65, victim Store — Harrowfield, detection probability 0.20
- day 4: transport company premises building in Harrowfield: Harrowfield Transport (sponsor Harrowfield Housing — Rental transferred $1,000.00 seed capital)
- day 4: transport company premises building in Lakeside: Lakeside Transport (sponsor Lakeside General Store transferred $1,000.00 seed capital)
- day 4: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0001, cost $364.00, vacancy now 9.7%)
- day 4: HOUSING BUILT: 20 standard units in Lakeside (project housing_project_0002, cost $364.00, vacancy now 10.2%)
- day 4: HOUSING BUILT: 20 standard units in Harrowfield (project housing_project_0003, cost $364.00, vacancy now 10.5%)

### Day 5

- Operations 1, capital $6,528.94, population 27,001.3.
- Day 5: port operating in Ironbridge
- Day 5: port operating in Lakeside
- Day 5: port operating in Harrowfield
- Day 5: air operating in Ironbridge — Lakeside
- Day 5: air operating in Ironbridge — Harrowfield
- Day 5: air operating in Lakeside — Harrowfield
- Day 5: shared_tool_shortage Assembly Plant — shared tools stock 0.1 < wear 6.9: assembly tool factor 0.85 (construction sites drew from the same stock earlier today)
- Day 5: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 5: petty_crime_caught dispute_0002 — petty crime in Ironbridge caught: loss $153, victim Store — Ironbridge, detection probability 0.41, case filed
- day 5: transport company operating in Ironbridge: Ironbridge Transport (staff 3, first vehicle van)
- day 5: first route Ironbridge -> Lakeside: Ironbridge Transport, fare $12.00, freight $1.62
- day 5: first route Ironbridge -> Harrowfield: Ironbridge Transport, fare $12.00, freight $1.62
- day 5: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- day 5: housing build started in Lakeside: 20 units, 3 days, cost $364.00
- day 5: housing build started in Harrowfield: 20 units, 3 days, cost $364.00
- Day 5: outbreak strain_a emerged in Ironbridge (15 initial cases)
- Day 5: outbreak strain_b emerged in Lakeside (8 initial cases)
- Day 5: outbreak strain_c emerged in Lakeside (13 initial cases)

### Day 6

- Operations 1, capital $6,827.88, population 27,001.5.
- Day 6: airport operating in Ironbridge
- Day 6: airport operating in Lakeside
- Day 6: airport operating in Harrowfield
- Day 6: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 6: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 6: petty_crime_caught dispute_0003 — petty crime in Ironbridge caught: loss $80, victim Store — Ironbridge, detection probability 0.41, case filed
- Day 6: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $188, victim Store — Lakeside, detection probability 0.20
- day 6: transport company operating in Harrowfield: Harrowfield Transport (staff 3, first vehicle van)
- day 6: transport company operating in Lakeside: Lakeside Transport (staff 3, first vehicle van)
- day 6: first route Harrowfield -> Ironbridge: Harrowfield Transport, fare $12.00, freight $2.40
- day 6: first route Harrowfield -> Lakeside: Harrowfield Transport, fare $12.00, freight $2.40
- day 6: first route Lakeside -> Ironbridge: Lakeside Transport, fare $12.00, freight $2.40
- day 6: first route Lakeside -> Harrowfield: Lakeside Transport, fare $12.00, freight $2.40
- Day 6: transport operator formed in Ironbridge (layer fleet, seed $1,000).
- Day 6: transport operator formed in Lakeside (layer fleet, seed $1,000).

### Day 7

- Operations 1, capital $6,861.41, population 27,001.8.
- Day 7: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 7: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 7: petty_crime_caught dispute_0004 — petty crime in Harrowfield caught: loss $136, victim Store — Harrowfield, detection probability 0.20, case filed
- day 7: Ironbridge Transport buys a bus ($600.00, fleet 2)
- Day 7: outbreak strain_b emerged in Harrowfield (11 initial cases)
- Day 7: transport operator formed in Harrowfield (layer fleet, seed $1,000).
- Day 7: car manufactured in Ironbridge for private in Ironbridge at $178.80.
- Day 7: car manufactured in Lakeside for private in Lakeside at $178.80.
- Day 7: car manufactured in Harrowfield for private in Harrowfield at $178.80.

### Day 8

- Operations 1, capital $6,861.41, population 27,002.0.
- Day 8: charter_applied Labour — Ironbridge — Shortage — charter applied at town level to Ironbridge Town Council: proto active 7 days, 7 transactions, pooled $99, decision day 11
- Day 8: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 8: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 8: routed_permit_applied Labour — Ironbridge — Shortage Charter — Labour — Ironbridge — Shortage Charter applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 11
- day 8: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0004, cost $364.00, vacancy now 10.3%)
- day 8: HOUSING BUILT: 20 standard units in Lakeside (project housing_project_0005, cost $364.00, vacancy now 10.9%)
- day 8: HOUSING BUILT: 20 standard units in Harrowfield (project housing_project_0006, cost $364.00, vacancy now 11.6%)
- Day 8: outbreak strain_a emerged in Lakeside (10 initial cases)
- Day 8: outbreak strain_c emerged in Harrowfield (8 initial cases)
- Day 8: car manufactured in Ironbridge for private in Ironbridge at $178.80.
- Day 8: car manufactured in Lakeside for private in Lakeside at $178.80.
- Day 8: car manufactured in Harrowfield for private in Harrowfield at $178.80.

### Day 9

- Operations 1, capital $5,580.77, population 27,002.3.
- Day 9: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 9: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 9: dispute_filed dispute_0005 — contract dispute in Ironbridge: Ironbridge -to-Power Distribution Works #1 vs Ironbridge -to-Power Distribution Works #1, claim $500, merit 0.50, cause: supply shortfall / stalled sites in Ironbridge (14 stalled, unmet services 809), clash factor 0.00
- Day 9: petty_crime_caught dispute_0006 — petty crime in Ironbridge caught: loss $51, victim Store — Ironbridge, detection probability 0.41, case filed
- Day 9: petty_crime_uncaught Store — Harrowfield — petty crime in Harrowfield uncaught: loss $56, victim Store — Harrowfield, detection probability 0.20
- day 9: Ironbridge Transport buys a bus ($600.00, fleet 3)
- day 9: Harrowfield Transport buys a bus ($600.00, fleet 2)
- day 9: Lakeside Transport buys a bus ($600.00, fleet 2)
- day 9: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- day 9: housing build started in Lakeside: 20 units, 3 days, cost $364.00
- day 9: housing build started in Harrowfield: 20 units, 3 days, cost $364.00
- Day 9: car manufactured in Ironbridge for private in Ironbridge at $178.80.
- Day 9: car manufactured in Lakeside for private in Lakeside at $178.80.
- Day 9: car manufactured in Harrowfield for private in Harrowfield at $178.80.

### Day 10

- Operations 1, capital $5,438.13, population 27,002.5.
- day 10: expansion candidate Southport County New Town 1: proto complete in Lakeside (origins ['Ironbridge', 'Lakeside', 'Harrowfield'], charter routed to state authority state_central_province)
- Day 10: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 10: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 10: dispute_filed dispute_0007 — contract dispute in Ironbridge: Ironbridge -to-Power Distribution Works #1 vs Ironbridge -to-Power Distribution Works #1, claim $500, merit 0.50, cause: supply shortfall / stalled sites in Ironbridge (14 stalled, unmet services 820), clash factor 0.00
- Day 10: petty_crime_caught dispute_0008 — petty crime in Ironbridge caught: loss $179, victim Store — Ironbridge, detection probability 0.41, case filed
- Day 10: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $167, victim Store — Lakeside, detection probability 0.20
- Day 10: petty_crime_uncaught Store — Harrowfield — petty crime in Harrowfield uncaught: loss $72, victim Store — Harrowfield, detection probability 0.20
- day 10: Ironbridge Transport buys a bus ($600.00, fleet 4)

### Day 11

- Operations 1, capital $5,763.22, population 27,002.8.
- Day 11: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 11: routed_permit_delayed Labour — Ironbridge — Shortage Charter — delayed at town level (Ironbridge Town Council): score 0.54
- Day 11: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 11: petty_crime_uncaught Store — Ironbridge — petty crime in Ironbridge uncaught: loss $119, victim Store — Ironbridge, detection probability 0.41
- Day 11: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $144, victim Store — Lakeside, detection probability 0.20
- Day 11: petty_crime_caught dispute_0009 — petty crime in Harrowfield caught: loss $163, victim Store — Harrowfield, detection probability 0.20, case filed
- day 11: Ironbridge Transport buys a bus ($600.00, fleet 5)
- day 11: Harrowfield Transport buys a bus ($600.00, fleet 3)
- day 11: Lakeside Transport buys a bus ($600.00, fleet 3)

### Day 12

- Operations 2, capital $5,481.02, population 27,003.0.
- Day 12: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 12: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 12: petty_crime_uncaught Store — Harrowfield — petty crime in Harrowfield uncaught: loss $196, victim Store — Harrowfield, detection probability 0.20
- day 12: Ironbridge Transport buys a van ($300.00, fleet 6)
- day 12: Lakeside Transport buys a bus ($600.00, fleet 4)
- day 12: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0007, cost $364.00, vacancy now 10.9%)
- day 12: HOUSING BUILT: 20 standard units in Lakeside (project housing_project_0008, cost $364.00, vacancy now 11.7%)
- day 12: HOUSING BUILT: 20 standard units in Harrowfield (project housing_project_0009, cost $364.00, vacancy now 12.7%)
- day 12: CORRUPT DECISION (permit_flip) in Harrowfield: Harrowfield Housing — Rental paid $75.00 to holder Mayor Samuel Ortiz of Harrowfield (Harrowfield Town Council); payer cash $2,443.12 -> $2,368.12. denied permit permit_harrowfield_coal_3_40 (coal) re-filed as permit_harrowfield_coal_12_86 with corrupt appeal bonus 0.30
- day 12: CORRUPT DECISION (permit_flip) in Lakeside: Lakeside General Store paid $75.00 to holder Mayor Priya Nair of Lakeside (Lakeside Town Council); payer cash $532,153.66 -> $532,078.66. denied permit permit_lakeside_coal_3_43 (coal) re-filed as permit_lakeside_coal_12_87 with corrupt appeal bonus 0.30
- Day 12: outbreak strain_c emerged in Ironbridge (11 initial cases)
- Day 12: outbreak strain_a emerged in Harrowfield (13 initial cases)
- Day 12: military crackdown deployment to Ironbridge (staff 12, 3 days)
- Day 12: military crackdown deployment to Harrowfield (staff 12, 3 days)
- Day 12: military relief deployment to Lakeside (staff 12, 2 days)

### Day 13

- Operations 2, capital $5,204.06, population 27,003.3.
- day 13: CHARTER APPROVED for Southport County New Town 1 by state authority state_central_province (score 0.61 >= 0.50)
- Day 13: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 13: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 13: petty_crime_caught dispute_0010 — petty crime in Ironbridge caught: loss $103, victim Store — Ironbridge, detection probability 0.41, case filed
- day 13: Lakeside Transport buys a bus ($600.00, fleet 5)
- day 13: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- day 13: housing build started in Lakeside: 20 units, 3 days, cost $364.00
- Day 13: bus manufactured in Ironbridge for operator in Ironbridge at $276.00.
- Day 13: bus manufactured in Lakeside for operator in Lakeside at $276.00.
- Day 13: bus manufactured in Harrowfield for operator in Harrowfield at $276.00.

### Day 14

- Operations 2, capital $5,109.33, population 27,003.5.
- Day 14: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 14: routed_permit_delayed Labour — Ironbridge — Shortage Charter — delayed at town level (Ironbridge Town Council): score 0.54
- Day 14: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 14: petty_crime_uncaught Store — Ironbridge — petty crime in Ironbridge uncaught: loss $54, victim Store — Ironbridge, detection probability 0.41
- Day 14: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $104, victim Store — Lakeside, detection probability 0.20
- Day 14: petty_crime_uncaught Store — Harrowfield — petty crime in Harrowfield uncaught: loss $165, victim Store — Harrowfield, detection probability 0.20
- Day 14: bus manufactured in Ironbridge for operator in Ironbridge at $276.00.
- Day 14: bus manufactured in Lakeside for operator in Lakeside at $276.00.
- Day 14: bus manufactured in Harrowfield for operator in Harrowfield at $276.00.

### Day 15

- Operations 5, capital $4,869.32, population 27,003.8.
- Day 15: first religious event in Ironbridge (attendance 285)
- Day 15: first cultural event in Ironbridge (attendance 233)
- Day 15: first religious event in Lakeside (attendance 220)
- Day 15: first cultural event in Lakeside (attendance 179)
- Day 15: first religious event in Harrowfield (attendance 152)
- Day 15: first cultural event in Harrowfield (attendance 121)
- Day 15: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 15: routed_permit_applied Ironbridge Workshop — Ironbridge Workshop applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 18
- Day 15: routed_permit_applied Northfield Inter-town Road — Northfield Inter-town Road applied at county level to Northfield County (County Executive Nora Whitfield), towns Ironbridge, Harrowfield, decision day 18
- Day 15: routed_permit_applied Ironbridge-Lakeside Power Line — Ironbridge-Lakeside Power Line applied at state level to Central Province (Governor Helena Marsh), towns Ironbridge, Lakeside, decision day 18
- Day 15: routed_permit_applied Valdris National Grid Backbone — Valdris National Grid Backbone applied at country level to Government of Valdris (Chancellor Elena Voss), towns Ironbridge, Lakeside, Harrowfield, decision day 18
- Day 15: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 15: routed_permit_applied Meals — Ironbridge — Meal Shortage — Meals — Ironbridge — Meal Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 18
- Day 15: service_permit_applied Meals — Ironbridge — Meal Shortage — service permit applied at town level to Ironbridge Town Council: unmet meals_out demand 285/day in Ironbridge exceeds threshold 25; planned staff 10; decision day 18; demand was first unmet day 1
- Day 15: court_proto_started Town Court — Ironbridge — petty_crime — proto-court practice in Ironbridge: 8 unresolved disputes, 5 operations, dominant dispute kind petty_crime
- Day 15: white_collar_caught dispute_0011 — white-collar crime in Ironbridge caught at Ironbridge Coal-to-Coal Works #1: amount $1,573, audit detection probability 0.28
- Day 15: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $101, victim Store — Lakeside, detection probability 0.20
- Day 15: petty_crime_caught dispute_0012 — petty crime in Harrowfield caught: loss $125, victim Store — Harrowfield, detection probability 0.20, case filed
- day 15: CORRUPTION DETECTED in Harrowfield: permit_flip decision corrupt_0023 (payment $75.00, holder Mayor Samuel Ortiz of Harrowfield); investigation 3 days
- day 15: CORRUPTION DETECTED in Lakeside: permit_flip decision corrupt_0024 (payment $75.00, holder Mayor Priya Nair of Lakeside); investigation 3 days
- Day 15: first drought in Ironbridge (10-day rain 12.2)
- Day 15: bus manufactured in Ironbridge for operator in Ironbridge at $276.00.
- Day 15: bus manufactured in Lakeside for operator in Lakeside at $276.00.
- Day 15: bus manufactured in Harrowfield for operator in Harrowfield at $276.00.
- Day 15: military relief deployment to Harrowfield (staff 20, 2 days)

### Day 16

- Operations 6, capital $4,650.77, population 27,004.0.
- Day 16: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 16: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 16: routed_permit_applied Personal Care — Ironbridge — Care Shortage — Personal Care — Ironbridge — Care Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 19
- Day 16: service_permit_applied Personal Care — Ironbridge — Care Shortage — service permit applied at town level to Ironbridge Town Council: unmet personal_care demand 114/day in Ironbridge exceeds threshold 15; planned staff 15; decision day 19; demand was first unmet day 1
- Day 16: petty_crime_uncaught Store — Ironbridge — petty crime in Ironbridge uncaught: loss $169, victim Store — Ironbridge, detection probability 0.41
- Day 16: petty_crime_uncaught Store — Harrowfield — petty crime in Harrowfield uncaught: loss $153, victim Store — Harrowfield, detection probability 0.20
- day 16: accommodation premises building in Harrowfield: Harrowfield Inn (sponsor Harrowfield Housing — Rental transferred $500.00 seed capital)
- day 16: accommodation premises building in Lakeside: Lakeside Inn (sponsor Lakeside General Store transferred $500.00 seed capital)
- day 16: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0010, cost $364.00, vacancy now 11.4%)
- day 16: HOUSING BUILT: 20 standard units in Lakeside (project housing_project_0011, cost $364.00, vacancy now 12.4%)
- Day 16: first drought in Lakeside (10-day rain 14.8)

### Day 17

- Operations 7, capital $4,068.37, population 27,004.3.
- day 17: media premises building in Ironbridge: Ironbridge Print News (medium print, sponsor Ironbridge Steel Supply transferred $500.00 seed capital)
- Day 17: charter_approved Labour — Ironbridge — Shortage — charter approved (score 0.54 by Ironbridge Town Council); premises building starts: 3 days, materials {'lumber': 10.0, 'metal': 5.0, 'housing_material': 10.0}, cost $300
- Day 17: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 17: routed_permit_approved_with_conditions Labour — Ironbridge — Shortage Charter — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.59): score 0.54, breakdown {'baseline': 0.5, 'economic': 0.023, 'safety_risk': -0.075, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.022, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 17: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 17: routed_permit_applied Health Services — Ironbridge — Clinic Shortage — Health Services — Ironbridge — Clinic Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 20
- Day 17: routed_permit_applied Town Court — Ironbridge — petty_crime Charter — Town Court — Ironbridge — petty_crime Charter applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 20
- Day 17: service_permit_applied Health Services — Ironbridge — Clinic Shortage — service permit applied at town level to Ironbridge Town Council: unmet health_services demand 71/day in Ironbridge exceeds threshold 10; planned staff 12; decision day 20; demand was first unmet day 1
- Day 17: court_charter_applied Town Court — Ironbridge — petty_crime — charter applied at town level to Ironbridge Town Council: proto active 3 days, unresolved 9, decision day 20
- Day 17: petty_crime_caught dispute_0013 — petty crime in Lakeside caught: loss $116, victim Store — Lakeside, detection probability 0.20, case filed
- day 17: accommodation premises building in Ironbridge: Ironbridge Inn (sponsor Ironbridge Steel Supply transferred $500.00 seed capital)
- day 17: housing build started in Ironbridge: 20 units, 3 days, cost $364.00
- Day 17: military crackdown deployment to Lakeside (staff 27, 3 days)
- Day 17: media formation recorded: Ironbridge print

### Day 18

- Operations 7, capital $4,759.27, population 27,004.6.
- Day 18: first pop landlord in Southport County New Town 1 (mortgage $0.00)
- day 18: SETTLEMENT OPERATING: Southport County New Town 1 in Southport County (origins ['Ironbridge', 'Lakeside', 'Harrowfield'], migrants moved 400, population 400, housing 110 units, gov treasury $4,818.00)
- day 18: settlement enterprise in Southport County New Town 1: Southport County New Town 1 General Goods (seed $500.00 from settlement government)
- Day 18: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 18: routed_permit_approved Ironbridge Workshop — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.60): score 0.71, breakdown {'baseline': 0.5, 'economic': 0.076, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.075, 'support': 0.075, 'opposition': 0.0, 'trust': 0.024, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 18: routed_permit_approved_with_conditions Northfield Inter-town Road — decided at county level by Northfield County (County Executive Nora Whitfield, influence 0.62, approval 0.60): score 0.63, breakdown {'baseline': 0.5, 'economic': 0.095, 'safety_risk': -0.121, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.075, 'support': 0.075, 'opposition': 0.0, 'trust': 0.022, 'saturation': 0.0, 'office_holder': 0.024, 'country_backing': 0.0, 'effective_safety': 0.675}
- Day 18: routed_permit_approved_with_conditions Ironbridge-Lakeside Power Line — decided at state level by Central Province (Governor Helena Marsh, influence 0.68, approval 0.62): score 0.62, breakdown {'baseline': 0.5, 'economic': 0.079, 'safety_risk': -0.131, 'applicant_influence': 0.002, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.075, 'support': 0.075, 'opposition': 0.0, 'trust': 0.022, 'saturation': 0.0, 'office_holder': 0.036, 'country_backing': 0.0, 'effective_safety': 0.725}
- Day 18: routed_permit_approved Valdris National Grid Backbone — decided at country level by Government of Valdris (Chancellor Elena Voss, influence 0.90, approval 0.64): score 0.73, breakdown {'baseline': 0.5, 'economic': 0.135, 'safety_risk': -0.174, 'applicant_influence': 0.002, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.075, 'support': 0.075, 'opposition': 0.0, 'trust': 0.022, 'saturation': 0.0, 'office_holder': 0.08, 'country_backing': 0.05, 'effective_safety': 0.725}
- Day 18: routed_permit_approved_with_conditions Meals — Ironbridge — Meal Shortage — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.61): score 0.60, breakdown {'baseline': 0.5, 'economic': 0.041, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.026, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 18: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 18: routed_permit_applied Entertainment — Ironbridge — Leisure Shortage — Entertainment — Ironbridge — Leisure Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 21
- Day 18: service_permit_approved Meals — Ironbridge — Meal Shortage — permit approved (score 0.60 by Ironbridge Town Council); premises building starts: 3 days, materials {'lumber': 6.0, 'metal': 3.0, 'housing_material': 6.0}, cost $200
- Day 18: service_permit_applied Entertainment — Ironbridge — Leisure Shortage — service permit applied at town level to Ironbridge Town Council: unmet entertainment_leisure demand 142/day in Ironbridge exceeds threshold 20; planned staff 10; decision day 21; demand was first unmet day 1
- day 18: accommodation operating in Harrowfield: Harrowfield Inn (staff 5, rooms 20)
- day 18: accommodation operating in Lakeside: Lakeside Inn (staff 5, rooms 20)
- day 18: CORRUPTION CONVICTION in Harrowfield: permit_flip decision corrupt_0023: fine due $150.00, paid $75.00 from holder benefit ledger to Harrowfield Town Council treasury, unpaid $75.00; holder Mayor Samuel Ortiz of Harrowfield sanctioned (influence/approval/trust cut)
- day 18: CORRUPTION CONVICTION in Lakeside: permit_flip decision corrupt_0024: fine due $150.00, paid $75.00 from holder benefit ledger to Lakeside Town Council treasury, unpaid $75.00; holder Mayor Priya Nair of Lakeside sanctioned (influence/approval/trust cut)
- Day 18: force forming: police in Southport County New Town 1 (target staff 5, base capacity 6)
- Day 18: military relief deployment to Southport County New Town 1 (staff 20, 2 days)
- Day 18: military engineering deployment to Southport County New Town 1 (staff 20, 2 days)
- Day 18: settlement enterprise promoted to registry: Southport County New Town 1 General Goods in Southport County New Town 1 (company company_0036, cash $534.95)

### Day 19

- Operations 7, capital $4,658.92, population 27,004.8.
- Day 19: first breakthrough research outcome in Harrowfield (communication)
- day 19: media operating in Ironbridge: Ironbridge Print News (medium print, staff 5, stance Industrial Bloc)
- day 19: Ironbridge Print News files high-grievance news from Ironbridge (grievance 0.92, delay 1 days)
- Day 19: institution_opened Labour — Ironbridge — Shortage — formal union opened in Ironbridge: staff 5 hired from Ironbridge labour pool, premises cost $300, stalled 0 days, legitimacy 0.60
- Day 19: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 19: routed_permit_approved_with_conditions Personal Care — Ironbridge — Care Shortage — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.62): score 0.62, breakdown {'baseline': 0.5, 'economic': 0.061, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.028, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 19: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 19: routed_permit_applied Repair Services — Ironbridge — Repair Shortage — Repair Services — Ironbridge — Repair Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 22
- Day 19: service_permit_approved Personal Care — Ironbridge — Care Shortage — permit approved (score 0.62 by Ironbridge Town Council); premises building starts: 3 days, materials {'lumber': 6.0, 'metal': 3.0, 'housing_material': 6.0}, cost $200
- Day 19: service_permit_applied Repair Services — Ironbridge — Repair Shortage — service permit applied at town level to Ironbridge Town Council: unmet repair_services demand 54/day in Ironbridge exceeds threshold 10; planned staff 11; decision day 22; demand was first unmet day 1
- Day 19: petty_crime_uncaught Store — Ironbridge — petty crime in Ironbridge uncaught: loss $53, victim Store — Ironbridge, detection probability 0.41
- Day 19: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $194, victim Store — Lakeside, detection probability 0.20
- Day 19: petty_crime_caught dispute_0014 — petty crime in Harrowfield caught: loss $176, victim Store — Harrowfield, detection probability 0.20, case filed
- day 19: accommodation operating in Ironbridge: Ironbridge Inn (staff 5, rooms 20)
- day 19: corrupt permit flip SUCCEEDED in Harrowfield: permit_harrowfield_coal_12_86 approved (source permit_harrowfield_coal_3_40 was denied)
- day 19: corrupt permit flip SUCCEEDED in Lakeside: permit_lakeside_coal_12_87 approved (source permit_lakeside_coal_3_43 was denied)
- Day 19: first storm in Harrowfield (rain 4.3)
- Day 19: bus manufactured in Ironbridge for operator in Ironbridge at $276.00.
- Day 19: bus manufactured in Lakeside for operator in Lakeside at $276.00.
- Day 19: bus manufactured in Harrowfield for operator in Harrowfield at $276.00.

### Day 20

- Operations 7, capital $5,337.86, population 27,005.1.
- day 20: media premises building in Ironbridge: Ironbridge Broadcast News (medium broadcast, sponsor Ironbridge Steel Supply transferred $500.00 seed capital)
- Day 20: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 20: routed_permit_approved_with_conditions Health Services — Ironbridge — Clinic Shortage — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.63): score 0.63, breakdown {'baseline': 0.5, 'economic': 0.072, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.03, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 20: routed_permit_approved_with_conditions Town Court — Ironbridge — petty_crime Charter — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.64): score 0.59, breakdown {'baseline': 0.5, 'economic': 0.025, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.032, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 20: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 20: routed_permit_applied Meals — Ironbridge — Meal Shortage — Meals — Ironbridge — Meal Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 23
- Day 20: service_permit_approved Health Services — Ironbridge — Clinic Shortage — permit approved (score 0.63 by Ironbridge Town Council); premises building starts: 4 days, materials {'lumber': 6.0, 'metal': 3.0, 'housing_material': 6.0}, cost $200
- Day 20: service_opened Meals — Ironbridge — Meal Shortage — service business opened in Ironbridge: staff 10 hired from Ironbridge labour pool (free pool now 4578), quality 1.00, funding market; premises stalled 0 days; demand first unmet day 1
- Day 20: labour_competition Meals — Ironbridge — Meal Shortage — labour competition in Ironbridge: service hiring 10 workers while construction sites are active in the same town; free pool now 4578
- Day 20: service_permit_applied Meals — Ironbridge — Meal Shortage — service permit applied at town level to Ironbridge Town Council: unmet meals_out demand 263/day in Ironbridge exceeds threshold 25; planned staff 10; decision day 23; demand was first unmet day 1
- Day 20: court_charter_approved Town Court — Ironbridge — petty_crime — charter approved (score 0.59 by Ironbridge Town Council); premises building starts: 4 days, materials {'lumber': 15.0, 'metal': 10.0, 'housing_material': 15.0}, cost $800
- Day 20: petty_crime_uncaught Meals — Ironbridge — Meal Shortage — petty crime in Ironbridge uncaught: loss $152, victim Meals — Ironbridge — Meal Shortage, detection probability 0.41
- Day 20: petty_crime_caught dispute_0015 — petty crime in Lakeside caught: loss $159, victim Store — Lakeside, detection probability 0.20, case filed
- Day 20: petty_crime_uncaught Store — Harrowfield — petty crime in Harrowfield uncaught: loss $178, victim Store — Harrowfield, detection probability 0.20
- day 20: HOUSING BUILT: 20 standard units in Ironbridge (project housing_project_0012, cost $364.00, vacancy now 13.4%)
- Day 20: primary school operating in Southport County New Town 1 (capacity 51)
- Day 20: secondary school operating in Southport County New Town 1 (capacity 24)
- Day 20: hospital operating in Southport County New Town 1 (10 beds)
- Day 20: outbreak strain_b emerged in Ironbridge (15 initial cases)
- Day 20: fire station operating in Southport County New Town 1 (target staff 3)
- Day 20: ambulance station operating in Southport County New Town 1 (target staff 3)
- Day 20: rescue station operating in Southport County New Town 1 (target staff 3)
- Day 20: vehicle manufacturer formed in Southport County New Town 1 (seed $1,000).
- Day 20: bus manufactured in Ironbridge for operator in Ironbridge at $276.00.
- Day 20: bus manufactured in Lakeside for operator in Lakeside at $276.00.
- Day 20: bus manufactured in Harrowfield for operator in Harrowfield at $276.00.
- Day 20: force operating: police in Southport County New Town 1
- Day 20: media formation recorded: Ironbridge broadcast

### Day 21

- Operations 8, capital $5,311.77, population 27,005.3.
- Day 21: rail operating in Ironbridge — Southport County New Town 1
- Day 21: rail operating in Lakeside — Southport County New Town 1
- Day 21: rail operating in Harrowfield — Southport County New Town 1
- Day 21: proto_started Credit — Harrowfield — Capital Shortage — proto-bank practice in Harrowfield: cause Capital Shortage
- Day 21: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 21: routed_permit_approved_with_conditions Entertainment — Ironbridge — Leisure Shortage — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.65): score 0.60, breakdown {'baseline': 0.5, 'economic': 0.036, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.034, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 21: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 21: routed_permit_applied Library — Ironbridge — Reading Shortage — Library — Ironbridge — Reading Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 24
- Day 21: service_permit_approved Entertainment — Ironbridge — Leisure Shortage — permit approved (score 0.60 by Ironbridge Town Council); premises building starts: 3 days, materials {'lumber': 6.0, 'metal': 3.0, 'housing_material': 6.0}, cost $200
- Day 21: service_opened Personal Care — Ironbridge — Care Shortage — service business opened in Ironbridge: staff 15 hired from Ironbridge labour pool (free pool now 4509), quality 1.00, funding market; premises stalled 0 days; demand first unmet day 1
- Day 21: labour_competition Personal Care — Ironbridge — Care Shortage — labour competition in Ironbridge: service hiring 15 workers while construction sites are active in the same town; free pool now 4509
- Day 21: service_permit_applied Library — Ironbridge — Reading Shortage — service permit applied at town level to Ironbridge Town Council: unmet library demand 263/day in Ironbridge exceeds threshold 25; planned staff 7; decision day 24; demand was first unmet day 1
- day 21: LISTED Ironbridge personal_care Corporation — Personal Care — Ironbridge — Care Shortage as IRO-IRO at $2.78 (cash $0.00, profit $1,560.59, workforce 15, corporation)
- day 21: DIVIDEND IRO-IRO paid $12.91 ($0.2583/share) by Ironbridge personal_care Corporation — Personal Care — Ironbridge — Care Shortage
- Day 21: dispute_filed dispute_0016 — contract dispute in Ironbridge: Ironbridge -to-Power Distribution Works #1 vs Ironbridge Iron Ore-to-Iron Ore Works #1, claim $500, merit 0.50, cause: supply shortfall / stalled sites in Ironbridge (17 stalled, unmet services 795), clash factor 0.10
- Day 21: petty_crime_uncaught Meals — Ironbridge — Meal Shortage — petty crime in Ironbridge uncaught: loss $116, victim Meals — Ironbridge — Meal Shortage, detection probability 0.41
- Day 21: petty_crime_uncaught Store — Harrowfield — petty crime in Harrowfield uncaught: loss $163, victim Store — Harrowfield, detection probability 0.20
- Day 21: bus manufactured in Ironbridge for operator in Ironbridge at $276.00.
- Day 21: bus manufactured in Lakeside for operator in Lakeside at $276.00.
- Day 21: bus manufactured in Harrowfield for operator in Harrowfield at $276.00.

### Day 22

- Operations 8, capital $5,170.81, population 27,005.6.
- Day 22: SCRIPTED RUN SCENARIO (labelled, not an LLM decision): Ironbridge coal potential 300 -> 100/day. No closure is scripted; closures follow from the starvation rule.
- Day 22: air operating in Ironbridge — Southport County New Town 1
- Day 22: air operating in Lakeside — Southport County New Town 1
- Day 22: air operating in Harrowfield — Southport County New Town 1
- day 22: media operating in Ironbridge: Ironbridge Broadcast News (medium broadcast, staff 5, stance Industrial Bloc)
- Day 22: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 22: routed_permit_approved_with_conditions Repair Services — Ironbridge — Repair Shortage — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.66): score 0.63, breakdown {'baseline': 0.5, 'economic': 0.065, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.036, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 22: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 22: service_permit_approved Repair Services — Ironbridge — Repair Shortage — permit approved (score 0.63 by Ironbridge Town Council); premises building starts: 3 days, materials {'lumber': 6.0, 'metal': 3.0, 'housing_material': 6.0}, cost $200
- Day 22: petty_crime_uncaught Store — Harrowfield — petty crime in Harrowfield uncaught: loss $89, victim Store — Harrowfield, detection probability 0.20
- Day 22: military crackdown deployment to Harrowfield (staff 30, 3 days)

### Day 23

- Operations 8, capital $5,090.87, population 27,005.8.
- day 23: media premises building in Ironbridge: Ironbridge Broadcast News (medium broadcast, sponsor Ironbridge Steel Supply transferred $500.00 seed capital)
- Day 23: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 23: routed_permit_approved_with_conditions Meals — Ironbridge — Meal Shortage — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.67): score 0.61, breakdown {'baseline': 0.5, 'economic': 0.041, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.038, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 23: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 23: routed_permit_applied Health Services — Ironbridge — Clinic Shortage — Health Services — Ironbridge — Clinic Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 26
- Day 23: service_permit_approved Meals — Ironbridge — Meal Shortage — permit approved (score 0.61 by Ironbridge Town Council); premises building starts: 3 days, materials {'lumber': 6.0, 'metal': 3.0, 'housing_material': 6.0}, cost $200
- Day 23: service_opened Health Services — Ironbridge — Clinic Shortage — service business opened in Ironbridge: staff 12 hired from Ironbridge labour pool (free pool now 4426), quality 1.00, funding market; premises stalled 0 days; demand first unmet day 1
- Day 23: labour_competition Health Services — Ironbridge — Clinic Shortage — labour competition in Ironbridge: service hiring 12 workers while construction sites are active in the same town; free pool now 4426
- Day 23: service_opened Entertainment — Ironbridge — Leisure Shortage — service business opened in Ironbridge: staff 10 hired from Ironbridge labour pool (free pool now 4416), quality 1.00, funding market; premises stalled 0 days; demand first unmet day 1
- Day 23: labour_competition Entertainment — Ironbridge — Leisure Shortage — labour competition in Ironbridge: service hiring 10 workers while construction sites are active in the same town; free pool now 4416
- Day 23: service_permit_applied Health Services — Ironbridge — Clinic Shortage — service permit applied at town level to Ironbridge Town Council: unmet health_services demand 66/day in Ironbridge exceeds threshold 10; planned staff 11; decision day 26; demand was first unmet day 1
- Day 23: court_opened Town Court — Ironbridge — petty_crime — court opened in Ironbridge (town jurisdiction): staff 6 hired from skilled pool, premises stalled 0 days, legitimacy 0.65
- Day 23: dispute_filed dispute_0017 — contract dispute in Ironbridge: Ironbridge -to-Power Distribution Works #1 vs Ironbridge Iron Ore-to-Iron Ore Works #1, claim $500, merit 0.50, cause: supply shortfall / stalled sites in Ironbridge (20 stalled, unmet services 683), clash factor 0.10
- Day 23: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $135, victim Store — Lakeside, detection probability 0.20
- Day 23: case_dismissed_on_delay dispute_0001 — case dismissed on delay in Town Court — Ironbridge — petty_crime after 22 days waiting; legitimacy 0.63
- Day 23: petty_punished dispute_0002 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 11 days, score 0.63
- Day 23: petty_punished dispute_0003 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 7 days, score 0.63
- Day 23: petty_punished dispute_0004 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 10 days, score 0.63
- Day 23: case_settle dispute_0005 — settlement in Town Court — Ironbridge — petty_crime: $250 (50% of claim) from Ironbridge -to-Power Distribution Works #1 to Ironbridge -to-Power Distribution Works #1, score 0.45
- Day 23: petty_punished dispute_0006 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 5 days, score 0.68
- Day 23: case_settle dispute_0007 — settlement in Town Court — Ironbridge — petty_crime: $250 (50% of claim) from Ironbridge -to-Power Distribution Works #1 to Ironbridge -to-Power Distribution Works #1, score 0.50
- Day 23: petty_punished dispute_0008 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 13 days, score 0.68
- Day 23: petty_punished dispute_0009 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 12 days, score 0.69
- Day 23: petty_punished dispute_0010 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 8 days, score 0.69
- Day 23: white_collar_punished dispute_0011 — white-collar punished in Town Court — Ironbridge — petty_crime: fine $0 (2x amount), restitution $0, role removed for 30 days, score 0.69
- Day 23: petty_punished dispute_0012 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 10 days, score 0.69
- day 23: CORRUPT DECISION (utility_privatisation) in Ironbridge: Ironbridge Steel Supply paid $75.00 to holder Mayor Tomas Keller of Ironbridge (Ironbridge Town Council); payer cash $497,261.59 -> $497,186.59. garbage utility in Ironbridge privatised by payment (price x1.20 from next billing); billed at flip $93.15
- Day 23: first flood in Harrowfield (rain 4.7)
- Day 23: outbreak strain_b emerged in Southport County New Town 1 (10 initial cases)
- Day 23: media formation recorded: Ironbridge broadcast

### Day 24

- Operations 9, capital $5,279.23, population 27,006.1.
- Day 24: first patent granted in Harrowfield (communication)
- Day 24: proto_started Credit — Lakeside — Capital Shortage — proto-bank practice in Lakeside: cause Capital Shortage
- Day 24: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 24: routed_permit_approved_with_conditions Library — Ironbridge — Reading Shortage — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.68): score 0.59, breakdown {'baseline': 0.5, 'economic': 0.021, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.04, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 24: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 24: service_permit_approved Library — Ironbridge — Reading Shortage — permit approved (score 0.59 by Ironbridge Town Council); premises building starts: 4 days, materials {'lumber': 6.0, 'metal': 3.0, 'housing_material': 6.0}, cost $300
- Day 24: service_opened Repair Services — Ironbridge — Repair Shortage — service business opened in Ironbridge: staff 11 hired from Ironbridge labour pool (free pool now 4339), quality 1.00, funding market; premises stalled 0 days; demand first unmet day 1
- Day 24: labour_competition Repair Services — Ironbridge — Repair Shortage — labour competition in Ironbridge: service hiring 11 workers while construction sites are active in the same town; free pool now 4339
- day 24: LISTED Ironbridge entertainment_leisure Corporation — Entertainment — Ironbridge — Leisure Shortage as IRO-IRO2 at $3.40 (cash $0.00, profit $1,964.91, workforce 10, corporation)
- day 24: DIVIDEND IRO-IRO2 paid $25.17 ($0.5035/share) by Ironbridge entertainment_leisure Corporation — Entertainment — Ironbridge — Leisure Shortage
- Day 24: dispute_filed dispute_0018 — permit dispute in Lakeside: Mine applicants — Lakeside vs Lakeside Town Council, claim $1,000, merit 0.95, cause: permit denied for iron_ore (score 0.38), clash factor 0.00
- Day 24: dispute_filed dispute_0019 — permit dispute in Harrowfield: Mine applicants — Harrowfield vs Harrowfield Town Council, claim $1,350, merit 0.86, cause: permit denied for iron_ore (score 0.34), clash factor 0.00
- Day 24: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $127, victim Store — Lakeside, detection probability 0.20
- Day 24: petty_punished dispute_0013 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 9 days, score 0.69
- Day 24: petty_punished dispute_0014 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 13 days, score 0.69
- Day 24: case_settle dispute_0016 — settlement in Town Court — Ironbridge — petty_crime: $0 (50% of claim) from Ironbridge Iron Ore-to-Iron Ore Works #1 to Ironbridge -to-Power Distribution Works #1, score 0.51
- Day 24: case_settle dispute_0017 — settlement in Town Court — Ironbridge — petty_crime: $0 (50% of claim) from Ironbridge Iron Ore-to-Iron Ore Works #1 to Ironbridge -to-Power Distribution Works #1, score 0.51
- Day 24: car manufactured in Southport County New Town 1 for private in Southport County New Town 1 at $178.80.

### Day 25

- Operations 9, capital $7,249.65, population 27,006.3.
- day 25: media operating in Ironbridge: Ironbridge Broadcast News (medium broadcast, staff 5, stance Industrial Bloc)
- day 25: FAMILY formed: Shortage family — Ironbridge (pop, founder Founder — Personal Care — Ironbridge — Care Shortage, tier medium, seed $150.00 transferred from pop pools in Ironbridge, home company company_0040)
- Day 25: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 25: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 25: service_opened Meals — Ironbridge — Meal Shortage — service business opened in Ironbridge: staff 10 hired from Ironbridge labour pool (free pool now 4293), quality 1.00, funding market; premises stalled 0 days; demand first unmet day 1
- Day 25: labour_competition Meals — Ironbridge — Meal Shortage — labour competition in Ironbridge: service hiring 10 workers while construction sites are active in the same town; free pool now 4293
- day 25: LISTED Ironbridge repair_services Corporation — Repair Services — Ironbridge — Repair Shortage as IRO-IRO3 at $4.04 (cash $27.32, profit $2,264.26, workforce 11, corporation)
- day 25: DIVIDEND IRO-IRO3 paid $43.75 ($0.8751/share) by Ironbridge repair_services Corporation — Repair Services — Ironbridge — Repair Shortage
- Day 25: dispute_filed dispute_0020 — contract dispute in Harrowfield: Harrowfield Timber-to-Lumber Works #1 vs Harrowfield Timber-to-Lumber Works #1, claim $500, merit 0.50, cause: supply shortfall / stalled sites in Harrowfield (11 stalled, unmet services 472), clash factor 0.00
- Day 25: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $89, victim Store — Lakeside, detection probability 0.20
- Day 25: petty_crime_uncaught Store — Harrowfield — petty crime in Harrowfield uncaught: loss $138, victim Store — Harrowfield, detection probability 0.20
- Day 25: petty_punished dispute_0015 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 12 days, score 0.69
- day 25: Shortage family — Ironbridge rents a unit in Ironbridge (rent $2.16/day)
- Day 25: bus manufactured in Ironbridge for operator in Ironbridge at $276.00.
- Day 25: bus manufactured in Lakeside for operator in Lakeside at $276.00.
- Day 25: car manufactured in Southport County New Town 1 for private in Southport County New Town 1 at $178.80.

### Day 26

- Operations 10, capital $7,926.49, population 27,006.6.
- day 26: settlement enterprise in Southport County New Town 1: Southport County New Town 1 Transport Link (seed $500.00 from settlement government)
- day 26: media premises building in Ironbridge: Ironbridge Broadcast News (medium broadcast, sponsor Ironbridge Steel Supply transferred $500.00 seed capital)
- Day 26: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 26: routed_permit_approved_with_conditions Health Services — Ironbridge — Clinic Shortage — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.69): score 0.64, breakdown {'baseline': 0.5, 'economic': 0.07, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.042, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 26: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 26: service_permit_approved Health Services — Ironbridge — Clinic Shortage — permit approved (score 0.64 by Ironbridge Town Council); premises building starts: 4 days, materials {'lumber': 6.0, 'metal': 3.0, 'housing_material': 6.0}, cost $200
- Day 26: dispute_filed dispute_0021 — permit dispute in Lakeside: Mine applicants — Lakeside vs Lakeside Town Council, claim $1,000, merit 0.90, cause: permit denied for coal (score 0.36), clash factor 0.00
- Day 26: dispute_filed dispute_0022 — contract dispute in Harrowfield: Harrowfield Timber-to-Lumber Works #1 vs Harrowfield Timber-to-Lumber Works #1, claim $500, merit 0.50, cause: supply shortfall / stalled sites in Harrowfield (11 stalled, unmet services 472), clash factor 0.00
- Day 26: petty_crime_caught dispute_0023 — petty crime in Ironbridge caught: loss $166, victim Meals — Ironbridge — Meal Shortage, detection probability 0.41, case filed
- Day 26: white_collar_uncaught Ironbridge Coal-to-Coal Works #2 — white-collar event in Ironbridge at Ironbridge Coal-to-Coal Works #2 uncaught: amount $851, audit detection probability 0.30
- Day 26: petty_punished dispute_0023 — petty crime punished in Town Court — Ironbridge — petty_crime: fine $0 (1.5x loss), restitution $0, detention 12 days, score 0.69
- Day 26: bus manufactured in Ironbridge for operator in Ironbridge at $276.00.
- Day 26: bus manufactured in Lakeside for operator in Lakeside at $276.00.
- Day 26: car manufactured in Southport County New Town 1 for private in Southport County New Town 1 at $178.80.
- Day 26: military crackdown deployment to Ironbridge (staff 30, 3 days)
- Day 26: military relief deployment to Lakeside (staff 20, 2 days)
- Day 26: settlement enterprise promoted to registry: Southport County New Town 1 Transport Link in Southport County New Town 1 (company company_0052, cash $1,158.17)
- Day 26: media formation recorded: Ironbridge broadcast

### Day 27

- Operations 10, capital $9,341.91, population 27,006.8.
- Day 27: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 27: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 27: routed_permit_applied Library — Ironbridge — Reading Shortage — Library — Ironbridge — Reading Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 30
- Day 27: service_opened Library — Ironbridge — Reading Shortage — service business opened in Ironbridge: staff 7 hired from Ironbridge labour pool (free pool now 4174), quality 1.00, funding public; premises stalled 0 days; demand first unmet day 1
- Day 27: labour_competition Library — Ironbridge — Reading Shortage — labour competition in Ironbridge: service hiring 7 workers while construction sites are active in the same town; free pool now 4174
- Day 27: service_permit_applied Library — Ironbridge — Reading Shortage — service permit applied at town level to Ironbridge Town Council: unmet library demand 104/day in Ironbridge exceeds threshold 25; planned staff 4; decision day 30; demand was first unmet day 1
- Day 27: dispute_filed dispute_0024 — contract dispute in Ironbridge: Ironbridge -to-Power Distribution Works #1 vs Ironbridge Iron Ore-to-Iron Ore Works #1, claim $500, merit 0.50, cause: supply shortfall / stalled sites in Ironbridge (29 stalled, unmet services 478), clash factor 0.10
- Day 27: dispute_filed dispute_0025 — permit dispute in Lakeside: Timber Camp applicants — Lakeside vs Lakeside Town Council, claim $1,350, merit 0.89, cause: permit denied for timber (score 0.35), clash factor 0.00
- Day 27: white_collar_uncaught Repair Services — Ironbridge — Repair Shortage — white-collar event in Ironbridge at Repair Services — Ironbridge — Repair Shortage uncaught: amount $1,255, audit detection probability 0.30
- Day 27: petty_crime_caught dispute_0026 — petty crime in Lakeside caught: loss $122, victim Store — Lakeside, detection probability 0.20, case filed
- Day 27: case_settle dispute_0024 — settlement in Town Court — Ironbridge — petty_crime: $0 (50% of claim) from Ironbridge Iron Ore-to-Iron Ore Works #1 to Ironbridge -to-Power Distribution Works #1, score 0.52
- Day 27: bus manufactured in Ironbridge for operator in Ironbridge at $276.00.
- Day 27: bus manufactured in Lakeside for operator in Lakeside at $276.00.

### Day 28

- Operations 10, capital $9,732.83, population 27,007.1.
- Day 28: transit operating in Southport County New Town 1
- Day 28: postal operating in Southport County New Town 1
- day 28: expansion candidate Northfield County New Town 2: proto complete in Harrowfield (origins ['Ironbridge', 'Lakeside', 'Harrowfield'], charter routed to state authority state_central_province)
- day 28: media operating in Ironbridge: Ironbridge Broadcast News (medium broadcast, staff 5, stance Industrial Bloc)
- Day 28: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 28: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 28: routed_permit_applied Repair Services — Ironbridge — Repair Shortage — Repair Services — Ironbridge — Repair Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 31
- Day 28: service_permit_applied Repair Services — Ironbridge — Repair Shortage — service permit applied at town level to Ironbridge Town Council: unmet repair_services demand 48/day in Ironbridge exceeds threshold 10; planned staff 10; decision day 31; demand was first unmet day 1
- day 28: DIVIDEND IRO-IRO paid $571.70 ($0.6352/share) by Ironbridge personal_care Corporation — Personal Care — Ironbridge — Care Shortage
- Day 28: petty_crime_uncaught Meals — Ironbridge — Meal Shortage — petty crime in Ironbridge uncaught: loss $198, victim Meals — Ironbridge — Meal Shortage, detection probability 0.41
- Day 28: detention_released detained — 1 detention(s) released today
- day 28: CORRUPT DECISION (tax_waiver) in Harrowfield: Harrowfield Timber-to-Lumber Works #1 paid $25.53 to holder County Executive Nora Whitfield (Northfield County); payer cash $170.21 -> $144.68. corporate tax waiver set for next backbone day
- day 28: CORRUPT DECISION (tax_waiver) in Lakeside: Lakeside Timber-to-Lumber Works #1 paid $28.83 to holder County Executive Dario Fontaine (Southport County); payer cash $192.19 -> $163.36. corporate tax waiver set for next backbone day
- Day 28: car manufactured in Southport County New Town 1 for private in Southport County New Town 1 at $178.80.
- Day 28: military crackdown deployment to Lakeside (staff 30, 3 days)

### Day 29

- Operations 10, capital $10,201.90, population 27,007.3.
- day 29: media premises building in Ironbridge: Ironbridge Broadcast News (medium broadcast, sponsor Ironbridge Steel Supply transferred $500.00 seed capital)
- Day 29: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 29: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 29: service_premises_stalled Health Services — Ironbridge — Clinic Shortage — premises stalled: materials short ['metal']
- Day 29: service_closed Meals — Ironbridge — Meal Shortage — service business closed in Ironbridge: bankruptcy: company insolvent; staff 10 released to Ironbridge labour pool
- Day 29: dispute_filed dispute_0027 — permit dispute in Harrowfield: Mine applicants — Harrowfield vs Harrowfield Town Council, claim $1,150, merit 0.80, cause: permit denied for coal (score 0.32), clash factor 0.00
- Day 29: petty_crime_uncaught Meals — Ironbridge — Meal Shortage — petty crime in Ironbridge uncaught: loss $147, victim Meals — Ironbridge — Meal Shortage, detection probability 0.41
- Day 29: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $145, victim Store — Lakeside, detection probability 0.20
- Day 29: permit_reversed dispute_0018 — permit reversed in Town Court — Ironbridge — petty_crime: permit_lakeside_iron_ore_1_6 reinstated as pending with +0.20 court bonus, score 0.78
- Day 29: permit_reversed dispute_0019 — permit reversed in Town Court — Ironbridge — petty_crime: permit_harrowfield_iron_ore_1_0 reinstated as pending with +0.20 court bonus, score 0.73
- day 29: corrupt tax waiver REALISED in Harrowfield: Harrowfield Timber-to-Lumber Works #1 tax waived $6.55
- day 29: corrupt tax waiver REALISED in Lakeside: Lakeside Timber-to-Lumber Works #1 tax waived $11.59
- Day 29: car manufactured in Southport County New Town 1 for private in Southport County New Town 1 at $178.80.
- Day 29: military relief deployment to Harrowfield (staff 20, 2 days)
- Day 29: media formation recorded: Ironbridge broadcast

### Day 30

- Operations 12, capital $11,490.75, population 27,007.6.
- Day 30: port operating in Southport County New Town 1
- day 30: FAMILY formed: Shortage family II — Ironbridge (pop, founder Founder — Entertainment — Ironbridge — Leisure Shortage, tier medium, seed $150.00 transferred from pop pools in Ironbridge, home company company_0043)
- Day 30: proto_started Credit — Ironbridge — Capital Shortage — proto-bank practice in Ironbridge: cause Capital Shortage
- Day 30: shared_tool_shortage Assembly Plant — shared tools stock 0.0 < wear 6.9: assembly tool factor 0.70 (construction sites drew from the same stock earlier today)
- Day 30: seam_rejection Director Selma Vance — garbage seam response rejected in full, fallback negotiate applied; errors: ['too many expected effects: 4 > 3', 'effect 0: wage_multiplier 2.5 outside [1.0, 1.3] for concede', 'effect 1: quota 10.0 outside [35.0, 55.0] for concede', 'effect 2: rehire_count 99.0 outside [0, 45.0]', "effect 3: entity node_steel is outside the actor's scope", "effect 3: ('node_steel', 'production', 'quota') is not allowed for action concede"]
- Day 30: routed_permit_applied Ironbridge Workshop — Ironbridge Workshop applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 33
- Day 30: routed_permit_applied Northfield Inter-town Road — Northfield Inter-town Road applied at county level to Northfield County (County Executive Nora Whitfield), towns Ironbridge, Harrowfield, decision day 33
- Day 30: routed_permit_applied Ironbridge-Lakeside Power Line — Ironbridge-Lakeside Power Line applied at state level to Central Province (Governor Helena Marsh), towns Ironbridge, Lakeside, decision day 33
- Day 30: routed_permit_applied Valdris National Grid Backbone — Valdris National Grid Backbone applied at country level to Government of Valdris (Chancellor Elena Voss), towns Ironbridge, Lakeside, Harrowfield, decision day 33
- Day 30: routed_permit_approved_with_conditions Library — Ironbridge — Reading Shortage — decided at town level by Ironbridge Town Council (Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.70): score 0.59, breakdown {'baseline': 0.5, 'economic': 0.015, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.0, 'support': 0.0, 'opposition': 0.0, 'trust': 0.044, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- Day 30: country_subsidy Government of Valdris — country grievance above 0.65: subsidy $400 paid, town grievance effect -0.10 today
- Day 30: routed_permit_applied Meals — Ironbridge — Meal Shortage — Meals — Ironbridge — Meal Shortage applied at town level to Ironbridge Town Council (Mayor Tomas Keller of Ironbridge), towns Ironbridge, decision day 33
- Day 30: service_permit_approved Library — Ironbridge — Reading Shortage — permit approved (score 0.59 by Ironbridge Town Council); premises building starts: 4 days, materials {'lumber': 6.0, 'metal': 3.0, 'housing_material': 6.0}, cost $300
- Day 30: service_premises_stalled Health Services — Ironbridge — Clinic Shortage — premises stalled: materials short ['metal']
- Day 30: service_premises_stalled Library — Ironbridge — Reading Shortage — premises stalled: materials short ['metal']
- Day 30: service_permit_applied Meals — Ironbridge — Meal Shortage — service permit applied at town level to Ironbridge Town Council: unmet meals_out demand 258/day in Ironbridge exceeds threshold 25; planned staff 10; decision day 33; demand was first unmet day 1
- Day 30: dispute_filed dispute_0028 — permit dispute in Lakeside: Mine applicants — Lakeside vs Lakeside Town Council, claim $1,000, merit 0.90, cause: permit denied for iron_ore (score 0.36), clash factor 0.00
- Day 30: dispute_filed dispute_0029 — permit dispute in Harrowfield: Timber Camp applicants — Harrowfield vs Harrowfield Town Council, claim $1,350, merit 0.76, cause: permit denied for timber (score 0.31), clash factor 0.00
- Day 30: petty_crime_uncaught Personal Care — Ironbridge — Care Shortage — petty crime in Ironbridge uncaught: loss $182, victim Personal Care — Ironbridge — Care Shortage, detection probability 0.41
- Day 30: white_collar_caught dispute_0030 — white-collar crime in Ironbridge caught at Ironbridge Coal-to-Coal Works #2: amount $762, audit detection probability 0.30
- Day 30: white_collar_uncaught Ironbridge Timber-to-Timber Works #1 — white-collar event in Ironbridge at Ironbridge Timber-to-Timber Works #1 uncaught: amount $836, audit detection probability 0.30
- Day 30: white_collar_uncaught Ironbridge Timber-to-Lumber Works #1 — white-collar event in Ironbridge at Ironbridge Timber-to-Lumber Works #1 uncaught: amount $2,390, audit detection probability 0.30
- Day 30: petty_crime_uncaught Store — Lakeside — petty crime in Lakeside uncaught: loss $60, victim Store — Lakeside, detection probability 0.20
- Day 30: case_settle dispute_0020 — settlement in Town Court — Ironbridge — petty_crime: $168 (50% of claim) from Harrowfield Timber-to-Lumber Works #1 to Harrowfield Timber-to-Lumber Works #1, score 0.52
- Day 30: detention_released detained — 1 detention(s) released today
- Day 30: reversed_permit_compensation permit_lakeside_iron_ore_1_6 — reversed permit permit_lakeside_iron_ore_1_6 denied again; compensation $500 paid
- Day 30: reversed_permit_compensation permit_harrowfield_iron_ore_1_0 — reversed permit permit_harrowfield_iron_ore_1_0 denied again; compensation $500 paid
- day 30: Shortage family II — Ironbridge rents a unit in Ironbridge (rent $2.10/day)
- Day 30: bus manufactured in Harrowfield for operator in Harrowfield at $276.00.

## The day-22 coal event

On day 22 the labelled run scenario thinned Ironbridge coal potential from 300 to 100 per day.  In the last 8 days (days 22–30) operations moved from 8 to 12 and capital from $5,170.81 to $11,490.75.  No closure is scripted by the event; any closure in that window follows from the starvation rule, and the daily files for days 22–30 are the evidence for whether one occurred — the event's effect is not claimed beyond those two movements, because a 30-day window is too short to attribute a trajectory change to a single day-22 change.

## What changed vs the 75-day integration run

CAVEAT FIRST: a 30-day run is NOT directly comparable to a 75-day run.  Different run length means different late-run systems: anything that first occurs after day 30 in 75-day runs cannot occur here, and its absence is a window effect, not a regression.

- 75-day integration run: 140 operations, capital $44,059.00, academia stage 4, graduates 160.
- 30-day situation run: 12 operations, capital $11,490.75, academia stage 1, graduates 0.
- Operations and capital are lower in 30 days because the run is shorter and the construction cycle has had less time to build; this is a run-length difference, not a claimed improvement or regression.
- Systems ABSENT or QUIET in 30 days, and why (each proved in the 75-day runs or in tests, never filled with a 75-day number):
  - Northfield County New Town 2 does not form: it forms on day 36–38 in 75-day runs, outside a 30-day window.  Only Southport County New Town 1 operates here (settlements operating 1, migrants 556.0).
  - School graduations are 0: first primary graduation is day 33 in 75-day runs, so the skill feed and the integrated graduate injection are 0 in 30 days.
  - Unemployment claims are 0: first claim is day 56 in 75-day runs; the unemployment fund grows on contributions alone here.
  - Government borrowing is 0: first borrowing is day 44 in 75-day runs (Lakeside Town Council).
  - Corporate dissolutions are 0, bank failures/resolutions are 0, religion splits are 0 (first split around day 45), patent expiries are 0 (360-day term), and ecosystem collapses are 0 — all proved in tests or in 75-day runs, not in this window.
  - Seasons other than Spring do not occur: seasons are 90-day blocks of the 360-day year, so Summer, Autumn, and Winter are tests-only for any run under 90 days.
  - Online media do not occur here, and broadcast media beyond Ironbridge do not occur here: broadcast does operate in Ironbridge in 30 days (first operating day 22 in the daily files), but broadband unlocks around day 76 in 75-day runs, so no online outlet can form in 30 days.

## Honest caveats

- Every number in this report comes from the 30-day run snapshots (Reports/Days/) or from the 75-day integration run figures cited in the comparison section, which are labelled as 75-day figures and never presented as 30-day outcomes.
- Layer ledgers (stations, hospitals, schools, funds, labs, landlords, travellers) are never added to backbone totals, and backbone ledgers are never mutated except for the one bounded fire -> housing condition write from the integration layer.
- Money and debt transfers into family books and backbone treasuries stay ledger-only (see Integration itself).
- Deaths: the register total is the demographics all-cause total; disease and emergency deaths are attributed within it, never added.  Population accounting still uses demographics deaths only.
- Graduates: the register does NOT write into the trades ledger students path; writing school graduates into it as well would count the same graduate twice.
- Pollution -> disease risk is a ledger index, not a case write.
- Settlement grievance is a proxy index, not a backbone read: no backbone settlement grievance exists to read.
- Any system, town, or outcome that did not occur in 30 days is reported as a zero or as absent above, not filled.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or individual names.
