---
report_type: weekly_report
period_start: 0
period_end: 6
---
# Week 1 -- Detailed World Run

Simulation days **0-6**. This run covers two simulated days: Day 1, the severe drought, and Day 2, the government subsidy response.
- **Committed events**: `2`
- **State transitions in week**: `102`

## Drought Cascade: Before -> After Drought -> After Response
| Measure | Before | After drought | After response |
|---|---|---|---|
| Reservoir storage (mcm) | 100.00 | 40.00 | 40.00 |
| Water price | 50.00 | 158.00 | 118.00 |
| Electricity price | 50.00 | 170.00 | 140.00 |
| Bottling production (%) | 100.00 | 51.40 | 69.40 |
| Bottling margin (%) | 28.00 | -2.24 | 8.96 |
| Steel production (%) | 100.00 | 58.00 | 68.50 |
| Avg farm yield (tons) | 100.00 | 40.00 | 40.00 |
| Steel labourer income | 3800 | 3401 | 3501 |
| Lakeside grievance | 0.10 | 0.61 | 0.42 |
| Ironbridge grievance | 0.10 | 0.48 | 0.38 |
| Government reserves | 120.00 | 120.00 | 100.00 |
| Government faction tension | 0.20 | 0.56 | 0.51 |

## Government and Faction Response
Day 2 was the Government of Valdris emergency water and energy subsidy: water price -40 and electricity price -30, paid from emergency reserves (-20). It eased bottling and steel output but did not restore the reservoir, so production stayed below pre-drought levels.
- **Industrial Bloc tension**: `0.46`
- **Agrarian League tension**: `0.51`
- **Fiscal Conservatives tension**: `0.41`
- **Labour Alliance tension**: `0.56`
- **Green Accord tension**: `0.51`

## Events This Week
- Day 1: [[Events/Day_0001_Severe_Drought_in_Meridian_Region|Severe Drought in Meridian Region]] (severe_drought)
- Day 2: [[Events/Day_0002_Government_Emergency_Water_and_Energy_Subsidy|Government Emergency Water and Energy Subsidy]] (government_response)
