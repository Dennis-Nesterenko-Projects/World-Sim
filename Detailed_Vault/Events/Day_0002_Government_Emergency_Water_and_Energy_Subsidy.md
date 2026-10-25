---
event_id: "evt_gov_response_002"
simulation_time: 2.0
event_type: "government_response"
source: "agent"
forced: false
significance: 0.85
---
# Government Emergency Water and Energy Subsidy

> **Simulation Day**: 2.0 | **Type**: `government_response` | **Source**: `agent`

## Description
Facing rising grievance and faction tension, the Government of Valdris subsidises water and electricity from emergency reserves. This eases, but does not erase, the drought cascade.

## Causal Ancestry
- Caused by: [[evt_drought_detailed_001]]

## Affected Entities
- [[Entities/Aurelia/Meridian Region/Valdris/Meridian Water Authority|Meridian Water Authority]]
- [[Entities/Aurelia/Meridian Region/Valdris/Valdris Power Grid|Valdris Power Grid]]
- [[Entities/Aurelia/Meridian Region/Valdris/Government of Valdris|Government of Valdris]]

## Canonical State Transitions
- **water_utility** (`market.water_price`): `158.0` $\rightarrow$ `118.0`
- **grid_valdris** (`energy.electricity_price`): `170.0` $\rightarrow$ `140.0`
- **government_valdris** (`governance.emergency_reserves`): `120.0` $\rightarrow$ `100.0`
- **bottling_plant** (`industry.water_cost`): `158.0` $\rightarrow$ `118.0`
- **bottling_plant** (`industry.production_rate`): `51.4` $\rightarrow$ `69.4`
- **bottling_plant** (`industry.profit_margin`): `-2.240000000000002` $\rightarrow$ `8.959999999999997`
- **steel_plant** (`industry.production_rate`): `58.0` $\rightarrow$ `68.5`
- **hospital_ironbridge** (`services.capacity_percent`): `76.0` $\rightarrow$ `82.0`
- **school_harrowfield** (`services.capacity_percent`): `76.0` $\rightarrow$ `82.0`
- **bottling_plant** (`industry.employment`): `221.02` $\rightarrow$ `298.42`
- **pop_bottling_line** (`workforce.workers`): `164.48000000000002` $\rightarrow$ `222.08`
- **pop_bottling_technicians** (`workforce.workers`): `41.120000000000005` $\rightarrow$ `55.52`
- **pop_bottling_management** (`workforce.workers`): `27.57` $\rightarrow$ `28.47`
- **pop_bottling_line** (`workforce.avg_income`): `2986.9` $\rightarrow$ `3139.9`
- **pop_bottling_technicians** (`workforce.avg_income`): `4423.72` $\rightarrow$ `4600.120000000001`
- **pop_bottling_management** (`workforce.avg_income`): `7420.92` $\rightarrow$ `7561.320000000001`
- **pop_bottling_line** (`workforce.grievance`): `0.39159999999999995` $\rightarrow$ `0.28359999999999996`
- **pop_lakeside_residents** (`society.household_income`): `3483.0119999999997` $\rightarrow$ `3637.452`
- **pop_lakeside_residents** (`society.political_grievance`): `0.6075999999999999` $\rightarrow$ `0.4196`
- **steel_plant** (`industry.employment`): `1392.0` $\rightarrow$ `1644.0000000000002`
- **pop_steel_labourers** (`workforce.workers`): `1044.0` $\rightarrow$ `1233.0`
- **pop_steel_technicians** (`workforce.workers`): `261.0` $\rightarrow$ `308.25`
- **pop_steel_management** (`workforce.workers`): `137.4` $\rightarrow$ `140.55`
- **pop_steel_labourers** (`workforce.avg_income`): `3401.0` $\rightarrow$ `3500.75`
- **pop_steel_technicians** (`workforce.avg_income`): `4763.2` $\rightarrow$ `4872.400000000001`
- **pop_steel_management** (`workforce.avg_income`): `7855.599999999999` $\rightarrow$ `7941.7`
- **pop_steel_labourers** (`workforce.grievance`): `0.352` $\rightarrow$ `0.289`
- **pop_steel_technicians** (`workforce.grievance`): `0.24800000000000005` $\rightarrow$ `0.20599999999999996`
- **pop_ironbridge_residents** (`society.household_income`): `3580.0` $\rightarrow$ `3685.0`
- **pop_ironbridge_residents** (`society.political_grievance`): `0.4780000000000001` $\rightarrow$ `0.38349999999999995`
- **rail_depot** (`logistics.throughput_percent`): `58.0` $\rightarrow$ `68.5`
- **government_valdris** (`governance.faction_tension`): `0.56456` $\rightarrow$ `0.512`
- **faction_industrial** (`faction.tension`): `0.5038` $\rightarrow$ `0.46`
- **faction_agrarian** (`faction.tension`): `0.5538` $\rightarrow$ `0.51`
- **faction_fiscal** (`faction.tension`): `0.4538` $\rightarrow$ `0.41000000000000003`
- **faction_labour** (`faction.tension`): `0.6037999999999999` $\rightarrow$ `0.56`
- **faction_green** (`faction.tension`): `0.5538` $\rightarrow$ `0.51`
