# Towns + capital

## Expansion mode and thresholds

- Mode run: population_growth (setting EXPANSION_MODE in vespera/towns_capital.py; default "pressure" preserved exactly for worlds that do not opt in, proved in tests).
- Population-growth trigger: demographics total population >= 27,005 (27,000 start + 5, net) AND cumulative births > cumulative deaths, read BEFORE each wrapped step from demographics state.  Pressure alone never starts a candidate in this mode.
- Cap under this option: NO total cap (one candidate at a time still).  The old cap of 2 settlements is lifted only under the population-growth / both options, not in pressure mode.
- Candidate process (unchanged): proto -> charter -> building -> operating; charter routed by scale (county if all origins in one county, state if spanning counties); charter score 0.5 * trust + 0.5 * approval, bar 0.50; building 5 days; housing build cost $18.20/unit; migrants aggregate, subtracted from origins, no population created.
- County promotion: threshold UNCHANGED at 2,000; no new state created in this run (not reached at this scale).

## Towns formed

- Northfield County New Town 1: trigger population_growth, formed day 29, county Northfield County, charter state state_central_province (score 0.62), population 936.0, housing 234 units, gov treasury $3,941.33, enterprises 3 operating, counties promoted 0
- Northfield County New Town 2: trigger population_growth, formed day 38, county Northfield County, charter state state_central_province (score 0.63), population 828.0, housing 207 units, gov treasury $3,764.55, enterprises 3 operating, counties promoted 0
- Northfield County New Town 3: trigger population_growth, formed day 47, county Northfield County, charter state state_central_province (score 0.63), population 718.0, housing 180 units, gov treasury $3,589.13, enterprises 3 operating, counties promoted 0
- Northfield County New Town 4: trigger population_growth, formed day 56, county Northfield County, charter state state_central_province (score 0.64), population 607.6, housing 152 units, gov treasury $4,016.57, enterprises 2 operating, counties promoted 0
- Northfield County New Town 5: trigger population_growth, formed day 65, county Northfield County, charter state state_central_province (score 0.64), population 496.0, housing 124 units, gov treasury $4,280.55, enterprises 1 operating, counties promoted 0
- Northfield County New Town 6: trigger population_growth, formed day 74, county Northfield County, charter state state_central_province (score 0.65), population 319.1, housing 110 units, gov treasury $4,389.95, enterprises 0 operating, counties promoted 0
- Candidate in progress at end of run: Northfield County New Town 7 (trigger population_growth, status charter) — not counted as an operating town.

## Towns NOT formed, and why

- A further town did not open before day 75 because one candidate at a time + 3 charter days + 5 building days puts its opening after the run ends; it is reported as a candidate in progress above, not as an operating town.

## Population accounting

- Expansion-ledger total (origin-remaining + settlements): 27000.0 (must be 27,000; validated).
- Demographics total population (growing ledger, births - deaths): 27018.8.  These are two different ledgers and are NEVER summed: the expansion ledger conserves the 27,000 start, the demographics ledger grows.
- Settlement population total: 3904.7; migrants total: 3904.7.

## Downstream reach per town (empirical, from wrapped layers' own records)

- Northfield County New Town 1: reaches: care_home, food_stock, income_welfare, fire_pricing, emergency_station, hospital, school, security_force, infrastructure, religion_org, innovation_lab, case_register; does not reach: individualisation
- Northfield County New Town 2: reaches: care_home, food_stock, income_welfare, fire_pricing, emergency_station, hospital, school, security_force, infrastructure, innovation_lab, case_register; does not reach: religion_org, individualisation
- Northfield County New Town 3: reaches: care_home, food_stock, income_welfare, fire_pricing, emergency_station, hospital, school, security_force, infrastructure, case_register; does not reach: religion_org, innovation_lab, individualisation
- Northfield County New Town 4: reaches: care_home, food_stock, income_welfare, fire_pricing, emergency_station, hospital, school, security_force, infrastructure; does not reach: religion_org, innovation_lab, individualisation, case_register
- Northfield County New Town 5: reaches: care_home, food_stock, income_welfare, emergency_station, hospital, school, security_force; does not reach: fire_pricing, infrastructure, religion_org, innovation_lab, individualisation, case_register
- Northfield County New Town 6: reaches: food_stock, income_welfare, emergency_station, hospital, school, security_force; does not reach: care_home, fire_pricing, infrastructure, religion_org, innovation_lab, individualisation, case_register

A system listed as not reaching a town is a remaining gap, not filled by assertion.  In particular the case register has no cases for a new town unless a security case or courts dispute is itself town-keyed to that town, which those pipelines are not.

## Capital

- Capital city: Ironbridge, designated day 1, seat of Government of Valdris, holder Chancellor Elena Voss.
- Before this milestone: NO capital city existed as an entity (Ironbridge was the largest town and the Chancellor's reporting seat only).
- Capital administration staff (aggregate): 12; Ironbridge labour supply 4630.4; staff are a claim, NOT subtracted from backbone construction labour.
- Capital fund: seed $5,000.00 + allocations $3,750.00 - spending $2,250.00 = balance $6,500.00 (ledger-only; never deducted from the backbone country treasury, never double-counted with town council spending).
- Capital effect, stated plainly: designation + budget + reporting layer.  No backbone write to Ironbridge population, rent, service demand, or country treasury is claimed.
- The capital is a setting (CAPITAL_TOWN); a future change of capital is a setting change, not a code rewrite.  No purpose-built separate capital town was conjured and no population was moved to create one.
