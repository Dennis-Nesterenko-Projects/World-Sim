# Demands & conflict run summary (20 days)

Product: Meridian Field Lantern. Spring Maker halted days 5-6. Assembly quota 55 lanterns/day; shortfall raises Assembly Labourers' grievance.

## Decision rule (vespera/conflict.py, documented in code)

- Authority: Assembly Plant Management, stubbornness 0.95, cash taken from the assembly company each decision day.
- Refusal cost estimate = influence x $20,000, discounted by (1 - 0.60 x stubbornness).
- Concede if cash covers the demand cost AND effective refusal cost >= demand cost AND stubbornness < 0.75; negotiate (50%) if cash/refusal cover at least half; otherwise refuse.
- After a strike, stubbornness >= 0.70 attempts replacement; otherwise it capitulates.
- Replacement: hiring $300 + training $150 per hire; labourers train 0.40/0.60/0.80/0.95 over days 0-3, technicians slower (0.30/0.50/0.70/0.85/0.95); reputation falls 0.30 per attempt and scales future hiring.
- Resentment: grievance decays x0.90/day, resentment x0.98/day; +0.15 per refused day, +0.35 on displacement; effective grievance = grievance + 0.50 x resentment; resentment carries unchanged on split.

| Day | Assembly output | Distributor stock | Store stock | Store price | Conflict stage |
|----:|----------------:|------------------:|------------:|------------:|:---------------|
| 1 | 55 | 10 | 70 | $110 | (see daily reports) |
| 2 | 55 | 5 | 26 | $124 | (see daily reports) |
| 3 | 55 | 16 | 46 | $110 | (see daily reports) |
| 4 | 55 | 21 | 56 | $110 | (see daily reports) |
| 5 | 55 | 26 | 50 | $110 | (see daily reports) |
| 6 | 25 | 31 | 50 | $110 | (see daily reports) |
| 7 | 0 | 6 | 50 | $110 | (see daily reports) |
| 8 | 37 | 0 | 50 | $110 | (see daily reports) |
| 9 | 35 | 0 | 50 | $110 | (see daily reports) |
| 10 | 2 | 0 | 17 | $144 | (see daily reports) |
| 11 | 32 | 0 | 16 | $145 | (see daily reports) |
| 12 | 37 | 0 | 15 | $149 | (see daily reports) |
| 13 | 41 | 0 | 0 | $197 | (see daily reports) |
| 14 | 41 | 0 | 1 | $176 | (see daily reports) |
| 15 | 41 | 0 | 5 | $168 | (see daily reports) |
| 16 | 41 | 0 | 11 | $157 | (see daily reports) |
| 17 | 41 | 0 | 15 | $149 | (see daily reports) |
| 18 | 41 | 0 | 17 | $143 | (see daily reports) |
| 19 | 41 | 0 | 19 | $140 | (see daily reports) |
| 20 | 41 | 0 | 20 | $137 | (see daily reports) |

## Conflict arc

- Day 7: Group formed: Assembly Labourers — Quota Push, Shortage — Ironbridge (31 members, influence 0.42)
- Day 7: Demand made from tags ['quota_push', 'shortage']: Lower the daily production quota ($12,320); Restore supply of the scarce input ($2,000); Raise wages to offset shortage hardship ($1,085); total $15,405
- Day 7: Demand decided: refuse — effective refusal cost $3,635 < demand cost $15,405 after stubbornness discount (stubbornness 0.95), or cash $499,632 does not cover it
- Day 9: Escalated to STRIKE (output multiplier 0.05)
- Day 10: After strike: replace — stubbornness 0.95 >= 0.7 after strike; attempting replacement instead of capitulating
- Day 10: Replacement attempted: needed 45, hired 32, vacant 13, cost $14,400, reputation 1.00 -> 0.70

## Displaced workers & resentment

- Day 10: Displaced group created: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge, 45 members, resentment 0.80
- Day 10: Displaced re-organised: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge — Displaced — Ironbridge, 38 members, influence 0.71
- Final displaced group: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge, 45 members, grievance 0.30, resentment 0.65, effective grievance 0.62, status displaced, town grievance index 0.15.
- Final displaced emergent group: Displaced Assembly Labourers — Quota Push, Shortage — Ironbridge — Displaced — Ironbridge, 45 members, influence 0.53.
- Final replacement: hired 32 of 45, 13 vacant, reputation 0.70.

## End state (day 20)

- Assembly output day 20: 41 vs quota 55 — still depressed (vacancies + training + resentment pressure); management has NOT capitulated, and the displaced group's pressure remains open.
- Entities in vault at setup: 43 (plus emergent/displaced groups written only after they form). Entity notes rewritten across the run (changed only): 385 vs 860 for a full rewrite every day.

Not built in this milestone: no LLM, no voting system, no full official/HOA behaviour (political spillover is scores only), no benefit for displaced workers (income loss is modelled as lost wages, not as a benefit payment). The concession branch (flexible authority concedes, grievance falls, group shrinks) is proved in tests/test_conflict.py, not in this vault run, whose manager is deliberately stubborn so the refusal/replacement arc is the one shown.

Caveat: replacement wage accounting — the supply-chain wage bill is charged on effective (trained) workers; the gap for hired-but-not-yet-productive workers is deducted separately each day in this script and noted in the daily reports.
