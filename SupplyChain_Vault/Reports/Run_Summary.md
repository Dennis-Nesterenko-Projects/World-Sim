# Supply-chain run summary (12 days)

Product: Meridian Field Lantern. Spring Maker halted days 5-6.
Quota pressure: Assembly Plant quota 55 lanterns/day; shortfall raises Assembly Labourers' grievance (see daily reports).

| Day | Assembly spring stock | Assembly output | Distributor stock | Store stock | Store price |
|----:|----------------------:|----------------:|------------------:|------------:|------------:|
| 1 | 25 | 55 | 10 | 70 | $110 |
| 2 | 25 | 55 | 5 | 26 | $124 |
| 3 | 25 | 55 | 16 | 46 | $110 |
| 4 | 25 | 55 | 21 | 56 | $110 |
| 5 | 25 | 55 | 26 | 50 | $110 |
| 6 | 0 | 25 | 31 | 50 | $110 |
| 7 | 0 | 0 | 6 | 50 | $110 |
| 8 | 11 | 44 | 0 | 50 | $110 |
| 9 | 25 | 41 | 0 | 50 | $110 |
| 10 | 41 | 39 | 0 | 17 | $144 |
| 11 | 59 | 37 | 0 | 21 | $136 |
| 12 | 78 | 36 | 0 | 21 | $135 |

## Emergent groups (threshold rule, not scripted)

Thresholds: grievance >= 0.55, cohesion >= 0.60, candidate size >= 20. Growth +10% of parent size/day while above threshold; shrink x0.75/day below threshold, dissolve below minimum size.

- Day 7: Assembly Labourers — Quota Push, Shortage — Ironbridge (emergent_pop_assembly_labourers_ironbridge_quota_push_shortage): FORMED by threshold rule, 31 members, tags quota_push, shortage, influence 0.42, output factor 0.79, wage demand x1.16; effect applies to node_assembly from the next day
- Day 8: Assembly Labourers — Quota Push, Shortage — Ironbridge (emergent_pop_assembly_labourers_ironbridge_quota_push_shortage): active, 36 members, tags quota_push, shortage, influence 0.57, output factor 0.75, wage demand x1.19; effect applies to node_assembly from the next day
- Day 9: Assembly Labourers — Quota Push, Shortage — Ironbridge (emergent_pop_assembly_labourers_ironbridge_quota_push_shortage): active, 41 members, tags quota_push, shortage, influence 0.65, output factor 0.71, wage demand x1.22; effect applies to node_assembly from the next day
- Day 10: Assembly Labourers — Quota Push, Shortage — Ironbridge (emergent_pop_assembly_labourers_ironbridge_quota_push_shortage): active, 45 members, tags quota_push, shortage, influence 0.72, output factor 0.68, wage demand x1.24; effect applies to node_assembly from the next day
- Day 11: Assembly Labourers — Quota Push, Shortage — Ironbridge (emergent_pop_assembly_labourers_ironbridge_quota_push_shortage): active, 48 members, tags quota_push, shortage, influence 0.77, output factor 0.66, wage demand x1.25; effect applies to node_assembly from the next day
- Day 12: Assembly Labourers — Quota Push, Shortage — Ironbridge (emergent_pop_assembly_labourers_ironbridge_quota_push_shortage): active, 48 members, tags quota_push, shortage, influence 0.77, output factor 0.66, wage demand x1.25; effect applies to node_assembly from the next day
- Final active group: Assembly Labourers — Quota Push, Shortage — Ironbridge (emergent_pop_assembly_labourers_ironbridge_quota_push_shortage), 48 members, influence 0.77, output factor 0.66, wage demand x1.25.

Entities in vault at setup: 43 (plus emergent groups written only after they form). Entity notes rewritten across the run (changed only): 222 vs 516 for a full rewrite every day.

Not built in this milestone: no LLM, no voting system, no fixed union template, no ethnic-community system, no hardcoded ethnic identities. Influence is recorded on the subgroup for later management / official / institution use; that influence path is not modelled yet.
