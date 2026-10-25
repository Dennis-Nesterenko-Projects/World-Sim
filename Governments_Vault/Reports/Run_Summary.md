# Governments run summary (75 days)

## Hierarchy (see vespera/governments.py)
- Aurelia (continent, geography only) > Meridian Region (region, geography/weather only, NOT a state) > Valdris (country, Government of Valdris, Chancellor Elena Voss) > Central Province (NEW state/province, Governor Helena Marsh, both counties) > Northfield County (Executive Nora Whitfield: Ironbridge, Harrowfield) and Southport County (Executive Dario Fontaine: Lakeside) > towns (Mayors Keller / Nair / Ortiz) > suburbs (geography only).
- State choice: one province covering both counties, because a two-county single-country world does not need two state governments, and cross-county facilities then route to exactly one state.  It is named Central Province, deliberately distinct from Meridian Region.

## Fiscal system
- Country treasury start $120,000: the detailed world's emergency-reserves figure (120, in million-USD units) reconciled to the unified dollar scale (construction capital starts at $10,000, daily margins are a few thousand dollars), NOT $120,000,000.
- State start $30,000, each county $15,000, each town $5,000.
- Taxes per day on construction operating margins (capacity x margin, non-generator/distributor): country 5%, state 3%, county 2% (its towns only), town 1% (its town only) = 11% total burden, deducted from construction capital; plus $200 per routed permit approval to the routing government.
- Spending per day: country $200 army + $100 grid if a line operates + $400 subsidy when country grievance (before subsidy) > 0.65; state $250; county $120; town $30. Negative treasury = debt, not bankruptcy; spending is halved under austerity.

## Budgets at end
- Government of Valdris (country, holder Chancellor Elena Voss, influence 0.90, approval 0.67): start $120,000, revenue $10,500, spending $49,800, end $80,700, trust 0.65
- Central Province (state, holder Governor Helena Marsh, influence 0.68, approval 0.65): start $30,000, revenue $6,700, spending $18,750, end $17,950, trust 0.65
- Northfield County (county, holder County Executive Nora Whitfield, influence 0.62, approval 0.63): start $15,000, revenue $3,753, spending $9,000, end $9,753, trust 0.65
- Southport County (county, holder County Executive Dario Fontaine, influence 0.60, approval 0.57): start $15,000, revenue $1,047, spending $9,000, end $7,047, trust 0.60
- Ironbridge Town Council (town, holder Mayor Tomas Keller of Ironbridge, influence 0.65, approval 0.62): start $5,000, revenue $2,024, spending $2,250, end $4,774, trust 0.65
- Lakeside Town Council (town, holder Mayor Priya Nair of Lakeside, influence 0.65, approval 0.64): start $5,000, revenue $524, spending $2,250, end $3,274, trust 0.60
- Harrowfield Town Council (town, holder Mayor Samuel Ortiz of Harrowfield, influence 0.62, approval 0.59): start $5,000, revenue $352, spending $2,250, end $3,102, trust 0.60

## Routed permits by level (core proof)
- Town level: Ironbridge Workshop (Ironbridge), authority Ironbridge Town Council, score 0.67, status approved_with_conditions, breakdown {'baseline': 0.5, 'economic': 0.076, 'safety_risk': -0.037, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.044, 'support': 0.044, 'opposition': 0.0, 'trust': 0.02, 'saturation': 0.0, 'office_holder': 0.03, 'country_backing': 0.0, 'effective_safety': 0.625}
- County level: Northfield Inter-town Road (Ironbridge, Harrowfield), authority Northfield County, score 0.60, status approved_with_conditions, breakdown {'baseline': 0.5, 'economic': 0.095, 'safety_risk': -0.121, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.044, 'support': 0.044, 'opposition': 0.0, 'trust': 0.02, 'saturation': 0.0, 'office_holder': 0.024, 'country_backing': 0.0, 'effective_safety': 0.675}
- State level: Ironbridge-Lakeside Power Line (Ironbridge, Lakeside), authority Central Province, score 0.59, status approved_with_conditions, breakdown {'baseline': 0.5, 'economic': 0.079, 'safety_risk': -0.131, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.044, 'support': 0.044, 'opposition': 0.0, 'trust': 0.02, 'saturation': 0.0, 'office_holder': 0.036, 'country_backing': 0.0, 'effective_safety': 0.725}
- Country level: Valdris National Grid Backbone (Ironbridge, Lakeside, Harrowfield), authority Government of Valdris, score 0.64, status approved_with_conditions, breakdown {'baseline': 0.5, 'economic': 0.135, 'safety_risk': -0.174, 'applicant_influence': 0.0, 'identity_distance': -0.0, 'reputation': 0.04, 'net_interested': 0.044, 'support': 0.044, 'opposition': 0.0, 'trust': 0.02, 'saturation': 0.0, 'office_holder': 0.08, 'country_backing': 0.0, 'effective_safety': 0.725}
- Routed permits total: 20; approved: 10, approved with conditions: 10, delayed (at least once): 0, denied: 0, still pending: 0

## Policy change (faction influence, never voting)
- Day 4: state env_standard 0.1 -> 0.25 (Green Accord influence 0.22 >= 0.2); reference high-risk score 0.499 -> 0.472; later high-risk routed permit scores fall; state environmental standard tightens for all permits in Central Province

## Services and grievance
- Road factors: {'county_northfield': 1.2, 'county_southport': 1.0}; sheriff factors: {'county_northfield': 1.0, 'county_southport': 1.0}; state service factor: 1.00
- Ironbridge police effective patrol (base x Northfield sheriff factor): 9.0 (base 9.0)
- Town grievance (governments layer): Ironbridge: 0.79, Lakeside: 0.95, Harrowfield: 0.95
- County grievance: county_northfield: 0.84, county_southport: 0.95
- Country grievance: 0.88
- Subsidy days (country grievance > 0.65 before subsidy): 75
- Faction influences at end: Industrial Bloc 0.93, Agrarian League 0.22, Fiscal Conservatives 0.18, Labour Alliance 1.00, Green Accord 1.00

## Unified end state (backbone not broken)
- Construction operations: 176 across 14 outputs: {'power_distribution': 2, 'iron_ore': 11, 'coal': 8, 'timber': 7, 'metal': 6, 'tools': 29, 'energy': 9, 'housing_material': 22, 'medicine': 21, 'lumber': 16, 'food': 16, 'cloth': 16, 'furniture': 10, 'fuel': 3}
- Mines: 26, generators: 9, distributors: 2, lines: 2
- Grid delivered vs demand at end: {'Ironbridge': (509.8, 83.5, 426.3, 0.58), 'Lakeside': (293.9, 0.0, 293.9, 0.5), 'Harrowfield': (196.4, 3.9, 192.5, 0.51)}
- Lantern assembly output (last day): 21.12 (quota 48), store price: $190.50
- Construction capital (after government taxes): $65,412.98
- Unified workforce: 3,016.20, graduates: 320, academia stage: 4
- Construction permits (town system, unchanged): 551 total
- Validation passed: True; gaps: none
- Entity notes written incrementally: 76

## What was NOT built / honest caveats
- No LLM call, no voting/elections, no families/dynasties, no god-mode force/spawn notes, no second country, no rollback, no quarterly/yearly reports.
- No continent government (Aurelia is geography only) and no suburb councils.
- Government tax revenue is deducted from construction capital, not from individual enterprise cash: the governments layer is a fiscal accounting layer on top of the unified backbone, and enterprise-level cash (lantern companies, generator/distributor cash) is not debited by these taxes in this milestone.
- Routed permits are governments-layer decisions for facilities at each scale; the construction world's own town permits continue separately for its enterprises. A routed approval's physical effect is in the governments layer (road factor, grid backing, budget), not a second construction site in the construction world -- otherwise the same facility would be built twice and counted twice.
- Water, grain, herbs and fibre remain potential-capped in the construction backbone; within-town distribution is simplified, as in the unified run.
- If a routed permit was never decided at some level in this run, that level's example above says so plainly rather than inventing one.
