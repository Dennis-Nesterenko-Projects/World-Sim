# Run Summary — Health system

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.  No god-mode interventions were re-applied in this run.
- No hospital opening, disease outbreak, doctor hiring, or patient outcome was scripted for a specific entity.

## Health proof

- Hospitals: 5 formed; operating at end: 5; first hospitals: {'Ironbridge': 3, 'Lakeside': 3, 'Harrowfield': 3, 'Southport County New Town 1': 20, 'Northfield County New Town 2': 38}
- Doctors at end: 10 (graduates 10); nurses 24; support 13
- Disease: cases 723, hospitalisations 97, recovered 673, layer deaths 15, turned away 0, active at end 35
- Disease by town: {'Harrowfield': 133.0, 'Ironbridge': 200.0, 'Lakeside': 139.0, 'Northfield County New Town 2': 142.0, 'Southport County New Town 1': 109.0} (cases)
- Disease by strain: {'strain_a': 324.0, 'strain_b': 232.0, 'strain_c': 167.0} (cases)
- First outbreaks: {('Ironbridge', 'strain_a'): 5, ('Lakeside', 'strain_b'): 5, ('Lakeside', 'strain_c'): 5, ('Harrowfield', 'strain_b'): 7, ('Lakeside', 'strain_a'): 8, ('Harrowfield', 'strain_c'): 8, ('Ironbridge', 'strain_c'): 12, ('Harrowfield', 'strain_a'): 12, ('Ironbridge', 'strain_b'): 20, ('Southport County New Town 1', 'strain_b'): 23, ('Southport County New Town 1', 'strain_c'): 32, ('Northfield County New Town 2', 'strain_b'): 40, ('Northfield County New Town 2', 'strain_a'): 41, ('Southport County New Town 1', 'strain_a'): 45, ('Northfield County New Town 2', 'strain_c'): 51}
- Clinic-demand reference cumulative: 10125 (backbone need rate, NEVER summed with admissions)
- Labour-days lost (layer): 2974

## Construction vs emergency run

- Construction end state: 140 operations, construction investment capital $44,145.84, academia stage 4 (graduates 160).
- Emergency run (comparison): 140 operations, stage 4.

## Honest caveats

- Hospital cash, supply stocks, patient counts, and disease deaths are this layer's ledgers, not backbone totals; backbone ledgers are never mutated.
- Layer disease deaths are abstract and must never be summed with backbone demographics deaths.
- Clinic-demand reference is a backbone need rate, never summed with inpatient admissions.
- Any hospital, disease type, or outcome that did not occur in the run is proved in tests only and reported as a zero in Health.md, not filled.
- Turned away is 0 in this run: beds never bound admissions (occupancy ~0.02-0.14 at end), so capacity limiting admissions is proved in tests only, with an injected large outbreak.
- Doctor shortage worsening is measured via doctor effectiveness (0.67-0.83 at end, doctors at target but training quality below 1.0) and the mortality formula in tests; no town in the run ran with zero doctors.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode interventions in this run, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or hospital/disease names.
