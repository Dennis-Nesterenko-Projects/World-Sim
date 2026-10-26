# Run Summary -- Economic integrity (ranks 6, 7, 8)

- Run: 75 days, seed 20261024, mode population_growth, capital Ironbridge, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No specific person, pupil, or family was scripted for a specific day.

## Backbone end state

- Operations: 136, construction investment capital $44,469.96, academia stage 4 (graduates 160).
- Demographics total: 27018.8; expansion-ledger total: 27000.0 (must be 27,000, separate ledger, never summed with demographics).
- Settlements operating: 1, settlement population 964.0.

## Rank 6 -- media + policy

- Media companies: 6 (old full-chain run: 31, of which 19 Ironbridge broadcasts from the repeated-upgrade bug).
- Media faction delta (gross, cumulative): 0.1727 {'faction_industrial': 0.17271940099999997}.
- Media influence stock (decaying, capped at 0.25 per faction): {'faction_industrial': 0.12269126842572918}.
- Government factions: {'faction_industrial': 0.9527, 'faction_agrarian': 0.22, 'faction_fiscal': 0.18, 'faction_labour': 1.0, 'faction_green': 1.0}.
- Policy changes: 1 [{'day': 4, 'trigger': 'Green Accord influence 0.22 >= 0.2', 'policy': 'state env_standard', 'old': 0.1, 'new': 0.25, 'reference_score_before': 0.499, 'reference_score_after': 0.472, 'effect': 'later high-risk routed permit scores move with state environmental standard for all permits in Central Province'}]; env_standard end 0.25.

## Rank 7 -- exchange

- Listings: 26, trades: 310, dividends (gross): $27,364.37, dividend tax: $3,809.68, gain tax: $908.86, max price: $78.50, listings at $200: 0.

## Rank 8 -- government debt

- Debt issued: $3,834.82, principal: $1,908.28, repaid (principal): $25.96, interest repaid: $0.01, written off: $1,900.58, defaults: 1, net position (treasury - interest_due): $321,352.95 (old report treasury - total_owed would double-count the shortfall).
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.
