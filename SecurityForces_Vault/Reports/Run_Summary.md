# Run Summary — Security institutions

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No police formation, military deployment, arrest, prison opening, or misconduct case was scripted for a specific entity.

## Security proof

- Forces formed: 6; operating/distressed at end: 6
- Police forces by town (formed day): {'Ironbridge': 3, 'Lakeside': 3, 'Harrowfield': 3, 'Southport County New Town 1': 20, 'Northfield County New Town 2': 38}
- Staff at end: 250 (trained 250); graduates total: 254
- Cases: 95 total, by stage {'closed': 62, 'dismissed': 1, 'acquitted': 16, 'prison': 9, 'court': 3, 'investigation': 4}; by source backbone_dispute 54, patrol 41
- Prison population at end: 9; prison admissions: 33; releases: 24
- Military deployments: 31 ({'crackdown': 17, 'relief': 12, 'engineering': 2}); first: crackdown to Ironbridge day 12
- Oversight cases: 16; sanctioned: 9; cleared: 5; pending: 2; bribe-influence cases: 3
- Shipments: 47 (47 delivered, 0 in transit); quantity shipped 760.0 units
- Layer grievance effect (crackdowns): 0.85; layer trust effect (sanctions): -0.45

## Construction vs god-mode run

- Construction end state: 137 operations, construction investment capital $39,207.06, academia stage 4 (graduates 160).
- God-mode run (comparison): 137 operations, stage 4, capital $38,697.48, graduates 160.

## Honest caveats

- Force cash, supply stocks, prison costs, and oversight fines are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- Layer prison population and backbone court detention overlap by design and must never be summed.
- Police corruption is modelled in this layer's oversight system (layer-ledger payments), not through CorruptionWorld.
- Bail is NOT built in this milestone.
- Any force, pipeline stage, deployment kind, or supply type that did not occur in the run is proved in tests only and reported as a zero in SecurityForces.md, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or force names.
