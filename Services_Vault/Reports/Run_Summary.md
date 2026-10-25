# Emergent services run summary (75 days)

## Design (see vespera/services.py)
- Service NEEDS, not business types, are added: meals_out, personal_care, professional_services, health_services, entertainment_leisure, repair_services, library.  Each need has a customer (population per capita, enterprises per enterprise, or government), a base price, a service rate per worker per day, a target skill mix, a funding model (market or public), a formation threshold, and goods inputs only where genuine (meals: food 0.5/unit; clinic visits: medicine 0.3/unit; repair: metal 0.1/unit from the materials stock).
- Service production: NO inventory.  Capacity = staff x rate x quality x (0.5 + 0.5 x town grid power factor).  Demand is allocated among businesses of the same need in proportion to capacity x quality.  Unmet demand is lost sales that day, not stock, and raises a service grievance overlay (unmet share x 0.30) in the town.
- Market price = base x clamp(0.8 + 0.4 x demand/capacity, 0.7, 1.6) x (0.9 + 0.2 x quality), so price moves with demand vs capacity and with quality.  Public services charge users $0; their cost (wages $2/worker/day + $25/day overhead, plus premises) is paid by the funding town government via add_spending, so budgets reconcile.
- Market revenue goes to the business's own cash account, minus wages and minus 11% governments tax (country 5% / state 3% / county 2% / town 1%, split via add_revenue).  It does NOT go into construction capital: an early version that pooled service revenue there inflated construction capital to $320,951 (vs $60,508 in the institutions run) and stalled construction at 1 operation, because 18 service businesses also consumed the seed materials stock for premises on day 6.  That version was fixed by business cash accounting, a formation gate (town must have >=5 operating enterprises), one new service permit per town per day, and shopfront premises costs ($200 market, $300 library).
- Formation: unmet demand above threshold -> permit (governments routed-permit machinery, town level) -> premises (small shopfront materials: lumber 6 / metal 3 / housing 6, 3-4 days, stalled if stock or capital is short) -> staff hired from the town labour pool only up to the free pool.  Names are generated from service + town + cause, never from a preset business-name list.
- Census approach: NAICS 2-digit (20 sectors) and service-relevant 3-digit subsectors are a reference checklist only (see Reports/Census_Audit.md and Reports/NAICS_Reference.md).  The 6-digit NAICS list (1,012 industries) is NOT imported, and no business forms because it is on a list.

## Service needs added
- meals_out (Meals): customer population, per_capita 0.02, per_enterprise 0.0, base price $8, rate 20.0/worker/day, skilled share 0.3, funding market, threshold 25.0, goods input food 0.5/unit, cause Meal Shortage
- personal_care (Personal Care): customer population, per_capita 0.008, per_enterprise 0.0, base price $12, rate 8.0/worker/day, skilled share 0.4, funding market, threshold 15.0, goods input None 0.0/unit, cause Care Shortage
- professional_services (Professional Services): customer enterprises, per_capita 0.0, per_enterprise 0.25, base price $25, rate 4.0/worker/day, skilled share 0.85, funding market, threshold 5.0, goods input None 0.0/unit, cause Bookkeeping Shortage
- health_services (Health Services): customer population, per_capita 0.005, per_enterprise 0.0, base price $20, rate 6.0/worker/day, skilled share 0.7, funding market, threshold 10.0, goods input medicine 0.3/unit, cause Clinic Shortage
- entertainment_leisure (Entertainment): customer population, per_capita 0.01, per_enterprise 0.0, base price $6, rate 15.0/worker/day, skilled share 0.3, funding market, threshold 20.0, goods input None 0.0/unit, cause Leisure Shortage
- repair_services (Repair Services): customer population+enterprises, per_capita 0.004, per_enterprise 0.15, base price $18, rate 5.0/worker/day, skilled share 0.6, funding market, threshold 10.0, goods input metal 0.1/unit, cause Repair Shortage
- library (Library): customer population, per_capita 0.02, per_enterprise 0.0, base price $0, rate 30.0/worker/day, skilled share 0.7, funding public, threshold 25.0, goods input None 0.0/unit, cause Reading Shortage

## Service businesses formed
- Meals — Ironbridge — Meal Shortage (meals_out, Ironbridge, operating, funding market): permit day 15, formed day 20, staff 10, quality 0.56, delivered total 677, revenue $7,401, cost $2,134, premises stalled 0 days, demand first unmet day 1
- Personal Care — Ironbridge — Care Shortage (personal_care, Ironbridge, operating, funding market): permit day 16, formed day 21, staff 12, quality 1.00, delivered total 4137, revenue $78,718, cost $10,179, premises stalled 0 days, demand first unmet day 1
- Health Services — Ironbridge — Clinic Shortage (health_services, Ironbridge, operating, funding market): permit day 17, formed day 23, staff 10, quality 0.71, delivered total 361, revenue $9,025, cost $2,253, premises stalled 0 days, demand first unmet day 1
- Entertainment — Ironbridge — Leisure Shortage (entertainment_leisure, Ironbridge, operating, funding market): permit day 18, formed day 23, staff 8, quality 1.00, delivered total 4991, revenue $47,458, cost $6,268, premises stalled 0 days, demand first unmet day 1
- Repair Services — Ironbridge — Repair Shortage (repair_services, Ironbridge, operating, funding market): permit day 19, formed day 24, staff 10, quality 1.00, delivered total 2042, revenue $59,622, cost $7,798, premises stalled 0 days, demand first unmet day 1
- Meals — Ironbridge — Meal Shortage (meals_out, Ironbridge, operating, funding market): permit day 20, formed day 25, staff 10, quality 0.57, delivered total 677, revenue $7,449, cost $2,039, premises stalled 0 days, demand first unmet day 1
- Library — Ironbridge — Reading Shortage (library, Ironbridge, operating, funding public): permit day 21, formed day 27, staff 7, quality 1.00, delivered total 8076, revenue $0, cost $2,211, premises stalled 0 days, demand first unmet day 1
- Health Services — Ironbridge — Clinic Shortage (health_services, Ironbridge, operating, funding market): permit day 23, formed day 29, staff 10, quality 0.77, delivered total 414, revenue $10,446, cost $2,289, premises stalled 0 days, demand first unmet day 1
- Library — Ironbridge — Reading Shortage (library, Ironbridge, operating, funding public): permit day 27, formed day 33, staff 3, quality 1.00, delivered total 3056, revenue $0, cost $1,633, premises stalled 0 days, demand first unmet day 1
- Professional Services — Ironbridge — Bookkeeping Shortage (professional_services, Ironbridge, operating, funding market): permit day 45, formed day 50, staff 3, quality 1.00, delivered total 231, revenue $9,420, cost $1,392, premises stalled 0 days, demand first unmet day 5
- Meals — Lakeside — Meal Shortage (meals_out, Lakeside, operating, funding market): permit day 49, formed day 54, staff 9, quality 0.84, delivered total 783, revenue $8,304, cost $1,509, premises stalled 0 days, demand first unmet day 1
- Personal Care — Lakeside — Care Shortage (personal_care, Lakeside, operating, funding market): permit day 50, formed day 55, staff 9, quality 1.00, delivered total 1155, revenue $22,199, cost $3,020, premises stalled 0 days, demand first unmet day 1
- Health Services — Lakeside — Clinic Shortage (health_services, Lakeside, operating, funding market): permit day 51, formed day 57, staff 8, quality 0.94, delivered total 370, revenue $10,007, cost $1,605, premises stalled 0 days, demand first unmet day 1
- Meals — Harrowfield — Meal Shortage (meals_out, Harrowfield, operating, funding market): permit day 51, formed day 56, staff 6, quality 0.89, delivered total 648, revenue $6,610, cost $1,167, premises stalled 0 days, demand first unmet day 1
- Entertainment — Lakeside — Leisure Shortage (entertainment_leisure, Lakeside, operating, funding market): permit day 53, formed day 58, staff 6, quality 1.00, delivered total 1235, revenue $11,878, cost $1,723, premises stalled 0 days, demand first unmet day 1
- Meals — Lakeside — Meal Shortage (meals_out, Lakeside, operating, funding market): permit day 54, formed day 59, staff 8, quality 0.90, delivered total 690, revenue $7,178, cost $1,262, premises stalled 0 days, demand first unmet day 1
- Personal Care — Harrowfield — Care Shortage (personal_care, Harrowfield, operating, funding market): permit day 54, formed day 59, staff 6, quality 1.00, delivered total 612, revenue $11,848, cost $1,707, premises stalled 0 days, demand first unmet day 1
- Repair Services — Lakeside — Repair Shortage (repair_services, Lakeside, operating, funding market): permit day 55, formed day 60, staff 8, quality 1.00, delivered total 487, revenue $13,969, cost $1,993, premises stalled 0 days, demand first unmet day 1
- Health Services — Harrowfield — Clinic Shortage (health_services, Harrowfield, operating, funding market): permit day 55, formed day 61, staff 5, quality 1.00, delivered total 330, revenue $10,634, cost $1,520, premises stalled 0 days, demand first unmet day 1
- Library — Lakeside — Reading Shortage (library, Lakeside, operating, funding public): permit day 56, formed day 62, staff 6, quality 1.00, delivered total 1914, revenue $0, cost $818, premises stalled 0 days, demand first unmet day 1
- Meals — Harrowfield — Meal Shortage (meals_out, Harrowfield, operating, funding market): permit day 56, formed day 61, staff 6, quality 0.94, delivered total 667, revenue $6,866, cost $1,135, premises stalled 0 days, demand first unmet day 1
- Health Services — Lakeside — Clinic Shortage (health_services, Lakeside, operating, funding market): permit day 57, formed day 63, staff 6, quality 1.00, delivered total 259, revenue $6,823, cost $1,106, premises stalled 0 days, demand first unmet day 1
- Entertainment — Harrowfield — Leisure Shortage (entertainment_leisure, Harrowfield, operating, funding market): permit day 57, formed day 62, staff 4, quality 1.00, delivered total 630, revenue $6,098, cost $983, premises stalled 0 days, demand first unmet day 1
- Repair Services — Harrowfield — Repair Shortage (repair_services, Harrowfield, operating, funding market): permit day 58, formed day 63, staff 6, quality 1.00, delivered total 292, revenue $8,225, cost $1,261, premises stalled 0 days, demand first unmet day 1
- Library — Harrowfield — Reading Shortage (library, Harrowfield, operating, funding public): permit day 59, formed day 65, staff 4, quality 1.00, delivered total 990, revenue $0, cost $663, premises stalled 0 days, demand first unmet day 1
- Professional Services — Lakeside — Bookkeeping Shortage (professional_services, Lakeside, operating, funding market): permit day 67, formed day 72, staff 3, quality 1.00, delivered total 32, revenue $1,140, cost $349, premises stalled 0 days, demand first unmet day 21
- Professional Services — Harrowfield — Bookkeeping Shortage (professional_services, Harrowfield, operating, funding market): permit day 67, formed day 72, staff 3, quality 1.00, delivered total 30, revenue $1,029, cost $337, premises stalled 0 days, demand first unmet day 43
- Professional Services — Ironbridge — Bookkeeping Shortage (professional_services, Ironbridge, building, funding market): permit day 71, formed day None, staff 0, quality 0.85, delivered total 0, revenue $0, cost $133, premises stalled 0 days, demand first unmet day 5
- Repair Services — Ironbridge — Repair Shortage (repair_services, Ironbridge, building, funding market): permit day 72, formed day None, staff 0, quality 0.85, delivered total 0, revenue $0, cost $67, premises stalled 0 days, demand first unmet day 1

## Service demand vs delivered vs unmet at end (per town/need)
- Harrowfield entertainment_leisure: demand 60, delivered 45, unmet 15, price $8.80, businesses 1
- Harrowfield health_services: demand 30, delivered 22, unmet 8, price $29.33, businesses 1
- Harrowfield library: demand 120, delivered 90, unmet 30, price $0.00, businesses 1
- Harrowfield meals_out: demand 120, delivered 120, unmet 0, price $9.46, businesses 2
- Harrowfield personal_care: demand 48, delivered 36, unmet 12, price $17.60, businesses 1
- Harrowfield professional_services: demand 8, delivered 8, unmet 0, price $31.78, businesses 1
- Harrowfield repair_services: demand 29, delivered 22, unmet 6, price $25.98, businesses 1
- Ironbridge entertainment_leisure: demand 120, delivered 95, unmet 25, price $8.62, businesses 1
- Ironbridge health_services: demand 60, delivered 60, unmet 0, price $23.98, businesses 2
- Ironbridge library: demand 240, delivered 237, unmet 3, price $0.00, businesses 2
- Ironbridge meals_out: demand 240, delivered 140, unmet 100, price $10.83, businesses 2
- Ironbridge personal_care: demand 96, delivered 76, unmet 20, price $17.23, businesses 1
- Ironbridge professional_services: demand 23, delivered 9, unmet 13, price $44.00, businesses 1
- Ironbridge repair_services: demand 62, delivered 40, unmet 22, price $28.18, businesses 1
- Lakeside entertainment_leisure: demand 90, delivered 68, unmet 22, price $8.78, businesses 1
- Lakeside health_services: demand 45, delivered 45, unmet 0, price $23.94, businesses 2
- Lakeside library: demand 180, delivered 136, unmet 44, price $0.00, businesses 1
- Lakeside meals_out: demand 180, delivered 125, unmet 55, price $9.65, businesses 2
- Lakeside personal_care: demand 72, delivered 54, unmet 18, price $17.56, businesses 1
- Lakeside professional_services: demand 8, delivered 8, unmet 0, price $32.33, businesses 1
- Lakeside repair_services: demand 41, delivered 30, unmet 11, price $26.63, businesses 1

## Service totals over the run (per town/need)
- Harrowfield entertainment_leisure: demand 4500, delivered 630, unmet 3870, revenue $6,098, cost $783
- Harrowfield health_services: demand 2250, delivered 330, unmet 1920, revenue $10,634, cost $1,320
- Harrowfield library: demand 9000, delivered 990, unmet 8010, revenue $0, cost $363
- Harrowfield meals_out: demand 9000, delivered 1315, unmet 7685, revenue $13,476, cost $1,902
- Harrowfield personal_care: demand 3600, delivered 612, unmet 2988, revenue $11,848, cost $1,507
- Harrowfield professional_services: demand 107, delivered 30, unmet 77, revenue $1,029, cost $137
- Harrowfield repair_services: demand 1864, delivered 292, unmet 1572, revenue $8,225, cost $1,061
- Ironbridge entertainment_leisure: demand 9000, delivered 4991, unmet 4009, revenue $47,458, cost $6,068
- Ironbridge health_services: demand 4500, delivered 775, unmet 3725, revenue $19,470, cost $4,142
- Ironbridge library: demand 18000, delivered 11132, unmet 6868, revenue $0, cost $3,244
- Ironbridge meals_out: demand 18000, delivered 1354, unmet 16646, revenue $14,850, cost $3,773
- Ironbridge personal_care: demand 7200, delivered 4137, unmet 3063, revenue $78,718, cost $9,979
- Ironbridge professional_services: demand 459, delivered 231, unmet 228, revenue $9,420, cost $1,192
- Ironbridge repair_services: demand 3876, delivered 2042, unmet 1833, revenue $59,622, cost $7,598
- Lakeside entertainment_leisure: demand 6750, delivered 1235, unmet 5515, revenue $11,878, cost $1,523
- Lakeside health_services: demand 3375, delivered 629, unmet 2746, revenue $16,830, cost $2,311
- Lakeside library: demand 13500, delivered 1914, unmet 11586, revenue $0, cost $518
- Lakeside meals_out: demand 13500, delivered 1473, unmet 12027, revenue $15,482, cost $2,371
- Lakeside personal_care: demand 5400, delivered 1155, unmet 4245, revenue $22,199, cost $2,820
- Lakeside professional_services: demand 122, delivered 32, unmet 90, revenue $1,140, cost $149
- Lakeside repair_services: demand 2773, delivered 487, unmet 2286, revenue $13,969, cost $1,793

## Quality, labour-competition, and goods-input evidence
- Quality drift in the run: Ironbridge meals businesses fell to quality 0.56/0.57 (delivery below 50% of capacity under the food constraint, so quality drifts down 0.01/day), while Ironbridge personal care held quality 1.00 (delivery above 80% of capacity).  Quality also enters price (price_last = town price x (0.9 + 0.2 x quality)).  The controlled allocation effect (same town, same capacity, quality 1.0 vs 0.5, higher quality delivers more) is proved in tests/test_services.py, because run totals across different needs and towns are not a controlled experiment.
- Labour-competition events logged: 27
- Service grievance overlay at end: {'Ironbridge': 0.003199240780070056, 'Lakeside': 0.07364016973008049, 'Harrowfield': 0.075}
- Goods supply at end (capacity, not stock): food {'Ironbridge': 34.97624295037759, 'Lakeside': 31.35843696418027, 'Harrowfield': 44.38}, medicine {'Ironbridge': 32.87766837335493, 'Lakeside': 18.690097124249494, 'Harrowfield': 18.880000000000003}

## Blocked service permits
- Blocked reasons logged: 690
- Sample: ['day 1 service meals_out Ironbridge: not formed: operating enterprises 0 < 5', 'day 1 service personal_care Ironbridge: not formed: operating enterprises 0 < 5', 'day 1 service health_services Ironbridge: not formed: operating enterprises 0 < 5', 'day 1 service entertainment_leisure Ironbridge: not formed: operating enterprises 0 < 5', 'day 1 service repair_services Ironbridge: not formed: operating enterprises 0 < 5']

## Institutions / governments end state (backbone not broken)
- Banks operating: 1, unions operating: 2
- Construction operations: 157 across 14 outputs: {'power_distribution': 2, 'iron_ore': 10, 'coal': 10, 'timber': 7, 'metal': 8, 'tools': 27, 'energy': 8, 'housing_material': 20, 'food': 11, 'medicine': 17, 'lumber': 15, 'cloth': 11, 'furniture': 8, 'fuel': 3}
- Mines: 27, generators: 8, distributors: 2, lines: 2
- Grid delivered vs demand at end: {'Ironbridge': (496.1, 82.3, 413.8, 0.58), 'Lakeside': (237.1, 4.3, 232.8, 0.51), 'Harrowfield': (184.8, 0.0, 184.8, 0.5)}
- Lantern assembly output (last day): 21.16 (quota 48), store price: $190.41
- Construction capital: $43,747.07, unified workforce: 3,018, graduates: 0, academia stage: 3
- Government budgets: Government of Valdris $97,602 (start $120,000, revenue $27,402, spending $49,800); Central Province $28,091 (start $30,000, revenue $16,841, spending $18,750); Northfield County $15,097 (start $15,000, revenue $9,097, spending $9,000); Southport County $8,464 (start $15,000, revenue $2,464, spending $9,000); Ironbridge Town Council $5,935 (start $5,000, revenue $7,029, spending $6,094); Lakeside Town Council $5,164 (start $5,000, revenue $3,232, spending $3,068); Harrowfield Town Council $4,506 (start $5,000, revenue $2,419, spending $2,913)
- Government policy changes: [{'day': 4, 'trigger': 'Green Accord influence 0.22 >= 0.2', 'policy': 'state env_standard', 'old': 0.1, 'new': 0.25, 'reference_score_before': 0.499, 'reference_score_after': 0.472, 'effect': 'later high-risk routed permit scores fall; state environmental standard tightens for all permits in Central Province'}]
- Validation passed: True; gaps: none
- Entity notes written incrementally: 80

## What was NOT built / honest caveats
- No LLM call, no voting/elections, no families/dynasties, no god-mode force/spawn notes, no second country, no rollback, no quarterly/yearly reports.
- No 6-digit NAICS import, no bail bonds, no insurance, no hospitals as inpatient services, no real-estate brokerage, no accommodation service: see Census_Audit.md for the blocked reason for each (missing underlying system, not a business decision).
- Service market revenue goes to each business's own cash account (revenue minus wages minus tax), not into construction capital; household savings are still not modelled separately, and service businesses do not yet have individual owners or shareholders.  Premises for a public service are paid by the funding town government, for a market service from construction capital as an investment.
- Service premises are small shopfront builds, not full construction-world sites, so a service premises cannot be double-counted as an enterprise site; quality is a documented drift factor, not a full reputation system with word-of-mouth or advertising.
- If a service need never formed in a town in this run, that town/need line in the end-state table shows it plainly (businesses 0, unmet = demand) rather than inventing one.
