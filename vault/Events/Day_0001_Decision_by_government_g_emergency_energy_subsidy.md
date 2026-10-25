---
event_id: "agent_evt_gov_req_1"
simulation_time: 1.0
event_type: "agent_action_emergency_energy_subsidy"
source: "agent"
forced: false
significance: 0.7
---
# Decision by government_g: emergency_energy_subsidy

> **Simulation Day**: 1.0 | **Type**: `agent_action_emergency_energy_subsidy` | **Source**: `agent`

## Description
Subsidizing power grid to protect industrial employment and reduce public grievances.

## Causal Ancestry
- Caused by: [[evt_drought_001]]

## Affected Entities
- [[grid_g]]
- [[government_g]]

## Canonical State Transitions
- **grid_g** (`energy.electricity_price`): `170.0` $\rightarrow$ `140.0`
- **government_g** (`governance.emergency_reserves`): `100.0` $\rightarrow$ `80.0`
- **factory_g** (`industry.production_rate`): `40.0` $\rightarrow$ `55.0`
- **factory_g** (`industry.employment`): `2000.0` $\rightarrow$ `2750.0`
- **population_g** (`society.household_income`): `2800.0` $\rightarrow$ `3100.0`
- **population_g** (`society.political_grievance`): `0.52` $\rightarrow$ `0.41500000000000004`
