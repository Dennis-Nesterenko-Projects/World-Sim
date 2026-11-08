# Run Summary — Security institutions

- Run: 75 days, seed 20261024, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.
- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No police formation, military deployment, arrest, prison opening, or misconduct case was scripted for a specific entity.

## Security proof

- Forces formed: 6; operating/distressed at end: 6
- Police forces by town (formed day): {'Fenley': 3, 'Wenland': 3, 'Corshire': 3, 'Brenford County New Town 1': 20, 'Thornwick County New Town 2': 38}
- Staff at end: 249 (trained 249); graduates total: 252
- Cases: 114 total, by stage {'closed': 71, 'dismissed': 1, 'acquitted': 20, 'prison': 5, 'court': 2, 'arrested': 3, 'investigation': 12}; by source backbone_dispute 77, patrol 37
- Prison population at end: 5; prison admissions: 32; releases: 27
- Military deployments: 29 ({'crackdown': 15, 'relief': 12, 'engineering': 2}); first: crackdown to Fenley day 12
- Oversight cases: 17; sanctioned: 8; cleared: 8; pending: 1; bribe-influence cases: 4
- Shipments: 47 (47 delivered, 0 in transit); quantity shipped 760.0 units
- Layer grievance effect (crackdowns): 0.75; layer trust effect (sanctions): -0.40

## Construction vs god-mode run

- Construction end state: 176 operations, construction investment capital $6,329.69, academia stage 4 (graduates 240).
- God-mode run (comparison): 137 operations, stage 4, capital $38,697.48, graduates 160.

## Honest caveats

- Force cash, supply stocks, prison costs, and oversight fines are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- Layer prison population and backbone court detention overlap by design and must never be summed.
- Police corruption is modelled in this layer's oversight system (layer-ledger payments), not through CorruptionWorld.
- Bail is NOT built in this milestone.
- Any force, pipeline stage, deployment kind, or supply type that did not occur in the run is proved in tests only and reported as a zero in SecurityForces.md, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or force names.
