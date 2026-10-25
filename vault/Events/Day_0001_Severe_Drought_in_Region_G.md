---
event_id: "evt_drought_001"
simulation_time: 1.0
event_type: "severe_drought"
source: "hazard"
forced: false
significance: 0.9
---
# Severe Drought in Region G

> **Simulation Day**: 1.0 | **Type**: `severe_drought` | **Source**: `hazard`

## Description
Precipitation drops by 70%, draining regional reservoirs.

## Causal Ancestry
*Root / Exogenous event.*

## Affected Entities
- [[reservoir_g]]

## Canonical State Transitions
- **reservoir_g** (`hydrology.water_level`): `100.0` $\rightarrow$ `40.0`
- **hydro_g** (`energy.generation_mw`): `500.0` $\rightarrow$ `200.0`
- **farm_g** (`agriculture.crop_yield`): `100.0` $\rightarrow$ `60.0`
- **grid_g** (`energy.electricity_price`): `50.0` $\rightarrow$ `170.0`
- **factory_g** (`industry.production_rate`): `100.0` $\rightarrow$ `40.0`
- **factory_g** (`industry.employment`): `5000.0` $\rightarrow$ `2000.0`
- **population_g** (`society.household_income`): `4000.0` $\rightarrow$ `2800.0`
- **population_g** (`society.political_grievance`): `0.1` $\rightarrow$ `0.52`
