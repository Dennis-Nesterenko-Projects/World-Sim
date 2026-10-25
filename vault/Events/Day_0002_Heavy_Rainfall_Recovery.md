---
event_id: "evt_rain_002"
simulation_time: 2.0
event_type: "heavy_rainfall"
source: "hazard"
forced: false
significance: 0.6
---
# Heavy Rainfall Recovery

> **Simulation Day**: 2.0 | **Type**: `heavy_rainfall` | **Source**: `hazard`

## Description
Unexpected heavy rains restore some reservoir levels.

## Causal Ancestry
*Root / Exogenous event.*

## Affected Entities
- [[reservoir_g]]

## Canonical State Transitions
- **reservoir_g** (`hydrology.water_level`): `40.0` $\rightarrow$ `80.0`
- **hydro_g** (`energy.generation_mw`): `200.0` $\rightarrow$ `400.0`
- **farm_g** (`agriculture.crop_yield`): `60.0` $\rightarrow$ `100.0`
- **grid_g** (`energy.electricity_price`): `140.0` $\rightarrow$ `90.0`
- **factory_g** (`industry.production_rate`): `55.0` $\rightarrow$ `80.0`
- **factory_g** (`industry.employment`): `2750.0` $\rightarrow$ `4000.0`
- **population_g** (`society.household_income`): `3100.0` $\rightarrow$ `3600.0`
- **population_g** (`society.political_grievance`): `0.41500000000000004` $\rightarrow$ `0.24`
