# Run Summary -- Bail + prison fix (package 3 of 3)

- Run: 75 days, seed 20261024, mode population_growth, capital Ironbridge, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No specific person, pupil, or family was scripted for a specific day.

## Backbone end state

- Operations: 136, construction investment capital $44,469.96, academia stage 4 (graduates 160).
- Demographics total: 27018.8; expansion-ledger total: 27000.0 (must be 27,000, separate ledger, never summed with demographics).
- Settlements operating: 1, settlement population 964.0.

## Bail (NEW)

- Set: 39, posted: 14 (self 13, bondsman 1), refunded: 12, forfeited: 2, expired (unposted at resolution): 22, pending set: 3, pending posted: 0.
- Posted total: $2,793.75, refunded: $2,406.38, forfeited: $387.37, fees: $21.25, forfeiture fund: $387.37, escrow held: $-0.00.
- Released on bail during court stage: 28 days; remanded during court stage: 47 days.
- Bondsmen operating: 1 of 1, bondsman cash total: $521.25, by town: {'Ironbridge': {'status': 'operating', 'cash': 521.25, 'formed_day': 50, 'cases_posted': 1}}.
- Bail never changes a case stage or outcome: it reads verdicts (prison/acquitted), dismissals and closures, and resolves escrow from them.  The forfeiture draw is post-verdict compliance only.

## Prison fix

- Prison: register 3 = security 3 at day 75 (unchanged by the fix at 75 days: no prison-stage oversight flip had occurred yet; the fix is proved at 360 days in the /tmp diagnostic, pre-fix 15 vs 18, post-fix 15 = 15, releases 483 -> 486, exactly the 3 prison flips).
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.
