---
event_id: "evt_drought_detailed_001"
simulation_time: 1.0
event_type: "severe_drought"
source: "hazard"
forced: false
significance: 0.95
---
# Severe Drought in Meridian Region

> **Simulation Day**: 1.0 | **Type**: `severe_drought` | **Source**: `hazard`

## Description
Precipitation collapses across Meridian. Households and firms buy up water, the reservoir is drawn down, and water and power prices rise through the whole supply chain.

## Causal Ancestry
*Root / Exogenous event.*

## Affected Entities
- [[Entities/Aurelia/Meridian Region/Valdris/Southport County/Lakeside/Meridian Reservoir|Meridian Reservoir]]

## Canonical State Transitions
- **reservoir_meridian** (`hydrology.storage`): `100.0` $\rightarrow$ `40.0`
- **water_utility** (`market.water_supply`): `100.0` $\rightarrow$ `40.0`
- **water_utility** (`market.water_price`): `50.0` $\rightarrow$ `158.0`
- **dam_meridian** (`energy.generation_mw`): `500.0` $\rightarrow$ `200.0`
- **treatment_lakeside** (`treatment.throughput_percent`): `100.0` $\rightarrow$ `40.0`
- **farm_northfield** (`agriculture.irrigation_available`): `1.0` $\rightarrow$ `0.8`
- **farm_northfield** (`agriculture.crop_yield`): `100.0` $\rightarrow$ `40.0`
- **farm_lakeside** (`agriculture.irrigation_available`): `1.0` $\rightarrow$ `0.8`
- **farm_lakeside** (`agriculture.crop_yield`): `100.0` $\rightarrow$ `40.0`
- **farm_harrow** (`agriculture.irrigation_available`): `1.0` $\rightarrow$ `0.8`
- **farm_harrow** (`agriculture.crop_yield`): `100.0` $\rightarrow$ `40.0`
- **bottling_plant** (`industry.water_cost`): `50.0` $\rightarrow$ `158.0`
- **bottling_plant** (`industry.production_rate`): `100.0` $\rightarrow$ `51.4`
- **bottling_plant** (`industry.profit_margin`): `28.0` $\rightarrow$ `-2.240000000000002`
- **grid_valdris** (`energy.electricity_price`): `50.0` $\rightarrow$ `170.0`
- **pop_farm_labourers** (`workforce.workers`): `520` $\rightarrow$ `208.0`
- **pop_farm_supervisors** (`workforce.workers`): `60` $\rightarrow$ `24.0`
- **pop_farm_labourers** (`workforce.avg_income`): `3000` $\rightarrow$ `2460.0`
- **pop_farm_supervisors** (`workforce.avg_income`): `4600` $\rightarrow$ `4186.0`
- **pop_farm_labourers** (`workforce.grievance`): `0.1` $\rightarrow$ `0.45999999999999996`
- **market_lakeside** (`commerce.food_price`): `100.0` $\rightarrow$ `154.0`
- **pop_harrow_residents** (`society.household_income`): `3600` $\rightarrow$ `3060.0`
- **pop_harrow_residents** (`society.political_grievance`): `0.1` $\rightarrow$ `0.52`
- **steel_plant** (`industry.production_rate`): `100.0` $\rightarrow$ `58.0`
- **hospital_ironbridge** (`services.capacity_percent`): `100.0` $\rightarrow$ `76.0`
- **school_harrowfield** (`services.capacity_percent`): `100.0` $\rightarrow$ `76.0`
- **pop_market_traders** (`workforce.avg_income`): `3400` $\rightarrow$ `3583.6000000000004`
- **government_valdris** (`governance.faction_tension`): `0.2` $\rightarrow$ `0.512`
- **faction_industrial** (`faction.tension`): `0.2` $\rightarrow$ `0.46`
- **faction_agrarian** (`faction.tension`): `0.2` $\rightarrow$ `0.51`
- **faction_fiscal** (`faction.tension`): `0.2` $\rightarrow$ `0.41000000000000003`
- **faction_labour** (`faction.tension`): `0.2` $\rightarrow$ `0.56`
- **faction_green** (`faction.tension`): `0.2` $\rightarrow$ `0.51`
- **bottling_plant** (`industry.employment`): `430.0` $\rightarrow$ `221.02`
- **pop_bottling_line** (`workforce.workers`): `320` $\rightarrow$ `164.48000000000002`
- **pop_bottling_technicians** (`workforce.workers`): `80` $\rightarrow$ `41.120000000000005`
- **pop_bottling_management** (`workforce.workers`): `30` $\rightarrow$ `27.57`
- **pop_bottling_line** (`workforce.avg_income`): `3400` $\rightarrow$ `2986.9`
- **pop_bottling_technicians** (`workforce.avg_income`): `4900` $\rightarrow$ `4423.72`
- **pop_bottling_management** (`workforce.avg_income`): `7800` $\rightarrow$ `7420.92`
- **pop_bottling_line** (`workforce.grievance`): `0.1` $\rightarrow$ `0.39159999999999995`
- **pop_lakeside_residents** (`society.household_income`): `3900` $\rightarrow$ `3483.0119999999997`
- **pop_lakeside_residents** (`society.political_grievance`): `0.1` $\rightarrow$ `0.6075999999999999`
- **steel_plant** (`industry.employment`): `2400.0` $\rightarrow$ `1392.0`
- **pop_steel_labourers** (`workforce.workers`): `1800` $\rightarrow$ `1044.0`
- **pop_steel_technicians** (`workforce.workers`): `450` $\rightarrow$ `261.0`
- **pop_steel_management** (`workforce.workers`): `150` $\rightarrow$ `137.4`
- **pop_steel_labourers** (`workforce.avg_income`): `3800` $\rightarrow$ `3401.0`
- **pop_steel_technicians** (`workforce.avg_income`): `5200` $\rightarrow$ `4763.2`
- **pop_steel_management** (`workforce.avg_income`): `8200` $\rightarrow$ `7855.599999999999`
- **pop_steel_labourers** (`workforce.grievance`): `0.1` $\rightarrow$ `0.352`
- **pop_steel_technicians** (`workforce.grievance`): `0.1` $\rightarrow$ `0.24800000000000005`
- **pop_ironbridge_residents** (`society.household_income`): `4000` $\rightarrow$ `3580.0`
- **pop_ironbridge_residents** (`society.political_grievance`): `0.1` $\rightarrow$ `0.4780000000000001`
- **rail_depot** (`logistics.throughput_percent`): `100.0` $\rightarrow$ `58.0`
- **pop_hospital_staff** (`workforce.grievance`): `0.1` $\rightarrow$ `0.22`
- **pop_school_staff** (`workforce.grievance`): `0.1` $\rightarrow$ `0.22`
- **government_valdris** (`governance.faction_tension`): `0.512` $\rightarrow$ `0.56456`
- **faction_industrial** (`faction.tension`): `0.46` $\rightarrow$ `0.5038`
- **faction_agrarian** (`faction.tension`): `0.51` $\rightarrow$ `0.5538`
- **faction_fiscal** (`faction.tension`): `0.41000000000000003` $\rightarrow$ `0.4538`
- **faction_labour** (`faction.tension`): `0.56` $\rightarrow$ `0.6037999999999999`
- **faction_green** (`faction.tension`): `0.51` $\rightarrow$ `0.5538`
- **pop_hospital_staff** (`workforce.grievance`): `0.22` $\rightarrow$ `0.19`
- **pop_school_staff** (`workforce.grievance`): `0.22` $\rightarrow$ `0.19`
