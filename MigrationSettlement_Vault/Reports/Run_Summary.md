# Run Summary -- Migration + settlement backbone (ranks 1, 2)

- Run: 75 days, seed 20261024, mode population_growth, capital Ironbridge, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No specific person, pupil, or family was scripted for a specific day.

## Backbone end state

- Operations: 142, construction investment capital $41,506.08, academia stage 4 (graduates 160).
- Demographics total: 27018.8; expansion-ledger total: 27000.0 (must be 27,000, separate ledger, never summed with demographics).
- Capital fund: $6,500.00 (staff 12).
- Traits (town mean): fear 0.4692, radicalisation 0.3780.

## Rank 1 -- migration fuel + lifecycle

- Settlements operating: 1, settlement population 964.0, migrants total 964.0, counties promoted 0.
- Migration fuel available at day 75: 3468.5 persons (old code, no replenishment, would be fuel minus replenished fuel: 3086.0).
- Replenished: 95.6 units (382.5 persons fuel) from vacant-to-rental conversion, capped at day-1 rental ceilings.
- Closed settlements: 0, merged: 0, returned population: 0.0, debt written off: $0.00, surplus on close: $0.00 (0 in-run is honest: settlement populations only grow in the expansion model, so the closure/merger triggers do not fire in-run; they are proved in tests by forced trigger).
- Town-spawn brake preserved unchanged: growth-triggered starts only when the youngest operating settlement is >= 1,000 people AND >= 400 rental migrants are available; held-not-empty (a candidate with 0 migrants is held, not opened empty) is preserved, and replenishment now lets a held candidate open later when fuel rebuilds.

## Rank 2 -- settlement backbone reach

- Courts operating: 1, court register: 1 cases (decided 1, pending 0, archived-pending 0).  Settlement security cases now take the court verdict rate (0.70) when a settlement court operates, instead of the no-court rate (0.60).
- Services operating: 0 (0 in-run at 75 days: backbone need thresholds are not met by a ~1,000-person settlement; thresholds were NOT lowered).
- Utilities operating: 3, utility subsidy total: $1,136.76 (settlement-government public-good subsidy, recorded as settlement gov spending).
- Telecom operating: 1, telecom subsidy total: $278.62.
- Media operating: 0 (0 in-run at 75 days: viability gate at backbone prices not met; thresholds were NOT lowered).
- Corruption decisions: 2 (active 0, detected 0, convicted 2); payments $150.00, fines paid $150.00, waived $39.33.
- Settlement grievance (measured, no 0.50 baseline): {'Northfield County New Town 1': 0.01005690811563062}.
- Settlement county map: {'Northfield County New Town 1': {'county_id': 'county_northfield', 'county_name': 'Northfield County', 'state': 'Central Province', 'country': 'Valdris', 'own_counties': '-', 'treasury': '2,330.26'}} (county threshold 2,000 unchanged).
- Transport: settlement transport is the pre-existing expansion link enterprises (transport_link) on settlement links; no second transport company was added, to avoid double-counting the same passengers.
- Backbone layers NOT refactored to iterate settlements (see MigrationSettlement.md for per-module reasons): courts, services, communication, media, companies, transport, governments base loops still iterate TOWNS only; settlement reach for those modules is provided by this wrapper layer, not by editing their ledgers.

## Honest caveats

- Settlement facility staff are counts, not hires from a labour pool (no settlement labour pool exists in the backbone ledgers).
- Settlement facilities do not pay backbone corporate tax (they are not backbone companies); settlement media faction influence is a layer index, not a backbone write; settlement telecom nodes do not feed backbone inter-town signals or tech-tree prereqs.
- Settlement utility/telecom subsidies are real settlement-government spending, so they can drain a settlement treasury toward the closure-debt line — that causal chain is intentional.
- Validation: passed: True; gaps: 0
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities.
