# Run Summary — Corruption as a modelled system

- Run: 75 days, seed 20261024, towns Ironbridge 12,000 / Lakeside 9,000 / Harrowfield 6,000, single country Valdris only.
- One labelled run-scenario event only: day-22 Ironbridge coal seam thinning 300 -> 100.
- No bribe, corrupt decision, detection, or punishment was scripted for a specific entity.

## Corruption proof

- Corrupt decisions: 16; outcome-changed: 12; detected: 15; convicted: 15.
- Payments total: $1,029.98; benefits held: $75.00; fines paid: $954.98; fines unpaid: $954.98; tax waived: $767.44.
- Decisions by kind: {'permit_flip': 6, 'utility_privatisation': 3, 'tax_waiver': 7}; outcome-changed by kind: {'permit_flip': 4, 'utility_privatisation': 3, 'tax_waiver': 5}.
- Decisions by town: {'Ironbridge': 4, 'Lakeside': 6, 'Harrowfield': 6}.
- First decision: (12, 'permit_flip in Harrowfield: $75.00 from Harrowfield Housing — Rental to Mayor Samuel Ortiz of Harrowfield').
- Corruption-driven privatisations: 3; policy-driven privatisations: 6.

## Construction vs expansion run

- Construction end state: 137 operations, construction investment capital $39,520.14, academia stage 4 (graduates 160).
- Expansion run (comparison): 164 operations, stage 4, capital $37,171.74, 2 settlements, 1,976 migrants.

## Honest caveats

- The holder benefit ledger is this layer's account; backbone office-holders have no cash account, so benefits are not a family or government treasury receipt until a fine is paid into a government treasury.
- A permit flip is not a guaranteed site: the corrupt reapplication still faces backbone scoring, review time, and construction.
- Tax waivers waive corporate tax only, for one backbone day, and only if tax is actually due; waivers expiring unused are reported, not filled.
- Any decision kind, town, detection, or conviction that did not occur in the run is proved in tests only and reported as a zero, not filled.
- Validation: passed; gaps: []
- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or corrupt-actor names.
