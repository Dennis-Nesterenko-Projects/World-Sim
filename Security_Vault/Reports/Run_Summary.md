# Security run summary (24 days)

Product: Meridian Field Lantern. Spring Maker halted days 5-6. Assembly quota 55 lanterns/day.

## Security rules (vespera/security.py, documented in code)

- Ironbridge Police: capacity 40, loyalty to Ironbridge town government; Valdris Army Detachment: capacity 300, loyalty to central government. Effectiveness = capacity x loyalty; patrol = 25% of effectiveness.
- Response ladder: monitor -> patrol -> investigate -> arrest -> military, by capability, support, and repeat acts. Deployment has cost and political cost; it is not a free win.
- Insurgent thresholds: effective grievance >= 0.85, resentment >= 0.6, cohesion >= 0.7, after replacement/displacement. No scripted formation day.
- Lone actor: extreme grievance with low cohesion, or a suppressed parent with resentment still high; cooldown 5 days; size 1.
- Crackdown backlash: heavier responses reduce capability more but raise resentment and town grievance more, scaled by sympathy; loyalty falls on high-sympathy crackdowns.

| Day | Assembly output | Store stock | Store price | Conflict stage | Insurgent size | Lone |
|----:|----------------:|------------:|------------:|:---------------|---------------:|-----:|
| 1 | 55 | 70 | $110 | (see daily reports) | 0.0 | 0.0 |
| 2 | 55 | 26 | $124 | (see daily reports) | 0.0 | 0.0 |
| 3 | 55 | 46 | $110 | (see daily reports) | 0.0 | 0.0 |
| 4 | 55 | 56 | $110 | (see daily reports) | 0.0 | 0.0 |
| 5 | 55 | 50 | $110 | (see daily reports) | 0.0 | 0.0 |
| 6 | 25 | 50 | $110 | (see daily reports) | 0.0 | 0.0 |
| 7 | 0 | 50 | $110 | (see daily reports) | 0.0 | 0.0 |
| 8 | 37 | 50 | $110 | (see daily reports) | 0.0 | 0.0 |
| 9 | 35 | 50 | $110 | (see daily reports) | 0.0 | 0.0 |
| 10 | 2 | 17 | $144 | (see daily reports) | 9.5 | 0.0 |
| 11 | 24 | 16 | $145 | (see daily reports) | 10.9 | 0.0 |
| 12 | 28 | 15 | $149 | (see daily reports) | 8.2 | 0.0 |
| 13 | 41 | 0 | $197 | (see daily reports) | 3.3 | 1.0 |
| 14 | 37 | 0 | $187 | (see daily reports) | 3.3 | 1.0 |
| 15 | 41 | 0 | $182 | (see daily reports) | 3.3 | 0.0 |
| 16 | 41 | 7 | $164 | (see daily reports) | 3.3 | 0.0 |
| 17 | 41 | 10 | $159 | (see daily reports) | 3.3 | 0.0 |
| 18 | 41 | 14 | $150 | (see daily reports) | 3.3 | 0.0 |
| 19 | 41 | 17 | $144 | (see daily reports) | 3.3 | 0.0 |
| 20 | 41 | 19 | $140 | (see daily reports) | 3.3 | 0.0 |
| 21 | 41 | 20 | $138 | (see daily reports) | 3.3 | 0.0 |
| 22 | 41 | 20 | $136 | (see daily reports) | 3.3 | 0.0 |
| 23 | 41 | 21 | $136 | (see daily reports) | 3.3 | 0.0 |
| 24 | 41 | 21 | $135 | (see daily reports) | 3.3 | 0.0 |

## Conflict arc

- Day 7: Group formed: Assembly Labourers — Quota Push, Shortage — Ironbridge (31 members, influence 0.42)
- Day 7: Demand made from tags ['quota_push', 'shortage']: total $15,405
- Day 7: Demand decided: refuse
- Day 9: Escalated to STRIKE
- Day 10: After strike: replace
- Day 10: Replacement: hired 32 of 45, vacant 13, cost $14,400, reputation 1.00 -> 0.70

## Displaced workers & resentment

- Day 10: Displaced group created: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge, 45 members, resentment 0.80
- Day 10: Displaced re-organised: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge — Displaced — Ironbridge
- Final displaced group: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge, 45 members, grievance 0.19, resentment 0.80, effective grievance 0.59, town grievance 0.40.

## Security arc

- Day 10: Insurgent subgroup FORMED by threshold rule: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge — Displaced — Ironbridge (10 members, secrecy 0.85, support 0.70, capability 10.4, effective 14.2); parent effective grievance 1.00 >= 0.85, resentment 0.80 >= 0.6, cohesion 0.85 >= 0.7, after replacement
- Day 11: Abstract disruption by insurgent (Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge — Displaced — Ironbridge): effective capability 14.2 > patrol effectiveness 9.0; assembly output multiplier x0.75 today (simulation effect only, no method detail)
- Day 11: Response decided for tomorrow: ARREST by Ironbridge Police in response to today's insurgent disruption (capability 12.0, support 0.70)
- Day 12: ARREST by Ironbridge Police: capability 12.0 -> 6.9, resentment +0.06, town +0.06, loyalty -0.02 -> 0.88, cost $5,000, political 0.05
- Day 12: Abstract disruption by insurgent (Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge — Displaced — Ironbridge): effective capability 9.4 > patrol effectiveness 8.8; assembly output multiplier x0.75 today (simulation effect only, no method detail)
- Day 12: Response decided for tomorrow: MILITARY by Valdris Army Detachment in response to today's insurgent disruption (capability 8.4, support 0.63)
- Day 13: MILITARY by Valdris Army Detachment: capability 8.4 -> 2.7, resentment +0.14, town +0.14, loyalty -0.03 -> 0.92, cost $20,000, political 0.15
- Day 13: Lone actor FORMED by threshold rule after insurgent suppression: Lone actor — Ironbridge — displaced, quota push, shortage (size 1, secrecy 0.85, support 0.48, effective capability 12.8); displaced resentment 0.94 still high
- Day 14: Abstract disruption by lone_actor (Lone actor — Ironbridge — displaced, quota push, shortage): effective capability 12.8 > patrol effectiveness 8.8; assembly output multiplier x0.90 today (simulation effect only, no method detail)
- Day 14: Response decided for tomorrow: ARREST by Ironbridge Police in response to today's lone_actor disruption (capability 12.8, support 0.48)
- Day 15: ARREST by Ironbridge Police: capability 12.8 -> 8.3, resentment +0.05, town +0.05, loyalty -0.01 -> 0.86, cost $5,000, political 0.05
- Day 15: Lone actor detained/removed after arrest (size 0.65)

## End state (day 24)

- Assembly output day 24: 41 vs quota 55
- Ironbridge Police: loyalty 0.86, effectiveness 34.6, budget $90,000, total cost $10,000, political 0.10
- Valdris Army Detachment: loyalty 0.92, effectiveness 277.5, budget $480,000, total cost $20,000, political 0.15
- Insurgent: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge — Displaced — Ironbridge, size 3.3, capability 2.7, suppressed True, acts 2
- Lone actor: none active (see arc for any detained actor), acts 1
- Displaced resentment: 0.80, town grievance: 0.40, accumulated security backlash on town: 0.24
- Entities in vault at setup: 45 (plus emergent/displaced/radical groups written only after they form). Entity notes rewritten across the run (changed only): 488 vs 1080 for a full rewrite every day.

Not built in this milestone: no LLM, no voting system, no full official/HOA behaviour (political spillover is scores only), no benefit for displaced workers. Disruptive acts are abstract simulation effects only (output multiplier for a day); no real-world method detail is modelled or described.
