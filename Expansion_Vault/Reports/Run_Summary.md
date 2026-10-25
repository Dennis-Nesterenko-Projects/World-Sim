# Run Summary — In-country expansion

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No settlement formation, charter, migration wave, or enterprise opening in a new area was scripted for a specific entity.

## Expansion proof

- Settlements: 2 formed; operating at end: 2; firsts: {'settlement_Southport County New Town 1': (18, 'Southport County New Town 1 operating, population 412'), 'settlement_Northfield County New Town 2': (36, 'Northfield County New Town 2 operating, population 412')}.
- Settlement population total: 1,976; total migrants: 1,976 {'Ironbridge': 748, 'Lakeside': 659, 'Harrowfield': 570}.
- Settlement enterprises operating: 6; settlement housing units: 494; settlement unhoused: 0.
- Settlement link passengers delivered: 2,168; freight delivered: 438.
- New counties formed: 0.
- Origin rents at end: {'Ironbridge': 1.73, 'Lakeside': 1.69, 'Harrowfield': 1.62} (media run end: Ironbridge 1.89, Lakeside 1.90, Harrowfield 1.87); origin vacancy at end: {'Ironbridge': 0.175, 'Lakeside': 0.19, 'Harrowfield': 0.214} (media run end: 0.123/0.122/0.127).

## Construction vs media run

- Construction end state: 164 operations, construction investment capital $37,171.74, academia stage 4 (graduates 220).
- Media run (comparison): 164 operations, stage 4, capital $42,904.54, 3 print outlets, 101 coverage records.

## Honest caveats

- Migrants and settlement residents are aggregate population, not named individuals; no family moves to a settlement in this build.
- Settlement enterprises, government, and links are expansion-layer ledgers, NOT shared-registry Companies (see Expansion.md for why); promoting them to registry Companies is a future hook.
- Settlement government seed ($5,000) is a primitive, NOT deducted from a backbone county treasury, to keep backbone government budget reconciliation exact; splitting settlement corporate tax up to county/state/country is the same future hook.
- Backbone service/transport/media demand still uses the constant backbone town populations; the measured origin relief is vacancy and rent, not a backbone demand fall. Crowding remaining is essentially unchanged and is NOT claimed as relief.
- No new county formed in the run (no settlement reached 2,000 population); county formation is proved in tests only. No new state layer is reached or built.
- One candidate settlement at a time; at most two settlements in a run.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or town/county/state names.
